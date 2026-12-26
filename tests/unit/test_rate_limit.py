"""Rate limits shared through Redis, and the behaviour without Redis."""

import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.rate_limit import LoginRateLimiter, UserRateLimiter
from app.core.redis_client import get_redis
from app.db.testing import erase_redis

EMAIL = "ali@example.com"


@pytest.fixture()
def redis_down(isolated_redis, monkeypatch):
    """Point the app at a port where nothing is listening."""
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/15")
    get_settings.cache_clear()
    get_redis.cache_clear()


# Chat


def test_instances_share_one_chat_limit(isolated_redis):
    first, second = UserRateLimiter(), UserRateLimiter()

    allowed = [limiter.allow(1) for _ in range(20) for limiter in (first, second)]

    assert allowed == [True] * 30 + [False] * 10
    assert first.allow(2) is True


def test_simultaneous_messages_never_exceed_the_limit(isolated_redis):
    limiters = [UserRateLimiter() for _ in range(4)]

    with ThreadPoolExecutor(20) as pool:
        allowed = list(pool.map(lambda i: limiters[i % 4].allow(1), range(200)))

    assert sum(allowed) == 30


def test_chat_limit_comes_from_settings(isolated_redis, monkeypatch):
    monkeypatch.setenv("CHAT_RATE_LIMIT_PER_MIN", "2")
    get_settings.cache_clear()

    assert [UserRateLimiter().allow(1) for _ in range(3)] == [True, True, False]


def test_chat_limit_must_be_positive(monkeypatch):
    monkeypatch.setenv("CHAT_RATE_LIMIT_PER_MIN", "0")

    with pytest.raises(ValidationError, match="CHAT_RATE_LIMIT_PER_MIN"):
        Settings()


def test_messages_are_allowed_again_after_the_window(isolated_redis, monkeypatch):
    monkeypatch.setenv("CHAT_RATE_LIMIT_PER_MIN", "1")
    get_settings.cache_clear()
    limiter = UserRateLimiter(window_seconds=0.5)

    assert [limiter.allow(1), limiter.allow(1)] == [True, False]
    time.sleep(0.7)
    assert get_redis().keys("*") == []
    assert limiter.allow(1) is True


def test_chat_is_allowed_without_redis(redis_down):
    assert UserRateLimiter().allow(1) is True


# Sign-in


def _fail(limiter: LoginRateLimiter, ip: str, times: int = 1, email: str = EMAIL) -> list[bool]:
    """Make failed attempts and return whether each one was allowed."""
    return [limiter.start_attempt(email, ip) is not None for _ in range(times)]


def test_instances_share_the_limit_per_ip(isolated_redis):
    first, second = LoginRateLimiter(), LoginRateLimiter()

    assert _fail(first, "1.1.1.1", 4) == [True] * 4
    assert _fail(second, "1.1.1.1", 2, EMAIL.upper()) == [True, False]
    assert _fail(first, "1.1.1.1") == [False]
    assert _fail(first, "2.2.2.2") == [True]
    assert _fail(first, "1.1.1.1", email="other@example.com") == [True]


def test_many_ips_are_stopped_by_the_limit_per_email(isolated_redis):
    limiter = LoginRateLimiter()

    allowed = [_fail(limiter, f"1.1.1.{i}")[0] for i in range(25)]

    assert allowed == [True] * 20 + [False] * 5


def test_blocked_attempts_are_not_counted(isolated_redis):
    """One IP must not be able to use up the email limit."""
    limiter = LoginRateLimiter()

    assert sum(_fail(limiter, "1.1.1.1", 30)) == 5
    assert _fail(limiter, "2.2.2.2") == [True]


@pytest.mark.parametrize("fixture", ["isolated_redis", "redis_down"])
def test_simultaneous_attempts_never_exceed_the_limit(request, fixture):
    request.getfixturevalue(fixture)
    limiter = LoginRateLimiter()

    with ThreadPoolExecutor(20) as pool:
        allowed = list(pool.map(lambda _: _fail(limiter, "1.1.1.1")[0], range(40)))

    assert sum(allowed) == 5


@pytest.mark.parametrize("fixture", ["isolated_redis", "redis_down"])
def test_successful_sign_ins_are_never_limited(request, fixture):
    request.getfixturevalue(fixture)
    limiter = LoginRateLimiter()

    for _ in range(25):
        attempt_id = limiter.start_attempt(EMAIL, "1.1.1.1")
        assert attempt_id is not None
        limiter.attempt_succeeded(EMAIL, "1.1.1.1", attempt_id)


def test_signing_in_clears_only_the_counter_per_ip(isolated_redis):
    limiter = LoginRateLimiter()
    _fail(limiter, "1.1.1.1", 4)

    limiter.attempt_succeeded(EMAIL, "1.1.1.1", limiter.start_attempt(EMAIL, "1.1.1.1"))

    assert _fail(limiter, "1.1.1.1", 6) == [True] * 5 + [False]
    # 4 + 5 failures so far, so 11 more are allowed from other IPs
    assert sum(_fail(limiter, f"2.2.2.{i}")[0] for i in range(15)) == 11


def test_redis_keys_expire_and_contain_no_email(isolated_redis):
    _fail(LoginRateLimiter(), "1.1.1.1")

    keys = get_redis().keys("*")
    assert len(keys) == 2
    assert all(b"ali" not in key and 0 < get_redis().ttl(key) <= 900 for key in keys)


def test_failures_during_an_outage_still_count_afterwards(isolated_redis, monkeypatch):
    limiter = LoginRateLimiter()
    working_url = get_settings().REDIS_URL
    for url, expected in [("redis://127.0.0.1:1/15", [True] * 3), (working_url, [True] * 2 + [False])]:
        monkeypatch.setenv("REDIS_URL", url)
        get_settings.cache_clear()
        get_redis.cache_clear()
        assert _fail(limiter, "1.1.1.1", 3) == expected


def test_both_limits_apply_without_redis(redis_down):
    limiter = LoginRateLimiter()

    assert _fail(limiter, "1.1.1.1", 6) == [True] * 5 + [False]
    assert sum(_fail(limiter, f"2.2.2.{i}")[0] for i in range(20)) == 15


def test_only_the_test_redis_database_can_be_erased():
    with pytest.raises(RuntimeError, match="Refusing"):
        erase_redis("redis://127.0.0.1:6379/0")
