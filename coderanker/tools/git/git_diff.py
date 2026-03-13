"""Outil git diff."""

from __future__ import annotations

import subprocess

from coderanker.tools.base import BaseTool

MAX_DIFF = 100_000


class GitDiffTool(BaseTool):
    name = "git_diff"
    description = (
        "Show diff of changes in the repository. "
        "By default shows unstaged changes. "
        "Set staged=true for staged changes, or provide a commit ref."
    )
    parameters = {
        "type": "object",
        "properties": {
            "staged": {
                "type": "boolean",
                "description": "Show staged (cached) changes. Default false.",
                "default": False,
            },
            "ref": {
                "type": "string",
                "description": "Compare against this commit/branch (e.g. 'HEAD~1', 'main'). Optional.",
                "default": "",
            },
            "path": {
                "type": "string",
                "description": "Limit diff to this file or directory (relative to project root). Optional.",
                "default": "",
            },
        },
    }
    required_params = []

    def execute(
        self,
        staged: bool = False,
        ref: str = "",
        path: str = "",
        **_,
    ) -> dict:
        cmd = ["git", "diff"]

        if staged:
            cmd.append("--cached")

        if ref:
            cmd.append(ref)

        cmd.extend(["--", path] if path else ["--"])

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git diff failed: {result.stderr.strip()}")

        diff = result.stdout
        truncated = False
        if len(diff) > MAX_DIFF:
            diff = diff[:MAX_DIFF] + "\n...[truncated]"
            truncated = True

        # Count stats
        lines_added = diff.count("\n+") - diff.count("\n+++")
        lines_removed = diff.count("\n-") - diff.count("\n---")

        return {
            "diff": diff,
            "lines_added": max(0, lines_added),
            "lines_removed": max(0, lines_removed),
            "truncated": truncated,
            "empty": not diff.strip(),
        }
