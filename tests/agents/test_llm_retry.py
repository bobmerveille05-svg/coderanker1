"""Tests for LLM retry/backoff helper."""

from __future__ import annotations

import pytest

from coderanker.agents.llm.retry import RetryConfig, retry_with_backoff


def test_retry_succeeds_after_transient_failures(monkeypatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("coderanker.agents.llm.retry.time.sleep", lambda d: sleeps.append(d))

    attempts = {"n": 0}

    def _op() -> str:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise ConnectionError("temporary")
        return "ok"

    out = retry_with_backoff(
        _op,
        RetryConfig(max_retries=3, initial_delay=0.1, factor=2.0, max_delay=1.0),
        retry_on=(ConnectionError,),
    )

    assert out == "ok"
    assert attempts["n"] == 3
    assert sleeps == [0.1, 0.2]


def test_retry_raises_after_exhaustion(monkeypatch) -> None:
    monkeypatch.setattr("coderanker.agents.llm.retry.time.sleep", lambda d: None)

    def _op() -> str:
        raise TimeoutError("boom")

    with pytest.raises(TimeoutError):
        retry_with_backoff(
            _op,
            RetryConfig(max_retries=2, initial_delay=0.01, factor=2.0, max_delay=1.0),
            retry_on=(TimeoutError,),
        )


def test_retry_does_not_retry_non_retryable() -> None:
    calls = {"n": 0}

    def _op() -> str:
        calls["n"] += 1
        raise ValueError("bad request")

    with pytest.raises(ValueError):
        retry_with_backoff(
            _op,
            RetryConfig(max_retries=3, initial_delay=0.01, factor=2.0, max_delay=1.0),
            retry_on=(ConnectionError,),
        )

    assert calls["n"] == 1
