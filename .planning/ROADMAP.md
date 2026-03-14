# CodeRanker — Roadmap

## Phase 1 — Fondations & Outils (TERMINEE)

**Objectif** : Base solide, zéro logique d'agent, tout testable unitairement.

```
core/           → Machine à états, transitions, guards, artifacts
contracts/      → Types partagés entre tous les composants
tools/          → 15 outils exécutables avec sandbox
pyproject.toml  → Setup du projet
```

**Durée estimée** : 1 session

---

## Phase 2 — Agents Spécialisés (TERMINEE)

**Objectif** : Implémenter les 7 agents avec leur boucle tool-call.

```
agents/base.py          → BaseAgent ABC + boucle LLM
agents/registry.py      → Registre d'agents
llm/client.py           → Client Ollama (+ Anthropic/OpenAI)
llm/models.py           → Configuration des modèles
llm/prompts/            → System prompts par agent
agents/planner.py       → Briefing, Design, Planning
agents/researcher.py    → Exploration du codebase
agents/coder.py         → Implémentation du plan
agents/reviewer.py      → Review + verdict
agents/tester.py        → Tests
agents/summarizer.py    → Archive
```

---

## Phase 3 — Orchestrateur (TERMINEE)

**Objectif** : Pipeline complet de handoff entre agents.

```
orchestrator/router.py           → Dispatch stage -> agent
orchestrator/handoff.py          → Protocole de handoff
orchestrator/context_builder.py  → Assemblage ContextBundle
orchestrator/resume_manager.py   → Reprise après crash
orchestrator/runtime.py          → Boucle d'execution (run_once/run_until_terminal)
```

---

## Phase 4 — CLI & Polish (TERMINEE)

**Objectif** : Interface utilisateur complète.

```
__main__.py             → Groupe de commandes Click (init/status/advance/run)
orchestrator/runtime.py → Execution depuis CLI
workflow/               → policies/retry implemente + integre
```

**Etat courant** : commandes CLI principales stables (`init/status/advance/run/resume`) + options de retry CLI exposees.

---

## Phase 5 — Tests & Production (TERMINEE)

**Objectif** : Couverture de tests > 80%, robustesse production.

```
tests/core/             → Tests unitaires core
tests/tools/            → Tests unitaires tools
tests/agents/           → Tests agents + handoff
tests/e2e/              → Pipeline complet
llm/retry.py            → Retry avec backoff exponentiel
Logging structuré
Documentation
```

**Livre en phase 5** :
- Hardening des tools sous-couverts (`run_tests`, `list_files`, `write_file`, `search_code`)
- E2E supplementaires (resume, logs, checkpoints)
- Retry LLM exponentiel (`coderanker/agents/llm/retry.py`) integre a OllamaClient
- Suite de tests complete verte (241 tests)
