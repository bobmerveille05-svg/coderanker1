from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from coderanker.__main__ import main
from coderanker.core.state import Stage, StateManager
from coderanker.orchestrator.resume_manager import ResumeManager


def test_e2e_init_run_once_status(tmp_path: Path) -> None:
    runner = CliRunner()

    init = runner.invoke(
        main,
        ["init", "e2e-demo"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
        catch_exceptions=False,
    )
    assert init.exit_code == 0

    run = runner.invoke(
        main,
        ["run", "--once", "--mock-agents"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
        catch_exceptions=False,
    )
    assert run.exit_code == 0

    status = runner.invoke(
        main,
        ["status"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
        catch_exceptions=False,
    )
    assert status.exit_code == 0
    assert "Project: e2e-demo" in status.output
    assert "Stage: briefing" in status.output


def test_e2e_resume_then_status(tmp_path: Path) -> None:
    sm = StateManager(tmp_path)
    state = sm.init_project("e2e-resume")

    # checkpoint at UNINIT then diverge current state
    resume = ResumeManager(tmp_path)
    resume.create_checkpoint(state=state, note="checkpoint-uninit")
    current = sm.load()
    current.stage = Stage.ARCHIVE
    sm.save(current)

    runner = CliRunner()
    run = runner.invoke(
        main,
        ["run", "--resume", "--once", "--mock-agents"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
        catch_exceptions=False,
    )
    assert run.exit_code == 0

    status = runner.invoke(
        main,
        ["status"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
        catch_exceptions=False,
    )
    assert status.exit_code == 0
    assert "Stage: briefing" in status.output


def test_e2e_run_once_writes_log_and_checkpoint(tmp_path: Path) -> None:
    runner = CliRunner()

    init = runner.invoke(
        main,
        ["init", "e2e-observability"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
        catch_exceptions=False,
    )
    assert init.exit_code == 0

    run = runner.invoke(
        main,
        ["run", "--once", "--mock-agents"],
        env={"CODERANKER_PROJECT_ROOT": str(tmp_path)},
        catch_exceptions=False,
    )
    assert run.exit_code == 0

    logs = sorted((tmp_path / "project_ai" / "logs").glob("run-*.jsonl"))
    assert logs, "expected at least one structured run log"
    log_content = logs[-1].read_text(encoding="utf-8")
    assert "run_once_start" in log_content
    assert "run_once_end" in log_content

    checkpoints = sorted(
        (tmp_path / "project_ai" / "memory" / "sessions").glob("checkpoint_*.json")
    )
    assert checkpoints, "expected at least one checkpoint after run_once"
