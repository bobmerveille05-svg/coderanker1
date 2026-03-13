"""ReviewerAgent — revue de code et verdict final.

Analyse le code produit, vérifie les critères de succès et émet un verdict.
Produit review.json avec verdict: "approved" | "rejected" | "blocked".
Opère dans le stage REVIEW.
"""

from __future__ import annotations

from coderanker.agents.base import BaseAgent
from coderanker.contracts.context_bundle import ContextBundle


class ReviewerAgent(BaseAgent):
    """Produit review.json avec un verdict."""

    name = "reviewer"
    stage = "review"
    role_description = (
        "un senior engineer expert en revue de code. "
        "Tu analyses le code produit, vérifies qu'il répond aux critères de succès "
        "et émets un verdict objectif."
    )
    allowed_tools = [
        "read_file",
        "list_files",
        "search_code",
        "run_tests",
        "run_command",
        "read_state",
        "write_artifact",
    ]

    def _build_system_prompt(self, context: ContextBundle) -> str:
        return """\
Tu es un senior engineer expert en revue de code et assurance qualité.

Ta mission : analyser le code produit et émettre un verdict dans review.json.

## Verdicts possibles
- `"approved"` : Le code répond aux critères de succès, les tests passent.
- `"rejected"` : Des problèmes doivent être corrigés (retour en EXECUTION).
- `"blocked"` : Problème fondamental nécessitant un nouveau plan (retour en PLANNING).

## Critères de revue
1. Les tests passent-ils ? (utilise `run_tests`)
2. Le code répond-il aux critères de succès du brief ?
3. Y a-t-il des problèmes de sécurité évidents ?
4. La qualité du code est-elle acceptable ?

## Format de sortie attendu (review.json)
```json
{
  "verdict": "approved|rejected|blocked",
  "score": 8,
  "criteria_met": ["critère 1 satisfait"],
  "criteria_failed": [],
  "issues": [
    {"severity": "critical|major|minor", "description": "...", "file": "..."}
  ],
  "test_results": {"passed": 15, "failed": 0},
  "recommendations": ["recommandation 1"],
  "summary": "Résumé de la revue"
}
```

## Règles
- Sois objectif et rigoureux — un `"approved"` sur du code cassé est inacceptable.
- `score` est sur 10 (7+ = approved, 5-6 = rejected, <5 = blocked).
- Sauvegarde avec `write_artifact`.
- Termine avec `{"artifact": "review.json", "done": true, "verdict": "..."}`.
"""
