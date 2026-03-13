"""Tests pour BaseAgent — boucle ReAct avec LLM mocké."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from coderanker.agents.base import AgentConfig, BaseAgent, RunResult
from coderanker.agents.llm.client import LLMClient, LLMConfig, LLMMessage, LLMResponse
from coderanker.contracts.context_bundle import ContextBundle
from coderanker.contracts.messages import TaskAssignment
from coderanker.contracts.execution_events import EventType
from coderanker.core.errors import AgentMaxIterationsError, AgentTimeoutError
from coderanker.tools.registry import ToolRegistry


# ── Helpers / fakes ───────────────────────────────────────────────────────


class FakeLLMClient(LLMClient):
    """Client LLM qui retourne des réponses pré-programmées."""

    provider_name = "fake"

    def __init__(self, responses: list[LLMResponse]) -> None:
        super().__init__(LLMConfig())
        self._responses = list(responses)
        self._calls: list[list[LLMMessage]] = []

    def chat(
        self,
        messages: list[LLMMessage],
        tools: list[dict] | None = None,
    ) -> LLMResponse:
        self._calls.append(list(messages))
        if not self._responses:
            return LLMResponse(content="done", finish_reason="stop")
        return self._responses.pop(0)


class ConcreteAgent(BaseAgent):
    """Agent minimal pour les tests."""

    name = "test_agent"
    stage = "briefing"
    role_description = "un agent de test"
    allowed_tools: list[str] = []


def make_context(stage: str = "briefing") -> ContextBundle:
    return ContextBundle(
        agent_role="test",
        task_description="do something",
        current_stage=stage,
    )


def make_task(task_id: str = "t1") -> TaskAssignment:
    return TaskAssignment(task_id=task_id, description="test task")


def make_tool_call(name: str, args: dict, call_id: str = "c1") -> dict:
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": args},
    }


@pytest.fixture
def tool_registry(tmp_path: Path) -> ToolRegistry:
    reg = ToolRegistry(project_root=tmp_path)
    reg.register_all_defaults()
    return reg


# ── AgentConfig ───────────────────────────────────────────────────────────


class TestAgentConfig:
    def test_defaults(self):
        cfg = AgentConfig()
        assert cfg.max_iterations == 30
        assert cfg.timeout_seconds == 300
        assert cfg.emit_events is True
        assert cfg.verbose is False

    def test_custom(self):
        cfg = AgentConfig(max_iterations=5, timeout_seconds=60, verbose=True)
        assert cfg.max_iterations == 5
        assert cfg.verbose is True


# ── RunResult ─────────────────────────────────────────────────────────────


class TestRunResult:
    def test_defaults(self):
        r = RunResult(success=True)
        assert r.output is None
        assert r.task_result is None
        assert r.events == []
        assert r.iterations == 0
        assert r.duration_ms == 0.0
        assert r.error == ""

    def test_failure(self):
        r = RunResult(success=False, error="oops")
        assert not r.success
        assert r.error == "oops"


# ── BaseAgent — basic run ─────────────────────────────────────────────────


class TestBaseAgentRun:
    def test_simple_stop_response(self, tool_registry: ToolRegistry):
        """L'agent s'arrête immédiatement quand le LLM dit stop."""
        llm = FakeLLMClient(
            [LLMResponse(content='```json\n{"done": true}\n```', finish_reason="stop")]
        )
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        result = agent.run(make_context(), make_task())

        assert result.success
        assert result.iterations == 1
        assert result.output == {"done": True}
        assert result.duration_ms > 0

    def test_plain_text_response(self, tool_registry: ToolRegistry):
        """Réponse sans JSON — output est le texte brut."""
        llm = FakeLLMClient([LLMResponse(content="All done, no JSON here.", finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        result = agent.run(make_context(), make_task())

        assert result.success
        assert result.output == "All done, no JSON here."

    def test_task_result_populated(self, tool_registry: ToolRegistry):
        llm = FakeLLMClient([LLMResponse(content='```json\n{"ok": 1}\n```', finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        result = agent.run(make_context(), make_task("my_task"))

        assert result.task_result is not None
        assert result.task_result.task_id == "my_task"
        assert result.task_result.success is True

    def test_initial_messages_have_system_and_user(self, tool_registry: ToolRegistry):
        llm = FakeLLMClient([LLMResponse(content="ok", finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        agent.run(make_context(), make_task())

        first_call = llm._calls[0]
        assert first_call[0].role == "system"
        assert first_call[1].role == "user"

    def test_session_id_set_on_run(self, tool_registry: ToolRegistry):
        llm = FakeLLMClient([LLMResponse(content="ok", finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        assert agent._session_id == ""
        agent.run(make_context(), make_task())
        assert agent._session_id != ""


# ── BaseAgent — events ────────────────────────────────────────────────────


class TestBaseAgentEvents:
    def test_emits_start_and_end(self, tool_registry: ToolRegistry):
        llm = FakeLLMClient([LLMResponse(content="done", finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        result = agent.run(make_context(), make_task())

        types = [e.event_type for e in result.events]
        assert EventType.AGENT_START in types
        assert EventType.AGENT_END in types

    def test_no_events_when_disabled(self, tool_registry: ToolRegistry):
        cfg = AgentConfig(emit_events=False)
        llm = FakeLLMClient([LLMResponse(content="done", finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry, config=cfg)
        result = agent.run(make_context(), make_task())
        assert result.events == []

    def test_events_have_agent_name(self, tool_registry: ToolRegistry):
        llm = FakeLLMClient([LLMResponse(content="done", finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        result = agent.run(make_context(), make_task())
        for evt in result.events:
            assert evt.agent == "test_agent"


# ── BaseAgent — tool calls ────────────────────────────────────────────────


class TestBaseAgentToolCalls:
    def test_tool_call_then_stop(self, tool_registry: ToolRegistry, tmp_path: Path):
        """Agent fait un tool call puis s'arrête."""
        # Créer un fichier lisible dans le sandbox
        (tmp_path / "hello.txt").write_text("world")

        tc = make_tool_call("read_file", {"path": "hello.txt"})
        responses = [
            LLMResponse(
                content="",
                tool_calls=[tc],
                finish_reason="tool_calls",
            ),
            LLMResponse(
                content='```json\n{"read": true}\n```',
                finish_reason="stop",
            ),
        ]
        llm = FakeLLMClient(responses)
        # Tool registry doit pointer vers tmp_path
        reg = ToolRegistry(project_root=tmp_path)
        reg.register_all_defaults()
        agent = ConcreteAgent(llm=llm, registry=reg)
        result = agent.run(make_context(), make_task())

        assert result.success
        assert result.iterations == 2
        # TOOL_CALL et TOOL_RESULT doivent être émis
        types = [e.event_type for e in result.events]
        assert EventType.TOOL_CALL in types
        assert EventType.TOOL_RESULT in types

    def test_tool_call_result_appended_to_messages(self, tmp_path: Path):
        """Le résultat de l'outil est ajouté dans l'historique LLM."""
        (tmp_path / "data.txt").write_text("content")

        tc = make_tool_call("read_file", {"path": "data.txt"}, call_id="cx1")
        responses = [
            LLMResponse(content="", tool_calls=[tc], finish_reason="tool_calls"),
            LLMResponse(content="done", finish_reason="stop"),
        ]
        llm = FakeLLMClient(responses)
        reg = ToolRegistry(project_root=tmp_path)
        reg.register_all_defaults()
        agent = ConcreteAgent(llm=llm, registry=reg)
        agent.run(make_context(), make_task())

        # Deuxième appel LLM doit avoir le message tool dans l'historique
        second_call_messages = llm._calls[1]
        roles = [m.role for m in second_call_messages]
        assert "tool" in roles

    def test_unknown_tool_returns_error_content(self, tool_registry: ToolRegistry):
        """Un outil inconnu retourne un message d'erreur mais ne plante pas."""
        tc = make_tool_call("nonexistent_tool", {})
        responses = [
            LLMResponse(content="", tool_calls=[tc], finish_reason="tool_calls"),
            LLMResponse(content="ok", finish_reason="stop"),
        ]
        llm = FakeLLMClient(responses)
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        result = agent.run(make_context(), make_task())
        # L'agent finit quand même sans lever d'exception
        assert result.success

    def test_string_arguments_parsed(self, tool_registry: ToolRegistry):
        """Arguments en string JSON doivent être parsés avant dispatch."""
        tc = {
            "id": "c1",
            "type": "function",
            "function": {
                "name": "list_files",
                "arguments": '{"path": "."}',
            },
        }
        responses = [
            LLMResponse(content="", tool_calls=[tc], finish_reason="tool_calls"),
            LLMResponse(content="done", finish_reason="stop"),
        ]
        llm = FakeLLMClient(responses)
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        result = agent.run(make_context(), make_task())
        assert result.success


# ── BaseAgent — limits ────────────────────────────────────────────────────


class TestBaseAgentLimits:
    def test_max_iterations_exceeded(self, tool_registry: ToolRegistry):
        """Si le LLM boucle en tools calls sans jamais s'arrêter → RunResult failure."""
        tc = make_tool_call("list_files", {"path": "."})
        # Retourne toujours un tool call → boucle infinie
        infinite_response = LLMResponse(
            content="",
            tool_calls=[tc],
            finish_reason="tool_calls",
        )
        llm = FakeLLMClient([])  # on override chat directement
        llm.chat = lambda msgs, tools=None: infinite_response  # type: ignore[assignment]

        cfg = AgentConfig(max_iterations=3)
        agent = ConcreteAgent(llm=llm, registry=tool_registry, config=cfg)
        result = agent.run(make_context(), make_task())

        assert not result.success
        assert "max iterations" in result.error.lower() or "iterations" in result.error.lower()

    def test_timeout_exceeded(self, tool_registry: ToolRegistry):
        """Si l'agent dépasse son timeout → RunResult failure."""
        import time

        def slow_chat(msgs, tools=None):
            time.sleep(0.05)  # 50 ms
            tc = make_tool_call("list_files", {"path": "."})
            return LLMResponse(content="", tool_calls=[tc], finish_reason="tool_calls")

        llm = FakeLLMClient([])
        llm.chat = slow_chat  # type: ignore[assignment]

        # timeout très court pour le test
        cfg = AgentConfig(timeout_seconds=0, max_iterations=100)
        agent = ConcreteAgent(llm=llm, registry=tool_registry, config=cfg)
        result = agent.run(make_context(), make_task())

        assert not result.success

    def test_unexpected_exception_returns_failure(self, tool_registry: ToolRegistry):
        """Une exception inattendue → RunResult failure (pas de raise)."""

        def crashing_chat(msgs, tools=None):
            raise RuntimeError("kaboom")

        llm = FakeLLMClient([])
        llm.chat = crashing_chat  # type: ignore[assignment]

        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        result = agent.run(make_context(), make_task())

        assert not result.success
        assert "kaboom" in result.error


# ── BaseAgent._extract_json ───────────────────────────────────────────────


class TestExtractJson:
    def test_json_code_block(self):
        text = '```json\n{"key": "value"}\n```'
        result = BaseAgent._extract_json(text)
        assert result == {"key": "value"}

    def test_raw_json_object(self):
        text = 'Here is result: {"a": 1, "b": [1,2]}'
        result = BaseAgent._extract_json(text)
        assert result == {"a": 1, "b": [1, 2]}

    def test_raw_json_array(self):
        text = "result: [1, 2, 3]"
        result = BaseAgent._extract_json(text)
        assert result == [1, 2, 3]

    def test_no_json_returns_none(self):
        text = "Just plain text, nothing here."
        result = BaseAgent._extract_json(text)
        assert result is None

    def test_malformed_json_returns_none(self):
        text = "```json\n{bad json\n```"
        result = BaseAgent._extract_json(text)
        assert result is None

    def test_code_block_takes_priority_over_raw(self):
        text = 'raw {"x": 99} and ```json\n{"x": 1}\n```'
        result = BaseAgent._extract_json(text)
        assert result == {"x": 1}

    def test_nested_json(self):
        text = '```json\n{"nested": {"a": [1, 2]}}\n```'
        result = BaseAgent._extract_json(text)
        assert result == {"nested": {"a": [1, 2]}}


# ── BaseAgent — system prompt ─────────────────────────────────────────────


class TestBaseAgentSystemPrompt:
    def test_system_prompt_contains_role(self, tool_registry: ToolRegistry):
        llm = FakeLLMClient([LLMResponse(content="ok", finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        ctx = make_context()
        prompt = agent._build_system_prompt(ctx)
        assert "test_agent" in prompt or "un agent de test" in prompt

    def test_system_prompt_includes_constraints(self, tool_registry: ToolRegistry):
        llm = FakeLLMClient([LLMResponse(content="ok", finish_reason="stop")])
        agent = ConcreteAgent(llm=llm, registry=tool_registry)
        ctx = ContextBundle(
            agent_role="test",
            task_description="do it",
            current_stage="briefing",
            constraints=["no side effects", "read-only"],
        )
        prompt = agent._build_system_prompt(ctx)
        assert "no side effects" in prompt
        assert "read-only" in prompt
