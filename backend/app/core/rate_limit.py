"""In-memory sliding-window rate limiters."""

import time
from collections import defaultdict
from threading import Lock


class LoginRateLimiter:
    """Sliding-window rate limiter for failed login attempts per (email, ip)."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 15 * 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[tuple[str, str], list[float]] = defaultdict(list)
        self._lock = Lock()

    def _prune(self, key: tuple[str, str], now: float) -> list[float]:
        cutoff = now - self.window_seconds
        recent = [t for t in self._attempts[key] if t > cutoff]
        self._attempts[key] = recent
        return recent

    def is_blocked(self, email: str, ip: str) -> bool:
        """Return True if this (email, ip) has exceeded max failed attempts."""
        now = time.monotonic()
        key = (email.lower(), ip)
        with self._lock:
            recent = self._prune(key, now)
            return len(recent) >= self.max_attempts

    def record_failure(self, email: str, ip: str) -> None:
        """Record a failed login attempt."""
        now = time.monotonic()
        key = (email.lower(), ip)
        with self._lock:
            self._prune(key, now)
            self._attempts[key].append(now)

    def reset(self, email: str, ip: str) -> None:
        """Clear failed attempts after a successful login."""
        key = (email.lower(), ip)
        with self._lock:
            self._attempts.pop(key, None)


login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=15 * 60)


class UserRateLimiter:
    """Sliding-window per-user rate limiter (e.g. for chat requests)."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[int, list[float]] = defaultdict(list)
        self._lock = Lock()

    def allow(self, user_id: int) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            recent = [t for t in self._hits[user_id] if t > cutoff]
            if len(recent) >= self.max_requests:
                self._hits[user_id] = recent
                return False
            recent.append(now)
            self._hits[user_id] = recent
            return True


chat_rate_limiter = UserRateLimiter(max_requests=30, window_seconds=60)
