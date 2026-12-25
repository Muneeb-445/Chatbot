from app.core.config import PROJECT_ROOT, get_settings


def test_relative_paths_are_resolved_from_project_root(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./data/chatbot.db")
    monkeypatch.setenv("CHROMA_PATH", "./data/chroma")
    monkeypatch.setenv("UPLOAD_DIR", "./data/uploads")
    get_settings.cache_clear()

    settings = get_settings()

    assert settings.DATABASE_URL == f"sqlite:///{(PROJECT_ROOT / 'data' / 'chatbot.db').resolve().as_posix()}"
    assert settings.CHROMA_PATH == str((PROJECT_ROOT / "data" / "chroma").resolve())
    assert settings.UPLOAD_DIR == str((PROJECT_ROOT / "data" / "uploads").resolve())

    get_settings.cache_clear()
