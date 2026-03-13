# CodeRanker — Project Context

## Vision

CodeRanker est un framework d'orchestration multi-agents pour le développement logiciel assisté par IA. Il transforme une demande utilisateur en code livrable à travers un pipeline structuré de 7 étapes, chacune exécutée par un agent spécialisé.

## Idée Maîtresse

Division du travail cognitif : au lieu d'une seule IA qui essaie de tout faire, une légion de spécialistes collaborent via un protocole de handoff rigoureux :

- **Planner** — Conçoit la stratégie (le "Quoi")
- **Researcher** — Explore le codebase existant
- **Coder** — Applique les changements (le "Comment")
- **Reviewer** — Vérifie la qualité
- **Tester** — Valide les tests
- **Summarizer** — Archive le résultat

## Stack Technique

- **Langage** : Python 3.11+
- **LLM** : Ollama (provider local, extensible vers Anthropic/OpenAI)
- **CLI** : Click + Rich
- **Tests** : pytest + pytest-asyncio

## Principes de Design

1. **ARTIFACT-DRIVEN** — Chaque stage produit un artifact JSON validé
2. **AGENT-AGNOSTIC** — Les agents ne connaissent que leur ContextBundle
3. **STATE-MACHINE** — Transitions strictement validées
4. **CRASH-RESILIENT** — Checkpoints + resume après interruption
5. **AUDITABLE** — Tout est loggé (tool calls, diffs, transcripts)

## Répertoire

`D:\pln kiro\testfree\test2`

## Date de Création

2026-03-13
