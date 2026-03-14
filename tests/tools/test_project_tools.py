"""Tests for project tools (read_state, write_artifact)."""

from __future__ import annotations

from pathlib import Path

from coderanker.contracts.tool_io import ToolCall, ToolStatus
from coderanker.core.state import StateManager
from coderanker.tools.project.read_state import ReadStateTool
from coderanker.tools.project.write_artifact import WriteArtifactTool


def test_read_state_uninitialized(project_root: Path) -> None:
    tool = ReadStateTool(project_root)
    result = tool(ToolCall(tool_name="read_state", arguments={}))
    assert result.ok
    assert result.output["initialized"] is False


def test_read_state_includes_artifacts(project_root: Path) -> None:
    sm = StateManager(project_root)
    sm.init_project("demo")
    writer = WriteArtifactTool(project_root)
    writer(
        ToolCall(
            tool_name="write_artifact",
            arguments={
                "name": "brief.json",
                "data": {
                    "title": "t",
                    "objective": "o",
                    "success_criteria": [],
                },
            },
        )
    )

    reader = ReadStateTool(project_root)
    result = reader(ToolCall(tool_name="read_state", arguments={"include_artifacts": True}))
    assert result.ok
    assert "brief.json" in result.output["artifacts"]


def test_write_artifact_requires_json_suffix(project_root: Path) -> None:
    tool = WriteArtifactTool(project_root)
    result = tool(
        ToolCall(
            tool_name="write_artifact",
            arguments={"name": "brief.txt", "data": {}},
        )
    )
    assert result.status == ToolStatus.ERROR
    assert ".json" in (result.error or "")


def test_write_artifact_saves_file(project_root: Path) -> None:
    sm = StateManager(project_root)
    sm.init_project("demo")

    tool = WriteArtifactTool(project_root)
    result = tool(
        ToolCall(
            tool_name="write_artifact",
            arguments={
                "name": "brief.json",
                "data": {
                    "title": "x",
                    "objective": "y",
                    "success_criteria": [],
                },
            },
        )
    )

    assert result.ok
    assert result.output["saved"] is True
    assert result.output["name"] == "brief.json"
