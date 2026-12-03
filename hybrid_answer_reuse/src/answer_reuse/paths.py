"""Default locations for downloaded data and generated files outside Git."""

import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
"""Root of the ``hybrid_answer_reuse`` project folder."""

REPO_DIR = PROJECT_DIR.parent
"""Monorepo root that holds the shared ``.local-data`` folder."""


def data_dir() -> Path:
    """Return the folder for raw dumps, prepared JSONL files and embedding caches.

    ``ANSWER_REUSE_DATA_DIR`` overrides the default ``<repo>/.local-data/hybrid_answer_reuse``.

    Returns:
        Absolute path of the data folder. It is not created here.
    """
    override = os.environ.get("ANSWER_REUSE_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return REPO_DIR / ".local-data" / "hybrid_answer_reuse"
