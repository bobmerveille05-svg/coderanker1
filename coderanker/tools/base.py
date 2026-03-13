"""Classe abstraite BaseTool."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from pathlib import Path

from coderanker.contracts.tool_io import ToolCall, ToolResult, ToolSchema, ToolStatus


class BaseTool(ABC):
    """Interface que chaque outil doit implémenter.

    La méthode __call__ wraps execute() avec :
    - Validation des paramètres requis
    - Timing
    - Catch d'exceptions → ToolResult(ERROR)
    """

    # À surcharger dans chaque sous-classe
    name: str = ""
    description: str = ""
    parameters: dict = {}
    required_params: list[str] = []
    requires_approval: bool = False
    allowed_stages: list[str] = []  # [] = tous les stages
    allowed_agents: list[str] = []  # [] = tous les agents

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root).resolve()

    def get_schema(self) -> ToolSchema:
        return ToolSchema(
            name=self.name,
            description=self.description,
            parameters=self.parameters,
            required_params=self.required_params,
            requires_approval=self.requires_approval,
            allowed_stages=self.allowed_stages,
            allowed_agents=self.allowed_agents,
        )

    def __call__(self, call: ToolCall) -> ToolResult:
        """Point d'entrée public — valide, time, exécute, catch."""
        start = time.perf_counter()

        # Validation des paramètres requis
        for param in self.required_params:
            if param not in call.arguments:
                return ToolResult(
                    tool_name=self.name,
                    status=ToolStatus.ERROR,
                    output=None,
                    error=f"Missing required parameter: {param!r}",
                    call_id=call.call_id,
                )

        try:
            output = self.execute(**call.arguments)
            duration_ms = (time.perf_counter() - start) * 1000
            return ToolResult.success(self.name, output, call.call_id, duration_ms)
        except Exception as exc:  # noqa: BLE001
            duration_ms = (time.perf_counter() - start) * 1000
            return ToolResult(
                tool_name=self.name,
                status=ToolStatus.ERROR,
                output=None,
                error=str(exc),
                call_id=call.call_id,
                duration_ms=duration_ms,
            )

    @abstractmethod
    def execute(self, **kwargs) -> object:
        """Logique métier de l'outil. Lève une exception en cas d'erreur."""
        ...

    # ── Sandbox helper ────────────────────────────────────────────────

    def _resolve_safe(self, path: str) -> Path:
        """Résout un chemin relatif et vérifie qu'il est dans project_root."""
        resolved = (self.project_root / path).resolve()
        try:
            resolved.relative_to(self.project_root)
        except ValueError:
            from coderanker.core.errors import SandboxViolationError

            raise SandboxViolationError(str(resolved), str(self.project_root))
        return resolved
