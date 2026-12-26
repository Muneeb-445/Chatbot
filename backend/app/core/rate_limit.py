"""Sliding-window rate limiters, shared by all application instances through Redis.

Each counter is a Redis sorted set holding one entry per event, scored by its
time in milliseconds. Scripts run atomically and use the Redis server's clock.
"""

import hashlib
import logging
import time
import uuid
from threading import Lock

from redis import RedisError

from app.core.config import get_settings
from app.core.logging_config import log_event
from app.core.redis_client import get_redis

logger = logging.getLogger("chatbot.rate_limit")

# KEYS: any number of counters. ARGV: window in ms, unique entry name, one limit per key.
# Returns 1 and counts the event in every counter, or returns 0 when any limit is reached.
_ADD_IF_ALLOWED = """
local t = redis.call('TIME')
local now = t[1] * 1000 + math.floor(t[2] / 1000)
for i, key in ipairs(KEYS) do
  redis.call('ZREMRANGEBYSCORE', key, '-inf', now - ARGV[1])
  if redis.call('ZCARD', key) >= tonumber(ARGV[i + 2]) then return 0 end
end
for _, key in ipairs(KEYS) do
  redis.call('ZADD', key, now, ARGV[2])
  redis.call('PEXPIRE', key, ARGV[1])
end
return 1
"""


def _log_redis_unavailable(limiter: str, exc: RedisError) -> None:
    log_event(
        logger,
        "warning",
        "rate_limit_redis_unavailable",
        "Redis is unavailable for rate limiting",
        limiter=limiter,
        exception_type=type(exc).__name__,
    )


class UserRateLimiter:
    """Limits chat messages per user to CHAT_RATE_LIMIT_PER_MIN.

    Messages are allowed while Redis is unavailable.
    """

    def __init__(self, window_seconds: float = 60):
        self._window_ms = int(window_seconds * 1000)

    def allow(self, user_id: int) -> bool:
        """Count a message and return True, or return False when over the limit."""
        limit = get_settings().CHAT_RATE_LIMIT_PER_MIN
        key = f"ratelimit:chat:{user_id}"
        try:
            return bool(
                get_redis().eval(_ADD_IF_ALLOWED, 1, key, self._window_ms, uuid.uuid4().hex, limit)
            )
        except RedisError as exc:
            _log_redis_unavailable("chat", exc)
            return True


class _MemoryCounters:
    """Per-process counters, used only while Redis is unavailable."""

    def __init__(self, window_seconds: float):
        self._window = window_seconds
        self._events: dict[str, dict[str, float]] = {}
        self._lock = Lock()

    def _current(self, key: str) -> dict[str, float]:
        cutoff = time.monotonic() - self._window
        return {name: t for name, t in self._events.get(key, {}).items() if t > cutoff}

    def count(self, key: str) -> int:
        with self._lock:
            return len(self._current(key))

    def add_if_allowed(self, keys: tuple[str, ...], limits: tuple[int, ...], name: str) -> bool:
        """Count the event in every counter, or in none when any limit is reached."""
        with self._lock:
            current = [self._current(key) for key in keys]
            if any(len(events) >= limit for events, limit in zip(current, limits)):
                return False
            for key, events in zip(keys, current):
                self._events[key] = {**events, name: time.monotonic()}
            return True

    def remove(self, key: str, name: str) -> None:
        with self._lock:
            self._events.get(key, {}).pop(name, None)

    def clear(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)


class LoginRateLimiter:
    """Limits failed sign-ins per email and IP, and per email from any IP.

    Every attempt is counted before the password is checked and taken back when it
    succeeds. Counting only afterwards would let simultaneous guesses slip through.

    The higher per-email limit stops attackers who use many IPs, while making it
    hard to lock a user out on purpose. Falls back to per-process counters while
    Redis is unavailable, so sign-in is never unprotected.
    """

    def __init__(
        self,
        max_per_ip: int = 5,
        max_per_email: int = 20,
        window_seconds: float = 15 * 60,
    ):
        self._limits = (max_per_ip, max_per_email)
        self._window_ms = int(window_seconds * 1000)
        self._fallback = _MemoryCounters(window_seconds)

    @staticmethod
    def _keys(email: str, ip: str) -> tuple[str, str]:
        """Return the (email and IP, email) keys, hashed so Redis stores no emails."""
        email = email.lower()
        ip_hash = hashlib.sha256(f"{email}|{ip}".encode()).hexdigest()
        email_hash = hashlib.sha256(email.encode()).hexdigest()
        return f"ratelimit:login:ip:{ip_hash}", f"ratelimit:login:email:{email_hash}"

    def start_attempt(self, email: str, ip: str) -> str | None:
        """Count an attempt and return its ID, or return None when a limit is reached."""
        keys = self._keys(email, ip)
        attempt_id = uuid.uuid4().hex
        # Failures recorded during a Redis outage still count afterwards
        limits = [limit - self._fallback.count(key) for key, limit in zip(keys, self._limits)]
        try:
            allowed = get_redis().eval(
                _ADD_IF_ALLOWED, len(keys), *keys, self._window_ms, attempt_id, *limits
            )
        except RedisError as exc:
            _log_redis_unavailable("login", exc)
            allowed = self._fallback.add_if_allowed(keys, self._limits, attempt_id)
        return attempt_id if allowed else None

    def attempt_succeeded(self, email: str, ip: str, attempt_id: str) -> None:
        """Take back a successful attempt and clear the email and IP counter.

        Earlier failures stay in the email counter. Otherwise each sign-in by the
        real user would give an attacker a fresh set of attempts.
        """
        ip_key, email_key = self._keys(email, ip)
        self._fallback.clear(ip_key)
        self._fallback.remove(email_key, attempt_id)
        try:
            with get_redis().pipeline() as pipeline:
                pipeline.delete(ip_key).zrem(email_key, attempt_id).execute()
        except RedisError as exc:
            _log_redis_unavailable("login", exc)


login_rate_limiter = LoginRateLimiter()
chat_rate_limiter = UserRateLimiter()
