"""Throwaway database for the automated tests and the evaluation script."""

from sqlalchemy import create_engine, make_url, text

from app.core.config import get_settings

TEST_DATABASE = "chatbot_test"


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
