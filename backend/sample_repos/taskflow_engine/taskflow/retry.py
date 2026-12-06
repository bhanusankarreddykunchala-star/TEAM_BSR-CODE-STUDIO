"""Retry backoff calculation helpers."""

from dataclasses import dataclass


@dataclass
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 0.5
    max_delay: float = 10.0
    multiplier: float = 2.0


def compute_backoff_delay(attempt: int, policy: RetryPolicy) -> float:
    """Compute exponential backoff delay for a 1-based retry attempt."""
    if attempt < 0:
        return 0.0
    delay = policy.base_delay * (policy.multiplier ** attempt)
    return min(delay, policy.max_delay)
