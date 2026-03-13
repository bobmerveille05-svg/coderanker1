"""Outil git status."""

from __future__ import annotations

import subprocess

from coderanker.tools.base import BaseTool


class GitStatusTool(BaseTool):
    name = "git_status"
    description = (
        "Show the working tree status of the project git repository. "
        "Returns staged, unstaged, and untracked file lists."
    )
    parameters = {
        "type": "object",
        "properties": {},
    }
    required_params = []

    def execute(self, **_) -> dict:
        self._assert_git_repo()

        result = subprocess.run(
            ["git", "status", "--porcelain=v1", "-u"],
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            timeout=15,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git status failed: {result.stderr.strip()}")

        staged: list[str] = []
        unstaged: list[str] = []
        untracked: list[str] = []
        conflicts: list[str] = []

        for line in result.stdout.splitlines():
            if len(line) < 2:
                continue
            xy = line[:2]
            filepath = line[3:].strip()
            x, y = xy[0], xy[1]

            if x == "?" and y == "?":
                untracked.append(filepath)
            elif x in ("U", "A", "D") and y in ("U", "A", "D"):
                conflicts.append(filepath)
            else:
                if x != " " and x != "?":
                    staged.append(f"{x} {filepath}")
                if y != " " and y != "?":
                    unstaged.append(f"{y} {filepath}")

        # Also get current branch
        branch_result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            timeout=10,
        )
        branch = (
            branch_result.stdout.strip() if branch_result.returncode == 0 else "unknown"
        )

        return {
            "branch": branch,
            "staged": staged,
            "unstaged": unstaged,
            "untracked": untracked,
            "conflicts": conflicts,
            "clean": not (staged or unstaged or untracked or conflicts),
            "raw": result.stdout,
        }

    def _assert_git_repo(self) -> None:
        result = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            timeout=10,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Not a git repository: {self.project_root}")
