"""Check that test fixtures stay small, text-only and free of real data blobs."""

from pathlib import Path

ALLOWED_SUFFIXES = {".json", ".yaml", ".txt"}
MAX_BYTES = 64 * 1024


def find_violations(root: Path) -> list[str]:
    """Return one message per policy violation below ``root``."""
    violations: list[str] = []
    if not root.is_dir():
        return violations
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if relative.as_posix() == "README.md":
            continue
        if path.suffix.lower() not in ALLOWED_SUFFIXES:
            violations.append(f"{relative}: extension not allowed")
        if path.stat().st_size >= MAX_BYTES:
            violations.append(f"{relative}: too large (limit {MAX_BYTES} bytes)")
    return violations
