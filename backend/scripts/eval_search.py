"""Measure how well document search answers real questions about real PDFs.

Run from backend/:
    python -m scripts.eval_search

Processes the PDFs named in data/search_questions.json with the current pipeline and
searches them. Uses the chatbot_test database, which is erased first. The stored PDFs
and the real database are not changed.

Each question has the PDF's path inside UPLOAD_DIR, the pages with the answer, and a
short phrase copied from the answer.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings
from app.db import session as db_session
from app.db.migrate import init_db
from app.db.testing import erase_database, get_test_database_url
from app.services import auth as auth_service
from app.services import documents as document_service

QUESTIONS_FILE = BACKEND_DIR / "data" / "search_questions.json"
RESULT_LIMIT = document_service.SEARCH_RESULT_LIMIT


def _normalize(text: str) -> str:
    """Keep letters and digits only, so spacing and punctuation do not matter."""
    return re.sub(r"[\W_]+", "", text.lower())


def _ingest(files: set[str], upload_dir: Path) -> tuple[int, dict[int, str]]:
    """Process the PDFs for a new user. Returns the user ID and document ID -> file."""
    with db_session.SessionLocal() as db:
        user, _ = auth_service.register(db, "eval@example.com", "EvalPassword1")
        documents: dict[int, str] = {}
        for file in sorted(files):
            started = time.perf_counter()
            path = upload_dir / file
            document = document_service.upload_document(db, user.id, path.name, path.read_bytes())
            document_service.process_document(document.id)
            db.refresh(document)
            if document.status != "ready":
                raise RuntimeError(f"{file}: {document.status} {document.error_message}")
            documents[document.id] = file
            seconds = time.perf_counter() - started
            print(f"Processed {document.page_count} pages in {seconds:.0f} s: {path.name}")
        return user.id, documents


def run_eval() -> int:
    if not QUESTIONS_FILE.exists():
        print(f"Question file not found: {QUESTIONS_FILE}")
        return 1
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    upload_dir = Path(get_settings().UPLOAD_DIR)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        database_url = get_test_database_url()
        os.environ["DATABASE_URL"] = database_url
        os.environ["UPLOAD_DIR"] = tmp
        get_settings.cache_clear()
        erase_database(database_url)
        db_session.bind_database(database_url)
        init_db()

        user_id, documents = _ingest({q["file"] for q in questions}, upload_dir)

        first = page_found = answer_found = characters = 0
        print("\nPage = rank of the right page, Answer = answer text is in the results")
        for q in questions:
            with db_session.SessionLocal() as db:
                results = document_service.search_chunks(
                    db, user_id, q["question"], limit=RESULT_LIMIT
                )
            rank = next(
                (
                    i
                    for i, r in enumerate(results, start=1)
                    if documents[r["document_id"]] == q["file"] and r["page"] in q["pages"]
                ),
                None,
            )
            answered = any(
                documents[r["document_id"]] == q["file"]
                and _normalize(q["answer"]) in _normalize(r["text"])
                for r in results
            )
            first += rank == 1
            page_found += rank is not None
            answer_found += answered
            characters += sum(len(r["text"]) for r in results)
            print(f"  Page {rank or '-'}  Answer {'yes' if answered else 'no ':3}  {q['question']}")

    total = len(questions)
    print(f"\nRight page first:       {first}/{total}")
    print(f"Right page in top {RESULT_LIMIT}:    {page_found}/{total}")
    print(f"Answer text in top {RESULT_LIMIT}:   {answer_found}/{total}")
    print(f"Text given to the chat: {characters // total} characters per question")
    return 0


if __name__ == "__main__":
    sys.exit(run_eval())
