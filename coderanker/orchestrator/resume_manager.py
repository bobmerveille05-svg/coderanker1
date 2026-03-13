"""Resume manager — lightweight checkpoint save/load for crash recovery."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from coderanker.contracts.execution_events import ExecutionEvent
from coderanker.core.state import ProjectState, StateManager


@dataclass
class CheckpointRecord:
    checkpoint_id: str
    created_at: float
    state: dict[str, Any]
    note: str = ""
    event: dict[str, Any] | None = None


class ResumeManager:
    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root)
        self.state_manager = StateManager(self.project_root)
        self.sessions_dir = self.state_manager.ai_dir / "memory" / "sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def create_checkpoint(
        self,
        state: ProjectState,
        note: str = "",
        event: ExecutionEvent | None = None,
    ) -> Path:
        checkpoint_id = uuid.uuid4().hex[:12]
        payload = CheckpointRecord(
            checkpoint_id=checkpoint_id,
            created_at=time.time(),
            state=state.to_dict(),
            note=note,
            event=event.to_dict() if event else None,
        )

        path = self.sessions_dir / f"checkpoint_{payload.created_at:.6f}_{checkpoint_id}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload.__dict__, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        return path

    def latest_checkpoint_path(self) -> Path | None:
        checkpoints = sorted(
            self.sessions_dir.glob("checkpoint_*.json"), key=lambda p: p.stat().st_mtime
        )
        if not checkpoints:
            return None
        return checkpoints[-1]

    def latest_checkpoint(self) -> CheckpointRecord | None:
        path = self.latest_checkpoint_path()
        if path is None:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return CheckpointRecord(**data)

    def recover_state(self) -> ProjectState | None:
        cp = self.latest_checkpoint()
        if cp is None:
            return None
        return ProjectState.from_dict(cp.state)
