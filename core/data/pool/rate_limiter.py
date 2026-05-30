"""API rate limiting to prevent being blocked by data sources."""

import time
import threading
from collections import deque
from loguru import logger


class RateLimiter:
    """Token bucket rate limiter for API calls.

    Ensures API calls don't exceed configured limits to prevent being blocked.
    """

    def __init__(self, calls_per_second: float = 1.0, burst_size: int = 1):
        """Initialize rate limiter.

        Args:
            calls_per_second: Maximum calls per second
            burst_size: Maximum burst size
        """
        self.calls_per_second = calls_per_second
        self.burst_size = burst_size
        self._tokens = float(burst_size)
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()
        self._call_times: deque = deque(maxlen=100)

    def acquire(self, timeout: float = 30.0) -> bool:
        """Acquire a token, blocking if necessary.

        Args:
            timeout: Maximum wait time in seconds

        Returns:
            True if token acquired, False if timeout
        """
        deadline = time.monotonic() + timeout

        while True:
            with self._lock:
                self._refill()
                if self._tokens >= 1:
                    self._tokens -= 1
                    self._call_times.append(time.monotonic())
                    return True

            # Check timeout
            if time.monotonic() >= deadline:
                logger.warning("Rate limiter timeout exceeded")
                return False

            # Wait a bit before retrying
            wait_time = min(0.1, deadline - time.monotonic())
            if wait_time > 0:
                time.sleep(wait_time)

    def _refill(self):
        """Refill tokens based on elapsed time."""
        now = time.monotonic()
        elapsed = now - self._last_refill
        new_tokens = elapsed * self.calls_per_second
        self._tokens = min(self.burst_size, self._tokens + new_tokens)
        self._last_refill = now

    def get_stats(self) -> dict:
        """Get rate limiter statistics."""
        with self._lock:
            now = time.monotonic()
            recent_calls = sum(1 for t in self._call_times if now - t < 60)
            return {
                "tokens_available": self._tokens,
                "calls_last_minute": recent_calls,
                "calls_per_second": self.calls_per_second,
            }
