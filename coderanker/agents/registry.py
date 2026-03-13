"""AgentRegistry — point d'entrée unique pour l'instanciation des agents."""

from __future__ import annotations

from pathlib import Path
from typing import Type

from coderanker.agents.base import BaseAgent, AgentConfig
from coderanker.agents.llm.client import LLMClient
from coderanker.core.errors import AgentNotFoundError
from coderanker.tools.registry import ToolRegistry


class AgentRegistry:
    """Catalogue de tous les agents disponibles.

    Instancie les agents à la demande (lazy) avec le LLM et le ToolRegistry
    partagés.
    """

    def __init__(
        self,
        llm: LLMClient,
        tool_registry: ToolRegistry,
        config: AgentConfig | None = None,
    ) -> None:
        self.llm = llm
        self.tool_registry = tool_registry
        self.config = config or AgentConfig()
        self._classes: dict[str, Type[BaseAgent]] = {}
        self._instances: dict[str, BaseAgent] = {}

    # ── Registration ──────────────────────────────────────────────────

    def register(self, agent_class: Type[BaseAgent]) -> None:
        """Enregistre une classe d'agent par son nom."""
        instance = agent_class.__new__(agent_class)
        name = agent_class.name
        if not name:
            raise ValueError(f"Agent class {agent_class.__name__} has no 'name' attribute")
        self._classes[name] = agent_class

    def register_all_defaults(self) -> None:
        """Enregistre les 6 agents spécialisés par défaut."""
        from coderanker.agents.summarizer import SummarizerAgent
        from coderanker.agents.researcher import ResearcherAgent
        from coderanker.agents.planner import PlannerAgent
        from coderanker.agents.coder import CoderAgent
        from coderanker.agents.tester import TesterAgent
        from coderanker.agents.reviewer import ReviewerAgent

        for cls in [
            SummarizerAgent,
            ResearcherAgent,
            PlannerAgent,
            CoderAgent,
            TesterAgent,
            ReviewerAgent,
        ]:
            self.register(cls)

    # ── Retrieval ─────────────────────────────────────────────────────

    def get(self, name: str) -> BaseAgent:
        """Retourne l'instance d'un agent (création lazy).

        Raises:
            AgentNotFoundError: si l'agent n'est pas enregistré.
        """
        if name not in self._classes:
            raise AgentNotFoundError(name)

        if name not in self._instances:
            cls = self._classes[name]
            self._instances[name] = cls(
                llm=self.llm,
                registry=self.tool_registry,
                config=self.config,
            )

        return self._instances[name]

    def list_names(self) -> list[str]:
        """Liste les noms de tous les agents enregistrés."""
        return sorted(self._classes.keys())

    def is_registered(self, name: str) -> bool:
        return name in self._classes

    # ── Factory ───────────────────────────────────────────────────────

    @classmethod
    def create_default(
        cls,
        project_root: Path,
        llm: LLMClient,
        config: AgentConfig | None = None,
    ) -> "AgentRegistry":
        """Crée un registry complet (outils + agents par défaut)."""
        tool_registry = ToolRegistry(project_root)
        tool_registry.register_all_defaults()
        registry = cls(llm=llm, tool_registry=tool_registry, config=config)
        registry.register_all_defaults()
        return registry
