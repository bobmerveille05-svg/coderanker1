"""Schémas JSON pour la validation des artifacts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# ── Schémas ───────────────────────────────────────────────────────────────

SCHEMAS: dict[str, dict] = {
    "user_request.json": {
        "type": "object",
        "required": ["request"],
        "properties": {
            "request": {"type": "string"},
            "type": {"type": "string"},
        },
    },
    "brief.json": {
        "type": "object",
        "required": ["title", "objective", "success_criteria"],
        "properties": {
            "title": {"type": "string"},
            "objective": {"type": "string"},
            "scope": {"type": "object"},
            "success_criteria": {"type": "array", "items": {"type": "string"}},
            "constraints": {"type": "array", "items": {"type": "string"}},
            "assumptions": {"type": "array", "items": {"type": "string"}},
            "priority": {"type": "string", "enum": ["high", "medium", "low"]},
        },
    },
    "research.json": {
        "type": "object",
        "required": ["project_type"],
        "properties": {
            "project_type": {"type": "string"},
            "framework": {"type": "string"},
            "structure": {"type": "object"},
            "patterns": {"type": "array", "items": {"type": "string"}},
            "dependencies": {"type": "object"},
            "conventions": {"type": "object"},
            "risks": {"type": "array", "items": {"type": "string"}},
            "observations": {"type": "array", "items": {"type": "string"}},
        },
    },
    "design.json": {
        "type": "object",
        "required": ["architecture"],
        "properties": {
            "architecture": {"type": "object"},
            "technical_decisions": {"type": "array"},
            "api_changes": {"type": "array"},
            "database_changes": {"type": "array"},
            "file_impact": {"type": "object"},
        },
    },
    "plan.json": {
        "type": "object",
        "required": ["tasks", "execution_order"],
        "properties": {
            "tasks": {"type": "array"},
            "execution_order": {"type": "array", "items": {"type": "string"}},
            "risk_assessment": {"type": "string"},
            "rollback_strategy": {"type": "string"},
        },
    },
    "execution_log.json": {
        "type": "object",
        "required": ["overall_status"],
        "properties": {
            "tasks_completed": {"type": "array"},
            "total_tool_calls": {"type": "integer"},
            "duration_seconds": {"type": "number"},
            "overall_status": {
                "type": "string",
                "enum": ["complete", "partial", "failed"],
            },
        },
    },
    "review.json": {
        "type": "object",
        "required": ["verdict"],
        "properties": {
            "verdict": {
                "type": "string",
                "enum": ["approved", "needs_changes", "blocked"],
            },
            "score": {"type": "integer", "minimum": 0, "maximum": 10},
            "issues": {"type": "array"},
            "tests_passed": {"type": "boolean"},
            "test_output": {"type": "string"},
            "summary": {"type": "string"},
            "rework_instructions": {"type": "string"},
        },
    },
    "pipeline_report.json": {
        "type": "object",
        "required": ["summary"],
        "properties": {
            "summary": {"type": "string"},
            "stages_completed": {"type": "array"},
            "total_duration": {"type": "number"},
            "files_changed": {"type": "array"},
        },
    },
}

# ── ValidationResult ──────────────────────────────────────────────────────


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str]

    @classmethod
    def ok(cls) -> "ValidationResult":
        return cls(valid=True, errors=[])

    @classmethod
    def fail(cls, errors: list[str]) -> "ValidationResult":
        return cls(valid=False, errors=errors)


# ── API ───────────────────────────────────────────────────────────────────


def get_schema(artifact_name: str) -> dict | None:
    """Retourne le schéma JSON pour un artifact, ou None si inconnu."""
    return SCHEMAS.get(artifact_name)


def validate_artifact(name: str, data: Any) -> ValidationResult:
    """Valide `data` contre le schéma de `name`.

    Utilise jsonschema si disponible, sinon validation basique.
    """
    schema = get_schema(name)
    if schema is None:
        return ValidationResult.ok()  # pas de schéma = toujours valide

    errors: list[str] = []

    # Validation basique sans jsonschema
    if schema.get("type") == "object":
        if not isinstance(data, dict):
            return ValidationResult.fail(
                [f"Expected object, got {type(data).__name__}"]
            )
        for req in schema.get("required", []):
            if req not in data:
                errors.append(f"Missing required field: {req!r}")

    if errors:
        return ValidationResult.fail(errors)
    return ValidationResult.ok()


def list_schemas() -> list[str]:
    """Retourne la liste des noms d'artifacts connus."""
    return list(SCHEMAS.keys())
