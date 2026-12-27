"""pgvector queries: order, scores, user isolation, and cascades."""

import pytest
from sqlalchemy import func, select

from app.core.security import hash_password
from app.db.base import EMBEDDING_DIMENSIONS
from app.db.models import DocumentChunk
from app.db.testing import erase_database
from app.repositories import documents as document_repo
from app.repositories import notes as note_repo
from app.repositories import users as user_repo
from app.services import auth as auth_service
from app.services import documents as document_service
from app.services import notes as note_service


def _vector(x: float, y: float) -> list[float]:
    return [x, y] + [0.0] * (EMBEDDING_DIMENSIONS - 2)


@pytest.fixture()
def users(db):
    created = [user_repo.add(db, f"v{i}@example.com", hash_password("Password1")) for i in (1, 2)]
    db.commit()
    return created


@pytest.fixture()
def document(db, users):
    """A two-page document of the first user, with one chunk per page."""
    doc = document_repo.add(db, users[0].id, filename="a.pdf", file_path="1/a.pdf", file_size=1)
    db.flush()
    for page, vector in [(2, _vector(0, 1)), (1, _vector(1, 0))]:
        document_repo.add_chunk(
            db, doc, page=page, chunk_index=0, text=f"page {page}", embedding=vector
        )
    db.commit()
    return doc


@pytest.fixture()
def fake_embeddings(monkeypatch):
    """Embed every query as the same vector, close to page 1."""
    monkeypatch.setattr(document_service, "embed_texts", lambda texts: [_vector(0.6, 0.0)])


def test_notes_are_ordered_by_similarity_and_scoped_to_the_user(db, users):
    for user, title, vector in [
        (users[0], "far", _vector(0, 1)),
        (users[0], "near", _vector(1, 0.1)),
        (users[1], "other user's exact match", _vector(1, 0)),
    ]:
        note = note_repo.add(db, user.id, title=title, body="", tags="")
        note.embedding = vector
    db.commit()

    matches = note_repo.search(db, users[0].id, _vector(1, 0), limit=10)

    assert [note.title for note, _ in matches] == ["near", "far"]
    assert matches[1][1] == pytest.approx(1.0)


def test_editing_a_note_updates_its_embedding(db, users):
    note = note_service.create_note(db, users[0].id, title="Groceries", body="milk and eggs")
    before = list(note.embedding)

    note_service.update_note(db, users[0].id, note.id, body="cloud hosting budget")

    assert list(note.embedding) != before


def test_chunk_search_drops_weak_matches_and_other_users(db, users, document, fake_embeddings):
    found = document_service.search_chunks(db, users[0].id, "anything")

    assert [(c["filename"], c["page"], c["score"]) for c in found] == [("a.pdf", 1, 1.0)]
    assert document_service.search_chunks(db, users[0].id, "anything", document.id + 1) == []
    assert document_service.search_chunks(db, users[1].id, "anything", document.id) == []


@pytest.fixture()
def add_chunks(db, document):
    """Add chunks that vector search ranks last or drops, so only their words can match."""

    def add(*texts: str, is_reference: bool = False) -> None:
        first_page = db.scalar(select(func.max(DocumentChunk.page))) + 1
        for page, text in enumerate(texts, start=first_page):
            document_repo.add_chunk(
                db,
                document,
                page=page,
                chunk_index=0,
                text=text,
                embedding=_vector(0, 1),
                is_reference=is_reference,
            )
        db.commit()

    return add


def _search(db, user, query, **options) -> list[str]:
    return [c["text"] for c in document_service.search_chunks(db, user.id, query, **options)]


def test_words_find_a_chunk_that_vector_search_drops(db, users, add_chunks, fake_embeddings):
    add_chunks("Invoice INV-2041 was paid.", "Invoice INV-2042 is overdue.")

    assert _search(db, users[0], "What about INV-2042?")[0] == "Invoice INV-2042 is overdue."
    assert _search(db, users[1], "What about INV-2042?") == []


def test_both_searches_share_the_results_without_duplicates(
    db, users, document, add_chunks, fake_embeddings
):
    add_chunks("zebra zebra", "zebra stripes and a long tail")

    # "page 1" matches by its words and by its vector
    found = _search(db, users[0], "zebra page 1")

    assert sorted(found) == sorted({"zebra zebra", "zebra stripes and a long tail", "page 1", "page 2"})
    assert _search(db, users[0], "zebra", limit=2) == ["zebra zebra", "page 1"]


def test_a_rare_word_counts_more_than_a_common_one(db, users, add_chunks, fake_embeddings):
    add_chunks(*[f"soil soil soil report {i}" for i in range(20)], "one zebra")

    found = _search(db, users[0], "soil zebra", limit=30)

    assert found[0] == "one zebra"
    # Sharing only the common word is not enough
    assert not any("soil" in text for text in found)


def test_references_are_searched_only_when_asked_for(db, users, add_chunks, fake_embeddings):
    add_chunks("Zebra, A. (2020). Stripes.", is_reference=True)

    assert _search(db, users[0], "zebra") == ["page 1"]
    assert "Zebra, A. (2020). Stripes." in _search(db, users[0], "zebra", include_references=True)


@pytest.mark.parametrize("query", ["?!", "the of and", "' OR 1=1 --", "a & b | !c:*", "%_\\", "کیا ہے"])
def test_unusual_questions_do_not_fail(db, users, document, fake_embeddings, query):
    assert _search(db, users[0], query)[0].startswith("page")


def test_summary_is_in_reading_order(db, users, document):
    summary, count = document_service.summarize_documents(db, users[0].id)

    assert count == 2
    assert summary.endswith("- [a.pdf, p. 1] page 1\n- [a.pdf, p. 2] page 2")
    assert document_service.summarize_documents(db, users[1].id) == ("", 0)


def test_summary_of_a_long_document_is_short_and_covers_all_of_it(db, users, document):
    for page in range(3, 501):
        document_repo.add_chunk(
            db, document, page=page, chunk_index=0, text="word " * 200, embedding=_vector(1, 0)
        )
    db.commit()

    summary, count = document_service.summarize_documents(db, users[0].id)

    excerpts = summary.splitlines()[1:]
    assert count == 500
    assert len(excerpts) == document_service.MAX_SUMMARY_EXCERPTS
    assert "p. 1]" in excerpts[0] and "p. 484]" in excerpts[-1]
    assert excerpts[-1].endswith("... (cut)")
    assert len(summary) < 11_000


@pytest.mark.parametrize("target", ["document", "account"])
def test_chunks_are_removed_with_their_document_or_owner(db, users, document, target):
    if target == "document":
        document_service.delete_document(db, users[0].id, document.id)
    else:
        auth_service.delete_account(db, users[0], "Password1")

    assert db.scalar(select(func.count()).select_from(DocumentChunk)) == 0


def test_only_test_databases_can_be_erased():
    with pytest.raises(RuntimeError, match="_test"):
        erase_database("postgresql+psycopg://user:pw@127.0.0.1:1/chatbot")
