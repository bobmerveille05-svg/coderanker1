"""Outil shell sandboxé avec blacklist de commandes dangereuses."""

from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path

from coderanker.tools.base import BaseTool

# Commandes et patterns interdits
BLACKLISTED_COMMANDS = {
    # Destruction de données
    "rm",
    "rmdir",
    "del",
    "rd",
    # Formatage / partition
    "format",
    "mkfs",
    "fdisk",
    "parted",
    # Réseau dangereux
    "wget",
    "curl",  # autorisés via des arguments spécifiques
    # Escalade de privilèges
    "sudo",
    "su",
    "runas",
    "doas",
    # Shutdown/reboot
    "shutdown",
    "reboot",
    "halt",
    "poweroff",
    # Accès direct au système
    "dd",
    "mount",
    "umount",
    # Exfiltration
    "scp",
    "rsync",
    "nc",
    "netcat",
    # Code arbitraire
    "eval",
    "exec",
}

# Patterns regex supplémentaires bloqués (dans la commande entière)
BLACKLISTED_PATTERNS = [
    r">\s*/dev/",
    r"rm\s+-rf",
    r"rm\s+--rf",
    r":\(\)\{",  # fork bomb
]

DEFAULT_TIMEOUT = 60  # secondes
MAX_OUTPUT = 100_000  # chars


class RunCommandTool(BaseTool):
    name = "run_command"
    description = (
        "Execute a shell command in the project root directory. "
        "The working directory is always the project root. "
        "Dangerous commands (rm, sudo, shutdown, etc.) are blocked. "
        "Output is capped at 100,000 characters."
    )
    parameters = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Shell command to execute.",
            },
            "timeout": {
                "type": "integer",
                "description": f"Timeout in seconds. Default {DEFAULT_TIMEOUT}.",
                "default": DEFAULT_TIMEOUT,
            },
            "env": {
                "type": "object",
                "description": "Additional environment variables (merged with current env).",
                "default": {},
            },
        },
    }
    required_params = ["command"]
    requires_approval = True

    def execute(
        self,
        command: str,
        timeout: int = DEFAULT_TIMEOUT,
        env: dict | None = None,
        **_,
    ) -> dict:
        import re

        # 1. Blacklist check
        try:
            tokens = shlex.split(command, posix=True)
        except ValueError:
            tokens = command.split()

        if tokens:
            base_cmd = Path(tokens[0]).name.lower()
            if base_cmd in BLACKLISTED_COMMANDS:
                raise PermissionError(
                    f"Command {base_cmd!r} is blacklisted for safety reasons."
                )

        for pat in BLACKLISTED_PATTERNS:
            if re.search(pat, command):
                raise PermissionError(f"Command matches forbidden pattern: {pat!r}")

        # 2. Build environment
        merged_env = os.environ.copy()
        if env:
            merged_env.update({str(k): str(v) for k, v in env.items()})

        # 3. Execute
        try:
            proc = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=str(self.project_root),
                env=merged_env,
            )
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"Command timed out after {timeout}s: {command!r}")

        stdout = proc.stdout or ""
        stderr = proc.stderr or ""

        truncated = False
        combined = stdout + (("\nSTDERR:\n" + stderr) if stderr else "")
        if len(combined) > MAX_OUTPUT:
            combined = combined[:MAX_OUTPUT] + "\n...[truncated]"
            truncated = True

        return {
            "command": command,
            "returncode": proc.returncode,
            "output": combined,
            "stdout": stdout[:MAX_OUTPUT]
            if len(stdout) <= MAX_OUTPUT
            else stdout[:MAX_OUTPUT] + "...",
            "stderr": stderr[:MAX_OUTPUT]
            if len(stderr) <= MAX_OUTPUT
            else stderr[:MAX_OUTPUT] + "...",
            "success": proc.returncode == 0,
            "truncated": truncated,
        }
