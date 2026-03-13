"""StageRouter — résout quel agent doit traiter un stage donné.

La table de routage est statique par défaut mais peut être surchargée
à l'instanciation pour des pipelines custom.
"""

from __future__ import annotations

from coderanker.core.state import Stage
from coderanker.core.errors import AgentNotFoundError


# ── Table de routage par défaut ───────────────────────────────────────────

DEFAULT_ROUTING: dict[str, str] = {
    Stage.BRIEFING.value: "summarizer",
    Stage.RESEARCH.value: "researcher",
    Stage.DESIGN.value: "researcher",  # le researcher peut aussi faire du design
    Stage.PLANNING.value: "planner",
    Stage.EXECUTION.value: "coder",
    Stage.REVIEW.value: "reviewer",
    # ARCHIVE et FAILED n'ont pas d'agent actif
}


class StageRouter:
    """Résout le nom de l'agent responsable d'un stage.

    Usage::

        router = StageRouter()
        agent_name = router.resolve("briefing")   # → "summarizer"
    """

    def __init__(self, routing: dict[str, str] | None = None) -> None:
        self._routing: dict[str, str] = dict(DEFAULT_ROUTING)
        if routing:
            self._routing.update(routing)

    # ── Resolution ────────────────────────────────────────────────────

    def resolve(self, stage: str | Stage) -> str:
        """Retourne le nom de l'agent pour un stage.

        Args:
            stage: Valeur du stage (str ou enum Stage).

        Returns:
            Nom de l'agent enregistré pour ce stage.

        Raises:
            AgentNotFoundError: Si aucun agent n'est configuré pour ce stage.
        """
        key = stage.value if isinstance(stage, Stage) else str(stage)
        if key not in self._routing:
            raise AgentNotFoundError(f"<no agent for stage={key!r}>")
        return self._routing[key]

    def has_agent(self, stage: str | Stage) -> bool:
        """True si un agent est configuré pour ce stage."""
        key = stage.value if isinstance(stage, Stage) else str(stage)
        return key in self._routing

    # ── Configuration ─────────────────────────────────────────────────

    def register(self, stage: str | Stage, agent_name: str) -> None:
        """Enregistre ou remplace le routage pour un stage."""
        key = stage.value if isinstance(stage, Stage) else str(stage)
        self._routing[key] = agent_name

    def unregister(self, stage: str | Stage) -> None:
        """Supprime le routage pour un stage."""
        key = stage.value if isinstance(stage, Stage) else str(stage)
        self._routing.pop(key, None)

    def list_routes(self) -> dict[str, str]:
        """Retourne une copie de la table de routage."""
        return dict(self._routing)

    # ── Stage sequence helpers ─────────────────────────────────────────

    def next_stage(self, current: str | Stage) -> str | None:
        """Retourne le prochain stage du happy path, ou None si terminal."""
        from coderanker.core.transitions import HAPPY_PATH

        key = current.value if isinstance(current, Stage) else str(current)
        happy = [s.value for s in HAPPY_PATH]
        try:
            idx = happy.index(key)
        except ValueError:
            return None
        if idx + 1 < len(happy):
            return happy[idx + 1]
        return None
