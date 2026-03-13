"""Tests pour coderanker.core.transitions."""

from __future__ import annotations

import pytest

from coderanker.core.state import Stage
from coderanker.core.transitions import (
    validate_transition,
    can_transition,
    get_next_stages,
    get_happy_path,
    TRANSITION_MAP,
)
from coderanker.core.errors import InvalidTransitionError


class TestTransitions:
    # ── Transitions valides ──────────────────────────────────────────

    def test_uninit_to_briefing(self):
        validate_transition(Stage.UNINIT, Stage.BRIEFING)  # no raise

    def test_briefing_to_design(self):
        validate_transition(Stage.BRIEFING, Stage.DESIGN)

    def test_briefing_to_research(self):
        validate_transition(Stage.BRIEFING, Stage.RESEARCH)

    def test_execution_to_review(self):
        validate_transition(Stage.EXECUTION, Stage.REVIEW)

    def test_review_to_archive(self):
        validate_transition(Stage.REVIEW, Stage.ARCHIVE)

    def test_any_to_failed(self):
        for stage in [
            Stage.BRIEFING,
            Stage.RESEARCH,
            Stage.DESIGN,
            Stage.PLANNING,
            Stage.EXECUTION,
            Stage.REVIEW,
        ]:
            validate_transition(stage, Stage.FAILED)

    # ── Transitions invalides ────────────────────────────────────────

    def test_uninit_to_execution_invalid(self):
        with pytest.raises(InvalidTransitionError):
            validate_transition(Stage.UNINIT, Stage.EXECUTION)

    def test_archive_is_terminal(self):
        for stage in Stage:
            if stage == Stage.ARCHIVE:
                continue
            with pytest.raises(InvalidTransitionError):
                validate_transition(Stage.ARCHIVE, stage)

    def test_briefing_to_uninit_invalid(self):
        with pytest.raises(InvalidTransitionError):
            validate_transition(Stage.BRIEFING, Stage.UNINIT)

    # ── can_transition ───────────────────────────────────────────────

    def test_can_transition_true(self):
        assert can_transition(Stage.UNINIT, Stage.BRIEFING) is True

    def test_can_transition_false(self):
        assert can_transition(Stage.ARCHIVE, Stage.BRIEFING) is False

    # ── get_next_stages ──────────────────────────────────────────────

    def test_get_next_stages_uninit(self):
        nxt = get_next_stages(Stage.UNINIT)
        assert Stage.BRIEFING in nxt

    def test_get_next_stages_archive_empty(self):
        assert get_next_stages(Stage.ARCHIVE) == []

    # ── get_happy_path ───────────────────────────────────────────────

    def test_happy_path_length(self):
        hp = get_happy_path()
        assert len(hp) == 8

    def test_happy_path_starts_with_uninit(self):
        hp = get_happy_path()
        assert hp[0] == Stage.UNINIT

    def test_happy_path_ends_with_archive(self):
        hp = get_happy_path()
        assert hp[-1] == Stage.ARCHIVE

    # ── TRANSITION_MAP completeness ──────────────────────────────────

    def test_all_stages_in_map(self):
        for stage in Stage:
            assert stage in TRANSITION_MAP, f"Stage {stage} missing from TRANSITION_MAP"
