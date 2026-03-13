"""Outil de création/écrasement de fichier avec backup."""

from __future__ import annotations

import os
import shutil
import time

from coderanker.tools.base import BaseTool


class WriteFileTool(BaseTool):
    name = "write_file"
    description = (
        "Create or overwrite a file with the given content. Backs up existing files."
    )
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path from project root",
            },
            "content": {"type": "string", "description": "File content to write"},
        },
    }
    required_params = ["path", "content"]
    allowed_stages = ["execution"]
    allowed_agents = ["coder", "tester"]

    def execute(self, path: str, content: str, **_) -> dict:
        resolved = self._resolve_safe(path)

        # Backup de l'ancienne version si elle existe
        backed_up = False
        if resolved.exists():
            backup_dir = (
                self.project_root / "project_ai" / "memory" / "checkpoints" / "files"
            )
            backup_dir.mkdir(parents=True, exist_ok=True)
            ts = int(time.time())
            safe_name = path.replace("/", "_").replace("\\", "_")
            dest = backup_dir / f"{safe_name}.{ts}.bak"
            shutil.copy2(resolved, dest)
            backed_up = True

        # Création des répertoires parents
        resolved.parent.mkdir(parents=True, exist_ok=True)

        # Écriture atomique
        tmp = resolved.with_suffix(resolved.suffix + ".tmp")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, resolved)

        return {
            "path": path,
            "size": len(content),
            "backed_up": backed_up,
            "message": f"File {'updated' if backed_up else 'created'}: {path}",
        }
