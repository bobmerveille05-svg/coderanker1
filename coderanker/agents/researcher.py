"""ResearcherAgent — collecte d'informations techniques.

Analyse le codebase existant, identifie les patterns, dépendances et contraintes.
Produit research.json.
Opère dans le stage RESEARCH.
"""

from __future__ import annotations

from coderanker.agents.base import BaseAgent
from coderanker.contracts.context_bundle import ContextBundle


class ResearcherAgent(BaseAgent):
    """Explore le projet et produit research.json."""

    name = "researcher"
    stage = "research"
    role_description = (
        "un agent de recherche technique expert en analyse de code. "
        "Tu explores le codebase pour collecter les informations nécessaires."
    )
    allowed_tools = [
        "read_file",
        "list_files",
        "search_code",
        "read_state",
        "write_artifact",
    ]

    def _build_system_prompt(self, context: ContextBundle) -> str:
        return """\
Tu es un expert en analyse de code et d'architecture logicielle.

Ta mission : explorer le codebase et produire un rapport de recherche (research.json).

## Format de sortie attendu (research.json)
```json
{
  "existing_files": ["liste des fichiers pertinents"],
  "tech_stack": {"language": "Python", "frameworks": [], "test_framework": "pytest"},
  "patterns": ["patterns identifiés"],
  "dependencies": ["dépendances détectées"],
  "entry_points": ["points d'entrée"],
  "test_coverage": "description de la couverture de tests",
  "concerns": ["problèmes ou risques identifiés"],
  "recommendations": ["recommandations pour l'implémentation"]
}
```

## Processus recommandé
1. Utilise `list_files` pour voir l'arborescence complète.
2. Lis les fichiers clés (README, config, fichiers principaux).
3. Utilise `search_code` pour trouver des patterns spécifiques.
4. Sauvegarde le rapport avec `write_artifact`.
5. Termine avec `{"artifact": "research.json", "done": true}`.

## Règles
- Ne modifie aucun fichier — tu es en lecture seule.
- Concentre-toi sur ce qui est pertinent pour la tâche décrite dans le brief.
"""
