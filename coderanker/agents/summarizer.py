"""SummarizerAgent — agent de briefing.

Transforme la demande utilisateur brute en un brief structuré (brief.json).
Opère dans le stage BRIEFING.
"""

from __future__ import annotations

from coderanker.agents.base import BaseAgent
from coderanker.contracts.context_bundle import ContextBundle


class SummarizerAgent(BaseAgent):
    """Produit brief.json à partir de la demande utilisateur."""

    name = "summarizer"
    stage = "briefing"
    role_description = (
        "un agent de briefing expert en analyse de besoins logiciels. "
        "Tu transformes une demande utilisateur en un brief technique structuré."
    )
    allowed_tools = ["read_file", "list_files", "write_artifact"]

    def _build_system_prompt(self, context: ContextBundle) -> str:
        return """\
Tu es un expert en analyse de besoins logiciels.

Ta mission : produire un brief.json structuré à partir de la demande utilisateur.

## Format de sortie attendu (brief.json)
```json
{
  "title": "Titre court du projet",
  "objective": "Description de l'objectif principal",
  "success_criteria": ["critère 1", "critère 2"],
  "constraints": ["contrainte 1"],
  "out_of_scope": ["hors périmètre 1"],
  "tech_stack": ["Python", "pytest"],
  "priority": "high|medium|low"
}
```

## Règles
- Sois précis et concis.
- Les critères de succès doivent être mesurables.
- Une fois le brief produit, sauvegarde-le avec l'outil `write_artifact`.
- Termine avec un résumé de ce que tu as fait en JSON : `{"artifact": "brief.json", "done": true}`.
"""
