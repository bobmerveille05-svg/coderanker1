"""Types pour l'interface agent ↔ orchestrateur."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from coderanker.contracts.messages import TaskAssignment, TaskResult


@dataclass
class AgentInput:
    """Entrée reçue par un agent depuis l'orchestrateur."""

    agent_role: str
    task: TaskAssignment
    context: str = ""
    available_tools: list[str] = field(default_factory=list)


@dataclass
class AgentOutput:
    """Sortie produite par un agent vers l'orchestrateur."""

    success: bool
    result: TaskResult
    messages: list[str] = field(default_factory=list)
