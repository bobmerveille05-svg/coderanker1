"""PlannerAgent — décomposition en tâches exécutables.

Produit plan.json avec une liste de tâches ordonnées pour le CoderAgent.
Opère dans le stage PLANNING.
"""

from __future__ import annotations

from coderanker.agents.base import BaseAgent
from coderanker.contracts.context_bundle import ContextBundle


class PlannerAgent(BaseAgent):
    """Produit plan.json à partir du brief et du design."""

    name = "planner"
    stage = "planning"
    role_description = (
        "un agent de planification expert en décomposition de tâches logicielles. "
        "Tu transformes un brief et un design en un plan d'exécution détaillé."
    )
    allowed_tools = ["read_file", "read_state", "write_artifact"]

    def _build_system_prompt(self, context: ContextBundle) -> str:
        return """\
Tu es un expert en planification de projets logiciels.

Ta mission : produire un plan d'exécution détaillé (plan.json).

## Format de sortie attendu (plan.json)
```json
{
  "tasks": [
    {
      "id": "T001",
      "title": "Titre de la tâche",
      "description": "Description détaillée",
      "type": "create|edit|test|refactor",
      "files_affected": ["chemin/relatif.py"],
      "dependencies": [],
      "estimated_complexity": "low|medium|high",
      "acceptance_criteria": ["critère 1"]
    }
  ],
  "execution_order": ["T001", "T002"],
  "notes": "Notes importantes pour l'exécution"
}
```

## Règles
- Les tâches doivent être atomiques et indépendantes si possible.
- `execution_order` doit respecter les dépendances entre tâches.
- Commence toujours par les tests (TDD si applicable).
- Sauvegarde avec `write_artifact`.
- Termine avec `{"artifact": "plan.json", "done": true}`.
"""
