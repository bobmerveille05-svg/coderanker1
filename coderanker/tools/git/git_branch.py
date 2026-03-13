"""Outil git branch."""

from __future__ import annotations

import subprocess

from coderanker.tools.base import BaseTool


class GitBranchTool(BaseTool):
    name = "git_branch"
    description = (
        "List, create, or switch git branches. Default action: list all branches."
    )
    parameters = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "description": "Action: 'list' (default), 'create', 'switch', 'create_and_switch'.",
                "enum": ["list", "create", "switch", "create_and_switch"],
                "default": "list",
            },
            "name": {
                "type": "string",
                "description": "Branch name (required for create/switch).",
                "default": "",
            },
        },
    }
    required_params = []
    requires_approval = False
    allowed_stages = ["execution", "planning"]

    def execute(
        self,
        action: str = "list",
        name: str = "",
        **_,
    ) -> dict:
        self._assert_git_repo()

        if action == "list":
            return self._list_branches()
        elif action == "create":
            return self._create_branch(name)
        elif action == "switch":
            return self._switch_branch(name)
        elif action == "create_and_switch":
            return self._create_branch(name, switch=True)
        else:
            raise ValueError(
                f"Unknown action: {action!r}. Use 'list', 'create', 'switch', or 'create_and_switch'."
            )

    def _list_branches(self) -> dict:
        result = subprocess.run(
            ["git", "branch", "-a", "--format=%(refname:short) %(HEAD)"],
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            timeout=10,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git branch failed: {result.stderr.strip()}")

        branches = []
        current = ""
        for line in result.stdout.splitlines():
            parts = line.strip().split()
            if not parts:
                continue
            branch_name = parts[0]
            is_current = len(parts) > 1 and parts[1] == "*"
            branches.append({"name": branch_name, "current": is_current})
            if is_current:
                current = branch_name

        return {"action": "list", "branches": branches, "current": current}

    def _create_branch(self, name: str, switch: bool = False) -> dict:
        if not name:
            raise ValueError("Branch name is required for create action.")
        cmd = ["git", "checkout", "-b", name] if switch else ["git", "branch", name]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            timeout=10,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git branch create failed: {result.stderr.strip()}")
        return {
            "action": "create_and_switch" if switch else "create",
            "name": name,
            "success": True,
            "output": result.stdout.strip() or result.stderr.strip(),
        }

    def _switch_branch(self, name: str) -> dict:
        if not name:
            raise ValueError("Branch name is required for switch action.")
        result = subprocess.run(
            ["git", "checkout", name],
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            timeout=10,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git checkout failed: {result.stderr.strip()}")
        return {
            "action": "switch",
            "name": name,
            "success": True,
            "output": result.stdout.strip() or result.stderr.strip(),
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
