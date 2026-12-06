"""In-memory sliding window rate limiter."""

from collections import deque
from typing import Deque, Dict


class SlidingWindowLimiter:
    """Tracks timestamps per key within a rolling window."""

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._events: Dict[str, Deque[float]] = {}

    def allow(self, key: str, now: float) -> bool:
        bucket = self._events.setdefault(key, deque())
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True
