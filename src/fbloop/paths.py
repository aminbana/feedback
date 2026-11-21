"""Filesystem locations. Everything is relative to the repo root unless overridden by env vars,
so the repo can be copied to another machine and run as is.

    FBLOOP_DATA   datasets, test cases, compiled checkers, sandbox helper   (default: <repo>/data)
    FBLOOP_TMP    parent of the per-run temporary folders                   (default: system temp dir)
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIGS_DIR = REPO_ROOT / "configs"
PROMPTS_DIR = REPO_ROOT / "prompts"


def data_root() -> Path:
    return Path(os.environ.get("FBLOOP_DATA") or REPO_ROOT / "data").resolve()


def tmp_root() -> Path:
    return Path(os.environ.get("FBLOOP_TMP") or tempfile.gettempdir()).resolve()


def resolve_repo_path(p: str | os.PathLike) -> Path:
    """Relative paths in configs are relative to the repo root, not the CWD."""
    p = Path(p).expanduser()
    return p if p.is_absolute() else (REPO_ROOT / p)
