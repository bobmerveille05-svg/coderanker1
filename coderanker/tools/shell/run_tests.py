"""Outil d'exécution de tests avec détection automatique du framework."""

from __future__ import annotations

import subprocess
from pathlib import Path

from coderanker.tools.base import BaseTool

DEFAULT_TIMEOUT = 300  # 5 minutes
MAX_OUTPUT = 200_000


class RunTestsTool(BaseTool):
    name = "run_tests"
    description = (
        "Run the project's test suite. "
        "Auto-detects the test framework (pytest, jest, cargo test, go test, etc.). "
        "Returns pass/fail summary, output, and detected framework."
    )
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Subdirectory or file to run tests in. Default '.' (all tests).",
                "default": ".",
            },
            "framework": {
                "type": "string",
                "description": (
                    "Force a specific framework: 'pytest', 'jest', 'cargo', 'go', 'npm', 'yarn'. "
                    "If omitted, auto-detected."
                ),
                "default": "",
            },
            "extra_args": {
                "type": "string",
                "description": "Extra arguments appended to the test command. Optional.",
                "default": "",
            },
            "timeout": {
                "type": "integer",
                "description": f"Timeout in seconds. Default {DEFAULT_TIMEOUT}.",
                "default": DEFAULT_TIMEOUT,
            },
        },
    }
    required_params = []
    requires_approval = False

    def execute(
        self,
        path: str = ".",
        framework: str = "",
        extra_args: str = "",
        timeout: int = DEFAULT_TIMEOUT,
        **_,
    ) -> dict:
        test_path = self._resolve_safe(path)

        detected = (
            framework.strip().lower() if framework.strip() else self._detect_framework()
        )

        cmd = self._build_command(
            detected, str(test_path.relative_to(self.project_root)), extra_args
        )

        try:
            proc = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=str(self.project_root),
            )
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"Tests timed out after {timeout}s")

        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        combined = stdout + (("\nSTDERR:\n" + stderr) if stderr else "")

        truncated = False
        if len(combined) > MAX_OUTPUT:
            combined = combined[:MAX_OUTPUT] + "\n...[truncated]"
            truncated = True

        return {
            "framework": detected,
            "command": cmd,
            "returncode": proc.returncode,
            "output": combined,
            "passed": proc.returncode == 0,
            "truncated": truncated,
            "summary": self._extract_summary(detected, stdout + stderr),
        }

    # ── Detection ─────────────────────────────────────────────────────

    def _detect_framework(self) -> str:
        """Detect test framework from project files."""
        root = self.project_root

        # Python — pytest
        if (root / "pytest.ini").exists() or (root / "pyproject.toml").exists():
            if (root / "pyproject.toml").exists():
                content = (root / "pyproject.toml").read_text(
                    encoding="utf-8", errors="replace"
                )
                if "pytest" in content:
                    return "pytest"
            if (root / "pytest.ini").exists() or (root / "setup.cfg").exists():
                return "pytest"
            # Check for tests/ dir with Python files
            if (root / "tests").exists() and any((root / "tests").rglob("test_*.py")):
                return "pytest"

        # Rust — cargo
        if (root / "Cargo.toml").exists():
            return "cargo"

        # Go
        if (root / "go.mod").exists():
            return "go"

        # Node — jest (package.json with jest)
        pkg = root / "package.json"
        if pkg.exists():
            try:
                import json

                data = json.loads(pkg.read_text(encoding="utf-8"))
                if "jest" in data.get("devDependencies", {}) or "jest" in data.get(
                    "dependencies", {}
                ):
                    return "jest"
                scripts = data.get("scripts", {})
                if "test" in scripts:
                    return "npm"
            except Exception:
                return "npm"

        # Default — pytest
        return "pytest"

    def _build_command(self, framework: str, path: str, extra_args: str) -> str:
        extra = f" {extra_args}" if extra_args.strip() else ""
        if framework == "pytest":
            return f"python -m pytest {path} -v{extra}"
        elif framework == "cargo":
            return f"cargo test{extra}"
        elif framework == "go":
            return f"go test ./...{extra}"
        elif framework == "jest":
            return f"npx jest {path}{extra}"
        elif framework == "npm":
            return f"npm test{extra}"
        elif framework == "yarn":
            return f"yarn test{extra}"
        else:
            return f"python -m pytest {path} -v{extra}"

    def _extract_summary(self, framework: str, output: str) -> str:
        """Extract a short human-readable summary from test output."""
        import re

        if framework == "pytest":
            # Look for "X passed, Y failed" line
            m = re.search(r"(\d+ passed.*?)\n", output)
            if m:
                return m.group(1).strip()
            m = re.search(r"(FAILED|ERROR|passed|failed)", output)
            if m:
                return m.group(0)
        elif framework == "cargo":
            m = re.search(r"test result:.*", output)
            if m:
                return m.group(0)
        elif framework == "go":
            m = re.search(r"(ok|FAIL)\s+\S+", output)
            if m:
                return m.group(0)

        # Generic: last non-empty line
        lines = [l.strip() for l in output.splitlines() if l.strip()]
        return lines[-1] if lines else ""
