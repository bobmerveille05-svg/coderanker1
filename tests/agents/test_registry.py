"""Tests pour AgentRegistry — enregistrement et instanciation lazy."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from coderanker.agents.base import AgentConfig, BaseAgent
from coderanker.agents.registry import AgentRegistry
from coderanker.agents.llm.client import LLMClient, LLMConfig, LLMMessage, LLMResponse
from coderanker.core.errors import AgentNotFoundError
from coderanker.tools.registry import ToolRegistry


# ── Fakes ─────────────────────────────────────────────────────────────────


class FakeLLMClient(LLMClient):
    provider_name = "fake"

    def chat(self, messages, tools=None) -> LLMResponse:
        return LLMResponse(content="ok", finish_reason="stop")


class AgentAlpha(BaseAgent):
    name = "alpha"
    stage = "briefing"
    role_description = "alpha agent"


class AgentBeta(BaseAgent):
    name = "beta"
    stage = "research"
    role_description = "beta agent"


class AgentNoName(BaseAgent):
    name = ""
    stage = "briefing"
    role_description = "no name agent"


@pytest.fixture
def llm() -> FakeLLMClient:
    return FakeLLMClient(LLMConfig())


@pytest.fixture
def tool_registry(tmp_path: Path) -> ToolRegistry:
    reg = ToolRegistry(project_root=tmp_path)
    reg.register_all_defaults()
    return reg


@pytest.fixture
def registry(llm: FakeLLMClient, tool_registry: ToolRegistry) -> AgentRegistry:
    return AgentRegistry(llm=llm, tool_registry=tool_registry)


# ── Registration ──────────────────────────────────────────────────────────


class TestAgentRegistryRegistration:
    def test_register_single_agent(self, registry: AgentRegistry):
        registry.register(AgentAlpha)
        assert registry.is_registered("alpha")

    def test_register_multiple_agents(self, registry: AgentRegistry):
        registry.register(AgentAlpha)
        registry.register(AgentBeta)
        assert registry.is_registered("alpha")
        assert registry.is_registered("beta")

    def test_register_no_name_raises(self, registry: AgentRegistry):
        with pytest.raises(ValueError, match="no 'name' attribute"):
            registry.register(AgentNoName)

    def test_list_names_sorted(self, registry: AgentRegistry):
        registry.register(AgentBeta)
        registry.register(AgentAlpha)
        names = registry.list_names()
        assert names == sorted(names)
        assert "alpha" in names
        assert "beta" in names

    def test_list_names_empty(self, registry: AgentRegistry):
        assert registry.list_names() == []

    def test_is_registered_false_for_unknown(self, registry: AgentRegistry):
        assert not registry.is_registered("unknown_agent")

    def test_register_all_defaults(self, llm: FakeLLMClient, tool_registry: ToolRegistry):
        reg = AgentRegistry(llm=llm, tool_registry=tool_registry)
        reg.register_all_defaults()
        expected = ["coder", "planner", "researcher", "reviewer", "summarizer", "tester"]
        for name in expected:
            assert reg.is_registered(name), f"Agent {name!r} not registered"


# ── Retrieval (lazy instantiation) ────────────────────────────────────────


class TestAgentRegistryGet:
    def test_get_returns_agent_instance(self, registry: AgentRegistry):
        registry.register(AgentAlpha)
        agent = registry.get("alpha")
        assert isinstance(agent, AgentAlpha)

    def test_get_same_instance_twice(self, registry: AgentRegistry):
        """La même instance est retournée (lazy singleton)."""
        registry.register(AgentAlpha)
        a1 = registry.get("alpha")
        a2 = registry.get("alpha")
        assert a1 is a2

    def test_get_unknown_raises(self, registry: AgentRegistry):
        with pytest.raises(AgentNotFoundError):
            registry.get("ghost")

    def test_get_agent_has_correct_llm(self, registry: AgentRegistry, llm: FakeLLMClient):
        registry.register(AgentAlpha)
        agent = registry.get("alpha")
        assert agent.llm is llm

    def test_get_agent_has_correct_registry(
        self, registry: AgentRegistry, tool_registry: ToolRegistry
    ):
        registry.register(AgentAlpha)
        agent = registry.get("alpha")
        assert agent.registry is tool_registry

    def test_get_agent_uses_config(self, llm: FakeLLMClient, tool_registry: ToolRegistry):
        cfg = AgentConfig(max_iterations=5, verbose=True)
        reg = AgentRegistry(llm=llm, tool_registry=tool_registry, config=cfg)
        reg.register(AgentAlpha)
        agent = reg.get("alpha")
        assert agent.config.max_iterations == 5
        assert agent.config.verbose is True

    def test_different_agents_are_different_instances(self, registry: AgentRegistry):
        registry.register(AgentAlpha)
        registry.register(AgentBeta)
        a = registry.get("alpha")
        b = registry.get("beta")
        assert a is not b

    def test_instances_cached_after_first_get(self, registry: AgentRegistry):
        registry.register(AgentAlpha)
        agent = registry.get("alpha")
        # L'instance doit être dans le cache
        assert "alpha" in registry._instances
        assert registry._instances["alpha"] is agent


# ── Factory ───────────────────────────────────────────────────────────────


class TestAgentRegistryFactory:
    def test_create_default_registers_all_six_agents(self, llm: FakeLLMClient, tmp_path: Path):
        reg = AgentRegistry.create_default(project_root=tmp_path, llm=llm)
        expected = ["coder", "planner", "researcher", "reviewer", "summarizer", "tester"]
        for name in expected:
            assert reg.is_registered(name), f"Agent {name!r} missing"

    def test_create_default_with_config(self, llm: FakeLLMClient, tmp_path: Path):
        cfg = AgentConfig(max_iterations=10)
        reg = AgentRegistry.create_default(project_root=tmp_path, llm=llm, config=cfg)
        # Récupère un agent et vérifie sa config
        agent = reg.get("summarizer")
        assert agent.config.max_iterations == 10

    def test_create_default_tool_registry_created(self, llm: FakeLLMClient, tmp_path: Path):
        reg = AgentRegistry.create_default(project_root=tmp_path, llm=llm)
        # Tool registry doit avoir des outils enregistrés
        assert len(reg.tool_registry._tools) > 0


# ── AgentNotFoundError ────────────────────────────────────────────────────


class TestAgentNotFoundError:
    def test_message_contains_name(self):
        err = AgentNotFoundError("my_agent")
        assert "my_agent" in str(err)

    def test_code(self):
        err = AgentNotFoundError("x")
        assert err.code == "AGENT_NOT_FOUND"
