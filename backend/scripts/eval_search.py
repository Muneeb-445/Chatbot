"""Measure how well document search answers real questions about real PDFs.

Run from backend/:
    python -m scripts.eval_search

Processes the PDFs named in data/search_questions.json with the current pipeline and
searches them. Uses the chatbot_test database, which is erased first. The stored PDFs
and the real database are not changed.

Each question has the PDF's path inside UPLOAD_DIR, the pages with the answer, a short
phrase copied from the answer (or a list, when several places answer it), and a group:
    old   questions used to tune the search
    new   questions kept for the final check; do not tune on them
    none  questions that no PDF answers (question and group only)
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, get_settings
from app.db import session as db_session
from app.db.migrate import init_db
from app.db.testing import erase_database, get_test_database_url
from app.repositories import documents as document_repo
from app.services import auth as auth_service
from app.services import documents as document_service

QUESTIONS_FILE = BACKEND_DIR / "data" / "search_questions.json"
RESULT_LIMIT = document_service.SEARCH_RESULT_LIMIT
DEEP_LIMIT = 30  # shows answers that are found but ranked too low
RANKS = (1, 3, 5, 8, DEEP_LIMIT)


def _normalize(text: str) -> str:
    """Keep letters and digits only, so spacing and punctuation do not matter."""
    return re.sub(r"[\W_]+", "", text.lower())


def _has_answer(text: str, answers: list[str]) -> bool:
    return any(answer in text for answer in answers)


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

        user_id, documents = _ingest({q["file"] for q in questions if "file" in q}, upload_dir)

        with db_session.SessionLocal() as db:
            stored = [
                (documents[chunk.document_id], _normalize(chunk.text))
                for chunk, _ in document_repo.list_chunks(db, user_id)
            ]
            document_service.search_chunks(db, user_id, "warm up")  # not timed

            for group in ("old", "new"):
                group_questions = [q for q in questions if q.get("group", "old") == group]
                if group_questions:
                    _score_group(db, user_id, group, group_questions, documents, stored)
            _score_unanswerable(db, user_id, [q for q in questions if q.get("group") == "none"])
    return 0


def _score_group(
    db: Session,
    user_id: int,
    group: str,
    questions: list[dict],
    documents: dict[int, str],
    stored: list[tuple[str, str]],
) -> None:
    """Print the rank of the answer for each question, then the totals."""
    print(f"\n=== {group}: {len(questions)} questions ===")
    print(f"Rank of the first result with the right page / the answer text (top {DEEP_LIMIT})")
    page_ranks: list[int | None] = []
    answer_ranks: list[int | None] = []
    characters = 0
    seconds = 0.0
    for q in questions:
        phrases = [q["answer"]] if isinstance(q["answer"], str) else q["answer"]
        answers = [_normalize(phrase) for phrase in phrases]
        started = time.perf_counter()
        results = document_service.search_chunks(db, user_id, q["question"], limit=DEEP_LIMIT)
        seconds += time.perf_counter() - started
        same_file = [
            (rank, r) for rank, r in enumerate(results, 1) if documents[r["document_id"]] == q["file"]
        ]
        page_rank = next((rank for rank, r in same_file if r["page"] in q["pages"]), None)
        answer_rank = next(
            (rank for rank, r in same_file if _has_answer(_normalize(r["text"]), answers)), None
        )
        page_ranks.append(page_rank)
        answer_ranks.append(answer_rank)
        characters += sum(len(r["text"]) for r in results[:RESULT_LIMIT])
        # Without this, a wrong phrase in the question file looks like a search failure
        missing = not any(file == q["file"] and _has_answer(text, answers) for file, text in stored)
        note = "  (answer text is in no chunk)" if missing else ""
        print(f"  Page {page_rank or '-':>2}  Answer {answer_rank or '-':>2}  {q['question']}{note}")

    print("\n" + " " * 14 + "".join(f"top {k:<5}" for k in RANKS))
    for label, ranks in (("Right page", page_ranks), ("Answer text", answer_ranks)):
        counts = [sum(rank is not None and rank <= k for rank in ranks) for k in RANKS]
        print(f"{label:<14}" + "".join(f"{count:<9}" for count in counts))
    print(f"Text given to the chat (top {RESULT_LIMIT}): {characters // len(questions)} characters")
    print(f"Search time: {seconds / len(questions) * 1000:.0f} ms per question")


def _score_unanswerable(db: Session, user_id: int, questions: list[dict]) -> None:
    """Print how many chunks are returned when no PDF has the answer. Fewer is better."""
    if not questions:
        return
    print(f"\n=== none: {len(questions)} questions without an answer ===")
    for q in questions:
        results = document_service.search_chunks(db, user_id, q["question"], limit=RESULT_LIMIT)
        best = max((r["score"] for r in results), default=0)
        print(f"  Results {len(results)}  Best score {best:.2f}  {q['question']}")


if __name__ == "__main__":
    sys.exit(run_eval())
