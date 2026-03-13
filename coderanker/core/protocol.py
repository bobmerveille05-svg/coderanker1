"""Protocol classes (interfaces) pour le duck-typing dans CodeRanker."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class StateReader(Protocol):
    """Peut lire l'état du projet."""

    def load(self) -> Any: ...
    def transition(self, new_stage: Any, agent: str | None = None) -> Any: ...


@runtime_checkable
class ArtifactStore(Protocol):
    """Peut lire et écrire des artifacts."""

    def save(self, name: str, data: dict, backup: bool = True) -> Path: ...
    def load(self, name: str) -> dict: ...
    def exists(self, name: str) -> bool: ...


@runtime_checkable
class ToolExecutor(Protocol):
    """Peut exécuter un outil par son nom."""

    def call(self, tool_call: Any) -> Any: ...


@runtime_checkable
class AgentRunner(Protocol):
    """Peut exécuter un agent avec un ContextBundle."""

    async def run(self, context: Any) -> Any: ...
