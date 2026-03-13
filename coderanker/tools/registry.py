"""Registre central de tous les outils."""

from __future__ import annotations

from pathlib import Path
from typing import Type

from coderanker.tools.base import BaseTool
from coderanker.contracts.tool_io import ToolCall, ToolResult, ToolSchema, ToolStatus
from coderanker.core.errors import ToolNotFoundError, ToolDeniedError


class ToolRegistry:
    """Point d'entrée unique pour l'exécution des outils.

    Applique le filtrage par stage/agent avant dispatch.
    """

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root)
        self._tools: dict[str, BaseTool] = {}

    # ── Enregistrement ────────────────────────────────────────────────

    def register(self, tool_class: Type[BaseTool]) -> None:
        """Enregistre une classe d'outil (instanciée avec project_root)."""
        instance = tool_class(self.project_root)
        self._tools[instance.name] = instance

    def register_all_defaults(self) -> None:
        """Enregistre tous les outils par défaut."""
        from coderanker.tools.fs.read_file import ReadFileTool
        from coderanker.tools.fs.write_file import WriteFileTool
        from coderanker.tools.fs.edit_file import EditFileTool
        from coderanker.tools.fs.list_files import ListFilesTool
        from coderanker.tools.fs.search_code import SearchCodeTool
        from coderanker.tools.shell.run_command import RunCommandTool
        from coderanker.tools.shell.run_tests import RunTestsTool
        from coderanker.tools.git.git_status import GitStatusTool
        from coderanker.tools.git.git_diff import GitDiffTool
        from coderanker.tools.git.git_commit import GitCommitTool
        from coderanker.tools.git.git_branch import GitBranchTool
        from coderanker.tools.project.read_state import ReadStateTool
        from coderanker.tools.project.write_artifact import WriteArtifactTool

        for cls in [
            ReadFileTool,
            WriteFileTool,
            EditFileTool,
            ListFilesTool,
            SearchCodeTool,
            RunCommandTool,
            RunTestsTool,
            GitStatusTool,
            GitDiffTool,
            GitCommitTool,
            GitBranchTool,
            ReadStateTool,
            WriteArtifactTool,
        ]:
            self.register(cls)

    # ── Queries ────────────────────────────────────────────────────────

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def get_schemas(self, stage: str = "", agent: str = "") -> list[ToolSchema]:
        """Retourne les schémas filtrés par stage et agent."""
        schemas = []
        for tool in self._tools.values():
            if tool.allowed_stages and stage and stage not in tool.allowed_stages:
                continue
            if tool.allowed_agents and agent and agent not in tool.allowed_agents:
                continue
            schemas.append(tool.get_schema())
        return schemas

    def get_openai_tools(self, stage: str = "", agent: str = "") -> list[dict]:
        """Format OpenAI/Ollama pour function calling."""
        return [s.to_openai_function() for s in self.get_schemas(stage, agent)]

    # ── Exécution ──────────────────────────────────────────────────────

    def call(self, tool_call: ToolCall, stage: str = "", agent: str = "") -> ToolResult:
        """Exécute un outil après vérification des permissions."""
        tool = self._tools.get(tool_call.tool_name)
        if tool is None:
            return ToolResult.error(
                tool_call.tool_name,
                f"Tool {tool_call.tool_name!r} not found",
                tool_call.call_id,
            )

        # Vérification stage
        if tool.allowed_stages and stage and stage not in tool.allowed_stages:
            return ToolResult.denied(
                tool_call.tool_name,
                f"Tool not allowed in stage {stage!r}",
                tool_call.call_id,
            )

        # Vérification agent
        if tool.allowed_agents and agent and agent not in tool.allowed_agents:
            return ToolResult.denied(
                tool_call.tool_name,
                f"Tool not allowed for agent {agent!r}",
                tool_call.call_id,
            )

        return tool(tool_call)
