"""Command-line interface for pep594-check."""
import argparse
import sys
from typing import Optional, Sequence

from . import __version__
from .formatters import format_result
from .scanner import SUPPORTED_TARGETS, scan_directory


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pep594-check",
        description="Scan Python codebases and dependency files for PEP 594 / Python 3.12-3.14 upgrade blockers.",
    )
    parser.add_argument("targets", nargs="*", help="Files or directories to scan (default: whole repo)")
    parser.add_argument(
        "--target",
        choices=sorted(SUPPORTED_TARGETS.keys()),
        default="3.13",
        help="Target Python version (default: 3.13)",
    )
    parser.add_argument(
        "--format",
        dest="fmt",
        choices=("pretty", "json", "github"),
        default="pretty",
        help="Output format (default: pretty)",
    )
    parser.add_argument("--ignore", action="append", default=[], help="Glob pattern to skip (repeatable)")
    parser.add_argument(
        "--include-guarded",
        action="store_true",
        help="Report imports wrapped in try/except ImportError or sys.version_info guards as warnings",
    )
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors (exit 1)")
    parser.add_argument("--no-git", action="store_true", help="Walk filesystem instead of git ls-files")
    parser.add_argument("--cwd", default=".", help="Root directory to inspect (default: .)")
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        result = scan_directory(
            root_dir=args.cwd,
            target=args.target,
            ignore=args.ignore,
            include_guarded=args.include_guarded,
            use_git=not args.no_git,
            targets=args.targets,
            strict=args.strict,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    output = format_result(result, fmt=args.fmt)
    if output:
        print(output)
    return 0 if result.ok else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
