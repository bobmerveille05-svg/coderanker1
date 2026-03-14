"""Tests for fs tools (list_files, write_file)."""

from __future__ import annotations

from pathlib import Path

from coderanker.contracts.tool_io import ToolCall, ToolStatus
from coderanker.tools.fs.list_files import ListFilesTool
from coderanker.tools.fs.write_file import WriteFileTool


def test_list_files_excludes_hidden_by_default(project_root: Path) -> None:
    (project_root / ".secret").write_text("x", encoding="utf-8")
    (project_root / "visible.txt").write_text("ok", encoding="utf-8")

    tool = ListFilesTool(project_root)
    result = tool(ToolCall(tool_name="list_files", arguments={}))

    assert result.ok
    assert "visible.txt" in result.output["files"]
    assert ".secret" not in result.output["files"]


def test_list_files_includes_hidden_when_requested(project_root: Path) -> None:
    (project_root / ".secret").write_text("x", encoding="utf-8")
    tool = ListFilesTool(project_root)

    result = tool(
        ToolCall(
            tool_name="list_files",
            arguments={"include_hidden": True},
        )
    )

    assert result.ok
    assert ".secret" in result.output["files"]


def test_list_files_respects_max_depth(project_root: Path) -> None:
    (project_root / "a" / "b").mkdir(parents=True)
    (project_root / "a" / "b" / "deep.txt").write_text("x", encoding="utf-8")
    (project_root / "a" / "root.txt").write_text("x", encoding="utf-8")
    tool = ListFilesTool(project_root)

    result = tool(ToolCall(tool_name="list_files", arguments={"path": "a", "max_depth": 1}))

    assert result.ok
    assert "a/root.txt" in result.output["files"]
    assert "a/b/deep.txt" not in result.output["files"]


def test_write_file_creates_parent_directories(project_root: Path) -> None:
    tool = WriteFileTool(project_root)

    result = tool(
        ToolCall(
            tool_name="write_file",
            arguments={"path": "src/new/file.txt", "content": "hello"},
        )
    )

    assert result.ok
    assert (project_root / "src" / "new" / "file.txt").read_text(encoding="utf-8") == "hello"
    assert result.output["backed_up"] is False


def test_write_file_overwrite_creates_backup(project_root: Path) -> None:
    target = project_root / "note.txt"
    target.write_text("v1", encoding="utf-8")

    tool = WriteFileTool(project_root)
    result = tool(
        ToolCall(
            tool_name="write_file",
            arguments={"path": "note.txt", "content": "v2"},
        )
    )

    backup_dir = project_root / "project_ai" / "memory" / "checkpoints" / "files"
    backups = list(backup_dir.glob("note.txt.*.bak"))

    assert result.ok
    assert result.output["backed_up"] is True
    assert len(backups) >= 1


def test_write_file_sandbox_violation_returns_error(project_root: Path) -> None:
    tool = WriteFileTool(project_root)
    result = tool(
        ToolCall(
            tool_name="write_file",
            arguments={"path": "../../evil.txt", "content": "x"},
        )
    )

    assert result.status == ToolStatus.ERROR
    assert "sandbox" in (result.error or "").lower() or "escapes" in (result.error or "").lower()
