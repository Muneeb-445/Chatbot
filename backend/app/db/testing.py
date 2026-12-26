"""Throwaway PostgreSQL and Redis databases for the tests and the evaluation script."""

from redis import Redis
from sqlalchemy import create_engine, make_url, text

from app.core.config import get_settings

TEST_DATABASE = "chatbot_test"
TEST_REDIS_DB = 15


def get_test_database_url() -> str:
    """Return the test database URL on the configured PostgreSQL server."""
    url = make_url(get_settings().DATABASE_URL).set(database=TEST_DATABASE)
    return url.render_as_string(hide_password=False)


def erase_database(database_url: str) -> None:
    """Drop everything in a test database. Refuses to touch any other database."""
    if not (make_url(database_url).database or "").endswith("_test"):
        raise RuntimeError("Refusing to erase a database whose name does not end in _test.")
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("SET lock_timeout = '10s'"))
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()


def get_test_redis_url() -> str:
    """Return the test database URL on the configured Redis server."""
    url = make_url(get_settings().REDIS_URL).set(database=str(TEST_REDIS_DB))
    return url.render_as_string(hide_password=False)


def erase_redis(redis_url: str) -> None:
    """Clear the test Redis database. Refuses to touch any other database."""
    if make_url(redis_url).database != str(TEST_REDIS_DB):
        raise RuntimeError(f"Refusing to erase a Redis database other than {TEST_REDIS_DB}.")
    with Redis.from_url(redis_url, socket_connect_timeout=2) as client:
        client.flushdb()
