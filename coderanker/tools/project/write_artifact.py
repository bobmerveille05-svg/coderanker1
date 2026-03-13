"""Outil d'écriture d'artifact dans project_ai/artifacts/."""

from __future__ import annotations

from coderanker.tools.base import BaseTool

# Agents autorisés à écrire des artifacts
ALLOWED_AGENTS = [
    "planner",
    "researcher",
    "coder",
    "reviewer",
    "tester",
    "summarizer",
    "briefing",
]


class WriteArtifactTool(BaseTool):
    name = "write_artifact"
    description = (
        "Save a JSON artifact to project_ai/artifacts/. "
        "Validates against the known schema for the artifact name. "
        "Creates a backup of the previous version automatically."
    )
    parameters = {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": (
                    "Artifact filename (e.g. 'plan.json', 'brief.json'). "
                    "Must end with .json."
                ),
            },
            "data": {
                "type": "object",
                "description": "JSON data to save as the artifact.",
            },
            "backup": {
                "type": "boolean",
                "description": "Create a backup of the previous version. Default true.",
                "default": True,
            },
        },
    }
    required_params = ["name", "data"]

    def execute(
        self,
        name: str,
        data: dict,
        backup: bool = True,
        **_,
    ) -> dict:
        from coderanker.core.artifacts import ArtifactStore
        from coderanker.core.schema_registry import validate_artifact

        if not name.endswith(".json"):
            raise ValueError(f"Artifact name must end with .json, got: {name!r}")

        # Validate first (soft — warns but doesn't block)
        validation = validate_artifact(name, data)

        ai_dir = self.project_root / "project_ai"
        store = ArtifactStore(ai_dir)
        path = store.save(name, data, backup=backup)

        return {
            "name": name,
            "path": str(path.relative_to(self.project_root)).replace("\\", "/"),
            "saved": True,
            "valid": validation.valid,
            "validation_errors": validation.errors,
        }
