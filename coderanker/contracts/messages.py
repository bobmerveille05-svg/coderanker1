"""Types de messages inter-composants."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class MessageType(str, Enum):
    TASK_ASSIGN = "task_assign"
    CONTEXT_UPDATE = "context_update"
    ABORT = "abort"
    TASK_RESULT = "task_result"
    TOOL_REQUEST = "tool_request"
    NEED_INFO = "need_info"
    HANDOFF_REQUEST = "handoff_request"
    ERROR_REPORT = "error_report"
    CHECKPOINT = "checkpoint"
    HEARTBEAT = "heartbeat"


class Priority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Message:
    type: MessageType
    sender: str
    receiver: str
    payload: dict[str, Any]
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: float = field(default_factory=time.time)
    priority: Priority = Priority.NORMAL
    reply_to: str | None = None


@dataclass
class TaskAssignment:
    task_id: str
    description: str
    context_files: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    expected_output: str = ""
    max_tool_calls: int = 50
    timeout_seconds: int = 300


@dataclass
class TaskResult:
    task_id: str
    success: bool
    output: Any = None
    artifacts_produced: list[str] = field(default_factory=list)
    files_modified: list[str] = field(default_factory=list)
    summary: str = ""
    errors: list[str] = field(default_factory=list)
    tool_calls_count: int = 0


@dataclass
class HandoffRequest:
    from_agent: str
    to_agent: str
    reason: str
    context_summary: str = ""
    pending_tasks: list[str] = field(default_factory=list)
