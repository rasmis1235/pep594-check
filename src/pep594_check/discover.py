"""Safe file discovery via `git ls-files -z` or cycle-safe filesystem walks."""
from fnmatch import fnmatch
import os
from pathlib import Path
import subprocess
from typing import List, Sequence, Set

DEFAULT_SKIP_DIRS: Set[str] = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
}


def _is_inside(root: Path, candidate: Path) -> bool:
    try:
        candidate.relative_to(root)
        return True
    except ValueError:
        return False


def _try_git_ls_files(root: Path) -> List[str] | None:
    try:
        inside = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip() != "true":
            return None

        res = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=str(root),
            capture_output=True,
            check=False,
        )
        if res.returncode != 0:
            return None
        parts = [p.decode("utf-8", errors="replace") for p in res.stdout.split(b"\x00") if p]
        return sorted(set(parts))
    except OSError:
        return None


def _walk_dir(root: Path, start: Path, ignore: Sequence[str]) -> List[str]:
    results: List[str] = []
    visited_dirs: Set[Path] = set()

    for current_str, dirnames, filenames in os.walk(start, followlinks=False):
        current = Path(current_str)
        try:
            real_current = current.resolve()
        except OSError:
            dirnames[:] = []
            continue

        if not _is_inside(root, real_current) or real_current in visited_dirs:
            dirnames[:] = []
            continue
        visited_dirs.add(real_current)

        kept_dirs: List[str] = []
        for d in sorted(dirnames):
            if d in DEFAULT_SKIP_DIRS or d.endswith(".egg-info"):
                continue
            rel_dir = (current / d).relative_to(root).as_posix()
            if any(fnmatch(rel_dir, pat) for pat in ignore):
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            full = current / fname
            if full.is_symlink():
                continue
            rel = full.relative_to(root).as_posix()
            if any(fnmatch(rel, pat) for pat in ignore):
                continue
            results.append(rel)

    return sorted(set(results))


def discover_files(
    root: Path,
    use_git: bool = True,
    targets: Sequence[str] = (),
    ignore: Sequence[str] = (),
) -> List[str]:
    root_resolved = root.resolve()

    if use_git and not targets:
        git_files = _try_git_ls_files(root_resolved)
        if git_files is not None:
            return git_files

    if not targets:
        return _walk_dir(root_resolved, root_resolved, ignore)

    results: List[str] = []
    for t in targets:
        candidate = (root_resolved / t).resolve()
        if not _is_inside(root_resolved, candidate):
            raise ValueError(f"Target path escapes root directory: {t}")
        if candidate.is_dir():
            results.extend(_walk_dir(root_resolved, candidate, ignore))
        elif candidate.is_file():
            results.append(candidate.relative_to(root_resolved).as_posix())
    return sorted(set(results))
