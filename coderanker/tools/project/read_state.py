"""Outil de lecture de l'état courant du projet (STATE.json)."""

from __future__ import annotations

from pathlib import Path

from coderanker.tools.base import BaseTool


class ReadStateTool(BaseTool):
    name = "read_state"
    description = (
        "Read the current project state from STATE.json. "
        "Returns stage, active agent, iteration, progress, and metadata. "
        "Also lists available artifacts."
    )
    parameters = {
        "type": "object",
        "properties": {
            "include_artifacts": {
                "type": "boolean",
                "description": "Include list of available artifacts. Default true.",
                "default": True,
            },
        },
    }
    required_params = []

    def execute(self, include_artifacts: bool = True, **_) -> dict:
        from coderanker.core.state import StateManager
        from coderanker.core.artifacts import ArtifactStore
        from coderanker.core.errors import StateCorruptedError

        sm = StateManager(self.project_root)
        ai_dir = self.project_root / "project_ai"

        try:
            state = sm.load()
        except StateCorruptedError as e:
            return {
                "error": str(e),
                "state": None,
                "initialized": False,
            }

        result: dict = {
            "initialized": True,
            "project_id": state.project_id,
            "stage": state.stage.value,
            "active_agent": state.active_agent,
            "run_id": state.run_id,
            "iteration": state.iteration,
            "progress": round(state.progress, 3),
            "tasks_total": state.tasks_total,
            "tasks_done": state.tasks_done,
            "needs_approval": state.needs_approval,
            "has_errors": state.has_errors,
            "last_error": state.last_error,
            "meta": state.meta,
        }

        if include_artifacts:
            store = ArtifactStore(ai_dir)
            result["artifacts"] = store.list_all()

        return result
