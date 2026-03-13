"""Types pour l'interface tool ↔ agent."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ToolStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"
    DENIED = "denied"
    TIMEOUT = "timeout"


@dataclass
class ToolCall:
    """Représente un appel d'outil demandé par un agent."""

    tool_name: str
    arguments: dict[str, Any]
    caller: str = ""
    call_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])


@dataclass
class ToolResult:
    """Résultat d'exécution d'un outil."""

    tool_name: str
    status: ToolStatus
    output: Any
    error: str | None = None
    call_id: str = ""
    duration_ms: float = 0.0

    @property
    def ok(self) -> bool:
        return self.status == ToolStatus.SUCCESS

    @classmethod
    def success(
        cls, tool_name: str, output: Any, call_id: str = "", duration_ms: float = 0.0
    ) -> "ToolResult":
        return cls(
            tool_name=tool_name,
            status=ToolStatus.SUCCESS,
            output=output,
            call_id=call_id,
            duration_ms=duration_ms,
        )

    @classmethod
    def error(cls, tool_name: str, error: str, call_id: str = "") -> "ToolResult":
        return cls(
            tool_name=tool_name,
            status=ToolStatus.ERROR,
            output=None,
            error=error,
            call_id=call_id,
        )

    @classmethod
    def denied(cls, tool_name: str, reason: str, call_id: str = "") -> "ToolResult":
        return cls(
            tool_name=tool_name,
            status=ToolStatus.DENIED,
            output=None,
            error=reason,
            call_id=call_id,
        )


@dataclass
class ToolSchema:
    """Description d'un outil pour le LLM (function calling)."""

    name: str
    description: str
    parameters: dict  # JSON Schema
    required_params: list[str] = field(default_factory=list)
    requires_approval: bool = False
    allowed_stages: list[str] = field(default_factory=list)
    allowed_agents: list[str] = field(default_factory=list)

    def to_openai_function(self) -> dict:
        """Format OpenAI function calling."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    **self.parameters,
                    "required": self.required_params,
                },
            },
        }

    def to_ollama_tool(self) -> dict:
        """Format Ollama tool (compatible OpenAI)."""
        return self.to_openai_function()
