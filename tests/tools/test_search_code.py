"""Tests for search_code tool behavior and hardening."""

from __future__ import annotations

import subprocess
from pathlib import Path

from coderanker.contracts.tool_io import ToolCall, ToolStatus
from coderanker.tools.fs.search_code import SearchCodeTool


def test_search_code_python_backend_finds_match(project_root: Path, monkeypatch) -> None:
    (project_root / "src").mkdir()
    (project_root / "src" / "app.py").write_text(
        "def hello():\n    return 'ok'\n", encoding="utf-8"
    )

    tool = SearchCodeTool(project_root)
    monkeypatch.setattr(tool, "_rg_available", lambda: False)

    result = tool(
        ToolCall(
            tool_name="search_code",
            arguments={"pattern": "hello", "include": "*.py"},
        )
    )

    assert result.ok
    assert result.output["backend"] == "python"
    assert result.output["count"] >= 1
    assert any(m["file"] == "src/app.py" for m in result.output["matches"])


def test_search_code_python_invalid_regex_returns_error(project_root: Path, monkeypatch) -> None:
    tool = SearchCodeTool(project_root)
    monkeypatch.setattr(tool, "_rg_available", lambda: False)

    result = tool(
        ToolCall(
            tool_name="search_code",
            arguments={"pattern": "("},
        )
    )

    assert result.status == ToolStatus.ERROR
    assert "invalid regex" in (result.error or "").lower()


def test_search_code_rg_invalid_pattern_returns_error(project_root: Path, monkeypatch) -> None:
    tool = SearchCodeTool(project_root)
    monkeypatch.setattr(tool, "_rg_available", lambda: True)

    def _fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=2,
            stdout="",
            stderr="regex parse error",
        )

    monkeypatch.setattr(subprocess, "run", _fake_run)

    result = tool(
        ToolCall(
            tool_name="search_code",
            arguments={"pattern": "("},
        )
    )

    assert result.status == ToolStatus.ERROR
    assert "regex" in (result.error or "").lower()


def test_search_code_rg_keeps_requested_pattern(project_root: Path, monkeypatch) -> None:
    tool = SearchCodeTool(project_root)
    monkeypatch.setattr(tool, "_rg_available", lambda: True)

    def _fake_run(*args, **kwargs):
        out = str(project_root / "a.py") + ":1:TODO: add test\n"
        return subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout=out,
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", _fake_run)

    result = tool(
        ToolCall(
            tool_name="search_code",
            arguments={"pattern": "TODO"},
        )
    )

    assert result.ok
    assert result.output["backend"] == "ripgrep"
    assert result.output["pattern"] == "TODO"
    assert result.output["count"] == 1
