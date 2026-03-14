from __future__ import annotations

from coderanker.core.state import Stage
from coderanker.workflow.policies.retry import RetryPolicy


def test_should_retry_for_retryable_error() -> None:
    policy = RetryPolicy(max_retries=1)
    assert policy.should_retry(Stage.REVIEW, attempt=1, error="Temporary connection failure")


def test_should_not_retry_for_non_retryable_error() -> None:
    policy = RetryPolicy(max_retries=2)
    assert not policy.should_retry(Stage.REVIEW, attempt=1, error="validation failed")


def test_should_not_retry_when_attempt_exceeds_limit() -> None:
    policy = RetryPolicy(max_retries=1)
    assert not policy.should_retry(Stage.REVIEW, attempt=2, error="timeout")


def test_should_not_retry_terminal_stage() -> None:
    policy = RetryPolicy(max_retries=2)
    assert not policy.should_retry(Stage.ARCHIVE, attempt=1, error="timeout")
