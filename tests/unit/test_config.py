import pytest
from pydantic import ValidationError

from app.core.config import PROJECT_ROOT, Settings


def test_relative_upload_dir_is_resolved_from_project_root(monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", "./data/uploads")

    assert Settings().UPLOAD_DIR == str((PROJECT_ROOT / "data" / "uploads").resolve())


@pytest.mark.parametrize(
    ("value", "expected"),
    [("", ""), (" ", ""), ("logs/a.log", str((PROJECT_ROOT / "logs" / "a.log").resolve()))],
)
def test_log_file_can_be_turned_off_or_relative(monkeypatch, value, expected):
    monkeypatch.setenv("LOG_FILE", value)

    assert Settings().LOG_FILE == expected


@pytest.mark.parametrize(
    ("value", "mode"), [("mock", "mock"), ("live", "live"), ("groq", "live"), (" Groq ", "live")]
)
def test_the_older_name_of_live_mode_still_works(monkeypatch, value, mode):
    monkeypatch.setenv("LLM_MODE", value)

    assert Settings().LLM_MODE == mode


@pytest.mark.parametrize("url", ["", "mysql://user:hunter2@localhost/db"])
def test_database_url_must_be_postgres_and_is_not_leaked(monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)

    with pytest.raises(ValidationError, match="DATABASE_URL must be set") as error:
        Settings()
    assert "hunter2" not in str(error.value)
