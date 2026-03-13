"""Tests pour EditFileTool — le moteur SEARCH/REPLACE."""

from __future__ import annotations

import pytest
from pathlib import Path

from coderanker.tools.fs.edit_file import EditFileTool
from coderanker.contracts.tool_io import ToolCall, ToolStatus


def _call(tool: EditFileTool, **kwargs):
    tc = ToolCall(tool_name="edit_file", arguments=kwargs)
    return tool(tc)


SAMPLE = """\
def greet(name):
    print(f"Hello, {name}!")

def farewell(name):
    print(f"Goodbye, {name}!")
"""


class TestEditFileTool:
    def _make_file(self, project_root: Path, name: str = "code.py", content: str = SAMPLE) -> Path:
        p = project_root / name
        p.write_text(content, encoding="utf-8")
        return p

    # ── Basic apply ──────────────────────────────────────────────────

    def test_simple_replacement(self, project_root: Path):
        self._make_file(project_root)
        tool = EditFileTool(project_root)
        result = _call(
            tool,
            file_path="code.py",
            edits=[{"search": "Hello", "replace": "Hi"}],
        )
        assert result.ok
        assert result.output["success"] is True
        assert len(result.output["applied"]) == 1
        assert "Hi" in (project_root / "code.py").read_text()

    def test_multiple_edits(self, project_root: Path):
        self._make_file(project_root)
        tool = EditFileTool(project_root)
        result = _call(
            tool,
            file_path="code.py",
            edits=[
                {"search": "Hello", "replace": "Hi"},
                {"search": "Goodbye", "replace": "See ya"},
            ],
        )
        assert result.ok
        content = (project_root / "code.py").read_text()
        assert "Hi" in content
        assert "See ya" in content

    def test_only_first_occurrence_replaced(self, project_root: Path):
        (project_root / "dup.py").write_text("x = 1\nx = 1\nx = 1\n")
        tool = EditFileTool(project_root)
        result = _call(
            tool,
            file_path="dup.py",
            edits=[{"search": "x = 1", "replace": "x = 99"}],
        )
        assert result.ok
        content = (project_root / "dup.py").read_text()
        assert content.count("x = 99") == 1
        assert content.count("x = 1") == 2

    # ── Not found ────────────────────────────────────────────────────

    def test_search_not_found_returns_failure(self, project_root: Path):
        self._make_file(project_root)
        tool = EditFileTool(project_root)
        result = _call(
            tool,
            file_path="code.py",
            edits=[{"search": "DOES_NOT_EXIST_XYZ", "replace": "nothing"}],
        )
        assert result.ok  # tool call succeeded
        assert result.output["success"] is False
        assert len(result.output["failed"]) == 1
        assert result.output["failed"][0]["status"] == "not_found"

    def test_file_unchanged_when_all_fail(self, project_root: Path):
        self._make_file(project_root)
        original = (project_root / "code.py").read_text()
        tool = EditFileTool(project_root)
        _call(
            tool,
            file_path="code.py",
            edits=[{"search": "NOTHERE", "replace": "x"}],
        )
        assert (project_root / "code.py").read_text() == original

    # ── Partial success ──────────────────────────────────────────────

    def test_partial_success_still_writes(self, project_root: Path):
        self._make_file(project_root)
        tool = EditFileTool(project_root)
        result = _call(
            tool,
            file_path="code.py",
            edits=[
                {"search": "Hello", "replace": "Hi"},
                {"search": "NOTHERE", "replace": "x"},
            ],
        )
        assert result.ok
        assert result.output["success"] is False  # partial failure
        assert len(result.output["applied"]) == 1
        assert len(result.output["failed"]) == 1
        assert "Hi" in (project_root / "code.py").read_text()

    # ── Backup ───────────────────────────────────────────────────────

    def test_backup_created(self, project_root: Path):
        self._make_file(project_root)
        backup_dir = project_root / "project_ai" / "memory" / "checkpoints" / "files"
        tool = EditFileTool(project_root)
        _call(
            tool,
            file_path="code.py",
            edits=[{"search": "Hello", "replace": "Hi"}],
        )
        assert backup_dir.exists()
        baks = list(backup_dir.glob("*.bak"))
        assert len(baks) >= 1

    # ── Atomic write ─────────────────────────────────────────────────

    def test_no_tmp_file_after_edit(self, project_root: Path):
        self._make_file(project_root)
        tool = EditFileTool(project_root)
        _call(tool, file_path="code.py", edits=[{"search": "Hello", "replace": "Hi"}])
        assert not (project_root / "code.py.tmp").exists()

    # ── Diff output ──────────────────────────────────────────────────

    def test_diff_is_generated(self, project_root: Path):
        self._make_file(project_root)
        tool = EditFileTool(project_root)
        result = _call(
            tool,
            file_path="code.py",
            edits=[{"search": "Hello", "replace": "Hi"}],
        )
        assert result.ok
        diff = result.output["diff"]
        assert "---" in diff or "+++" in diff

    # ── Sandbox ──────────────────────────────────────────────────────

    def test_sandbox_violation(self, project_root: Path):
        tool = EditFileTool(project_root)
        result = _call(
            tool,
            file_path="../../etc/passwd",
            edits=[{"search": "root", "replace": "x"}],
        )
        assert result.status == ToolStatus.ERROR

    # ── File not found ───────────────────────────────────────────────

    def test_file_not_found(self, project_root: Path):
        tool = EditFileTool(project_root)
        result = _call(
            tool,
            file_path="nonexistent.py",
            edits=[{"search": "x", "replace": "y"}],
        )
        assert result.status == ToolStatus.ERROR
        assert "not found" in result.error.lower()
