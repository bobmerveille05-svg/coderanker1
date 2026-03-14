"""Retry policy for transient runtime failures."""

from __future__ import annotations

from dataclasses import dataclass

from coderanker.core.state import Stage


@dataclass
class RetryPolicy:
    """Decides whether a failed stage execution should be retried."""

    max_retries: int = 1
    retryable_keywords: tuple[str, ...] = (
        "timeout",
        "tempor",
        "connection",
        "unavailable",
        "rate limit",
    )

    def should_retry(self, stage: Stage, attempt: int, error: str | None) -> bool:
        """Return True when current failure should trigger another attempt.

        `attempt` starts at 1 for the first failure.
        """
        if stage in {Stage.ARCHIVE, Stage.FAILED}:
            return False
        if attempt > max(0, self.max_retries):
            return False
        if not error:
            return False
        message = error.lower()
        return any(token in message for token in self.retryable_keywords)
