"""Tests for shell tools (run_command, run_tests)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from coderanker.contracts.tool_io import ToolCall, ToolStatus
from coderanker.tools.shell.run_command import RunCommandTool
from coderanker.tools.shell.run_tests import RunTestsTool


def test_run_command_blocks_blacklisted_command(project_root: Path) -> None:
    tool = RunCommandTool(project_root)
    result = tool(ToolCall(tool_name="run_command", arguments={"command": "rm -rf ."}))
    assert result.status == ToolStatus.ERROR
    assert "blacklisted" in (result.error or "").lower()


def test_run_command_executes_harmless_command(project_root: Path) -> None:
    tool = RunCommandTool(project_root)
    result = tool(
        ToolCall(
            tool_name="run_command",
            arguments={"command": "python --version"},
        )
    )
    assert result.ok
    assert result.output["returncode"] == 0
    assert "python" in result.output["output"].lower()


def test_run_tests_detects_pytest_by_pyproject(project_root: Path) -> None:
    (project_root / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
    (project_root / "tests").mkdir()
    (project_root / "tests" / "test_x.py").write_text("def test_x():\n    assert True\n")
    tool = RunTestsTool(project_root)
    assert tool._detect_framework() == "pytest"


def test_run_tests_build_command_pytest(project_root: Path) -> None:
    tool = RunTestsTool(project_root)
    cmd = tool._build_command("pytest", "tests", "-q")
    assert cmd == "python -m pytest tests -v -q"


def test_run_tests_extract_summary_pytest(project_root: Path) -> None:
    tool = RunTestsTool(project_root)
    summary = tool._extract_summary("pytest", "=== 3 passed, 1 warning in 0.3s ===\n")
    assert "passed" in summary


def test_run_tests_execute_timeout_returns_error(project_root: Path, monkeypatch) -> None:
    tool = RunTestsTool(project_root)

    def _raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="python -m pytest", timeout=1)

    monkeypatch.setattr(subprocess, "run", _raise_timeout)

    result = tool(
        ToolCall(
            tool_name="run_tests",
            arguments={"framework": "pytest", "timeout": 1},
        )
    )

    assert result.status == ToolStatus.ERROR
    assert "timed out" in (result.error or "").lower()


def test_run_tests_execute_truncates_large_output(project_root: Path, monkeypatch) -> None:
    tool = RunTestsTool(project_root)

    huge_out = "x" * 210_000

    def _fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args=args[0], returncode=0, stdout=huge_out, stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    result = tool(
        ToolCall(
            tool_name="run_tests",
            arguments={"framework": "pytest"},
        )
    )

    assert result.ok
    assert result.output["truncated"] is True
    assert result.output["passed"] is True
    assert result.output["output"].endswith("...[truncated]")
