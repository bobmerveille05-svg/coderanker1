"""Tests pour coderanker.core.guards."""

from __future__ import annotations

import json
import pytest
from pathlib import Path

from coderanker.core.state import Stage, ProjectState
from coderanker.core.guards import check_guards, GuardResult, REQUIRED_ARTIFACTS


class TestGuards:
    def _make_state(self, stage: Stage = Stage.BRIEFING, iteration: int = 0) -> ProjectState:
        return ProjectState(project_id="test", stage=stage, iteration=iteration)

    def _write_artifact(self, ai_dir: Path, name: str, data: dict) -> None:
        path = ai_dir / "artifacts" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    # ── No artifacts required ────────────────────────────────────────

    def test_uninit_always_passes(self, ai_dir: Path):
        state = self._make_state(Stage.UNINIT)
        result = check_guards(state, Stage.BRIEFING, ai_dir)
        assert result.passed

    def test_failed_always_passes(self, ai_dir: Path):
        state = self._make_state(Stage.BRIEFING)
        result = check_guards(state, Stage.FAILED, ai_dir)
        assert result.passed

    # ── Missing artifact → fail ──────────────────────────────────────

    def test_research_requires_brief(self, ai_dir: Path):
        state = self._make_state(Stage.BRIEFING)
        result = check_guards(state, Stage.RESEARCH, ai_dir)
        assert not result.passed
        assert "brief.json" in result.reason

    def test_research_passes_with_brief(self, ai_dir: Path):
        state = self._make_state(Stage.BRIEFING)
        self._write_artifact(ai_dir, "brief.json", {"title": "x"})
        result = check_guards(state, Stage.RESEARCH, ai_dir)
        assert result.passed

    def test_execution_requires_plan(self, ai_dir: Path):
        state = self._make_state(Stage.PLANNING)
        result = check_guards(state, Stage.EXECUTION, ai_dir)
        assert not result.passed
        assert "plan.json" in result.reason

    def test_planning_requires_brief_and_design(self, ai_dir: Path):
        state = self._make_state(Stage.DESIGN)
        # only brief present, missing design
        self._write_artifact(ai_dir, "brief.json", {})
        result = check_guards(state, Stage.PLANNING, ai_dir)
        assert not result.passed
        assert "design.json" in result.reason

    # ── ARCHIVE guard ────────────────────────────────────────────────

    def test_archive_requires_approved_verdict(self, ai_dir: Path):
        state = self._make_state(Stage.REVIEW)
        self._write_artifact(ai_dir, "review.json", {"verdict": "rejected"})
        result = check_guards(state, Stage.ARCHIVE, ai_dir)
        assert not result.passed
        assert "approved" in result.reason

    def test_archive_passes_with_approved(self, ai_dir: Path):
        state = self._make_state(Stage.REVIEW)
        self._write_artifact(ai_dir, "review.json", {"verdict": "approved"})
        result = check_guards(state, Stage.ARCHIVE, ai_dir)
        assert result.passed

    # ── EXECUTION retry guard ────────────────────────────────────────

    def test_execution_retry_blocked_by_blocked_verdict(self, ai_dir: Path):
        state = self._make_state(Stage.REVIEW, iteration=1)
        self._write_artifact(ai_dir, "plan.json", {})
        self._write_artifact(ai_dir, "review.json", {"verdict": "blocked"})
        result = check_guards(state, Stage.EXECUTION, ai_dir)
        assert not result.passed
        assert "blocked" in result.reason

    def test_execution_first_time_no_review_check(self, ai_dir: Path):
        state = self._make_state(Stage.PLANNING, iteration=0)
        self._write_artifact(ai_dir, "plan.json", {})
        result = check_guards(state, Stage.EXECUTION, ai_dir)
        assert result.passed

    # ── REQUIRED_ARTIFACTS completeness ─────────────────────────────

    def test_all_stages_in_required(self):
        for stage in Stage:
            assert stage in REQUIRED_ARTIFACTS
