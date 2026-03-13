"""Orchestrator runtime loop for one-stage execution."""

from __future__ import annotations

import uuid
from pathlib import Path

from coderanker.agents.base import RunResult
from coderanker.agents.registry import AgentRegistry
from coderanker.contracts.messages import TaskAssignment
from coderanker.core.state import Stage, StateManager
from coderanker.orchestrator.context_builder import ContextBuilder
from coderanker.orchestrator.resume_manager import ResumeManager
from coderanker.orchestrator.router import StageRouter
from coderanker.tools.registry import ToolRegistry


class OrchestratorRuntime:
    """Executes one orchestrator cycle: route -> run agent -> transition."""

    def __init__(
        self,
        project_root: Path,
        agent_registry: AgentRegistry,
        router: StageRouter | None = None,
    ) -> None:
        self.project_root = Path(project_root)
        self.state_manager = StateManager(self.project_root)
        self.agent_registry = agent_registry
        self.router = router or StageRouter()
        tool_registry = getattr(agent_registry, "tool_registry", None)
        if tool_registry is None:
            tool_registry = ToolRegistry(self.project_root)
            tool_registry.register_all_defaults()
        self.context_builder = ContextBuilder(self.project_root, tool_registry=tool_registry)
        self.resume_manager = ResumeManager(self.project_root)

    def run_once(self, task_description: str = "") -> RunResult:
        state = self.state_manager.load()
        stage_name = state.stage.value

        if not self.router.has_agent(stage_name):
            advanced = self._advance_without_agent(state)
            checkpoint_state = self.state_manager.load()
            self.resume_manager.create_checkpoint(
                state=checkpoint_state,
                note=f"after non-agent stage={stage_name} advanced={advanced}",
            )
            return RunResult(
                success=advanced or self._is_terminal(state.stage),
                output={"noop": True, "stage": stage_name, "advanced": advanced},
                iterations=0,
                error=""
                if (advanced or self._is_terminal(state.stage))
                else f"No route progress from stage {stage_name!r}",
            )

        agent_name = self.router.resolve(stage_name)
        agent = self.agent_registry.get(agent_name)

        context = self.context_builder.build(
            agent_name=agent_name,
            agent_role=getattr(agent, "role_description", agent_name),
            task_description=task_description or f"Execute stage {stage_name}",
            previous_summary=str(state.meta.get("previous_summary", ""))
            if isinstance(state.meta, dict)
            else "",
        )

        task = TaskAssignment(
            task_id=f"{stage_name}-{uuid.uuid4().hex[:8]}",
            description=task_description or f"Run stage {stage_name}",
        )

        result = agent.run(context, task)

        if result.success:
            self._on_success(state)
            updated = self.state_manager.load()
            updated.has_errors = False
            updated.last_error = None
            self.state_manager.save(updated)
        else:
            updated = self.state_manager.load()
            updated.has_errors = True
            updated.last_error = result.error or "agent execution failed"
            self.state_manager.save(updated)

        self.resume_manager.create_checkpoint(
            state=self.state_manager.load(),
            note=f"after stage={stage_name} success={result.success}",
        )
        return result

    def run_until_terminal(
        self,
        task_description: str = "",
        max_cycles: int = 30,
    ) -> RunResult:
        """Run cycles until terminal stage or failure/stall."""
        for i in range(max_cycles):
            before = self.state_manager.load().stage
            if self._is_terminal(before):
                return RunResult(
                    success=True,
                    output={"terminal_stage": before.value},
                    iterations=i,
                )

            result = self.run_once(task_description=task_description)
            if not result.success:
                result.iterations = i + 1
                return result

            after = self.state_manager.load().stage
            if after == before:
                return RunResult(
                    success=False,
                    iterations=i + 1,
                    error=f"Orchestrator stalled at stage {after.value!r}",
                )

        return RunResult(
            success=False,
            iterations=max_cycles,
            error=f"Orchestrator exceeded max cycles ({max_cycles})",
        )

    def _on_success(self, state) -> None:
        next_stage = self.router.next_stage(state.stage)
        if not next_stage:
            return
        try:
            self.state_manager.transition(Stage(next_stage), agent=self.router.resolve(state.stage))
        except Exception:
            pass

    def _advance_without_agent(self, state) -> bool:
        """Advance non-agent stages on the happy path when possible."""
        next_stage = self.router.next_stage(state.stage)
        if not next_stage:
            return False
        try:
            self.state_manager.transition(Stage(next_stage), agent=None)
            return True
        except Exception:
            return False

    @staticmethod
    def _is_terminal(stage: Stage) -> bool:
        return stage in {Stage.ARCHIVE, Stage.FAILED}
