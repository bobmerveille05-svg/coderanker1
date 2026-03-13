"""CLI entrypoint for CodeRanker."""

from __future__ import annotations

import os
from pathlib import Path

import click

from coderanker.agents.llm import LLMConfig, OllamaClient
from coderanker.agents.registry import AgentRegistry
from coderanker.agents.base import RunResult
from coderanker.contracts.messages import TaskResult
from coderanker.core.state import Stage, StateManager
from coderanker.core.transitions import get_next_stages
from coderanker.orchestrator.resume_manager import ResumeManager
from coderanker.orchestrator.runtime import OrchestratorRuntime
from coderanker.tools.registry import ToolRegistry


def _project_root_from_env() -> Path:
    raw = os.environ.get("CODERANKER_PROJECT_ROOT", "")
    if raw:
        return Path(raw)
    return Path.cwd()


class _CliNoopAgent:
    def __init__(self, name: str) -> None:
        self.name = name
        self.role_description = f"noop agent for {name}"

    def run(self, context, task) -> RunResult:  # noqa: ANN001
        return RunResult(
            success=True,
            output={"agent": self.name, "noop": True},
            task_result=TaskResult(task_id=task.task_id, success=True),
            iterations=1,
        )


class _CliNoopAgentRegistry:
    def __init__(self, project_root: Path) -> None:
        self.tool_registry = ToolRegistry(project_root)
        self.tool_registry.register_all_defaults()

    def get(self, name: str) -> _CliNoopAgent:
        return _CliNoopAgent(name)


def _build_agent_registry(
    project_root: Path,
    provider: str,
    model: str,
    base_url: str,
    mock_agents: bool,
):
    if mock_agents:
        return _CliNoopAgentRegistry(project_root)

    normalized = provider.strip().lower()
    if normalized != "ollama":
        raise click.ClickException(
            f"Unsupported provider {provider!r}. Supported: ollama (or use --mock-agents)."
        )

    llm = OllamaClient(LLMConfig(model=model, base_url=base_url))
    if not llm.is_available():
        raise click.ClickException(
            f"Ollama is not reachable at {base_url}. Start Ollama or use --mock-agents."
        )
    return AgentRegistry.create_default(project_root=project_root, llm=llm)


@click.group()
def main() -> None:
    """CodeRanker CLI."""


@main.command("init")
@click.argument("project_id", required=False)
def init_cmd(project_id: str | None) -> None:
    """Initialize project_ai and STATE.json."""
    project_root = _project_root_from_env()
    pid = project_id or project_root.name
    sm = StateManager(project_root)
    state = sm.init_project(pid)
    click.echo(f"Initialized project '{state.project_id}' at {project_root}")
    click.echo(f"Stage: {state.stage.value}")


@main.command("status")
def status_cmd() -> None:
    """Show current workflow state."""
    project_root = _project_root_from_env()
    sm = StateManager(project_root)
    try:
        state = sm.load()
    except Exception as exc:  # noqa: BLE001
        raise click.ClickException(f"Cannot load state: {exc}")

    click.echo(f"Project: {state.project_id}")
    click.echo(f"Stage: {state.stage.value}")
    click.echo(f"Active agent: {state.active_agent or '-'}")
    click.echo(f"Iteration: {state.iteration}")
    click.echo(f"Progress: {state.progress:.0%}")
    click.echo(f"Has errors: {state.has_errors}")
    if state.last_error:
        click.echo(f"Last error: {state.last_error}")


@main.command("advance")
def advance_cmd() -> None:
    """Advance to next valid stage on transition map."""
    project_root = _project_root_from_env()
    sm = StateManager(project_root)
    state = sm.load()

    next_stages = get_next_stages(state.stage)
    if not next_stages:
        click.echo(f"Already terminal at stage: {state.stage.value}")
        return

    target = next_stages[0]
    try:
        updated = sm.transition(target)
    except Exception as exc:  # noqa: BLE001
        raise click.ClickException(f"Cannot advance {state.stage.value} -> {target.value}: {exc}")

    click.echo(f"Advanced to stage: {updated.stage.value}")


@main.command("run")
@click.option("--once", "run_once", is_flag=True, help="Run a single orchestrator cycle.")
@click.option(
    "--max-cycles", default=30, show_default=True, type=int, help="Max cycles for full run."
)
@click.option("--task", "task_description", default="", help="Task description passed to runtime.")
@click.option("--provider", default="ollama", show_default=True, help="LLM provider name.")
@click.option("--model", default="llama3", show_default=True, help="LLM model identifier.")
@click.option(
    "--base-url",
    default="http://localhost:11434",
    show_default=True,
    help="Provider base URL.",
)
@click.option("--mock-agents", is_flag=True, help="Use local noop agents (no LLM calls).")
@click.option("--resume", is_flag=True, help="Resume from latest checkpoint before running.")
def run_cmd(
    run_once: bool,
    max_cycles: int,
    task_description: str,
    provider: str,
    model: str,
    base_url: str,
    mock_agents: bool,
    resume: bool,
) -> None:
    """Run orchestrator runtime using configured providers or noop mode."""
    project_root = _project_root_from_env()
    registry = _build_agent_registry(
        project_root=project_root,
        provider=provider,
        model=model,
        base_url=base_url,
        mock_agents=mock_agents,
    )
    runtime = OrchestratorRuntime(project_root=project_root, agent_registry=registry)

    if resume:
        sm = StateManager(project_root)
        restored = ResumeManager(project_root).recover_state()
        if restored is None:
            raise click.ClickException("No checkpoint found to resume from.")
        sm.save(restored)

    result = (
        runtime.run_once(task_description=task_description)
        if run_once
        else runtime.run_until_terminal(
            task_description=task_description,
            max_cycles=max_cycles,
        )
    )

    if not result.success:
        raise click.ClickException(f"Run failed: {result.error or 'unknown error'}")

    click.echo("Run success")
    click.echo(f"Iterations: {result.iterations}")


if __name__ == "__main__":
    main()
