"""Tests pour coderanker.core.state — StateManager et ProjectState."""

from __future__ import annotations

import json
import pytest
from pathlib import Path

from coderanker.core.state import Stage, ProjectState, StateManager
from coderanker.core.errors import StateCorruptedError


# ── ProjectState ──────────────────────────────────────────────────────────


class TestProjectState:
    def test_default_stage(self):
        s = ProjectState(project_id="test")
        assert s.stage == Stage.UNINIT

    def test_progress_no_tasks(self):
        s = ProjectState(project_id="test")
        assert s.progress == 0.0

    def test_progress_partial(self):
        s = ProjectState(project_id="test", tasks_total=10, tasks_done=5)
        assert s.progress == 0.5

    def test_progress_full(self):
        s = ProjectState(project_id="test", tasks_total=4, tasks_done=4)
        assert s.progress == 1.0

    def test_to_dict_stage_is_string(self):
        s = ProjectState(project_id="test", stage=Stage.BRIEFING)
        d = s.to_dict()
        assert d["stage"] == "briefing"
        assert isinstance(d["stage"], str)

    def test_roundtrip(self):
        s = ProjectState(project_id="my-proj", stage=Stage.PLANNING, iteration=3)
        s2 = ProjectState.from_dict(s.to_dict())
        assert s2.project_id == "my-proj"
        assert s2.stage == Stage.PLANNING
        assert s2.iteration == 3

    def test_touch_updates_timestamp(self):
        s = ProjectState(project_id="test")
        ts_before = s.updated_at
        import time

        time.sleep(0.01)
        s.touch()
        assert s.updated_at > ts_before


# ── StateManager ──────────────────────────────────────────────────────────


class TestStateManager:
    def test_init_project(self, project_root: Path):
        sm = StateManager(project_root)
        state = sm.init_project("proj-001")
        assert state.project_id == "proj-001"
        assert state.stage == Stage.UNINIT
        assert (project_root / "project_ai" / "STATE.json").exists()

    def test_load_after_init(self, project_root: Path):
        sm = StateManager(project_root)
        sm.init_project("proj-002")
        loaded = sm.load()
        assert loaded.project_id == "proj-002"

    def test_load_missing_raises(self, project_root: Path):
        sm = StateManager(project_root)
        with pytest.raises(StateCorruptedError):
            sm.load()

    def test_load_corrupted_raises(self, project_root: Path):
        sm = StateManager(project_root)
        sm.ensure_dirs()
        (project_root / "project_ai" / "STATE.json").write_text("not json")
        with pytest.raises(StateCorruptedError):
            sm.load()

    def test_save_is_atomic(self, project_root: Path):
        sm = StateManager(project_root)
        sm.init_project("proj-003")
        state = sm.load()
        state.stage = Stage.BRIEFING
        sm.save(state)
        assert not (project_root / "project_ai" / "STATE.tmp").exists()

    def test_history_appended(self, project_root: Path):
        sm = StateManager(project_root)
        sm.init_project("proj-004")
        history_path = project_root / "project_ai" / "memory" / "state_history.jsonl"
        assert history_path.exists()
        lines = history_path.read_text().strip().splitlines()
        assert len(lines) >= 1
