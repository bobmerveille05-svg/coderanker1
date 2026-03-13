from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from coderanker.__main__ import main
from coderanker.core.state import Stage, StateManager
from coderanker.orchestrator.resume_manager import ResumeManager


def test_help_command() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "init" in result.output
    assert "status" in result.output


def test_init_creates_state_file(tmp_path: Path) -> None:
    runner = CliRunner()
    result = runner.invoke(
        main,
        ["init", "my-project"],
        catch_exceptions=False,
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code == 0

    state = StateManager(tmp_path).load()
    assert state.project_id == "my-project"
    assert state.stage == Stage.UNINIT


def test_status_prints_stage(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    runner = CliRunner()
    result = runner.invoke(
        main, ["status"], catch_exceptions=False, env={"CODERANKER_PROJECT_ROOT": str(tmp_path)}
    )
    assert result.exit_code == 0
    assert "Stage:" in result.output
    assert "uninit" in result.output


def test_advance_moves_to_next_stage(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    runner = CliRunner()
    result = runner.invoke(
        main, ["advance"], catch_exceptions=False, env={"CODERANKER_PROJECT_ROOT": str(tmp_path)}
    )
    assert result.exit_code == 0

    state = sm.load()
    assert state.stage == Stage.BRIEFING


def test_run_once_advances_from_uninit(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--once", "--mock-agents"],
        catch_exceptions=False,
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code == 0
    assert "Run success" in result.output

    state = sm.load()
    assert state.stage == Stage.BRIEFING


def test_run_until_terminal_detects_stall(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    state = sm.init_project("demo")
    state.stage = Stage.BRIEFING
    sm.save(state)

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--max-cycles", "2", "--mock-agents"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code != 0
    assert "stalled" in result.output.lower() or "failed" in result.output.lower()


def test_run_invalid_provider_errors(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--once", "--provider", "openai"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code != 0
    assert "provider" in result.output.lower()


def test_run_resume_without_checkpoint_fails(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--resume", "--once", "--mock-agents"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code != 0
    assert "checkpoint" in result.output.lower()


def test_run_resume_restores_state_then_runs(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    state = sm.init_project("demo")
    state.stage = Stage.UNINIT

    resume = ResumeManager(tmp_path)
    resume.create_checkpoint(state=state, note="saved")

    # Corrupt current state to prove resume restores checkpoint first.
    current = sm.load()
    current.stage = Stage.ARCHIVE
    sm.save(current)

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--resume", "--once", "--mock-agents"],
        catch_exceptions=False,
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code == 0

    updated = sm.load()
    assert updated.stage == Stage.BRIEFING
