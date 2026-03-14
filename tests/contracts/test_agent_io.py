from __future__ import annotations

from coderanker.contracts.agent_io import AgentInput, AgentOutput
from coderanker.contracts.messages import TaskAssignment, TaskResult


def test_agent_input_fields() -> None:
    task = TaskAssignment(task_id="task-1", description="Test task")
    input_obj = AgentInput(
        agent_role="coder",
        task=task,
        context="Here is the project context",
    )
    assert input_obj.agent_role == "coder"
    assert input_obj.task.task_id == "task-1"
    assert input_obj.context == "Here is the project context"


def test_agent_input_defaults() -> None:
    input_obj = AgentInput(
        agent_role="tester", task=TaskAssignment(task_id="t", description="test")
    )
    assert input_obj.context == ""
    assert input_obj.available_tools == []


def test_agent_output_fields() -> None:
    output = AgentOutput(
        success=True,
        result=TaskResult(task_id="task-1", success=True, output={"status": "done"}),
        messages=["Task completed successfully"],
    )
    assert output.success is True
    assert output.result.task_id == "task-1"
    assert len(output.messages) == 1


def test_agent_output_failure() -> None:
    output = AgentOutput(
        success=False,
        result=TaskResult(task_id="task-1", success=False, errors=["Bug not fixed"]),
        messages=["Failed to complete task"],
    )
    assert output.success is False
    assert len(output.result.errors) == 1


def test_agent_output_defaults() -> None:
    output = AgentOutput(
        success=True,
        result=TaskResult(task_id="task-1", success=True),
    )
    assert output.messages == []
