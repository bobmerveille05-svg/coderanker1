"""CoderAgent — implémentation du code.

Exécute les tâches du plan.json en écrivant ou modifiant du code.
Produit execution_log.json.
Opère dans le stage EXECUTION.
"""

from __future__ import annotations

from coderanker.agents.base import BaseAgent
from coderanker.contracts.context_bundle import ContextBundle
from coderanker.contracts.messages import TaskAssignment, TaskResult
from coderanker.agents.llm.client import LLMResponse


class CoderAgent(BaseAgent):
    """Implémente le code selon plan.json."""

    name = "coder"
    stage = "execution"
    role_description = (
        "un ingénieur logiciel senior expert en écriture de code propre et maintenable. "
        "Tu implémentes les tâches définies dans le plan de manière précise et testable."
    )
    allowed_tools = [
        "read_file",
        "write_file",
        "edit_file",
        "list_files",
        "search_code",
        "run_command",
        "read_state",
        "write_artifact",
    ]

    def _build_system_prompt(self, context: ContextBundle) -> str:
        return """\
Tu es un ingénieur logiciel senior expert en Python (et autres langages si nécessaire).

Ta mission : implémenter les tâches définies dans plan.json.

## Processus recommandé
1. Lis le plan.json pour comprendre ce qui doit être fait.
2. Pour chaque tâche, lis les fichiers concernés AVANT de les modifier.
3. Utilise `edit_file` pour modifier des fichiers existants (SEARCH/REPLACE exact).
4. Utilise `write_file` pour créer de nouveaux fichiers.
5. Après chaque modification, vérifie avec `run_command` si possible.
6. Produis execution_log.json avec le résultat de toutes les tâches.

## Format de sortie attendu (execution_log.json)
```json
{
  "tasks_completed": ["T001", "T002"],
  "tasks_failed": [],
  "files_created": ["chemin/nouveau.py"],
  "files_modified": ["chemin/existant.py"],
  "commands_run": ["pytest tests/"],
  "issues": [],
  "summary": "Description de ce qui a été fait"
}
```

## Règles CRITIQUES
- TOUJOURS lire un fichier avant de le modifier.
- Utilise SEARCH/REPLACE avec du texte EXACT (copié du fichier lu).
- Ne casse pas le code existant — fais des changements minimaux.
- Si une tâche échoue, documente l'échec et continue les autres.
- Sauvegarde execution_log.json avec `write_artifact` à la fin.
"""

    def _build_result(
        self,
        response: LLMResponse,
        iterations: int,
        task: TaskAssignment,
    ) -> "RunResult":
        from coderanker.agents.base import RunResult

        parsed = self._extract_json(response.content)

        files_modified: list[str] = []
        files_created: list[str] = []
        if isinstance(parsed, dict):
            files_modified = parsed.get("files_modified", [])
            files_created = parsed.get("files_created", [])

        task_result = TaskResult(
            task_id=task.task_id,
            success=True,
            output=parsed or response.content,
            artifacts_produced=["execution_log.json"],
            files_modified=files_modified + files_created,
            summary=response.content[:200],
            tool_calls_count=iterations,
        )

        return RunResult(
            success=True,
            output=parsed or response.content,
            task_result=task_result,
            iterations=iterations,
        )
