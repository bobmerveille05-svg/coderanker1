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


def test_run_ollama_unavailable_errors(tmp_path: Path, monkeypatch) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    from coderanker import __main__ as cli_main

    monkeypatch.setattr(cli_main.OllamaClient, "is_available", lambda self: False)

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--once"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code != 0
    assert "ollama" in result.output.lower()


def test_run_invalid_max_cycles_option(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--max-cycles", "0", "--mock-agents"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code != 0
    assert "max-cycles" in result.output.lower() or "invalid" in result.output.lower()


def test_run_accepts_retry_options(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    runner = CliRunner()
    result = runner.invoke(
        main,
        [
            "run",
            "--once",
            "--mock-agents",
            "--retry-max-retries",
            "2",
            "--retry-initial-delay",
            "0.1",
            "--retry-factor",
            "2.5",
            "--retry-max-delay",
            "1.5",
        ],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code == 0


def test_run_invalid_retry_factor_option(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--once", "--mock-agents", "--retry-factor", "0.5"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code != 0
    assert "retry-factor" in result.output.lower() or "invalid" in result.output.lower()


def test_run_resume_corrupted_checkpoint_errors(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    sm.init_project("demo")
    sessions = tmp_path / "project_ai" / "memory" / "sessions"
    sessions.mkdir(parents=True, exist_ok=True)
    (sessions / "checkpoint_corrupt.json").write_text("{not-json", encoding="utf-8")

    runner = CliRunner()
    result = runner.invoke(
        main,
        ["run", "--resume", "--once", "--mock-agents"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.exit_code != 0
    assert "checkpoint" in result.output.lower()
