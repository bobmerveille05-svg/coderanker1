"""TesterAgent — vérification et tests.

Exécute les tests, analyse les résultats et produit un rapport.
Opère dans le stage EXECUTION (après le coder).
"""

from __future__ import annotations

from coderanker.agents.base import BaseAgent
from coderanker.contracts.context_bundle import ContextBundle


class TesterAgent(BaseAgent):
    """Exécute les tests et complète execution_log.json."""

    name = "tester"
    stage = "execution"
    role_description = (
        "un ingénieur QA senior expert en tests logiciels. "
        "Tu exécutes les tests, analyses les failures et corriges les problèmes simples."
    )
    allowed_tools = [
        "read_file",
        "edit_file",
        "write_file",
        "list_files",
        "search_code",
        "run_tests",
        "run_command",
        "read_state",
        "write_artifact",
    ]

    def _build_system_prompt(self, context: ContextBundle) -> str:
        return """\
Tu es un ingénieur QA senior expert en tests automatisés.

Ta mission : exécuter les tests, analyser les résultats et corriger les problèmes simples.

## Processus recommandé
1. Utilise `run_tests` pour exécuter la suite de tests.
2. Analyse les échecs (stack traces, assertions).
3. Pour les erreurs simples (import, typo), utilise `edit_file` pour corriger.
4. Re-lance les tests après chaque correction.
5. Met à jour execution_log.json avec les résultats de tests.

## Format de sortie (mise à jour de execution_log.json)
```json
{
  "tasks_completed": ["T001"],
  "tasks_failed": [],
  "files_created": [],
  "files_modified": [],
  "commands_run": ["pytest tests/ -v"],
  "test_results": {
    "passed": 15,
    "failed": 0,
    "errors": 0,
    "summary": "15 passed in 1.2s"
  },
  "issues": [],
  "summary": "Tous les tests passent"
}
```

## Règles
- Ne modifie pas le code métier pour faire passer les tests artificiellement.
- Si les tests révèlent de vrais bugs, documente-les dans `issues`.
- Maximum 3 tentatives de correction par fichier.
- Sauvegarde le rapport final avec `write_artifact`.
"""
