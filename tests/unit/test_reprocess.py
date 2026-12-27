"""Processing stored documents again must never lose the old chunks on failure."""

import pytest
from helpers import make_simple_pdf
from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import Document, DocumentChunk
from app.integrations import file_storage
from app.repositories import users as user_repo
from app.services import documents as document_service
from scripts.reprocess_documents import reprocess_all


@pytest.fixture()
def documents(db):
    """Two processed documents whose chunks were replaced by an "old" one."""
    user = user_repo.add(db, "r@example.com", hash_password("Password1"))
    db.commit()
    ids = []
    for name in ("one", "two"):
        content = make_simple_pdf(f"Text of document {name}.")
        document = document_service.upload_document(db, user.id, f"{name}.pdf", content)
        document_service.process_document(document.id)
        ids.append(document.id)
    for chunk in db.scalars(select(DocumentChunk)):
        chunk.text = "old"
    db.commit()
    return ids


def _texts(db) -> list[str]:
    db.expire_all()
    return list(db.scalars(select(DocumentChunk.text).order_by(DocumentChunk.document_id)))


def test_chunks_are_replaced(db, documents):
    assert reprocess_all() == 0

    assert _texts(db) == ["Text of document one.", "Text of document two."]


def test_a_failing_document_keeps_its_chunks_and_does_not_stop_the_others(db, documents, capsys):
    file_storage.delete(db.get(Document, documents[0]).file_path)

    assert reprocess_all() == 1

    assert _texts(db) == ["old", "Text of document two."]
    assert db.get(Document, documents[0]).status == "ready"
    assert f"Document {documents[0]}: FAILED" in capsys.readouterr().out


def test_failure_while_storing_keeps_the_old_chunks(db, documents, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("database error")

    monkeypatch.setattr(document_service.document_repo, "add_chunk", fail)

    assert reprocess_all() == 2
    assert _texts(db) == ["old", "old"]
