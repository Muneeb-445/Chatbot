"""Stage 5 tests: PDF upload, RAG citations, validation, and prompt-injection defense."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import create_app
from app.security import login_rate_limiter
from app.tools.document_tools import DOCUMENT_TOOL_SCHEMAS


def test_document_tool_schemas_allow_null_document_id():
    for tool in DOCUMENT_TOOL_SCHEMAS:
        document_id_schema = tool["function"]["parameters"]["properties"]["document_id"]
        assert document_id_schema["type"] == ["integer", "null"]


def _make_simple_pdf(text: str) -> bytes:
    """Create a minimal valid 1-page PDF containing the given ASCII text."""
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_data = f"BT\n/F1 12 Tf\n72 720 Td\n({safe}) Tj\nET\n".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
            + stream_data
            + b"endstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(out)


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_docs.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-12345")

    get_settings.cache_clear()
    login_rate_limiter._attempts.clear()

    import app.database as db_mod
    from sqlalchemy.orm import sessionmaker

    db_mod.engine = db_mod._make_engine(f"sqlite:///{db_file.as_posix()}")
    db_mod.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_mod.engine)
    init_db()

    app = create_app()
    with TestClient(app) as tc:
        yield tc

    get_settings.cache_clear()


def test_pdf_upload_validation_and_cited_answer(client: TestClient):
    u1 = client.post("/api/auth/register", json={"email": "doc1@example.com", "password": "Password1"}).json()
    u2 = client.post("/api/auth/register", json={"email": "doc2@example.com", "password": "Password1"}).json()
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}
    h2 = {"Authorization": f"Bearer {u2['access_token']}"}

    # Reject non-PDF
    bad_ext = client.post(
        "/api/documents",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers=h1,
    )
    assert bad_ext.status_code == 400

    # Reject fake PDF
    bad_magic = client.post(
        "/api/documents",
        files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
        headers=h1,
    )
    assert bad_magic.status_code == 400

    # Upload valid PDF
    pdf_bytes = _make_simple_pdf("The company vacation policy allows 20 paid days per year.")
    up = client.post(
        "/api/documents",
        files={"file": ("handbook.pdf", pdf_bytes, "application/pdf")},
        headers=h1,
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # TestClient runs BackgroundTasks synchronously before returning
    doc = client.get(f"/api/documents/{doc_id}", headers=h1).json()
    assert doc["status"] == "ready"
    assert doc["page_count"] == 1

    # Ask a question about the document -> cited answer
    with client.stream(
        "POST",
        "/api/chat",
        json={"message": "What does the document say about vacation policy?"},
        headers=h1,
    ) as res:
        body = "".join(res.iter_text())
    assert "handbook.pdf" in body
    assert '"page": 1' in body

    # User 2 cannot access User 1's document or its vectors
    assert client.get(f"/api/documents/{doc_id}", headers=h2).status_code == 404
    with client.stream(
        "POST",
        "/api/chat",
        json={"message": "What does the document say about vacation policy?"},
        headers=h2,
    ) as res2:
        body2 = "".join(res2.iter_text())
    assert "couldn't" in body2
    assert "documents" in body2

    # Reject oversized file (> 20 MB)
    oversized = b"%PDF-1.4\n" + (b"0" * (21 * 1024 * 1024))
    big_res = client.post(
        "/api/documents",
        files={"file": ("huge.pdf", oversized, "application/pdf")},
        headers=h1,
    )
    assert big_res.status_code == 413
