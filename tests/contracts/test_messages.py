from __future__ import annotations

import time

from coderanker.contracts.messages import (
    HandoffRequest,
    Message,
    MessageType,
    Priority,
    TaskAssignment,
    TaskResult,
)


def test_message_creation() -> None:
    msg = Message(
        type=MessageType.TASK_ASSIGN,
        sender="planner",
        receiver="coder",
        payload={"task_id": "task-1"},
    )
    assert msg.sender == "planner"
    assert msg.receiver == "coder"
    assert msg.type == MessageType.TASK_ASSIGN
    assert msg.id is not None
    assert msg.timestamp > 0


def test_message_with_priority() -> None:
    msg = Message(
        type=MessageType.ERROR_REPORT,
        sender="agent",
        receiver="orchestrator",
        payload={},
        priority=Priority.CRITICAL,
    )
    assert msg.priority == Priority.CRITICAL


def test_message_reply_to() -> None:
    msg = Message(
        type=MessageType.NEED_INFO,
        sender="coder",
        receiver="planner",
        payload={},
        reply_to="msg-123",
    )
    assert msg.reply_to == "msg-123"


def test_task_assignment_fields() -> None:
    task = TaskAssignment(
        task_id="task-1",
        description="Test task",
        context_files=["file1.py", "file2.py"],
        constraints=["no deletion", "maintain tests"],
        expected_output="A fixed bug",
        max_tool_calls=20,
        timeout_seconds=120,
    )
    assert task.task_id == "task-1"
    assert task.description == "Test task"
    assert len(task.context_files) == 2
    assert task.max_tool_calls == 20


def test_task_assignment_defaults() -> None:
    task = TaskAssignment(task_id="task-2", description="Simple task")
    assert task.context_files == []
    assert task.constraints == []
    assert task.expected_output == ""
    assert task.max_tool_calls == 50
    assert task.timeout_seconds == 300


def test_task_result_fields() -> None:
    result = TaskResult(
        task_id="task-1",
        success=True,
        output={"status": "completed"},
        artifacts_produced=["artifact1.json"],
        files_modified=["main.py"],
        summary="Fixed the bug",
        errors=[],
        tool_calls_count=5,
    )
    assert result.success is True
    assert result.task_id == "task-1"
    assert result.tool_calls_count == 5


def test_task_result_failure() -> None:
    result = TaskResult(
        task_id="task-1",
        success=False,
        errors=["File not found", "Permission denied"],
    )
    assert result.success is False
    assert len(result.errors) == 2


def test_handoff_request_fields() -> None:
    handoff = HandoffRequest(
        from_agent="coder",
        to_agent="reviewer",
        reason="Code review needed",
        context_summary="Completed feature implementation",
        pending_tasks=["update docs"],
    )
    assert handoff.from_agent == "coder"
    assert handoff.to_agent == "reviewer"
    assert handoff.reason == "Code review needed"


def test_handoff_request_defaults() -> None:
    handoff = HandoffRequest(from_agent="a", to_agent="b", reason="test")
    assert handoff.context_summary == ""
    assert handoff.pending_tasks == []
