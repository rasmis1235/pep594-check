# pep594-check

Scan Python codebases and dependency files (`pyproject.toml`, `requirements*.txt`) for **PEP 594** removed standard library modules and **Python 3.12–3.14** upgrade blockers — with drop-in replacement suggestions and **zero runtime dependencies**.

## Why?

Tools like `vermin` detect the *minimum* Python version your code requires, and Ruff's `pyupgrade` rules do not flag removed PEP 594 modules (`cgi`, `audioop`, `imghdr`, `aifc`, `telnetlib`, `pipes`, `uu`, etc.) or `pkg_resources`. `pep594-check` catches every upgrade blocker statically via AST before your team hits `ModuleNotFoundError` in production or CI.

## Quick Start

Run directly with `uvx` or install via `pip`:

```bash
uvx pep594-check
```

```bash
pip install pep594-check
pep594-check
```

## What It Checks

- **Python 3.13 PEP 594 removals:** `aifc`, `audioop`, `cgi`, `cgitb`, `chunk`, `crypt`, `imghdr`, `mailcap`, `msilib`, `nis`, `nntplib`, `ossaudiodev`, `pipes`, `sndhdr`, `spwd`, `sunau`, `telnetlib`, `uu`, `xdrlib`, plus `lib2to3` and `tkinter.tix`.
- **Python 3.12 removals:** `asynchat`, `asyncore`, `distutils`, `imp`, `smtpd`.
- **Packaging removals:** `pkg_resources` (dropped in modern `setuptools`).
- **Smart guard awareness:** Imports inside `try ... except ImportError/ModuleNotFoundError` or `if sys.version_info < ...:` are skipped by default (use `--include-guarded` to show as warnings), and relative imports (`from .cgi import ...`) are ignored.
- **Dependency metadata:** Flags `requires-python` upper bounds (`<3.13`) and known broken packages (`pydub` without `audioop-lts`, `pdfminer`, `fuzzywuzzy`) in `pyproject.toml` and `requirements*.txt`.

## CLI Options

```text
pep594-check [targets...] [options]

  --target {3.12,3.13,3.14}     Target Python version (default: 3.13)
  --format {pretty,json,github} Output format (default: pretty)
  --ignore GLOB                 Glob pattern to skip (repeatable)
  --include-guarded             Warn on guarded fallback imports
  --strict                      Treat warnings as errors (exit 1)
  --no-git                      Walk filesystem instead of git ls-files
  --cwd DIR                     Root directory to inspect (default: .)
```

## pre-commit Hook

```yaml
- repo: https://github.com/rasmis1235/pep594-check
  rev: v0.1.0
  hooks:
    - id: pep594-check
```

## License

MIT
