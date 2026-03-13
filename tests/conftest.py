"""Fixtures partagées pour tous les tests CodeRanker."""

from __future__ import annotations

import pytest
from pathlib import Path


@pytest.fixture
def project_root(tmp_path: Path) -> Path:
    """Un répertoire temporaire simulant project_root."""
    return tmp_path


@pytest.fixture
def ai_dir(project_root: Path) -> Path:
    """Crée et retourne project_ai/ dans le répertoire temporaire."""
    ai = project_root / "project_ai"
    ai.mkdir(parents=True)
    (ai / "artifacts").mkdir()
    (ai / "memory" / "checkpoints" / "files").mkdir(parents=True)
    (ai / "memory" / "handoffs").mkdir(parents=True)
    (ai / "memory" / "sessions").mkdir(parents=True)
    (ai / "runs").mkdir()
    (ai / "logs").mkdir()
    return ai
