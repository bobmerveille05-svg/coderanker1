from __future__ import annotations

from pathlib import Path

from coderanker.agents.base import RunResult
from coderanker.contracts.messages import TaskAssignment, TaskResult
from coderanker.core.artifacts import ArtifactStore
from coderanker.core.state import Stage, StateManager
from coderanker.orchestrator.runtime import OrchestratorRuntime


class _FakeAgent:
    name = "reviewer"
    role_description = "review specialist"

    def __init__(self, success: bool = True):
        self.success = success
        self.calls = 0

    def run(self, context, task: TaskAssignment) -> RunResult:
        self.calls += 1
        return RunResult(
            success=self.success,
            output={"ok": self.success},
            task_result=TaskResult(task_id=task.task_id, success=self.success),
            iterations=1,
            error="" if self.success else "agent failed",
        )


class _FakeAgentRegistry:
    def __init__(self, agent):
        self.agent = agent

    def get(self, name: str):
        return self.agent


class _SequenceAgent:
    name = "reviewer"
    role_description = "review specialist"

    def __init__(self, results: list[RunResult]):
        self.results = list(results)
        self.calls = 0

    def run(self, context, task: TaskAssignment) -> RunResult:
        self.calls += 1
        if self.results:
            return self.results.pop(0)
        return RunResult(
            success=False,
            output={"ok": False},
            task_result=TaskResult(task_id=task.task_id, success=False),
            iterations=1,
            error="agent execution failed",
        )


def _prepare_review_stage(project_root: Path) -> None:
    sm = StateManager(project_root)
    state = sm.init_project("proj")
    state.stage = Stage.REVIEW
    sm.save(state)


def test_run_once_success_transitions_to_archive(project_root: Path) -> None:
    _prepare_review_stage(project_root)

    store = ArtifactStore(project_root / "project_ai")
    store.save("review.json", {"verdict": "approved"})

    agent = _FakeAgent(success=True)
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    result = runtime.run_once(task_description="final review")
    assert result.success

    state = StateManager(project_root).load()
    assert state.stage == Stage.ARCHIVE
    assert agent.calls == 1


def test_run_once_failure_marks_state_error(project_root: Path) -> None:
    _prepare_review_stage(project_root)

    agent = _FakeAgent(success=False)
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    result = runtime.run_once(task_description="final review")
    assert not result.success

    state = StateManager(project_root).load()
    assert state.stage == Stage.REVIEW
    assert state.has_errors is True
    assert state.last_error


def test_run_once_terminal_stage_noop(project_root: Path) -> None:
    sm = StateManager(project_root)
    state = sm.init_project("proj")
    state.stage = Stage.ARCHIVE
    sm.save(state)

    agent = _FakeAgent(success=True)
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    result = runtime.run_once(task_description="noop")
    assert result.success
    assert result.iterations == 0
    assert agent.calls == 0


def test_run_once_non_agent_stage_advances_happy_path(project_root: Path) -> None:
    sm = StateManager(project_root)
    state = sm.init_project("proj")
    state.stage = Stage.UNINIT
    sm.save(state)

    agent = _FakeAgent(success=True)
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    result = runtime.run_once(task_description="bootstrap")
    assert result.success

    updated = StateManager(project_root).load()
    assert updated.stage == Stage.BRIEFING
    assert agent.calls == 0


def test_run_until_terminal_stops_on_archive(project_root: Path) -> None:
    sm = StateManager(project_root)
    state = sm.init_project("proj")
    state.stage = Stage.ARCHIVE
    sm.save(state)

    agent = _FakeAgent(success=True)
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    result = runtime.run_until_terminal(max_cycles=3)
    assert result.success
    assert result.iterations == 0


def test_run_until_terminal_returns_failure_on_stall(project_root: Path) -> None:
    _prepare_review_stage(project_root)

    # Sans review.json approved, transition review->archive ne peut pas passer.
    # L'agent réussit mais le stage ne bouge pas => stall détecté.
    agent = _FakeAgent(success=True)
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    result = runtime.run_until_terminal(max_cycles=2)
    assert not result.success
    assert "stalled" in result.error.lower()


def test_run_once_writes_structured_log(project_root: Path) -> None:
    _prepare_review_stage(project_root)

    store = ArtifactStore(project_root / "project_ai")
    store.save("review.json", {"verdict": "approved"})

    agent = _FakeAgent(success=True)
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    runtime.run_once(task_description="final review")

    logs_dir = project_root / "project_ai" / "logs"
    logs = sorted(logs_dir.glob("run-*.jsonl"))
    assert logs, "expected structured run log file"

    content = logs[-1].read_text(encoding="utf-8")
    assert "run_once_start" in content
    assert "run_once_end" in content


def test_run_once_retries_transient_failure_then_succeeds(project_root: Path) -> None:
    _prepare_review_stage(project_root)
    store = ArtifactStore(project_root / "project_ai")
    store.save("review.json", {"verdict": "approved"})

    first = RunResult(
        success=False,
        output={"ok": False},
        task_result=TaskResult(task_id="t1", success=False),
        iterations=1,
        error="temporary connection issue",
    )
    second = RunResult(
        success=True,
        output={"ok": True},
        task_result=TaskResult(task_id="t1", success=True),
        iterations=1,
        error="",
    )
    agent = _SequenceAgent([first, second])
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    result = runtime.run_once(task_description="retry review")
    assert result.success
    assert agent.calls == 2


def test_run_once_does_not_retry_non_retryable_failure(project_root: Path) -> None:
    _prepare_review_stage(project_root)
    first = RunResult(
        success=False,
        output={"ok": False},
        task_result=TaskResult(task_id="t1", success=False),
        iterations=1,
        error="schema mismatch",
    )
    second = RunResult(
        success=True,
        output={"ok": True},
        task_result=TaskResult(task_id="t1", success=True),
        iterations=1,
        error="",
    )
    agent = _SequenceAgent([first, second])
    runtime = OrchestratorRuntime(
        project_root=project_root,
        agent_registry=_FakeAgentRegistry(agent),
    )

    result = runtime.run_once(task_description="retry review")
    assert not result.success
    assert agent.calls == 1
