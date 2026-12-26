# Redis Rate Limiting Plan

Fix three rate limiting problems: counters that are not shared between application instances, a sign-in limit that can be bypassed, and a setting that has no effect.

**Status:** implemented (2026-12-26).

## The problems

### Problem 1: every instance has its own counters

`backend/app/core/rate_limit.py` keeps its counters in Python dictionaries. Each process has its own copy, so the real limit grows with the number of instances:

| Limit | Intended | With 3 instances |
|---|---|---|
| Chat messages per user | 30 per minute | 90 per minute |
| Failed sign-ins per email and IP | 5 per 15 minutes | 15 per 15 minutes |

This was reproduced with three processes, each allowing 30 chat requests for the same user. The counters are also lost whenever the application restarts.

**Solution:** keep the counters in Redis, shared by all instances.

### Problem 2: the sign-in limit can be bypassed (security)

Failed sign-ins are counted per email and IP address. `_client_ip` in `backend/app/api/routers/auth.py` takes the IP from the `X-Forwarded-For` header, which anyone can set to any value. Sending a new fake IP every 5 attempts allows unlimited password guesses.

This happens even with one instance, and Redis alone does not fix it.

**Solution, in two parts:**

1. Use the real connection address. Trust the header only when the request comes from our own proxy.
2. Add a second limit per email, whatever the IP, for attackers who really do have many IPs.

| Attack on one account, guesses per 15 minutes | Today | Part 1 only | Both parts |
|---|---|---|---|
| One computer sending fake IPs | Unlimited | 5 | 5 |
| 1,000 computers with real IPs | Unlimited | 5,000 | 20 |

### Problem 3: `CHAT_RATE_LIMIT_PER_MIN` has no effect

The setting exists in `backend/app/core/config.py`, but `rate_limit.py` uses a hardcoded 30. Changing the value in `.env` does nothing and gives no error.

**Solution:** make the chat limiter read the setting.

## Target setup

```text
App instance 1 ─┐
App instance 2 ─┼──> Redis (localhost:6379) ──> shared counters
App instance 3 ─┘
```

## Decisions

| Topic | Decision |
|---|---|
| Server | Redis 8 in Docker, in the existing `docker-compose.yml` |
| Port | `127.0.0.1:6379`, reachable only from this computer |
| Chat limit | `CHAT_RATE_LIMIT_PER_MIN` messages per minute per user, 30 by default |
| Sign-in limit per email and IP | 5 failures per 15 minutes, as today |
| Sign-in limit per email | New: 20 failures per 15 minutes, from any IP |
| Why 20 and not 5 | With 5, anyone could lock a user out by entering 5 wrong passwords. With 20, it takes at least 4 different IPs |
| After a successful sign-in | Clear the email and IP counter only. The email counter expires by itself, so a user signing in does not give an attacker new attempts |
| Client IP | `request.client.host`. Uvicorn handles trusted proxies through `--forwarded-allow-ips` |
| Method | Sliding window, as today, using a Redis sorted set per counter |
| Persistence | None. Counters are short-lived, so losing them when Redis restarts is acceptable |
| Redis unavailable, chat | Allow the message and log a warning |
| Redis unavailable, sign-in | Fall back to in-memory limits, so sign-in is never unprotected |

Out of scope: other uses of Redis, such as caching or background jobs.

## Step 1: Use the real connection address

This comes first because it is a small security fix that does not need Redis.

- [x] Change `_client_ip` in `api/routers/auth.py` to return only `request.client.host`, and stop reading `X-Forwarded-For` there.
- [x] Add a test: changing `X-Forwarded-For` on every request must still be blocked after 5 failures.
- [x] Document deployment behind a proxy in `README.md`: start Uvicorn with `--forwarded-allow-ips` set to the proxy's address. Never use `"*"` when the application can be reached directly.

**Done when:** fake headers no longer give extra attempts.

## Step 2: Start Redis in Docker

- [x] Add a `redis` service to `docker-compose.yml`:
  - image `redis:8-alpine`
  - port `127.0.0.1:6379:6379`
  - a health check using `redis-cli ping`
- [x] Start it with `docker compose up -d --wait`.

**Done when:** both containers are healthy and `docker compose exec redis redis-cli ping` answers `PONG`.

## Step 3: Connect the application

- [x] Add the `redis` package to `requirements.txt`.
- [x] Add a `REDIS_URL` setting to `core/config.py`, with the default `redis://127.0.0.1:6379/0`.
- [x] Add `core/redis_client.py`, which creates one shared client with short timeouts (about half a second), so a Redis problem never makes requests hang.

**Done when:** the application can read and write a test key.

## Step 4: Move the limiters to Redis

- [x] Rewrite `UserRateLimiter` and `LoginRateLimiter` in `core/rate_limit.py`, keeping the services almost unchanged.
- [x] For chat, check the limit and add the request in one atomic Lua script. Otherwise two instances could both read 29 and both allow a request.
- [x] Read the chat limit from `CHAT_RATE_LIMIT_PER_MIN`, and reject values below 1 at startup.
- [x] For sign-in, count each attempt before checking the password, in one atomic step, and take it back when the password is correct. Counting only afterwards lets simultaneous guesses exceed the limit.
- [x] Count each sign-in attempt twice: per email and IP, and per email. Block when either limit is reached, with the same error message for both.
- [x] Use the Redis server's clock inside the scripts, so differences between computers do not matter.
- [x] Set an expiry on every key (60 seconds for chat, 15 minutes for sign-in), so old counters delete themselves.
- [x] Use clear key names, with hashes so that no email addresses are stored in Redis:
  - `ratelimit:chat:<user id>`
  - `ratelimit:login:ip:<hash of email and IP>`
  - `ratelimit:login:email:<hash of email>`

**Done when:** the limits work with one instance, including the new email limit and a changed `CHAT_RATE_LIMIT_PER_MIN`.

## Step 5: Handle Redis being unavailable

- [x] Chat: allow the message and log a warning.
- [x] Sign-in: use in-memory limits as a fallback, for both counters, and log a warning.

**Done when:** the application still works after `docker compose stop redis`, and returns to shared limits once Redis is running again.

## Step 6: Test

- [x] Run the tests against a separate Redis database number, cleared before each test, so development counters are not touched.
- [x] Update `tests/conftest.py`, which currently clears the in-memory dictionaries directly.
- [x] Add tests for the shared counters:
  - two limiter objects sharing one limit
  - many simultaneous requests never exceeding the limit
  - requests being allowed again after the window passes
  - one user's limit not affecting another user
  - behaviour when Redis is unavailable
- [x] Add tests for the sign-in limits:
  - 20 failures from different IPs block the email
  - one IP is still blocked after 5 failures
  - 5 failures from one IP do not block the user on another IP
  - a successful sign-in does not clear the email counter
- [x] Add a test that `CHAT_RATE_LIMIT_PER_MIN` changes the chat limit.
- [x] Start the application with several workers and confirm that a user gets 30 messages in total, not 30 per worker.

**Done when:** all tests pass and the multi-worker check allows exactly 30.

## Step 7: Update the documentation

- [x] `README.md`: Redis setup, `REDIS_URL`, `CHAT_RATE_LIMIT_PER_MIN`, and troubleshooting.
- [x] `CLAUDE.md`: structure, commands, and where the counters are stored.

## Risks

| Risk | Protection |
|---|---|
| Redis stops working | Short timeouts plus the fallbacks in step 5 |
| Two instances allowing the same last request | Atomic Lua script |
| Old counters filling up memory | Every key expires |
| Redis exposed to the network | Port bound to `127.0.0.1`. Add a password before deploying to a server |
| Someone locking a user out on purpose through the email limit | Limit of 20 instead of 5, and the lock ends after 15 minutes |
| Behind a proxy without `--forwarded-allow-ips`, all visitors share the proxy's IP | Documented in step 1. Check it when deploying |

## Order of work

Work on a new branch and commit after each step. Steps 4 and 5 belong in one commit, so the application never depends on Redis without a fallback.
