from __future__ import annotations

import pytest

from coderanker.core.errors import AgentNotFoundError
from coderanker.core.state import Stage
from coderanker.orchestrator.router import StageRouter


def test_resolve_default_routes() -> None:
    router = StageRouter()
    assert router.resolve(Stage.BRIEFING) == "summarizer"
    assert router.resolve("planning") == "planner"


def test_has_agent_false_for_terminal_stages() -> None:
    router = StageRouter()
    assert not router.has_agent(Stage.ARCHIVE)
    assert not router.has_agent(Stage.FAILED)


def test_resolve_unknown_stage_raises() -> None:
    router = StageRouter()
    with pytest.raises(AgentNotFoundError):
        router.resolve("unknown")


def test_register_and_unregister_route() -> None:
    router = StageRouter()
    router.register("archive", "archiver")
    assert router.resolve("archive") == "archiver"
    router.unregister("archive")
    with pytest.raises(AgentNotFoundError):
        router.resolve("archive")


def test_next_stage_happy_path() -> None:
    router = StageRouter()
    assert router.next_stage(Stage.UNINIT) == Stage.BRIEFING.value
    assert router.next_stage(Stage.ARCHIVE) is None
