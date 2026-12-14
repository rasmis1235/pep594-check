"""Output formatters for pep594-check (pretty, json, github)."""
import json

from .scanner import ScanResult


def _escape_github_data(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_github_prop(value: str) -> str:
    return _escape_github_data(value).replace(":", "%3A").replace(",", "%2C")


def format_result(result: ScanResult, fmt: str = "pretty") -> str:
    if fmt == "json":
        return json.dumps(result.to_dict(), indent=2)

    if fmt == "github":
        lines = []
        for f in result.findings:
            level = "error" if f.severity == "error" else "warning"
            file_prop = _escape_github_prop(f.path)
            title_prop = _escape_github_prop(f"{f.pep}: {f.module}")
            msg = _escape_github_data(f"{f.message} Fix: {f.replacement}")
            lines.append(
                f"::{level} file={file_prop},line={f.line},col={f.column},title={title_prop}::{msg}"
            )
        return "\n".join(lines)

    lines = []
    for f in result.findings:
        tag = "ERROR" if f.severity == "error" else "WARN "
        lines.append(f"{tag} {f.path}:{f.line}:{f.column} [{f.pep}] {f.message}")
        lines.append(f"      -> {f.replacement}")
    if lines:
        lines.append("")
    lines.append(
        f"Checked {result.files_checked} file(s) against Python {result.target}: "
        f"{result.errors} error(s), {result.warnings} warning(s)."
    )
    return "\n".join(lines)
