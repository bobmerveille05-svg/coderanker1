"""Handoff manager — persist and track inter-agent handoffs."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, asdict, field
from pathlib import Path

from coderanker.contracts.messages import HandoffRequest


@dataclass
class HandoffRecord:
    handoff_id: str
    request: HandoffRequest
    status: str = "pending"
    created_at: float = field(default_factory=time.time)
    completed_at: float | None = None
    accepted: bool | None = None
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "handoff_id": self.handoff_id,
            "request": asdict(self.request),
            "status": self.status,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "accepted": self.accepted,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HandoffRecord":
        req = HandoffRequest(**data["request"])
        return cls(
            handoff_id=data["handoff_id"],
            request=req,
            status=data.get("status", "pending"),
            created_at=data.get("created_at", time.time()),
            completed_at=data.get("completed_at"),
            accepted=data.get("accepted"),
            notes=data.get("notes", ""),
        )


class HandoffManager:
    def __init__(self, ai_dir: Path) -> None:
        self.ai_dir = Path(ai_dir)
        self.handoffs_dir = self.ai_dir / "memory" / "handoffs"
        self.handoffs_dir.mkdir(parents=True, exist_ok=True)

    def create(self, request: HandoffRequest) -> HandoffRecord:
        handoff_id = uuid.uuid4().hex[:10]
        record = HandoffRecord(handoff_id=handoff_id, request=request)
        self._save(record)
        return record

    def complete(self, handoff_id: str, accepted: bool, notes: str = "") -> HandoffRecord:
        record = self.load(handoff_id)
        record.status = "completed"
        record.completed_at = time.time()
        record.accepted = accepted
        record.notes = notes
        self._save(record)
        return record

    def load(self, handoff_id: str) -> HandoffRecord:
        path = self._path(handoff_id)
        data = json.loads(path.read_text(encoding="utf-8"))
        return HandoffRecord.from_dict(data)

    def list_pending(self) -> list[HandoffRecord]:
        records: list[HandoffRecord] = []
        for path in sorted(self.handoffs_dir.glob("*.json")):
            try:
                rec = HandoffRecord.from_dict(json.loads(path.read_text(encoding="utf-8")))
            except Exception:
                continue
            if rec.status == "pending":
                records.append(rec)
        return records

    def _path(self, handoff_id: str) -> Path:
        return self.handoffs_dir / f"{handoff_id}.json"

    def _save(self, record: HandoffRecord) -> None:
        path = self._path(record.handoff_id)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
