"""Préconditions à vérifier avant chaque transition d'état."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from coderanker.core.state import Stage, ProjectState

# ── Artifacts requis par stage cible ──────────────────────────────────────

REQUIRED_ARTIFACTS: dict[Stage, list[str]] = {
    Stage.UNINIT: [],
    Stage.BRIEFING: [],
    Stage.RESEARCH: ["brief.json"],
    Stage.DESIGN: ["brief.json"],
    Stage.PLANNING: ["brief.json", "design.json"],
    Stage.EXECUTION: ["plan.json"],
    Stage.REVIEW: ["plan.json", "execution_log.json"],
    Stage.ARCHIVE: ["review.json"],
    Stage.FAILED: [],
}

# ── GuardResult ───────────────────────────────────────────────────────────


@dataclass
class GuardResult:
    passed: bool
    reason: str = ""

    @classmethod
    def ok(cls) -> "GuardResult":
        return cls(passed=True)

    @classmethod
    def fail(cls, reason: str) -> "GuardResult":
        return cls(passed=False, reason=reason)


# ── Garde principale ──────────────────────────────────────────────────────


def check_guards(
    state: ProjectState,
    target_stage: Stage,
    ai_dir: Path,
) -> GuardResult:
    """Vérifie toutes les préconditions pour une transition.

    1. Vérifie les artifacts requis sur disque.
    2. Garde spéciale ARCHIVE : review.json doit avoir verdict = "approved".
    3. Garde spéciale EXECUTION (iteration > 1) : pas de verdict "blocked".
    """
    artifacts_dir = ai_dir / "artifacts"

    # 1. Artifacts requis
    required = REQUIRED_ARTIFACTS.get(target_stage, [])
    for name in required:
        path = artifacts_dir / name
        if not path.exists():
            return GuardResult.fail(
                f"Required artifact {name!r} not found before transitioning to {target_stage.value!r}"
            )

    # 2. ARCHIVE nécessite un verdict "approved"
    if target_stage == Stage.ARCHIVE:
        review_path = artifacts_dir / "review.json"
        if review_path.exists():
            import json

            try:
                review = json.loads(review_path.read_text(encoding="utf-8"))
                verdict = review.get("verdict", "")
                if verdict != "approved":
                    return GuardResult.fail(
                        f"Cannot archive: review verdict is {verdict!r}, expected 'approved'"
                    )
            except (json.JSONDecodeError, OSError):
                return GuardResult.fail("Cannot read review.json before archiving")

    # 3. EXECUTION (retry) : pas de verdict "blocked"
    if target_stage == Stage.EXECUTION and state.iteration > 0:
        review_path = artifacts_dir / "review.json"
        if review_path.exists():
            import json

            try:
                review = json.loads(review_path.read_text(encoding="utf-8"))
                if review.get("verdict") == "blocked":
                    return GuardResult.fail(
                        "Cannot retry execution: review verdict is 'blocked', needs replanning"
                    )
            except (json.JSONDecodeError, OSError):
                pass

    return GuardResult.ok()
