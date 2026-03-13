"""Tests pour ToolRegistry."""

from __future__ import annotations

import pytest
from pathlib import Path

from coderanker.tools.registry import ToolRegistry
from coderanker.contracts.tool_io import ToolCall, ToolStatus


class TestToolRegistry:
    def _registry(self, project_root: Path) -> ToolRegistry:
        return ToolRegistry(project_root)

    # ── register / get ───────────────────────────────────────────────

    def test_register_and_get(self, project_root: Path):
        reg = self._registry(project_root)
        from coderanker.tools.fs.read_file import ReadFileTool

        reg.register(ReadFileTool)
        assert reg.get("read_file") is not None

    def test_get_unknown_returns_none(self, project_root: Path):
        reg = self._registry(project_root)
        assert reg.get("does_not_exist") is None

    # ── register_all_defaults ────────────────────────────────────────

    def test_register_all_defaults(self, project_root: Path):
        reg = self._registry(project_root)
        reg.register_all_defaults()
        expected_tools = [
            "read_file",
            "write_file",
            "edit_file",
            "list_files",
            "search_code",
            "run_command",
            "run_tests",
            "git_status",
            "git_diff",
            "git_commit",
            "git_branch",
            "read_state",
            "write_artifact",
        ]
        for name in expected_tools:
            assert reg.get(name) is not None, f"Tool {name!r} not registered"

    # ── get_schemas (filtering) ──────────────────────────────────────

    def test_get_schemas_all(self, project_root: Path):
        reg = self._registry(project_root)
        reg.register_all_defaults()
        schemas = reg.get_schemas()
        assert len(schemas) >= 13

    def test_get_schemas_stage_filter(self, project_root: Path):
        reg = self._registry(project_root)
        reg.register_all_defaults()
        # edit_file is only allowed in execution stage
        schemas_exec = reg.get_schemas(stage="execution")
        schema_names_exec = {s.name for s in schemas_exec}
        assert "edit_file" in schema_names_exec

        # edit_file should be filtered out in briefing stage
        schemas_brief = reg.get_schemas(stage="briefing")
        schema_names_brief = {s.name for s in schemas_brief}
        assert "edit_file" not in schema_names_brief

    def test_get_schemas_agent_filter(self, project_root: Path):
        reg = self._registry(project_root)
        reg.register_all_defaults()
        # edit_file is only for coder/tester agents
        schemas_coder = reg.get_schemas(agent="coder")
        names_coder = {s.name for s in schemas_coder}
        assert "edit_file" in names_coder

        schemas_planner = reg.get_schemas(agent="planner")
        names_planner = {s.name for s in schemas_planner}
        assert "edit_file" not in names_planner

    # ── get_openai_tools ─────────────────────────────────────────────

    def test_get_openai_tools_format(self, project_root: Path):
        reg = self._registry(project_root)
        from coderanker.tools.fs.read_file import ReadFileTool

        reg.register(ReadFileTool)
        tools = reg.get_openai_tools()
        assert len(tools) == 1
        t = tools[0]
        assert t["type"] == "function"
        assert "function" in t
        assert t["function"]["name"] == "read_file"

    # ── call ─────────────────────────────────────────────────────────

    def test_call_unknown_tool_returns_error(self, project_root: Path):
        reg = self._registry(project_root)
        tc = ToolCall(tool_name="unknown_tool", arguments={})
        result = reg.call(tc)
        assert result.status == ToolStatus.ERROR
        assert "not found" in result.error.lower()

    def test_call_denied_by_stage(self, project_root: Path):
        reg = self._registry(project_root)
        reg.register_all_defaults()
        # edit_file is only for execution stage — calling from briefing should be denied
        (project_root / "f.py").write_text("x=1")
        tc = ToolCall(tool_name="edit_file", arguments={"file_path": "f.py", "edits": []})
        result = reg.call(tc, stage="briefing")
        assert result.status == ToolStatus.DENIED

    def test_call_denied_by_agent(self, project_root: Path):
        reg = self._registry(project_root)
        reg.register_all_defaults()
        tc = ToolCall(tool_name="edit_file", arguments={"file_path": "f.py", "edits": []})
        result = reg.call(tc, stage="execution", agent="planner")
        assert result.status == ToolStatus.DENIED

    def test_call_success(self, project_root: Path):
        reg = self._registry(project_root)
        reg.register_all_defaults()
        (project_root / "hello.txt").write_text("hi there", encoding="utf-8")
        tc = ToolCall(tool_name="read_file", arguments={"path": "hello.txt"})
        result = reg.call(tc)
        assert result.ok
        assert result.output["content"] == "hi there"
