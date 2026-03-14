"""Outil de recherche de code (grep) avec contexte."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from coderanker.tools.base import BaseTool

MAX_RESULTS = 200
CONTEXT_LINES = 3


class SearchCodeTool(BaseTool):
    name = "search_code"
    description = (
        "Search for a pattern in source files using regex. "
        "Returns matching lines with surrounding context. "
        "Uses ripgrep (rg) if available, falls back to pure Python grep."
    )
    parameters = {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Regex pattern to search for.",
            },
            "path": {
                "type": "string",
                "description": "Directory or file to search in (relative to project root). Default '.'.",
                "default": ".",
            },
            "include": {
                "type": "string",
                "description": "Glob pattern to restrict file types (e.g. '*.py'). Optional.",
                "default": "",
            },
            "context_lines": {
                "type": "integer",
                "description": f"Lines of context around each match. Default {CONTEXT_LINES}.",
                "default": CONTEXT_LINES,
            },
            "case_sensitive": {
                "type": "boolean",
                "description": "Whether search is case-sensitive. Default true.",
                "default": True,
            },
            "max_results": {
                "type": "integer",
                "description": f"Maximum number of matches to return. Default {MAX_RESULTS}.",
                "default": MAX_RESULTS,
            },
        },
    }
    required_params = ["pattern"]

    def execute(
        self,
        pattern: str,
        path: str = ".",
        include: str = "",
        context_lines: int = CONTEXT_LINES,
        case_sensitive: bool = True,
        max_results: int = MAX_RESULTS,
        **_,
    ) -> dict:
        search_root = self._resolve_safe(path)

        if not search_root.exists():
            raise FileNotFoundError(f"Path not found: {path!r}")

        # Try ripgrep first
        if self._rg_available():
            return self._search_rg(
                pattern,
                search_root,
                include,
                context_lines,
                case_sensitive,
                max_results,
            )
        return self._search_python(
            pattern, search_root, include, context_lines, case_sensitive, max_results
        )

    # ── ripgrep backend ───────────────────────────────────────────────

    def _rg_available(self) -> bool:
        try:
            subprocess.run(
                ["rg", "--version"],
                capture_output=True,
                timeout=5,
            )
            return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def _search_rg(
        self,
        pattern: str,
        search_root: Path,
        include: str,
        context_lines: int,
        case_sensitive: bool,
        max_results: int,
    ) -> dict:
        cmd = [
            "rg",
            "--line-number",
            "--with-filename",
            f"--context={context_lines}",
            f"--max-count={max_results}",
            "--no-heading",
        ]
        if not case_sensitive:
            cmd.append("--ignore-case")
        if include:
            cmd.extend(["--glob", include])
        cmd.extend(["--", pattern, str(search_root)])

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                cwd=str(self.project_root),
            )
            raw = result.stdout
        except subprocess.TimeoutExpired:
            raise TimeoutError("Search timed out after 30 seconds")

        if result.returncode not in (0, 1):
            stderr = (result.stderr or "").strip()
            msg = stderr or f"ripgrep failed with exit code {result.returncode}"
            raise ValueError(msg)

        return self._parse_rg_output(pattern, raw, search_root, max_results)

    def _parse_rg_output(
        self,
        pattern: str,
        raw: str,
        search_root: Path,
        max_results: int,
    ) -> dict:
        matches: list[dict] = []
        current_file = None
        current_block: list[str] = []

        for line in raw.splitlines():
            if line == "--":
                # separator between match blocks
                if current_block and current_file:
                    matches.append({"file": current_file, "block": "\n".join(current_block)})
                    current_block = []
                    current_file = None
                continue

            # rg format: filepath:lineno:content  or filepath-lineno-content (context)
            m = re.match(r"^(.+?)([:-])(\d+)[:-](.*)$", line)
            if m:
                filepath = m.group(1)
                try:
                    rel = Path(filepath).relative_to(self.project_root)
                    filepath = str(rel).replace("\\", "/")
                except ValueError:
                    pass
                current_file = filepath
                current_block.append(line)
            else:
                current_block.append(line)

        if current_block and current_file:
            matches.append({"file": current_file, "block": "\n".join(current_block)})

        truncated = len(matches) >= max_results
        return {
            "pattern": pattern,
            "matches": matches[:max_results],
            "count": len(matches),
            "truncated": truncated,
            "backend": "ripgrep",
        }

    # ── Pure Python backend ───────────────────────────────────────────

    def _search_python(
        self,
        pattern: str,
        search_root: Path,
        include: str,
        context_lines: int,
        case_sensitive: bool,
        max_results: int,
    ) -> dict:
        flags = 0 if case_sensitive else re.IGNORECASE
        try:
            regex = re.compile(pattern, flags)
        except re.error as e:
            raise ValueError(f"Invalid regex pattern: {e}")

        # Collect files
        if search_root.is_file():
            file_list = [search_root]
        else:
            file_list = sorted(search_root.rglob("*"))

        # Filter by include glob
        if include:
            file_list = [f for f in file_list if f.is_file() and f.match(include)]
        else:
            file_list = [f for f in file_list if f.is_file()]

        # Exclude noise dirs
        excluded_dirs = {
            ".git",
            "node_modules",
            "__pycache__",
            ".venv",
            "venv",
            ".pytest_cache",
            ".mypy_cache",
            ".ruff_cache",
        }

        def in_excluded(p: Path) -> bool:
            return any(part in excluded_dirs for part in p.parts)

        file_list = [f for f in file_list if not in_excluded(f)]

        matches: list[dict] = []

        for filepath in file_list:
            if len(matches) >= max_results:
                break
            try:
                lines = filepath.read_text(encoding="utf-8", errors="replace").splitlines()
            except Exception:
                continue

            for lineno, line in enumerate(lines, 1):
                if len(matches) >= max_results:
                    break
                if regex.search(line):
                    start = max(0, lineno - 1 - context_lines)
                    end = min(len(lines), lineno + context_lines)
                    block_lines = []
                    for i in range(start, end):
                        prefix = ">" if i == lineno - 1 else " "
                        block_lines.append(f"{prefix} {i + 1}: {lines[i]}")

                    try:
                        rel = filepath.relative_to(self.project_root)
                        rel_str = str(rel).replace("\\", "/")
                    except ValueError:
                        rel_str = str(filepath)

                    matches.append(
                        {
                            "file": rel_str,
                            "line": lineno,
                            "block": "\n".join(block_lines),
                        }
                    )

        truncated = len(matches) >= max_results
        return {
            "pattern": pattern,
            "matches": matches,
            "count": len(matches),
            "truncated": truncated,
            "backend": "python",
        }
