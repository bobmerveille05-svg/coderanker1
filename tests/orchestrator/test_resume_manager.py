from __future__ import annotations

from pathlib import Path

from coderanker.contracts.execution_events import EventType, ExecutionEvent
from coderanker.core.state import ProjectState, Stage, StateManager
from coderanker.orchestrator.resume_manager import ResumeManager


def test_create_checkpoint_and_load_latest(project_root: Path) -> None:
    sm = StateManager(project_root)
    state = sm.init_project("p1")
    state.stage = Stage.EXECUTION

    rm = ResumeManager(project_root)
    path = rm.create_checkpoint(state, note="before run")
    assert path.exists()

    cp = rm.latest_checkpoint()
    assert cp is not None
    assert cp.note == "before run"
    assert cp.state["stage"] == "execution"


def test_recover_state_returns_project_state(project_root: Path) -> None:
    sm = StateManager(project_root)
    state = sm.init_project("p2")
    state.stage = Stage.REVIEW

    rm = ResumeManager(project_root)
    rm.create_checkpoint(state)
    recovered = rm.recover_state()

    assert recovered is not None
    assert recovered.stage == Stage.REVIEW
    assert recovered.project_id == "p2"


def test_latest_checkpoint_none_when_empty(project_root: Path) -> None:
    sm = StateManager(project_root)
    sm.init_project("p3")
    rm = ResumeManager(project_root)

    assert rm.latest_checkpoint() is None
    assert rm.recover_state() is None


def test_checkpoint_with_event(project_root: Path) -> None:
    sm = StateManager(project_root)
    state = sm.init_project("p4")
    rm = ResumeManager(project_root)

    event = ExecutionEvent(event_type=EventType.CHECKPOINT, stage="planning", data={"k": "v"})
    rm.create_checkpoint(state, event=event)
    cp = rm.latest_checkpoint()

    assert cp is not None
    assert cp.event is not None
    assert cp.event["event_type"] == "checkpoint"
