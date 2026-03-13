from __future__ import annotations

from pathlib import Path

from coderanker.core.state import StateManager, Stage
from coderanker.orchestrator.context_builder import ContextBuilder


def test_build_context_includes_state_and_tools(project_root: Path) -> None:
    sm = StateManager(project_root)
    state = sm.init_project("p1")
    state.stage = Stage.BRIEFING
    state.iteration = 2
    state.meta["constraints"] = ["no network"]
    sm.save(state)

    builder = ContextBuilder(project_root)
    ctx = builder.build(
        agent_name="summarizer",
        agent_role="briefing specialist",
        task_description="Create brief",
    )

    assert ctx.current_stage == "briefing"
    assert ctx.iteration == 2
    assert "no network" in ctx.constraints
    assert "write_artifact" in ctx.available_tools


def test_build_context_loads_artifacts(project_root: Path) -> None:
    sm = StateManager(project_root)
    sm.init_project("p1")
    store = ContextBuilder(project_root).artifact_store
    store.save("brief.json", {"title": "x", "objective": "y", "success_criteria": []})

    builder = ContextBuilder(project_root)
    ctx = builder.build(
        agent_name="researcher",
        agent_role="research",
        task_description="Analyze",
    )

    assert "brief.json" in ctx.artifacts


def test_build_file_tree_omits_project_ai(project_root: Path) -> None:
    sm = StateManager(project_root)
    sm.init_project("p1")
    (project_root / "src").mkdir()
    (project_root / "src" / "main.py").write_text("print('ok')", encoding="utf-8")

    builder = ContextBuilder(project_root)
    tree = builder._build_file_tree()
    assert "main.py" in tree
    assert "project_ai" not in tree
