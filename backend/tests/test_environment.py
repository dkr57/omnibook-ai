"""Zero-local-model / storage guard — Agentic QA test #1."""

from __future__ import annotations

from pathlib import Path

# Model weight extensions that must not exceed the size threshold
WEIGHT_SUFFIXES = (".safetensors", ".ckpt", ".bin", ".gguf")
MAX_BYTES = 50 * 1024 * 1024  # 50 MB

# Directories that are safe to skip while scanning
SKIP_DIR_NAMES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".tox",
    "dist",
    "build",
}


def _project_root() -> Path:
    # backend/tests/ → project root (阅读project)
    return Path(__file__).resolve().parents[2]


def _iter_weight_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.suffix.lower() in WEIGHT_SUFFIXES:
            yield path


def test_no_huge_local_model_weight_files():
    root = _project_root()
    assert root.is_dir()

    offenders = []
    for path in _iter_weight_files(root):
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > MAX_BYTES:
            offenders.append((str(path.relative_to(root)), size))

    assert not offenders, (
        "Found model weight files larger than 50MB (forbidden on host):\n"
        + "\n".join(f"  {p} ({sz / (1024 * 1024):.1f} MB)" for p, sz in offenders)
    )
