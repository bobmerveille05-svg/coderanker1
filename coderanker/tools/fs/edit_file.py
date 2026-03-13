"""Outil SEARCH/REPLACE — le plus critique du système."""

from __future__ import annotations

import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from coderanker.tools.base import BaseTool


@dataclass
class EditBlock:
    search: str
    replace: str


@dataclass
class EditResult:
    index: int
    search_preview: str
    status: str  # "applied" | "not_found" | "fuzzy_suggestion"
    suggestion: Optional[str] = None


class EditFileTool(BaseTool):
    name = "edit_file"
    description = (
        "Edit a file using SEARCH/REPLACE pairs. "
        "Each edit replaces the first exact occurrence of 'search' with 'replace'. "
        "ALWAYS read the file before editing to get exact text."
    )
    parameters = {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Relative path from project root",
            },
            "edits": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "search": {
                            "type": "string",
                            "description": "Exact text to find",
                        },
                        "replace": {
                            "type": "string",
                            "description": "Replacement text",
                        },
                    },
                    "required": ["search", "replace"],
                },
                "description": "List of SEARCH/REPLACE operations",
            },
        },
    }
    required_params = ["file_path", "edits"]
    allowed_stages = ["execution"]
    allowed_agents = ["coder", "tester"]

    def execute(self, file_path: str, edits: list[dict], **_) -> dict:
        resolved = self._resolve_safe(file_path)

        if not resolved.exists():
            raise FileNotFoundError(f"File not found: {file_path!r}")

        try:
            original_content = resolved.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"Binary file not supported: {file_path!r}")

        # Backup avant toute modification
        backup_dir = (
            self.project_root / "project_ai" / "memory" / "checkpoints" / "files"
        )
        backup_dir.mkdir(parents=True, exist_ok=True)
        ts = int(time.time())
        safe = file_path.replace("/", "_").replace("\\", "_")
        backup_path = backup_dir / f"{safe}.{ts}.bak"
        shutil.copy2(resolved, backup_path)

        # Application des edits
        content = original_content
        applied: list[EditResult] = []
        failed: list[EditResult] = []

        for i, edit in enumerate(edits):
            search = edit.get("search", "")
            replace = edit.get("replace", "")
            preview = search[:60] + ("..." if len(search) > 60 else "")

            if search in content:
                content = content.replace(search, replace, 1)
                applied.append(EditResult(i, preview, "applied"))
            else:
                suggestion = self._fuzzy_find(search, content)
                failed.append(EditResult(i, preview, "not_found", suggestion))

        # Si aucun edit réussi → ne pas modifier le fichier
        if not applied:
            return {
                "success": False,
                "applied": [],
                "failed": [
                    {
                        "index": r.index,
                        "search_preview": r.search_preview,
                        "status": r.status,
                        "suggestion": r.suggestion,
                    }
                    for r in failed
                ],
                "diff": "",
                "message": "No edits applied — file unchanged",
            }

        # Écriture atomique du contenu modifié
        tmp = resolved.with_suffix(resolved.suffix + ".tmp")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, resolved)

        diff = self._make_diff(original_content, content, file_path)

        return {
            "success": len(failed) == 0,
            "applied": [
                {
                    "index": r.index,
                    "search_preview": r.search_preview,
                    "status": r.status,
                }
                for r in applied
            ],
            "failed": [
                {
                    "index": r.index,
                    "search_preview": r.search_preview,
                    "status": r.status,
                    "suggestion": r.suggestion,
                }
                for r in failed
            ],
            "diff": diff,
            "message": f"{len(applied)} edit(s) applied, {len(failed)} failed",
        }

    # ── Helpers ────────────────────────────────────────────────────────

    def _fuzzy_find(
        self, search: str, content: str, max_lines: int = 3
    ) -> Optional[str]:
        """Cherche une correspondance approchée (whitespace normalisé)."""
        import re

        norm_search = re.sub(r"\s+", " ", search.strip())
        lines = content.splitlines()
        for i, line in enumerate(lines):
            norm_line = re.sub(r"\s+", " ", line.strip())
            if norm_search[:20] in norm_line:
                start = max(0, i - 1)
                end = min(len(lines), i + max_lines)
                return "\n".join(lines[start:end])
        return None

    def _make_diff(self, original: str, modified: str, path: str) -> str:
        """Génère un unified diff simplifié."""
        import difflib

        orig_lines = original.splitlines(keepends=True)
        mod_lines = modified.splitlines(keepends=True)
        diff = list(
            difflib.unified_diff(
                orig_lines,
                mod_lines,
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
                lineterm="",
            )
        )
        return "".join(diff)
