"""Graphe des transitions légales entre stages."""

from __future__ import annotations

from coderanker.core.state import Stage
from coderanker.core.errors import InvalidTransitionError

# ── Graphe ────────────────────────────────────────────────────────────────

TRANSITION_MAP: dict[Stage, set[Stage]] = {
    Stage.UNINIT: {Stage.BRIEFING},
    Stage.BRIEFING: {Stage.DESIGN, Stage.RESEARCH, Stage.FAILED},
    Stage.RESEARCH: {Stage.DESIGN, Stage.PLANNING, Stage.FAILED},
    Stage.DESIGN: {Stage.RESEARCH, Stage.PLANNING, Stage.FAILED},
    Stage.PLANNING: {Stage.EXECUTION, Stage.RESEARCH, Stage.FAILED},
    Stage.EXECUTION: {Stage.REVIEW, Stage.PLANNING, Stage.FAILED},
    Stage.REVIEW: {Stage.EXECUTION, Stage.ARCHIVE, Stage.FAILED},
    Stage.ARCHIVE: set(),
    Stage.FAILED: {Stage.BRIEFING, Stage.PLANNING, Stage.EXECUTION},
}

HAPPY_PATH: list[Stage] = [
    Stage.UNINIT,
    Stage.BRIEFING,
    Stage.RESEARCH,
    Stage.DESIGN,
    Stage.PLANNING,
    Stage.EXECUTION,
    Stage.REVIEW,
    Stage.ARCHIVE,
]

# ── API ───────────────────────────────────────────────────────────────────


def validate_transition(current: Stage, target: Stage) -> None:
    """Lève InvalidTransitionError si la transition n'est pas autorisée."""
    allowed = TRANSITION_MAP.get(current, set())
    if target not in allowed:
        raise InvalidTransitionError(current.value, target.value)


def get_next_stages(current: Stage) -> list[Stage]:
    """Retourne les stages cibles possibles depuis current."""
    return sorted(TRANSITION_MAP.get(current, set()), key=lambda s: s.value)


def get_happy_path() -> list[Stage]:
    """Retourne le chemin nominal du pipeline."""
    return list(HAPPY_PATH)


def can_transition(current: Stage, target: Stage) -> bool:
    """True si la transition est légale."""
    return target in TRANSITION_MAP.get(current, set())
