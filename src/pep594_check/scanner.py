"""Static AST and dependency scanners for PEP 594 / Python 3.12-3.14 blockers."""
import ast
from dataclasses import asdict, dataclass
from fnmatch import fnmatch
from pathlib import Path
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]

from .catalog import KNOWN_BLOCKED_PACKAGES, REMOVED_MODULES, RemovedModuleInfo
from .discover import discover_files

MAX_FILE_BYTES = 5 * 1024 * 1024
SUPPORTED_TARGETS: Dict[str, Tuple[int, int]] = {
    "3.12": (3, 12),
    "3.13": (3, 13),
    "3.14": (3, 14),
}

REQ_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
UPPER_BOUND_RE = re.compile(r"<\s*=?\s*3\.(\d+)")
PYPROJECT_REQ_PY_RE = re.compile(r'requires-python\s*=\s*["\']([^"\']+)["\']')


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    column: int
    module: str
    severity: str  # "error" | "warning"
    pep: str
    removed_in: str
    message: str
    replacement: str
    guarded: bool = False


@dataclass(frozen=True)
class ScanResult:
    ok: bool
    target: str
    files_checked: int
    errors: int
    warnings: int
    findings: List[Finding]

    def to_dict(self) -> Dict[str, object]:
        return {
            "ok": self.ok,
            "target": self.target,
            "files_checked": self.files_checked,
            "errors": self.errors,
            "warnings": self.warnings,
            "findings": [asdict(f) for f in self.findings],
        }


def _match_removed(module_name: str, target_ver: Tuple[int, int]) -> Optional[RemovedModuleInfo]:
    if not module_name:
        return None
    if module_name in REMOVED_MODULES:
        info = REMOVED_MODULES[module_name]
        return info if info.removed_in <= target_ver else None
    top = module_name.split(".", 1)[0]
    if top in REMOVED_MODULES:
        info = REMOVED_MODULES[top]
        return info if info.removed_in <= target_ver else None
    return None


def _handler_catches_import_error(node: ast.Try) -> bool:
    for handler in node.handlers:
        if handler.type is None:
            return True
        names: List[str] = []
        if isinstance(handler.type, ast.Name):
            names.append(handler.type.id)
        elif isinstance(handler.type, ast.Tuple):
            for elt in handler.type.elts:
                if isinstance(elt, ast.Name):
                    names.append(elt.id)
        if any(n in ("ImportError", "ModuleNotFoundError", "Exception", "BaseException") for n in names):
            return True
    return False


def _is_version_info_guard(test: ast.AST) -> bool:
    if isinstance(test, ast.Compare) and isinstance(test.left, ast.Attribute):
        if (
            isinstance(test.left.value, ast.Name)
            and test.left.value.id == "sys"
            and test.left.attr == "version_info"
        ):
            return True
    return False


class _ImportVisitor(ast.NodeVisitor):
    def __init__(self, path: str, target_ver: Tuple[int, int], include_guarded: bool) -> None:
        self.path = path
        self.target_ver = target_ver
        self.include_guarded = include_guarded
        self._guard_depth = 0
        self.findings: List[Finding] = []

    def _record(self, node: ast.AST, info: RemovedModuleInfo, raw_name: str) -> None:
        guarded = self._guard_depth > 0
        if guarded and not self.include_guarded:
            return
        ver_str = f"{info.removed_in[0]}.{info.removed_in[1]}"
        severity = "warning" if guarded else "error"
        suffix = " (inside fallback guard)" if guarded else ""
        self.findings.append(
            Finding(
                path=self.path,
                line=getattr(node, "lineno", 1),
                column=getattr(node, "col_offset", 0) + 1,
                module=raw_name,
                severity=severity,
                pep=info.pep,
                removed_in=ver_str,
                message=f"'{raw_name}' was removed in Python {ver_str} ({info.pep}){suffix}.",
                replacement=info.replacement,
                guarded=guarded,
            )
        )

    def visit_Try(self, node: ast.Try) -> None:
        catches = _handler_catches_import_error(node)
        if catches:
            self._guard_depth += 1
        try:
            for stmt in node.body:
                self.visit(stmt)
        finally:
            if catches:
                self._guard_depth -= 1
        for handler in node.handlers:
            self.visit(handler)
        for stmt in node.orelse:
            self.visit(stmt)
        for stmt in node.finalbody:
            self.visit(stmt)

    def visit_If(self, node: ast.If) -> None:
        guarded = _is_version_info_guard(node.test)
        if guarded:
            self._guard_depth += 1
        try:
            for stmt in node.body:
                self.visit(stmt)
        finally:
            if guarded:
                self._guard_depth -= 1
        for stmt in node.orelse:
            self.visit(stmt)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            info = _match_removed(alias.name, self.target_ver)
            if info is not None:
                self._record(node, info, alias.name)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        # Relative imports (`from .cgi import ...`) refer to local modules, not stdlib.
        if node.level and node.level > 0:
            return
        mod = node.module or ""
        info = _match_removed(mod, self.target_ver)
        if info is not None:
            self._record(node, info, mod)
            return
        # Handle `from tkinter import tix`.
        if mod == "tkinter":
            for alias in node.names:
                full = f"tkinter.{alias.name}"
                sub_info = _match_removed(full, self.target_ver)
                if sub_info is not None:
                    self._record(node, sub_info, full)

    def visit_Call(self, node: ast.Call) -> None:
        if (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "import_module"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "importlib"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            mod = node.args[0].value
            info = _match_removed(mod, self.target_ver)
            if info is not None:
                self._record(node, info, mod)
        self.generic_visit(node)


def scan_python_source(
    source: str,
    rel_path: str,
    target: str = "3.13",
    include_guarded: bool = False,
) -> List[Finding]:
    """Scan Python source text for removed stdlib / packaging imports."""
    target_ver = SUPPORTED_TARGETS[target]
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError:
        return []
    visitor = _ImportVisitor(rel_path, target_ver, include_guarded)
    visitor.visit(tree)
    return visitor.findings


def _normalize_pkg_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _check_requires_python(rel_path: str, spec: str, target_ver: Tuple[int, int]) -> List[Finding]:
    findings: List[Finding] = []
    for m in UPPER_BOUND_RE.finditer(spec):
        minor = int(m.group(1))
        if (3, minor) <= target_ver:
            findings.append(
                Finding(
                    path=rel_path,
                    line=1,
                    column=1,
                    module="requires-python",
                    severity="warning",
                    pep="Metadata",
                    removed_in=f"{target_ver[0]}.{target_ver[1]}",
                    message=f"requires-python='{spec}' restricts Python <3.{minor} (blocks {target_ver[0]}.{target_ver[1]}).",
                    replacement="Test on the target Python version and widen or remove the upper bound.",
                    guarded=False,
                )
            )
    return findings


def _check_dependency_names(
    rel_path: str,
    dep_entries: Sequence[Tuple[int, str]],
    target_ver: Tuple[int, int],
) -> List[Finding]:
    if target_ver < (3, 13):
        return []
    names_present: Set[str] = {_normalize_pkg_name(name) for _, name in dep_entries}
    findings: List[Finding] = []
    for line_no, raw_name in dep_entries:
        norm = _normalize_pkg_name(raw_name)
        if norm == "pydub" and "audioop-lts" in names_present:
            continue
        if norm in KNOWN_BLOCKED_PACKAGES:
            findings.append(
                Finding(
                    path=rel_path,
                    line=line_no,
                    column=1,
                    module=raw_name,
                    severity="warning",
                    pep="Dependency",
                    removed_in="3.13",
                    message=f"Dependency '{raw_name}' has known Python 3.13+ issues.",
                    replacement=KNOWN_BLOCKED_PACKAGES[norm],
                    guarded=False,
                )
            )
    return findings


def _extract_pyproject_deps_fallback(text: str) -> List[Tuple[int, str]]:
    """Extract PEP 621 dependencies when Python <3.11 lacks stdlib tomllib."""
    dep_entries: List[Tuple[int, str]] = []
    section = ""
    in_list = False
    list_buf: List[str] = []
    list_start_line = 1

    for idx, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.split("#", 1)[0].strip()
        if not stripped:
            continue
        if stripped.startswith("[") and not in_list:
            section = stripped.strip("[] ").lower()
            continue

        is_dep_line = (
            section == "project" and stripped.startswith("dependencies")
        ) or section == "project.optional-dependencies"

        if in_list:
            list_buf.append(stripped)
            if "]" in stripped:
                in_list = False
                joined = " ".join(list_buf)
                for q in re.findall(r"""(['"])([^'"]+)\1""", joined):
                    m = REQ_NAME_RE.match(q[1])
                    if m:
                        dep_entries.append((list_start_line, m.group(1)))
                list_buf = []
            continue

        if is_dep_line and "=" in stripped:
            _, rhs = stripped.split("=", 1)
            rhs = rhs.strip()
            if "[" in rhs and "]" in rhs:
                for q in re.findall(r"""(['"])([^'"]+)\1""", rhs):
                    m = REQ_NAME_RE.match(q[1])
                    if m:
                        dep_entries.append((idx, m.group(1)))
            elif "[" in rhs:
                in_list = True
                list_start_line = idx
                list_buf = [rhs]

    return dep_entries


def scan_pyproject_text(text: str, rel_path: str, target: str = "3.13") -> List[Finding]:
    target_ver = SUPPORTED_TARGETS[target]
    findings: List[Finding] = []
    dep_entries: List[Tuple[int, str]] = []

    if tomllib is not None:
        try:
            data = tomllib.loads(text)
        except Exception:
            return []
        project = data.get("project") if isinstance(data, dict) else None
        if isinstance(project, dict):
            req_py = project.get("requires-python")
            if isinstance(req_py, str):
                findings.extend(_check_requires_python(rel_path, req_py, target_ver))
            deps = project.get("dependencies")
            if isinstance(deps, list):
                for item in deps:
                    if isinstance(item, str):
                        m = REQ_NAME_RE.match(item)
                        if m:
                            dep_entries.append((1, m.group(1)))
            opt = project.get("optional-dependencies")
            if isinstance(opt, dict):
                for items in opt.values():
                    if isinstance(items, list):
                        for item in items:
                            if isinstance(item, str):
                                m = REQ_NAME_RE.match(item)
                                if m:
                                    dep_entries.append((1, m.group(1)))
    else:
        m = PYPROJECT_REQ_PY_RE.search(text)
        if m:
            findings.extend(_check_requires_python(rel_path, m.group(1), target_ver))
        dep_entries.extend(_extract_pyproject_deps_fallback(text))

    findings.extend(_check_dependency_names(rel_path, dep_entries, target_ver))
    return findings


def scan_requirements_text(text: str, rel_path: str, target: str = "3.13") -> List[Finding]:
    target_ver = SUPPORTED_TARGETS[target]
    dep_entries: List[Tuple[int, str]] = []
    for idx, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        m = REQ_NAME_RE.match(line)
        if m:
            dep_entries.append((idx, m.group(1)))
    return _check_dependency_names(rel_path, dep_entries, target_ver)


def _is_requirements_file(name: str) -> bool:
    lower = name.lower()
    return lower == "requirements.txt" or (lower.startswith("requirements") and lower.endswith(".txt"))


def scan_directory(
    root_dir: str,
    target: str = "3.13",
    ignore: Sequence[str] = (),
    include_guarded: bool = False,
    use_git: bool = True,
    targets: Sequence[str] = (),
    strict: bool = False,
) -> ScanResult:
    """Scan a repository or target paths for PEP 594 / Python upgrade blockers."""
    if target not in SUPPORTED_TARGETS:
        raise ValueError(f"Unsupported target '{target}'. Expected one of: {', '.join(SUPPORTED_TARGETS)}")

    root = Path(root_dir).resolve()
    rel_paths = discover_files(root, use_git=use_git, targets=targets, ignore=ignore)

    findings: List[Finding] = []
    checked = 0

    for rel in rel_paths:
        if any(fnmatch(rel, pat) for pat in ignore):
            continue
        full = root / rel
        if not full.is_file():
            continue
        try:
            if full.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue

        name = full.name
        if name.endswith(".py"):
            checked += 1
            try:
                source = full.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            findings.extend(scan_python_source(source, rel, target=target, include_guarded=include_guarded))
        elif name == "pyproject.toml":
            checked += 1
            try:
                text = full.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            findings.extend(scan_pyproject_text(text, rel, target=target))
        elif _is_requirements_file(name):
            checked += 1
            try:
                text = full.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            findings.extend(scan_requirements_text(text, rel, target=target))

    if strict:
        findings = [
            Finding(
                path=f.path,
                line=f.line,
                column=f.column,
                module=f.module,
                severity="error",
                pep=f.pep,
                removed_in=f.removed_in,
                message=f.message,
                replacement=f.replacement,
                guarded=f.guarded,
            )
            for f in findings
        ]

    findings.sort(key=lambda f: (f.path, f.line, f.column, f.module))
    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")
    return ScanResult(
        ok=(errors == 0),
        target=target,
        files_checked=checked,
        errors=errors,
        warnings=warnings,
        findings=findings,
    )
