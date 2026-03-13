from __future__ import annotations

from pathlib import Path

from coderanker.contracts.messages import HandoffRequest
from coderanker.orchestrator.handoff import HandoffManager


def test_create_and_load_handoff(ai_dir: Path) -> None:
    manager = HandoffManager(ai_dir)
    req = HandoffRequest(from_agent="coder", to_agent="reviewer", reason="ready")
    record = manager.create(req)

    loaded = manager.load(record.handoff_id)
    assert loaded.handoff_id == record.handoff_id
    assert loaded.request.to_agent == "reviewer"
    assert loaded.status == "pending"


def test_complete_handoff(ai_dir: Path) -> None:
    manager = HandoffManager(ai_dir)
    req = HandoffRequest(from_agent="planner", to_agent="coder", reason="plan ready")
    record = manager.create(req)

    done = manager.complete(record.handoff_id, accepted=True, notes="accepted")
    assert done.status == "completed"
    assert done.accepted is True
    assert done.notes == "accepted"
    assert done.completed_at is not None


def test_list_pending(ai_dir: Path) -> None:
    manager = HandoffManager(ai_dir)
    one = manager.create(HandoffRequest(from_agent="a", to_agent="b", reason="r1"))
    two = manager.create(HandoffRequest(from_agent="a", to_agent="c", reason="r2"))
    manager.complete(one.handoff_id, accepted=True)

    pending = manager.list_pending()
    ids = {p.handoff_id for p in pending}
    assert two.handoff_id in ids
    assert one.handoff_id not in ids
