"""BaseAgent — classe abstraite pour tous les agents CodeRanker.

Chaque agent suit une boucle ReAct (Reason + Act) :
  1. Construire le prompt système + l'historique
  2. Appeler le LLM
  3. Si tool_calls → dispatcher les outils, ajouter les résultats, goto 2
  4. Si stop → extraire le résultat final, retourner TaskResult
"""

from __future__ import annotations

import json
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from coderanker.agents.llm.client import LLMClient, LLMMessage, LLMResponse
from coderanker.contracts.context_bundle import ContextBundle
from coderanker.contracts.messages import TaskAssignment, TaskResult
from coderanker.contracts.execution_events import ExecutionEvent, EventType
from coderanker.contracts.tool_io import ToolCall, ToolStatus
from coderanker.core.errors import AgentTimeoutError, AgentMaxIterationsError
from coderanker.tools.registry import ToolRegistry


# ── AgentConfig ───────────────────────────────────────────────────────────


@dataclass
class AgentConfig:
    """Paramètres de comportement d'un agent."""

    max_iterations: int = 30
    """Nombre maximum de tours LLM (tool call + réponse)."""

    timeout_seconds: int = 300
    """Durée maximale d'exécution totale."""

    emit_events: bool = True
    """Émettre des ExecutionEvents pendant l'exécution."""

    verbose: bool = False
    """Afficher les échanges LLM sur stdout (debug)."""


# ── RunResult ─────────────────────────────────────────────────────────────


@dataclass
class RunResult:
    """Résultat complet d'une exécution d'agent."""

    success: bool
    output: Any = None
    task_result: TaskResult | None = None
    events: list[ExecutionEvent] = field(default_factory=list)
    iterations: int = 0
    duration_ms: float = 0.0
    error: str = ""


# ── BaseAgent ─────────────────────────────────────────────────────────────


class BaseAgent(ABC):
    """Interface que chaque agent spécialisé doit implémenter.

    Cycle d'exécution :
      run(context, task) → RunResult
        └─ boucle ReAct jusqu'à stop ou max_iterations
    """

    # À surcharger dans chaque sous-classe
    name: str = ""
    role_description: str = ""
    stage: str = ""  # stage dans lequel cet agent opère
    allowed_tools: list[str] = []  # [] = tous les outils du registry

    def __init__(
        self,
        llm: LLMClient,
        registry: ToolRegistry,
        config: AgentConfig | None = None,
    ) -> None:
        self.llm = llm
        self.registry = registry
        self.config = config or AgentConfig()
        self._events: list[ExecutionEvent] = []
        self._session_id: str = ""

    # ── Public entry point ────────────────────────────────────────────

    def run(
        self,
        context: ContextBundle,
        task: TaskAssignment,
    ) -> RunResult:
        """Lance l'agent sur une tâche. Point d'entrée unique."""
        self._session_id = uuid.uuid4().hex[:8]
        self._events = []
        start = time.perf_counter()

        self._emit(
            EventType.AGENT_START,
            {
                "agent": self.name,
                "task_id": task.task_id,
                "stage": context.current_stage,
            },
        )

        try:
            result = self._run_loop(context, task)
            self._emit(
                EventType.AGENT_END,
                {
                    "agent": self.name,
                    "success": result.success,
                    "iterations": result.iterations,
                },
            )
            result.events = list(self._events)
            result.duration_ms = (time.perf_counter() - start) * 1000
            return result

        except (AgentTimeoutError, AgentMaxIterationsError) as exc:
            self._emit(EventType.ERROR, {"agent": self.name, "error": str(exc)})
            return RunResult(
                success=False,
                error=str(exc),
                events=list(self._events),
                duration_ms=(time.perf_counter() - start) * 1000,
            )
        except Exception as exc:  # noqa: BLE001
            self._emit(EventType.ERROR, {"agent": self.name, "error": str(exc)})
            return RunResult(
                success=False,
                error=f"Unexpected error in agent {self.name!r}: {exc}",
                events=list(self._events),
                duration_ms=(time.perf_counter() - start) * 1000,
            )

    # ── ReAct loop ────────────────────────────────────────────────────

    def _run_loop(self, context: ContextBundle, task: TaskAssignment) -> RunResult:
        """Boucle ReAct principale."""
        deadline = time.time() + self.config.timeout_seconds
        messages: list[LLMMessage] = self._build_initial_messages(context, task)
        tools = self._get_tools_for_llm(context.current_stage)

        iterations = 0

        while True:
            if time.time() > deadline:
                raise AgentTimeoutError(
                    f"Agent {self.name!r} exceeded timeout of {self.config.timeout_seconds}s"
                )
            if iterations >= self.config.max_iterations:
                raise AgentMaxIterationsError(
                    f"Agent {self.name!r} reached max iterations ({self.config.max_iterations})"
                )

            iterations += 1

            if self.config.verbose:
                print(f"[{self.name}] iteration {iterations}, {len(messages)} messages")

            # Call LLM
            response = self.llm.chat(messages, tools=tools if tools else None)

            if self.config.verbose:
                print(
                    f"[{self.name}] finish_reason={response.finish_reason}, "
                    f"tool_calls={len(response.tool_calls)}"
                )

            # Add assistant turn to history
            messages.append(
                LLMMessage(
                    role="assistant",
                    content=response.content,
                    tool_calls=response.tool_calls,
                )
            )

            # If no tool calls → agent is done
            if not response.has_tool_calls:
                return self._build_result(response, iterations, task)

            # Dispatch tool calls
            for tc in response.tool_calls:
                tool_result_msg = self._dispatch_tool_call(tc, context.current_stage)
                messages.append(tool_result_msg)

    # ── Tool dispatch ─────────────────────────────────────────────────

    def _dispatch_tool_call(self, tc: dict, stage: str) -> LLMMessage:
        """Exécute un tool call et retourne le message résultat."""
        fn = tc.get("function", {})
        tool_name = fn.get("name", "")
        arguments = fn.get("arguments", {})
        call_id = tc.get("id", "")

        self._emit(
            EventType.TOOL_CALL,
            {
                "tool": tool_name,
                "call_id": call_id,
                "arguments": arguments,
            },
        )

        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                arguments = {}

        tool_call_obj = ToolCall(
            tool_name=tool_name,
            arguments=arguments,
            caller=self.name,
            call_id=call_id,
        )

        result = self.registry.call(tool_call_obj, stage=stage, agent=self.name)

        self._emit(
            EventType.TOOL_RESULT,
            {
                "tool": tool_name,
                "call_id": call_id,
                "status": result.status.value,
                "ok": result.ok,
            },
        )

        # Serialize result as string for LLM
        if result.ok:
            content = json.dumps(result.output, ensure_ascii=False, default=str)
        else:
            content = json.dumps(
                {
                    "error": result.error,
                    "status": result.status.value,
                }
            )

        return LLMMessage(
            role="tool",
            content=content,
            tool_call_id=call_id,
        )

    # ── Tools schema ──────────────────────────────────────────────────

    def _get_tools_for_llm(self, stage: str) -> list[dict]:
        """Retourne les schémas d'outils filtrés pour ce stage/agent."""
        schemas = self.registry.get_schemas(stage=stage, agent=self.name)
        if self.allowed_tools:
            schemas = [s for s in schemas if s.name in self.allowed_tools]
        return [s.to_openai_function() for s in schemas]

    # ── Message construction ──────────────────────────────────────────

    def _build_initial_messages(
        self,
        context: ContextBundle,
        task: TaskAssignment,
    ) -> list[LLMMessage]:
        """Construit les messages initiaux (system + user)."""
        system_prompt = self._build_system_prompt(context)
        user_prompt = self._build_user_prompt(context, task)
        return [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt),
        ]

    def _build_system_prompt(self, context: ContextBundle) -> str:
        """Construit le prompt système. Peut être surchargé."""
        lines = [
            f"Tu es {self.role_description}.",
            f"Stage actuel : {context.current_stage}",
            "",
            "## Règles importantes",
            "- Utilise les outils disponibles pour accomplir ta tâche.",
            "- Quand tu as terminé, réponds avec un JSON valide encadré par ```json ... ```.",
            "- Ne demande jamais de confirmation — agis directement.",
        ]
        if context.constraints:
            lines.append("\n## Contraintes")
            for c in context.constraints:
                lines.append(f"- {c}")
        return "\n".join(lines)

    def _build_user_prompt(
        self,
        context: ContextBundle,
        task: TaskAssignment,
    ) -> str:
        """Construit le prompt utilisateur avec le contexte complet."""
        return context.to_prompt_section()

    # ── Result extraction ─────────────────────────────────────────────

    def _build_result(
        self,
        response: LLMResponse,
        iterations: int,
        task: TaskAssignment,
    ) -> RunResult:
        """Extrait le résultat final de la réponse LLM."""
        parsed = self._extract_json(response.content)

        task_result = TaskResult(
            task_id=task.task_id,
            success=True,
            output=parsed or response.content,
            summary=response.content[:200],
            tool_calls_count=iterations,
        )

        return RunResult(
            success=True,
            output=parsed or response.content,
            task_result=task_result,
            iterations=iterations,
        )

    @staticmethod
    def _extract_json(text: str) -> dict | list | None:
        """Extrait le premier bloc JSON d'une réponse LLM."""
        import re

        # Try ```json ... ``` first
        m = re.search(r"```json\s*([\s\S]+?)\s*```", text)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                pass
        # Try raw JSON object/array
        m = re.search(r"(\{[\s\S]+\}|\[[\s\S]+\])", text)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                pass
        return None

    # ── Events ────────────────────────────────────────────────────────

    def _emit(self, event_type: EventType, data: dict) -> None:
        if self.config.emit_events:
            event = ExecutionEvent(
                event_type=event_type,
                agent=self.name,
                stage=self.stage,
                data=data,
                session_id=self._session_id,
            )
            self._events.append(event)

    # ── Abstract hook ─────────────────────────────────────────────────

    def build_system_prompt(self, context: ContextBundle) -> str:
        """Hook optionnel — surcharger pour personnaliser le prompt système."""
        return self._build_system_prompt(context)
