"""Outil git commit."""

from __future__ import annotations

import subprocess

from coderanker.tools.base import BaseTool


class GitCommitTool(BaseTool):
    name = "git_commit"
    description = (
        "Stage files and create a git commit. "
        "By default stages all changes (git add -A) before committing. "
        "Restricted to the 'execution' stage."
    )
    parameters = {
        "type": "object",
        "properties": {
            "message": {
                "type": "string",
                "description": "Commit message.",
            },
            "add_all": {
                "type": "boolean",
                "description": "Stage all changes before committing (git add -A). Default true.",
                "default": True,
            },
            "files": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Specific files to stage (used when add_all=false).",
                "default": [],
            },
        },
    }
    required_params = ["message"]
    requires_approval = True
    allowed_stages = ["execution"]

    def execute(
        self,
        message: str,
        add_all: bool = True,
        files: list[str] | None = None,
        **_,
    ) -> dict:
        self._assert_git_repo()

        # Stage
        if add_all:
            add_result = subprocess.run(
                ["git", "add", "-A"],
                capture_output=True,
                text=True,
                cwd=str(self.project_root),
                timeout=15,
            )
            if add_result.returncode != 0:
                raise RuntimeError(f"git add failed: {add_result.stderr.strip()}")
        elif files:
            for f in files:
                safe_path = self._resolve_safe(f)
                add_result = subprocess.run(
                    ["git", "add", "--", str(safe_path)],
                    capture_output=True,
                    text=True,
                    cwd=str(self.project_root),
                    timeout=15,
                )
                if add_result.returncode != 0:
                    raise RuntimeError(
                        f"git add {f!r} failed: {add_result.stderr.strip()}"
                    )

        # Commit
        commit_result = subprocess.run(
            ["git", "commit", "-m", message],
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            timeout=30,
        )

        success = commit_result.returncode == 0
        output = commit_result.stdout or commit_result.stderr

        # Get commit hash if successful
        sha = ""
        if success:
            sha_result = subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                cwd=str(self.project_root),
                timeout=10,
            )
            sha = sha_result.stdout.strip()

        return {
            "success": success,
            "sha": sha,
            "message": message,
            "output": output.strip(),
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
