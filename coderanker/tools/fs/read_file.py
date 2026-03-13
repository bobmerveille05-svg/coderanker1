"""Outil de lecture de fichier avec sandbox."""

from __future__ import annotations

from pathlib import Path

from coderanker.tools.base import BaseTool

MAX_CHARS = 50_000


class ReadFileTool(BaseTool):
    name = "read_file"
    description = (
        "Read the contents of a file. Returns the full text (max 50,000 chars)."
    )
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path from project root",
            },
        },
    }
    required_params = ["path"]

    def execute(self, path: str, **_) -> dict:
        resolved = self._resolve_safe(path)

        if not resolved.exists():
            raise FileNotFoundError(f"File not found: {path!r}")

        if not resolved.is_file():
            raise IsADirectoryError(f"Path is a directory: {path!r}")

        # Refus des fichiers binaires
        try:
            content = resolved.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"Binary file not supported: {path!r}")

        truncated = False
        if len(content) > MAX_CHARS:
            content = content[:MAX_CHARS]
            truncated = True

        return {
            "path": path,
            "content": content,
            "size": len(content),
            "truncated": truncated,
        }
