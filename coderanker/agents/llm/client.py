"""LLMClient — interface abstraite pour tous les providers LLM."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


# ── Types ─────────────────────────────────────────────────────────────────


@dataclass
class LLMMessage:
    """Un message dans la conversation (system / user / assistant / tool)."""

    role: str  # "system" | "user" | "assistant" | "tool"
    content: str
    tool_call_id: str = ""
    tool_calls: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        d: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_calls:
            d["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            d["tool_call_id"] = self.tool_call_id
        return d


@dataclass
class LLMResponse:
    """Réponse du LLM — soit du texte, soit des tool calls."""

    content: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    finish_reason: str = "stop"  # "stop" | "tool_calls" | "length" | "error"
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)

    @property
    def is_done(self) -> bool:
        """True if the LLM decided to stop (no more tool calls)."""
        return self.finish_reason == "stop" and not self.tool_calls


@dataclass
class LLMConfig:
    """Configuration d'un provider LLM."""

    model: str = "llama3"
    base_url: str = "http://localhost:11434"
    temperature: float = 0.2
    max_tokens: int = 4096
    timeout: int = 120
    api_key: str = ""
    extra: dict = field(default_factory=dict)


# ── Abstract client ───────────────────────────────────────────────────────


class LLMClient(ABC):
    """Interface commune pour tous les providers LLM.

    Implémente le protocole function calling (OpenAI-compatible).
    """

    def __init__(self, config: LLMConfig) -> None:
        self.config = config

    @abstractmethod
    def chat(
        self,
        messages: list[LLMMessage],
        tools: list[dict] | None = None,
    ) -> LLMResponse:
        """Envoie une conversation et retourne la réponse.

        Args:
            messages: Historique de la conversation.
            tools:    Schémas d'outils au format OpenAI function calling.

        Returns:
            LLMResponse avec content et/ou tool_calls.
        """
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Nom du provider (ex: 'ollama', 'openai', 'anthropic')."""
        ...

    def is_available(self) -> bool:
        """Vérifie si le provider est accessible. Retourne False si non."""
        return True

    # ── Helpers ────────────────────────────────────────────────────────

    @staticmethod
    def system(content: str) -> LLMMessage:
        return LLMMessage(role="system", content=content)

    @staticmethod
    def user(content: str) -> LLMMessage:
        return LLMMessage(role="user", content=content)

    @staticmethod
    def assistant(content: str, tool_calls: list[dict] | None = None) -> LLMMessage:
        return LLMMessage(role="assistant", content=content, tool_calls=tool_calls or [])

    @staticmethod
    def tool_result(tool_call_id: str, content: str) -> LLMMessage:
        return LLMMessage(role="tool", content=content, tool_call_id=tool_call_id)
