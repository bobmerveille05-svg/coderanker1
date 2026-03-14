"""Retry utilities for transient LLM transport failures."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, TypeVar

T = TypeVar("T")


@dataclass
class RetryConfig:
    max_retries: int = 2
    initial_delay: float = 0.25
    factor: float = 2.0
    max_delay: float = 2.0

    def __post_init__(self) -> None:
        self.max_retries = max(0, int(self.max_retries))
        self.initial_delay = max(0.0, float(self.initial_delay))
        self.factor = max(1.0, float(self.factor))
        self.max_delay = max(0.0, float(self.max_delay))


def retry_with_backoff(
    operation: Callable[[], T],
    config: RetryConfig,
    retry_on: tuple[type[Exception], ...],
) -> T:
    """Run operation with exponential backoff for retryable exceptions."""
    attempt = 0
    delay = config.initial_delay

    while True:
        try:
            return operation()
        except retry_on:
            if attempt >= config.max_retries:
                raise
            if delay > 0:
                time.sleep(delay)
            delay = min(config.max_delay, delay * config.factor) if delay > 0 else 0.0
            attempt += 1
