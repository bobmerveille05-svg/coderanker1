# CodeRanker — Requirements

## Phase 1 : Fondations & Outils (scope actuel)

### core/

- [ ] `state.py` — ProjectState, Stage enum, StateManager avec écriture atomique
- [ ] `transitions.py` — Graphe de transitions valides entre stages
- [ ] `guards.py` — Préconditions par stage (artifacts requis)
- [ ] `artifacts.py` — CRUD artifacts JSON avec backup automatique
- [ ] `schema_registry.py` — Schémas JSON pour validation des artifacts
- [ ] `errors.py` — Hiérarchie d'exceptions (MinilegionError → ...)
- [ ] `protocol.py` — Protocol classes (interfaces duck-typing)

### contracts/

- [ ] `messages.py` — Message, TaskAssignment, TaskResult, HandoffRequest
- [ ] `agent_io.py` — AgentInput, AgentOutput, ContextBundle
- [ ] `tool_io.py` — ToolCall, ToolResult, ToolSchema
- [ ] `context_bundle.py` — ContextBundle avec sérialisation en prompt
- [ ] `execution_events.py` — ExecutionEvent, EventType

### tools/

- [ ] `base.py` — BaseTool ABC
- [ ] `registry.py` — ToolRegistry avec filtrage par stage/agent
- [ ] `fs/read_file.py` — Lecture de fichier (sandbox, max 50k chars)
- [ ] `fs/write_file.py` — Création/écrasement avec backup
- [ ] `fs/edit_file.py` — SEARCH/REPLACE engine avec diff
- [ ] `fs/list_files.py` — Arborescence avec exclusions
- [ ] `fs/search_code.py` — Grep/ripgrep avec contexte
- [ ] `shell/run_command.py` — Shell sandboxé avec blacklist
- [ ] `shell/run_tests.py` — Détection auto du framework de test
- [ ] `git/git_status.py` — git status structuré
- [ ] `git/git_diff.py` — git diff par fichier
- [ ] `git/git_commit.py` — git add + commit
- [ ] `git/git_branch.py` — branch/checkout
- [ ] `project/read_state.py` — Lecture STATE.json
- [ ] `project/write_artifact.py` — Écriture artifact validé

### Projet

- [ ] `pyproject.toml` — Dépendances et scripts
- [ ] `__main__.py` — Entry point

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
