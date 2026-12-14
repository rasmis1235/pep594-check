"""pep594-check: Detect PEP 594 removed stdlib modules and Python 3.12-3.14 upgrade blockers."""
from .catalog import KNOWN_BLOCKED_PACKAGES, REMOVED_MODULES, RemovedModuleInfo
from .formatters import format_result
from .scanner import (
    Finding,
    ScanResult,
    scan_directory,
    scan_pyproject_text,
    scan_python_source,
    scan_requirements_text,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "Finding",
    "KNOWN_BLOCKED_PACKAGES",
    "REMOVED_MODULES",
    "RemovedModuleInfo",
    "ScanResult",
    "format_result",
    "scan_directory",
    "scan_pyproject_text",
    "scan_python_source",
    "scan_requirements_text",
]
