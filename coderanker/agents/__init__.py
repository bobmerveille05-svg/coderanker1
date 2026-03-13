"""Agents package — agents spécialisés et infrastructure LLM."""

from coderanker.agents.base import AgentConfig, BaseAgent, RunResult
from coderanker.agents.registry import AgentRegistry
from coderanker.agents.llm.client import LLMClient, LLMConfig, LLMMessage, LLMResponse
from coderanker.agents.llm.ollama_client import OllamaClient

__all__ = [
    "AgentConfig",
    "BaseAgent",
    "RunResult",
    "AgentRegistry",
    "LLMClient",
    "LLMConfig",
    "LLMMessage",
    "LLMResponse",
    "OllamaClient",
]
