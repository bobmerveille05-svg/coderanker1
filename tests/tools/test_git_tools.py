"""Tests for git tools (status, diff, branch, commit)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from coderanker.contracts.tool_io import ToolCall, ToolStatus
from coderanker.tools.git.git_branch import GitBranchTool
from coderanker.tools.git.git_commit import GitCommitTool
from coderanker.tools.git.git_diff import GitDiffTool
from coderanker.tools.git.git_status import GitStatusTool


def _init_repo(root: Path) -> None:
    subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )


def _seed_initial_commit(root: Path) -> None:
    p = root / "seed.txt"
    p.write_text("seed\n", encoding="utf-8")
    subprocess.run(["git", "add", "seed.txt"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "seed"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )


def test_git_status_not_repo_returns_error(project_root: Path) -> None:
    tool = GitStatusTool(project_root)
    result = tool(ToolCall(tool_name="git_status", arguments={}))
    assert result.status == ToolStatus.ERROR
    assert result.error


def test_git_status_lists_untracked(project_root: Path) -> None:
    _init_repo(project_root)
    (project_root / "a.txt").write_text("hello", encoding="utf-8")
    tool = GitStatusTool(project_root)
    result = tool(ToolCall(tool_name="git_status", arguments={}))
    assert result.ok
    assert any("a.txt" in x for x in result.output["untracked"])


def test_git_diff_shows_unstaged_changes(project_root: Path) -> None:
    _init_repo(project_root)
    _seed_initial_commit(project_root)
    p = project_root / "a.txt"
    p.write_text("line1\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt"], cwd=project_root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "init"], cwd=project_root, check=True, capture_output=True
    )
    p.write_text("line1\nline2\n", encoding="utf-8")

    tool = GitDiffTool(project_root)
    result = tool(ToolCall(tool_name="git_diff", arguments={}))
    assert result.ok
    assert "line2" in result.output["diff"]


def test_git_branch_create_and_list(project_root: Path) -> None:
    _init_repo(project_root)
    _seed_initial_commit(project_root)
    tool = GitBranchTool(project_root)
    created = tool(
        ToolCall(tool_name="git_branch", arguments={"action": "create", "name": "feat/x"})
    )
    assert created.ok

    listed = tool(ToolCall(tool_name="git_branch", arguments={"action": "list"}))
    assert listed.ok
    assert any(b["name"].endswith("feat/x") for b in listed.output["branches"])


def test_git_commit_returns_success_flag(project_root: Path) -> None:
    _init_repo(project_root)
    (project_root / "a.txt").write_text("hello", encoding="utf-8")
    tool = GitCommitTool(project_root)
    result = tool(ToolCall(tool_name="git_commit", arguments={"message": "test commit"}))
    assert result.ok
    assert "success" in result.output
    assert "output" in result.output
