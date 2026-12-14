# Changelog

## 0.1.0 - 2026-12-14

- Initial release.
- Added AST scanner for PEP 594 modules (`3.12` / `3.13` / `3.14`), `imp`, `distutils`, `lib2to3`, `tkinter.tix`, `pkg_resources`, and `importlib.import_module(...)`.
- Added fallback-guard detection (`try/except ImportError` and `sys.version_info`).
- Added `pyproject.toml` and `requirements*.txt` dependency checks.
- Added `pretty`, `json`, and `github` formatters plus `.pre-commit-hooks.yaml`.
