# CodeRanker — Requirements

## Phase 1 : Fondations & Outils (scope actuel)

### core/

- [x] `state.py` — ProjectState, Stage enum, StateManager avec écriture atomique
- [x] `transitions.py` — Graphe de transitions valides entre stages
- [x] `guards.py` — Préconditions par stage (artifacts requis)
- [x] `artifacts.py` — CRUD artifacts JSON avec backup automatique
- [x] `schema_registry.py` — Schémas JSON pour validation des artifacts
- [x] `errors.py` — Hiérarchie d'exceptions
- [x] `protocol.py` — Protocol classes (interfaces duck-typing)

### contracts/

- [x] `messages.py` — Message, TaskAssignment, TaskResult, HandoffRequest
- [x] `agent_io.py` — remplacé par `context_bundle.py` + `messages.py`
- [x] `tool_io.py` — ToolCall, ToolResult, ToolSchema
- [x] `context_bundle.py` — ContextBundle avec sérialisation en prompt
- [x] `execution_events.py` — ExecutionEvent, EventType

### tools/

- [x] `base.py` — BaseTool ABC
- [x] `registry.py` — ToolRegistry avec filtrage par stage/agent
- [x] `fs/read_file.py` — Lecture de fichier (sandbox, max 50k chars)
- [x] `fs/write_file.py` — Création/écrasement avec backup
- [x] `fs/edit_file.py` — SEARCH/REPLACE engine avec diff
- [x] `fs/list_files.py` — Arborescence avec exclusions
- [x] `fs/search_code.py` — Grep/ripgrep avec contexte
- [x] `shell/run_command.py` — Shell sandboxé avec blacklist
- [x] `shell/run_tests.py` — Détection auto du framework de test
- [x] `git/git_status.py` — git status structuré
- [x] `git/git_diff.py` — git diff par fichier
- [x] `git/git_commit.py` — git add + commit
- [x] `git/git_branch.py` — branch/checkout
- [x] `project/read_state.py` — Lecture STATE.json
- [x] `project/write_artifact.py` — Écriture artifact validé

### Projet

- [x] `pyproject.toml` — Dépendances et scripts
- [x] `__main__.py` — Entry point

## Contraintes

- Python 3.11+ (type hints modernes)
- Zéro dépendance externe dans `core/` et `contracts/`
- Écriture atomique de STATE.json (write tmp → rename)
- Sandbox : tous les outils fs/shell limités au project_root
- Tests : pytest, coverage > 80% sur core/

## Critères de Succès Phase 1

- `from coderanker.core.state import ProjectState` fonctionne
- `from coderanker.tools.registry import ToolRegistry` fonctionne
- Les tools fs peuvent lire/écrire/modifier des fichiers dans un sandbox
- Les transitions d'état sont validées et refusent les transitions invalides
- Les artifacts sont validés contre leurs schémas JSON

## Phase 5 : Tests & Production (hardening)

- [x] Durcir `run_tests` via tests timeout et troncature output
- [x] Durcir `list_files` / `write_file` via tests hidden/max_depth/sandbox/backup
- [x] Durcir `search_code` (gestion erreurs ripgrep + propagation pattern)
- [x] Ajouter E2E observabilite (logs structures + checkpoints)
- [x] Ajouter retry LLM avec backoff exponentiel (`agents/llm/retry.py`)
- [x] Mettre a jour documentation de planning (ROADMAP/STATE/REQUIREMENTS)
