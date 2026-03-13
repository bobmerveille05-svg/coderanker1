"""ContextBundle — le paquet de contexte qu'un agent reçoit."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ContextBundle:
    """Tout ce qu'un agent est autorisé à voir.

    Sérialisé en section de prompt via to_prompt_section().
    """

    agent_role: str
    task_description: str
    current_stage: str
    iteration: int = 0
    artifacts: dict[str, Any] = field(default_factory=dict)
    file_tree: str = ""
    relevant_files: dict[str, str] = field(default_factory=dict)
    previous_summary: str = ""
    handoff_notes: str = ""
    constraints: list[str] = field(default_factory=list)
    available_tools: list[str] = field(default_factory=list)

    def to_prompt_section(self) -> str:
        """Sérialise le bundle en bloc de prompt lisible par un LLM."""
        lines: list[str] = []

        lines.append(f"## Ton Rôle : {self.agent_role}")
        lines.append(f"## Tâche : {self.task_description}")
        lines.append(f"## Stage : {self.current_stage} (itération {self.iteration})")

        if self.handoff_notes:
            lines.append("\n## Notes de Handoff")
            lines.append(self.handoff_notes)

        if self.previous_summary:
            lines.append("\n## Résumé de la Session Précédente")
            lines.append(self.previous_summary)

        if self.artifacts:
            lines.append("\n## Artifacts Disponibles")
            for name, data in self.artifacts.items():
                lines.append(f"\n### {name}")
                lines.append("```json")
                lines.append(json.dumps(data, indent=2, ensure_ascii=False))
                lines.append("```")

        if self.file_tree:
            lines.append("\n## Arborescence du Projet")
            lines.append("```")
            lines.append(self.file_tree)
            lines.append("```")

        if self.relevant_files:
            lines.append("\n## Fichiers Pertinents")
            for path, content in self.relevant_files.items():
                lines.append(f"\n### {path}")
                lines.append("```")
                lines.append(content[:3000])  # tronqué si trop long
                if len(content) > 3000:
                    lines.append(f"... ({len(content) - 3000} chars truncated)")
                lines.append("```")

        if self.constraints:
            lines.append("\n## Contraintes")
            for c in self.constraints:
                lines.append(f"- {c}")

        if self.available_tools:
            lines.append("\n## Outils Disponibles")
            lines.append(", ".join(self.available_tools))

        return "\n".join(lines)
