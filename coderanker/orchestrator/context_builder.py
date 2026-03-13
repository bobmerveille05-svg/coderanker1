"""ContextBuilder — assemble a ContextBundle for a target agent."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from coderanker.contracts.context_bundle import ContextBundle
from coderanker.core.artifacts import ArtifactStore
from coderanker.core.state import StateManager
from coderanker.tools.registry import ToolRegistry


class ContextBuilder:
    """Builds the prompt context consumed by agents."""

    def __init__(self, project_root: Path, tool_registry: ToolRegistry | None = None) -> None:
        self.project_root = Path(project_root)
        self.state_manager = StateManager(self.project_root)
        self.artifact_store = ArtifactStore(self.state_manager.ai_dir)
        self.tool_registry = tool_registry or ToolRegistry(self.project_root)
        if not self.tool_registry.get("read_file"):
            self.tool_registry.register_all_defaults()

    def build(
        self,
        agent_name: str,
        agent_role: str,
        task_description: str,
        relevant_files: dict[str, str] | None = None,
        previous_summary: str = "",
        handoff_notes: str = "",
    ) -> ContextBundle:
        state = self.state_manager.load()
        stage = state.stage.value

        constraints = []
        if isinstance(state.meta, dict):
            raw = state.meta.get("constraints", [])
            if isinstance(raw, list):
                constraints = [str(c) for c in raw]

        available_tools = [
            schema.name for schema in self.tool_registry.get_schemas(stage=stage, agent=agent_name)
        ]

        return ContextBundle(
            agent_role=agent_role,
            task_description=task_description,
            current_stage=stage,
            iteration=state.iteration,
            artifacts=self._load_artifacts_for_stage(stage),
            file_tree=self._build_file_tree(),
            relevant_files=relevant_files or {},
            previous_summary=previous_summary,
            handoff_notes=handoff_notes,
            constraints=constraints,
            available_tools=available_tools,
        )

    def _load_artifacts_for_stage(self, stage: str) -> dict[str, Any]:
        names = self.artifact_store.list_all()
        loaded: dict[str, Any] = {}
        for name in names:
            try:
                loaded[name] = self.artifact_store.load(name)
            except Exception:
                continue
        return loaded

    def _build_file_tree(self, max_entries: int = 200) -> str:
        lines: list[str] = []
        count = 0
        ignore_roots = {".git", "__pycache__", ".pytest_cache", "project_ai"}

        for path in sorted(self.project_root.rglob("*")):
            if count >= max_entries:
                lines.append("... (truncated)")
                break

            rel = path.relative_to(self.project_root)
            parts = rel.parts
            if any(p in ignore_roots for p in parts):
                continue

            prefix = "  " * (len(parts) - 1)
            name = parts[-1] + ("/" if path.is_dir() else "")
            lines.append(f"{prefix}{name}")
            count += 1

        return "\n".join(lines)
