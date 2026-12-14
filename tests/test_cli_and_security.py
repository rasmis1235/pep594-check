import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pep594_check import format_result, scan_directory
from pep594_check.cli import main as cli_main
from pep594_check.scanner import Finding, ScanResult


class TestDiscoverCliAndSecurity(unittest.TestCase):
    def test_cli_detects_findings_and_outputs_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("import cgi\n", encoding="utf-8")
            (root / "ok.py").write_text("import json\n", encoding="utf-8")

            rc = cli_main(["--cwd", tmp, "--no-git", "--format", "json"])
            self.assertEqual(1, rc)

            res = scan_directory(tmp, use_git=False)
            self.assertFalse(res.ok)
            self.assertEqual(2, res.files_checked)
            self.assertEqual(1, res.errors)
            parsed = json.loads(format_result(res, fmt="json"))
            self.assertEqual("cgi", parsed["findings"][0]["module"])

    def test_git_mode_respects_gitignore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
            (root / ".gitignore").write_text("ignored_dir/\n", encoding="utf-8")
            (root / "ignored_dir").mkdir()
            (root / "ignored_dir" / "old.py").write_text("import cgi\n", encoding="utf-8")
            (root / "clean.py").write_text("import pathlib\n", encoding="utf-8")

            res = scan_directory(tmp, use_git=True)
            self.assertTrue(res.ok)
            self.assertEqual(1, res.files_checked)

    def test_security_rejects_escaping_target_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "repo"
            sub.mkdir()
            (Path(tmp) / "secret.py").write_text("import cgi\n", encoding="utf-8")

            with self.assertRaises(ValueError):
                scan_directory(str(sub), use_git=False, targets=["../secret.py"])

            self.assertEqual(2, cli_main(["--cwd", str(sub), "--no-git", "../secret.py"]))

    def test_security_escapes_github_annotation_characters(self):
        res = ScanResult(
            ok=False,
            target="3.13",
            files_checked=1,
            errors=1,
            warnings=0,
            findings=[
                Finding(
                    path="evil%0A::error::x:y,z\r\n.py",
                    line=1,
                    column=1,
                    module="cgi",
                    severity="error",
                    pep="PEP 594",
                    removed_in="3.13",
                    message="bad\nline%2",
                    replacement="urllib.parse",
                )
            ],
        )
        out = format_result(res, fmt="github")
        self.assertNotIn("\n", out)
        self.assertNotIn("\r", out)
        self.assertIn("%250A%3A%3Aerror%3A%3Ax%3Ay%2Cz%0D%0A.py", out)
        self.assertIn("bad%0Aline%252", out)

    def test_strict_promotes_warnings_to_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("pdfminer==20191125\n", encoding="utf-8")

            non_strict = scan_directory(tmp, use_git=False, strict=False)
            self.assertTrue(non_strict.ok)
            self.assertEqual(1, non_strict.warnings)

            strict_res = scan_directory(tmp, use_git=False, strict=True)
            self.assertFalse(strict_res.ok)
            self.assertEqual(1, strict_res.errors)


if __name__ == "__main__":
    unittest.main()
