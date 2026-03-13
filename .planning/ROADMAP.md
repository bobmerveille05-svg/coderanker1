# CodeRanker — Roadmap

## Phase 1 — Fondations & Outils (EN COURS)

**Objectif** : Base solide, zéro logique d'agent, tout testable unitairement.

```
core/           → Machine à états, transitions, guards, artifacts
contracts/      → Types partagés entre tous les composants
tools/          → 15 outils exécutables avec sandbox
pyproject.toml  → Setup du projet
```

**Durée estimée** : 1 session

---

## Phase 2 — Agents Spécialisés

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

## Phase 3 — Orchestrateur

**Objectif** : Pipeline complet de handoff entre agents.

```
agents/orchestrator/router.py         → Dispatch des agents
agents/orchestrator/handoff.py        → Protocole de handoff
agents/orchestrator/context_builder.py → Assemblage ContextBundle
agents/orchestrator/resume_manager.py  → Reprise après crash
memory/state_store.py                  → Wrapper STATE.json
memory/session_store.py               → Sessions actives
memory/handoff_log.py                 → Journal des handoffs
memory/context_window.py              → Budget tokens LLM
memory/checkpoints.py                 → Save/restore points
```

---

## Phase 4 — CLI & Polish

**Objectif** : Interface utilisateur complète.

```
cli/app.py              → Groupe de commandes Click
cli/commands/           → 12 sous-commandes
cli/render/             → Rich console, tables, timeline, diff
workflow/stages/        → Logique par étape
workflow/policies/      → Write/Command/Approval policies
```

---

## Phase 5 — Tests & Production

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
