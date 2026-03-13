"""Tests pour ReadFileTool."""

from __future__ import annotations

import pytest
from pathlib import Path

from coderanker.tools.fs.read_file import ReadFileTool
from coderanker.contracts.tool_io import ToolCall, ToolStatus


def _call(tool: ReadFileTool, **kwargs) -> object:
    tc = ToolCall(tool_name="read_file", arguments=kwargs)
    return tool(tc)


class TestReadFileTool:
    def test_read_existing_file(self, project_root: Path):
        (project_root / "hello.txt").write_text("hello world", encoding="utf-8")
        tool = ReadFileTool(project_root)
        result = _call(tool, path="hello.txt")
        assert result.ok
        assert result.output["content"] == "hello world"
        assert result.output["size"] == 11
        assert result.output["truncated"] is False

    def test_read_missing_file(self, project_root: Path):
        tool = ReadFileTool(project_root)
        result = _call(tool, path="nope.txt")
        assert result.status == ToolStatus.ERROR
        assert "not found" in result.error.lower()

    def test_read_directory_fails(self, project_root: Path):
        (project_root / "subdir").mkdir()
        tool = ReadFileTool(project_root)
        result = _call(tool, path="subdir")
        assert result.status == ToolStatus.ERROR

    def test_sandbox_violation(self, project_root: Path):
        tool = ReadFileTool(project_root)
        result = _call(tool, path="../../etc/passwd")
        assert result.status == ToolStatus.ERROR
        assert "sandbox" in result.error.lower() or "escapes" in result.error.lower()

    def test_missing_required_param(self, project_root: Path):
        tool = ReadFileTool(project_root)
        tc = ToolCall(tool_name="read_file", arguments={})
        result = tool(tc)
        assert result.status == ToolStatus.ERROR
        assert "path" in result.error

    def test_truncates_large_file(self, project_root: Path):
        big = "x" * 60_000
        (project_root / "big.txt").write_text(big, encoding="utf-8")
        tool = ReadFileTool(project_root)
        result = _call(tool, path="big.txt")
        assert result.ok
        assert result.output["truncated"] is True
        assert len(result.output["content"]) == 50_000

    def test_subdirectory_path(self, project_root: Path):
        (project_root / "src").mkdir()
        (project_root / "src" / "main.py").write_text("print('hi')", encoding="utf-8")
        tool = ReadFileTool(project_root)
        result = _call(tool, path="src/main.py")
        assert result.ok
        assert "print" in result.output["content"]
