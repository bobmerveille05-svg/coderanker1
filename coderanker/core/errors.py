"""Hiérarchie d'exceptions unifiée pour CodeRanker."""

from __future__ import annotations


class CodeRankerError(Exception):
    """Exception de base pour tous les modules CodeRanker."""

    def __init__(
        self, message: str, code: str = "", context: dict | None = None
    ) -> None:
        self.code = code
        self.context: dict = context or {}
        super().__init__(message)


# ── State ──────────────────────────────────────────────────────────────────


class StateError(CodeRankerError):
    """Erreurs liées à la machine à états."""


class InvalidTransitionError(StateError):
    """Transition d'état non autorisée."""

    def __init__(self, current: str, target: str) -> None:
        super().__init__(
            f"Cannot transition from {current!r} → {target!r}",
            code="INVALID_TRANSITION",
            context={"current": current, "target": target},
        )


class GuardFailedError(StateError):
    """Précondition non satisfaite avant une transition."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason, code="GUARD_FAILED", context={"reason": reason})


class StateCorruptedError(StateError):
    """STATE.json corrompu ou illisible."""


# ── Agent ──────────────────────────────────────────────────────────────────


class AgentError(CodeRankerError):
    """Erreurs liées aux agents."""


class AgentTimeoutError(AgentError):
    """L'agent a dépassé son timeout."""


class AgentMaxIterationsError(AgentError):
    """L'agent a atteint sa limite d'itérations."""


class AgentNotFoundError(AgentError):
    """Agent inconnu dans le registre."""

    def __init__(self, name: str) -> None:
        super().__init__(
            f"Agent {name!r} not found in registry", code="AGENT_NOT_FOUND"
        )


# ── Tool ───────────────────────────────────────────────────────────────────


class ToolError(CodeRankerError):
    """Erreurs liées aux outils."""


class ToolDeniedError(ToolError):
    """Outil non autorisé pour ce stage/agent."""

    def __init__(self, tool: str, reason: str = "") -> None:
        super().__init__(
            f"Tool {tool!r} denied: {reason}",
            code="TOOL_DENIED",
            context={"tool": tool, "reason": reason},
        )


class ToolNotFoundError(ToolError):
    """Outil inconnu dans le registre."""

    def __init__(self, name: str) -> None:
        super().__init__(f"Tool {name!r} not found in registry", code="TOOL_NOT_FOUND")


class ToolExecutionError(ToolError):
    """Erreur pendant l'exécution d'un outil."""


class SandboxViolationError(ToolError):
    """Tentative de sortie du sandbox projet."""

    def __init__(self, path: str, root: str) -> None:
        super().__init__(
            f"Path {path!r} escapes project root {root!r}",
            code="SANDBOX_VIOLATION",
            context={"path": path, "root": root},
        )


# ── Handoff ────────────────────────────────────────────────────────────────


class HandoffError(CodeRankerError):
    """Erreurs liées au protocole de handoff."""


class HandoffRejectedError(HandoffError):
    """Handoff refusé par l'agent destinataire."""


class HandoffTimeoutError(HandoffError):
    """Handoff non confirmé dans le délai imparti."""


# ── LLM ───────────────────────────────────────────────────────────────────


class LLMError(CodeRankerError):
    """Erreurs liées au client LLM."""


class LLMConnectionError(LLMError):
    """Impossible de joindre le provider LLM."""


class LLMRateLimitError(LLMError):
    """Rate limit atteint."""


class LLMResponseError(LLMError):
    """Réponse LLM invalide ou inattendue."""


# ── Artifact ──────────────────────────────────────────────────────────────


class ArtifactError(CodeRankerError):
    """Erreurs liées aux artifacts."""


class ArtifactNotFoundError(ArtifactError):
    """Artifact introuvable."""

    def __init__(self, name: str) -> None:
        super().__init__(f"Artifact {name!r} not found", code="ARTIFACT_NOT_FOUND")


class ArtifactInvalidError(ArtifactError):
    """Artifact ne respecte pas son schéma."""
