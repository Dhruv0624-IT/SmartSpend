"""A very small in-memory limiter for failed logins.

It protects against someone guessing passwords. It lives in the memory of
one server process, so with several workers each one keeps its own count;
for a bigger deployment replace it with something shared such as Redis.
"""

import threading
import time
from collections import defaultdict, deque


class LoginRateLimiter:

    def __init__(self, max_attempts: int = 5, window_seconds: int = 15 * 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._failures: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque:
        attempts = self._failures[key]

        while attempts and now - attempts[0] > self.window_seconds:
            attempts.popleft()

        return attempts

    def seconds_until_allowed(self, key: str) -> int:
        """0 if the login may be tried, otherwise seconds to wait."""

        now = time.monotonic()

        with self._lock:
            attempts = self._prune(key, now)

            if len(attempts) < self.max_attempts:
                return 0

            return max(1, int(self.window_seconds - (now - attempts[0])))

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._prune(key, time.monotonic()).append(time.monotonic())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


login_limiter = LoginRateLimiter()
