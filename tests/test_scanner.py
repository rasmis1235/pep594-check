import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pep594_check import (
    scan_pyproject_text,
    scan_python_source,
    scan_requirements_text,
)


class TestPythonSourceScanner(unittest.TestCase):
    def test_clean_code_has_zero_findings(self):
        src = "import json\nfrom pathlib import Path\nfrom .cgi import local_helper\n"
        self.assertEqual([], scan_python_source(src, "app.py"))

    def test_detects_pep594_and_importlib_and_tkinter_tix(self):
        src = (
            "import cgi\n"
            "from audioop import mul\n"
            "from tkinter import tix\n"
            "import importlib\n"
            "mod = importlib.import_module('imghdr')\n"
        )
        findings = scan_python_source(src, "legacy.py", target="3.13")
        modules = [f.module for f in findings]
        self.assertEqual(["cgi", "audioop", "tkinter.tix", "imghdr"], modules)
        self.assertTrue(all(f.severity == "error" for f in findings))

    def test_target_312_excludes_313_removals(self):
        src = "import distutils\nimport cgi\n"
        findings_312 = scan_python_source(src, "setup_like.py", target="3.12")
        self.assertEqual(["distutils"], [f.module for f in findings_312])

        findings_313 = scan_python_source(src, "setup_like.py", target="3.13")
        self.assertEqual(["distutils", "cgi"], [f.module for f in findings_313])

    def test_skips_guarded_imports_by_default_and_warns_when_requested(self):
        src = (
            "import sys\n"
            "try:\n"
            "    import audioop\n"
            "except ImportError:\n"
            "    import audioop_lts as audioop\n"
            "if sys.version_info < (3, 13):\n"
            "    import cgi\n"
        )
        self.assertEqual([], scan_python_source(src, "compat.py", include_guarded=False))
        warned = scan_python_source(src, "compat.py", include_guarded=True)
        self.assertEqual(["audioop", "cgi"], [f.module for f in warned])
        self.assertTrue(all(f.severity == "warning" and f.guarded for f in warned))

    def test_ignores_syntax_error_gracefully(self):
        self.assertEqual([], scan_python_source("def broken(:\n", "bad.py"))


class TestDependencyScanners(unittest.TestCase):
    def test_pyproject_requires_python_and_pydub_without_audioop_lts(self):
        toml_text = (
            '[project]\n'
            'name = "demo"\n'
            'requires-python = ">=3.9,<3.13"\n'
            'dependencies = ["pydub>=0.25"]\n'
        )
        findings = scan_pyproject_text(toml_text, "pyproject.toml", target="3.13")
        self.assertEqual(["requires-python", "pydub"], [f.module for f in findings])

    def test_pyproject_pydub_with_audioop_lts_does_not_warn(self):
        toml_text = (
            '[project]\n'
            'name = "demo"\n'
            'requires-python = ">=3.11"\n'
            'dependencies = ["pydub>=0.25", "audioop-lts>=0.2"]\n'
        )
        self.assertEqual([], scan_pyproject_text(toml_text, "pyproject.toml", target="3.13"))

    def test_pyproject_requires_python_and_pydub_without_audioop_lts_no_tomllib(self):
        from unittest.mock import patch
        import pep594_check.scanner as scanner_mod

        toml_text = (
            '[project]\n'
            'name = "demo"\n'
            'requires-python = ">=3.9,<3.13"\n'
            'dependencies = ["pydub>=0.25"]\n'
        )
        with patch.object(scanner_mod, "tomllib", None):
            findings = scan_pyproject_text(toml_text, "pyproject.toml", target="3.13")
        self.assertEqual(["requires-python", "pydub"], [f.module for f in findings])

    def test_requirements_flags_pdfminer_and_fuzzywuzzy(self):
        reqs = "# legacy\npdfminer==20191125\nfuzzywuzzy>=0.18\n"
        findings = scan_requirements_text(reqs, "requirements.txt", target="3.13")
        self.assertEqual(["pdfminer", "fuzzywuzzy"], [f.module for f in findings])


if __name__ == "__main__":
    unittest.main()
