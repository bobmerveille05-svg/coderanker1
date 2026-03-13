"""Événements typés émis pendant l'exécution."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class EventType(str, Enum):
    STAGE_START = "stage_start"
    STAGE_END = "stage_end"
    AGENT_START = "agent_start"
    AGENT_END = "agent_end"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    HANDOFF_START = "handoff_start"
    HANDOFF_COMPLETE = "handoff_complete"
    ERROR = "error"
    CHECKPOINT = "checkpoint"
    FILE_CHANGE = "file_change"


@dataclass
class ExecutionEvent:
    event_type: EventType
    timestamp: float = field(default_factory=time.time)
    agent: str | None = None
    stage: str | None = None
    data: dict[str, Any] = field(default_factory=dict)
    session_id: str = ""

    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type.value,
            "timestamp": self.timestamp,
            "agent": self.agent,
            "stage": self.stage,
            "data": self.data,
            "session_id": self.session_id,
        }
