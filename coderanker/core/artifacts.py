"""CRUD sur les artifacts JSON avec backup automatique."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any, Optional

from coderanker.core.schema_registry import validate_artifact, ValidationResult
from coderanker.core.errors import ArtifactNotFoundError


# ── ArtifactStore ─────────────────────────────────────────────────────────


class ArtifactStore:
    """Gère la lecture/écriture des artifacts dans project_ai/artifacts/.

    Chaque sauvegarde :
    - Valide contre le schéma (warning si invalide, mais sauvegarde quand même)
    - Injecte un champ _meta avec timestamp + checksum
    - Crée un backup dans checkpoints/ si le fichier existe déjà
    """

    def __init__(self, ai_dir: Path) -> None:
        self.ai_dir = Path(ai_dir)
        self.artifacts_dir = self.ai_dir / "artifacts"
        self.checkpoints_dir = self.ai_dir / "memory" / "checkpoints" / "files"

    def _ensure_dirs(self) -> None:
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.checkpoints_dir.mkdir(parents=True, exist_ok=True)

    # ── Helpers ────────────────────────────────────────────────────────

    def _checksum(self, data: str) -> str:
        return hashlib.sha256(data.encode()).hexdigest()[:12]

    def _artifact_path(self, name: str) -> Path:
        return self.artifacts_dir / name

    # ── Save ───────────────────────────────────────────────────────────

    def save(self, name: str, data: dict, backup: bool = True) -> Path:
        """Sauvegarde un artifact.

        Args:
            name:   Nom du fichier (ex: "plan.json")
            data:   Données à sauvegarder
            backup: Si True, copie l'ancienne version dans checkpoints/

        Returns:
            Path du fichier sauvegardé.
        """
        self._ensure_dirs()
        path = self._artifact_path(name)

        # Backup de l'ancienne version
        if backup and path.exists():
            ts = int(time.time())
            safe_name = name.replace("/", "_")
            dest = self.checkpoints_dir / f"{safe_name}.{ts}.bak"
            shutil.copy2(path, dest)

        # Validation (warning uniquement)
        result = validate_artifact(name, data)
        if not result.valid:
            import warnings

            warnings.warn(
                f"Artifact {name!r} does not match schema: {result.errors}",
                stacklevel=2,
            )

        # Ajout des métadonnées
        content_str = json.dumps(data, indent=2, ensure_ascii=False)
        data_with_meta = {
            **data,
            "_meta": {
                "artifact": name,
                "saved_at": time.time(),
                "checksum": self._checksum(content_str),
            },
        }

        # Écriture atomique
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(data_with_meta, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(tmp, path)
        return path

    # ── Load ───────────────────────────────────────────────────────────

    def load(self, name: str) -> dict:
        """Charge un artifact. Lève ArtifactNotFoundError s'il n'existe pas."""
        path = self._artifact_path(name)
        if not path.exists():
            raise ArtifactNotFoundError(name)
        return json.loads(path.read_text(encoding="utf-8"))

    def load_optional(self, name: str) -> Optional[dict]:
        """Charge un artifact ou retourne None s'il n'existe pas."""
        try:
            return self.load(name)
        except ArtifactNotFoundError:
            return None

    # ── Queries ────────────────────────────────────────────────────────

    def exists(self, name: str) -> bool:
        return self._artifact_path(name).exists()

    def list_all(self) -> list[str]:
        """Liste tous les artifacts présents."""
        if not self.artifacts_dir.exists():
            return []
        return sorted(p.name for p in self.artifacts_dir.glob("*.json"))

    def get_history(self, name: str) -> list[Path]:
        """Retourne les backups d'un artifact, du plus récent au plus ancien."""
        if not self.checkpoints_dir.exists():
            return []
        safe_name = name.replace("/", "_")
        backups = sorted(
            self.checkpoints_dir.glob(f"{safe_name}.*.bak"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        return backups
