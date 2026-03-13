# Phase 1: Fondations & Outils Implementation Plan

> **For Claude:** Use executing-plans skill to implement this plan task-by-task.

**Goal:** Build the foundation layer — core state machine, shared contracts, and 15 executable tools with sandboxing.

**Architecture:** Modular architecture with clear boundaries:
- `core/` — Zero-dep state management and transitions
- `contracts/` — Duck-typed interfaces shared across components
- `tools/` — Sandboxed executables (fs/shell/git/project)
- `pyproject.toml` — Project definition with all deps

**Tech Stack:** Python 3.11+, pytest, no external deps in core/contracts

---

## Task 1: Core Modules (state, transitions, guards, artifacts, schema_registry, errors, protocol)

**Files:**
- Create: `coderanker/__init__.py`
- Create: `coderanker/core/__init__.py`
- Create: `coderanker/core/state.py`
- Create: `coderanker/core/transitions.py`
- Create: `coderanker/core/guards.py`
- Create: `coderanker/core/artifacts.py`
- Create: `coderanker/core/schema_registry.py`
- Create: `coderanker/core/errors.py`
- Create: `coderanker/core/protocol.py`
- Test: `tests/core/__init__.py`
- Test: `tests/core/test_state.py`
- Test: `tests/core/test_transitions.py`
- Test: `tests/core/test_artifacts.py`

**Step 1: Write failing tests for ProjectState and StateManager**

```python
# tests/core/test_state.py
import pytest
from coderanker.core.state import ProjectState, Stage, StateManager

def test_project_state_defaults():
    state = ProjectState()
    assert state.stage == Stage.INIT
    assert state.phase is None

def test_state_manager_save():
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = StateManager(tmpdir)
        state = ProjectState(stage=Stage.PLANNING)
        manager.save(state)
        loaded = manager.load()
        assert loaded.stage == Stage.PLANNING

def test_stage_enum_values():
    assert Stage.INIT.value == "init"
    assert Stage.PLANNING.value == "planning"
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/core/test_state.py -v
```

**Step 3: Implement core/state.py**

```python
# coderanker/core/state.py
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
import json
import os
from pathlib import Path
from .errors import StateError

class Stage(Enum):
    INIT = "init"
    PLANNING = "planning"
    IMPLEMENTING = "implementing"
    REVIEWING = "reviewing"
    TESTING = "testing"
    COMPLETE = "complete"

@dataclass
class ProjectState:
    stage: Stage = Stage.INIT
    phase: Optional[int] = None
    artifacts: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

class StateManager:
    def __init__(self, state_dir: str = "."):
        self.state_dir = Path(state_dir)
        self.state_file = self.state_dir / "STATE.json"
    
    def save(self, state: ProjectState) -> None:
        data = {
            "stage": state.stage.value,
            "phase": state.phase,
            "artifacts": state.artifacts,
            "metadata": state.metadata
        }
        tmp = self.state_file.with_suffix('.tmp')
        tmp.write_text(json.dumps(data, indent=2))
        tmp.replace(self.state_file)
    
    def load(self) -> ProjectState:
        if not self.state_file.exists():
            return ProjectState()
        data = json.loads(self.state_file.read_text())
        return ProjectState(
            stage=Stage(data["stage"]),
            phase=data.get("phase"),
            artifacts=data.get("artifacts", {}),
            metadata=data.get("metadata", {})
        )
```

**Step 4: Run tests to verify they pass**

**Step 5: Write failing tests for transitions and guards**

```python
# tests/core/test_transitions.py
from coderanker.core.transitions import TransitionGraph, InvalidTransitionError
from coderanker.core.state import Stage

def test_valid_transition():
    graph = TransitionGraph()
    assert graph.can_transition(Stage.INIT, Stage.PLANNING)

def test_invalid_transition():
    graph = TransitionGraph()
    assert not graph.can_transition(Stage.INIT, Stage.COMPLETE)
```

**Step 6: Implement transitions.py, guards.py, artifacts.py, schema_registry.py, errors.py, protocol.py**

Each module follows the same TDD pattern. Complete implementation in each file, then run tests.

**Step 7: Commit**

---

## Task 2: Contracts Modules (messages, agent_io, tool_io, context_bundle, execution_events)

**Files:**
- Create: `coderanker/contracts/__init__.py`
- Create: `coderanker/contracts/messages.py`
- Create: `coderanker/contracts/agent_io.py`
- Create: `coderanker/contracts/tool_io.py`
- Create: `coderanker/contracts/context_bundle.py`
- Create: `coderanker/contracts/execution_events.py`
- Test: `tests/contracts/__init__.py`
- Test: `tests/contracts/test_messages.py`

**Follow TDD pattern** — write tests first for each contract class, then implement.

**Contract definitions from REQUIREMENTS.md:**
- `messages.py` — Message, TaskAssignment, TaskResult, HandoffRequest
- `agent_io.py` — AgentInput, AgentOutput, ContextBundle
- `tool_io.py` — ToolCall, ToolResult, ToolSchema
- `context_bundle.py` — ContextBundle with prompt serialization
- `execution_events.py` — ExecutionEvent, EventType

**Step 1: Write failing tests**

```python
# tests/contracts/test_messages.py
from coderanker.contracts.messages import Message, TaskAssignment, TaskResult, HandoffRequest

def test_message_creation():
    msg = Message(role="user", content="hello")
    assert msg.role == "user"
    assert msg.content == "hello"

def test_task_assignment_fields():
    task = TaskAssignment(
        task_id="task-1",
        description="Test task",
        assigned_agent="coder"
    )
    assert task.task_id == "task-1"
    assert task.assigned_agent == "coder"
```

**Step 2: Implement all contract modules**

**Step 3: Commit**

---

## Task 3: Tools Base + Registry

**Files:**
- Create: `coderanker/tools/__init__.py`
- Create: `coderanker/tools/base.py`
- Create: `coderanker/tools/registry.py`
- Test: `tests/tools/__init__.py`
- Test: `tests/tools/test_registry.py`

**Step 1: Write failing tests**

```python
# tests/tools/test_registry.py
from coderanker.tools.base import BaseTool
from coderanker.tools.registry import ToolRegistry

class EchoTool(BaseTool):
    name = "echo"
    description = "Echo back input"
    
    def execute(self, input_data: dict) -> dict:
        return {"result": input_data.get("message", "")}

def test_tool_registry_register():
    registry = ToolRegistry()
    tool = EchoTool()
    registry.register(tool)
    assert "echo" in registry.list_tools()

def test_tool_registry_filter_by_stage():
    registry = ToolRegistry()
    tool = EchoTool()
    registry.register(tool, stages=["planning"])
    tools = registry.list_tools(stage="planning")
    assert "echo" in tools
```

**Step 2: Implement base.py and registry.py**

**Step 3: Commit**

---

## Task 4: Tools - Filesystem (read_file, write_file, edit_file, list_files, search_code)

**Files:**
- Create: `coderanker/tools/fs/__init__.py`
- Create: `coderanker/tools/fs/read_file.py`
- Create: `coderanker/tools/fs/write_file.py`
- Create: `coderanker/tools/fs/edit_file.py`
- Create: `coderanker/tools/fs/list_files.py`
- Create: `coderanker/tools/fs/search_code.py`
- Test: `tests/tools/fs/__init__.py`
- Test: `tests/tools/fs/test_read_file.py`
- Test: `tests/tools/fs/test_edit_file.py`

**Implementation notes:**
- Sandbox: all paths must be within `project_root`
- Max 50k chars for read_file
- write_file includes backup before overwrite
- edit_file uses SEARCH/REPLACE with diff output

**Step 1: Write failing tests**

```python
# tests/tools/fs/test_read_file.py
import tempfile
from pathlib import Path
from coderanker.tools.fs.read_file import ReadFileTool

def test_read_file_sandbox_violation():
    tool = ReadFileTool(project_root="/safe")
    with pytest.raises(PermissionError):
        tool.execute({"path": "/etc/passwd"})

def test_read_file_max_chars():
    tool = ReadFileTool(project_root=".")
    # Create file > 50k chars
    # Verify truncation
```

**Step 2: Implement all fs tools**

**Step 3: Commit**

---

## Task 5: Tools - Shell (run_command, run_tests) + Git (status, diff, commit, branch)

**Files:**
- Create: `coderanker/tools/shell/__init__.py`
- Create: `coderanker/tools/shell/run_command.py`
- Create: `coderanker/tools/shell/run_tests.py`
- Create: `coderanker/tools/git/__init__.py`
- Create: `coderanker/tools/git/git_status.py`
- Create: `coderanker/tools/git/git_diff.py`
- Create: `coderanker/tools/git/git_commit.py`
- Create: `coderanker/tools/git/git_branch.py`
- Test: `tests/tools/shell/`, `tests/tools/git/`

**Implementation notes:**
- Shell sandbox: blacklist dangerous commands
- run_tests: auto-detect pytest, unittest, etc.
- Git tools return structured output

**Step 1: Write failing tests, then implement**

**Step 2: Commit**

---

## Task 6: Tools - Project (read_state, write_artifact) + Project Setup

**Files:**
- Create: `coderanker/tools/project/__init__.py`
- Create: `coderanker/tools/project/read_state.py`
- Create: `coderanker/tools/project/write_artifact.py`
- Create: `pyproject.toml`
- Create: `coderanker/__main__.py`
- Test: `tests/tools/project/`

**Step 1: Implement project tools**

**Step 2: Create pyproject.toml**

```toml
[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[project]
name = "coderanker"
version = "0.1.0"
description = "AI coding assistant with state machine"
requires-python = ">=3.11"
dependencies = []

[project.scripts]
coderanker = "coderanker.__main__:main"

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = "test_*.py"
```

**Step 3: Create __main__.py**

```python
# coderanker/__main__.py
from coderanker.core.state import StateManager, ProjectState, Stage

def main():
    manager = StateManager()
    state = manager.load()
    print(f"Current stage: {state.stage.value}")

if __name__ == "__main__":
    main()
```

**Step 4: Run final verification**

```bash
python -m coderanker
pytest tests/ -v --cov=coderanker --cov-report=term-missing
```

**Step 5: Commit**

---

## Success Criteria Verification

After all tasks complete, verify:

1. `from coderanker.core.state import ProjectState` ✓
2. `from coderanker.tools.registry import ToolRegistry` ✓
3. State transitions reject invalid transitions ✓
4. Tools work within sandbox ✓
5. Artifacts validate against JSON schemas ✓
6. Coverage > 80% on core/ ✓