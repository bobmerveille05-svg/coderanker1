"""Machine à états centrale de CodeRanker.

SOURCE DE VÉRITÉ UNIQUE pour l'état du projet.
Toute mutation passe par StateManager.transition().
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Optional

from coderanker.core.errors import StateCorruptedError


# ── Enums ─────────────────────────────────────────────────────────────────


class Stage(str, Enum):
    UNINIT = "uninit"
    BRIEFING = "briefing"
    RESEARCH = "research"
    DESIGN = "design"
    PLANNING = "planning"
    EXECUTION = "execution"
    REVIEW = "review"
    ARCHIVE = "archive"
    FAILED = "failed"


# ── ProjectState ──────────────────────────────────────────────────────────


@dataclass
class ProjectState:
    """État courant du projet. Sérialisé dans STATE.json."""

    project_id: str
    stage: Stage = Stage.UNINIT
    active_agent: Optional[str] = None
    run_id: Optional[str] = None
    iteration: int = 0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    tasks_total: int = 0
    tasks_done: int = 0
    needs_approval: bool = False
    has_errors: bool = False
    last_error: Optional[str] = None
    meta: dict = field(default_factory=dict)

    # ── Sérialisation ──────────────────────────────────────────────────

    def to_dict(self) -> dict:
        d = asdict(self)
        d["stage"] = self.stage.value
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "ProjectState":
        data = dict(data)
        data["stage"] = Stage(data["stage"])
        return cls(**data)

    # ── Helpers ────────────────────────────────────────────────────────

    @property
    def progress(self) -> float:
        """Pourcentage d'avancement (0.0 – 1.0)."""
        if self.tasks_total == 0:
            return 0.0
        return self.tasks_done / self.tasks_total

    def touch(self) -> None:
        self.updated_at = time.time()


# ── StateManager ──────────────────────────────────────────────────────────


class StateManager:
    """CRUD atomique sur STATE.json + historique."""

    STATE_FILE = "STATE.json"
    HISTORY_FILE = "state_history.jsonl"

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root)
        self.ai_dir = self.project_root / "project_ai"

    # ── Dirs ───────────────────────────────────────────────────────────

    def ensure_dirs(self) -> None:
        """Crée l'arborescence project_ai/ si nécessaire."""
        dirs = [
            self.ai_dir,
            self.ai_dir / "memory",
            self.ai_dir / "memory" / "checkpoints" / "files",
            self.ai_dir / "memory" / "handoffs",
            self.ai_dir / "memory" / "sessions",
            self.ai_dir / "artifacts",
            self.ai_dir / "runs",
            self.ai_dir / "logs",
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    # ── IO ─────────────────────────────────────────────────────────────

    @property
    def _state_path(self) -> Path:
        return self.ai_dir / self.STATE_FILE

    @property
    def _history_path(self) -> Path:
        return self.ai_dir / "memory" / self.HISTORY_FILE

    def load(self) -> ProjectState:
        """Charge STATE.json. Lève StateCorruptedError si invalide."""
        path = self._state_path
        if not path.exists():
            raise StateCorruptedError(f"STATE.json not found at {path}")
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            return ProjectState.from_dict(data)
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise StateCorruptedError(f"Corrupted STATE.json: {exc}") from exc

    def save(self, state: ProjectState) -> None:
        """Écriture atomique via fichier temporaire + rename."""
        state.touch()
        path = self._state_path
        tmp = path.with_suffix(".tmp")
        data = json.dumps(state.to_dict(), indent=2, ensure_ascii=False)
        tmp.write_text(data, encoding="utf-8")
        os.replace(tmp, path)  # atomique sur POSIX et Windows

    def _append_history(self, state: ProjectState) -> None:
        """Append une entrée dans state_history.jsonl."""
        path = self._history_path
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {**state.to_dict(), "_logged_at": time.time()}
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # ── Transitions ────────────────────────────────────────────────────

    def transition(self, new_stage: Stage, agent: Optional[str] = None) -> ProjectState:
        """Valide et applique une transition d'état.

        Délègue la validation à transitions.py et guards.py.
        """
        from coderanker.core.transitions import validate_transition
        from coderanker.core.guards import check_guards

        state = self.load()

        validate_transition(state.stage, new_stage)  # lève InvalidTransitionError
        guard = check_guards(state, new_stage, self.ai_dir)
        if not guard.passed:
            from coderanker.core.errors import GuardFailedError

            raise GuardFailedError(guard.reason)

        state.stage = new_stage
        state.active_agent = agent
        if new_stage == Stage.EXECUTION:
            state.iteration += 1

        self.save(state)
        self._append_history(state)
        return state

    # ── Init ───────────────────────────────────────────────────────────

    def init_project(self, project_id: str) -> ProjectState:
        """Crée un nouveau projet (STATE.json initial)."""
        self.ensure_dirs()
        state = ProjectState(project_id=project_id)
        self.save(state)
        self._append_history(state)
        return state
