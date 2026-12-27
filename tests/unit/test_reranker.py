"""Reranking search results, with a fake model so that nothing is downloaded."""

import pytest

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import EMBEDDING_DIMENSIONS
from app.integrations import reranker
from app.repositories import documents as document_repo
from app.repositories import users as user_repo
from app.services import documents as document_service


class FakeModel:
    """Prefers the text with the highest number at its end."""

    def __init__(self):
        self.calls: list[int] = []

    def predict(self, pairs, batch_size, show_progress_bar):
        self.calls.append(len(pairs))
        return [int(text.split()[-1]) for _, text in pairs]


@pytest.fixture()
def model(isolated_db, monkeypatch):
    monkeypatch.setenv("RERANK_ENABLED", "true")
    get_settings.cache_clear()
    fake = FakeModel()
    monkeypatch.setattr(reranker, "_get_model", lambda: fake)
    return fake


@pytest.fixture()
def search(db, monkeypatch):
    """Search 60 chunks called "chunk 0" to "chunk 59", which the first search ranks in order."""
    near = [1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 1)
    monkeypatch.setattr(document_service, "embed_texts", lambda texts: [near])
    user = user_repo.add(db, "r@example.com", hash_password("Password1"))
    db.flush()
    document = document_repo.add(db, user.id, filename="a.pdf", file_path="1/a.pdf", file_size=1)
    db.flush()
    for i in range(60):
        vector = [1.0, i / 100] + [0.0] * (EMBEDDING_DIMENSIONS - 2)
        document_repo.add_chunk(
            db, document, page=i + 1, chunk_index=0, text=f"chunk {i}", embedding=vector
        )
    db.commit()

    def run(**options) -> list[str]:
        found = document_service.search_chunks(db, user.id, "question", **options)
        return [chunk["text"] for chunk in found]

    return run


FIRST_ORDER = [f"chunk {i}" for i in range(8)]


def test_the_best_of_40_candidates_come_first(search, model):
    assert search() == [f"chunk {i}" for i in range(39, 31, -1)]
    assert model.calls == [40]


def test_a_larger_limit_is_respected(search, model):
    assert len(search(limit=50)) == 50


def test_the_order_improves_even_when_every_match_is_returned(search, model):
    assert search(limit=60) == [f"chunk {i}" for i in range(59, -1, -1)]


def test_it_can_be_turned_off(search, model, monkeypatch):
    monkeypatch.setenv("RERANK_ENABLED", "false")
    get_settings.cache_clear()

    assert search() == FIRST_ORDER
    assert model.calls == []


def test_a_failing_model_keeps_the_first_order(search, model, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("out of memory")

    monkeypatch.setattr(model, "predict", fail)

    assert search() == FIRST_ORDER


def test_a_missing_model_is_tried_once_and_search_still_works(search, monkeypatch):
    attempts = []

    def fail(*args, **kwargs):
        attempts.append(1)
        raise OSError("no internet connection")

    monkeypatch.setenv("RERANK_ENABLED", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(reranker, "CrossEncoder", fail)
    reranker._get_model.cache_clear()
    try:
        assert search() == FIRST_ORDER
        assert search() == FIRST_ORDER
    finally:
        reranker._get_model.cache_clear()
    assert len(attempts) == 1
