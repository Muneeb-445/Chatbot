"""Process all stored PDFs again, after a change to extraction, cleaning or chunking.

Back up the database first (see README.md). Run from backend/:
    python -m scripts.reprocess_documents

A document that fails keeps its old chunks. Running the script twice is harmless.
"""

import sys
import time

from app.db import session as db_session
from app.services import documents as document_service


def reprocess_all() -> int:
    """Return the number of documents that failed."""
    with db_session.SessionLocal() as db:
        document_ids = document_service.list_ready_document_ids(db)

    failed = 0
    for document_id in document_ids:
        started = time.perf_counter()
        try:
            old, new = document_service.reprocess_document(document_id)
        except Exception as exc:
            failed += 1
            print(f"Document {document_id}: FAILED, old chunks kept ({type(exc).__name__}: {exc})")
            continue
        seconds = time.perf_counter() - started
        print(f"Document {document_id}: {old} -> {new} chunks in {seconds:.0f} s")
    print(f"Done: {len(document_ids) - failed} of {len(document_ids)} documents")
    return failed


if __name__ == "__main__":
    sys.exit(1 if reprocess_all() else 0)
