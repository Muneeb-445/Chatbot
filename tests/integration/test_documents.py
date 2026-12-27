"""Stage 5 tests: PDF upload, RAG citations, validation, and prompt-injection defense."""

import io

from fastapi.testclient import TestClient
from helpers import make_scan, make_simple_pdf
from pypdf import PdfReader, PdfWriter

from app.ai.tools.document_tools import DOCUMENT_TOOL_SCHEMAS


def test_document_tool_schemas_allow_null_document_id():
    for tool in DOCUMENT_TOOL_SCHEMAS:
        document_id_schema = tool["function"]["parameters"]["properties"]["document_id"]
        assert document_id_schema["type"] == ["integer", "null"]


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
    pdf_bytes = make_simple_pdf("The company vacation policy allows 20 paid days per year.")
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


def test_password_protected_and_scanned_pdfs(client: TestClient, monkeypatch):
    user = client.post("/api/auth/register", json={"email": "d@example.com", "password": "Password1"}).json()
    headers = {"Authorization": f"Bearer {user['access_token']}"}

    def upload(content: bytes):
        return client.post(
            "/api/documents",
            files={"file": ("a.pdf", content, "application/pdf")},
            headers=headers,
        )

    def status(content: bytes) -> tuple[str, str]:
        document = client.get(f"/api/documents/{upload(content).json()['id']}", headers=headers).json()
        return document["status"], document["error_message"]

    writer = PdfWriter(clone_from=io.BytesIO(make_simple_pdf("Our refund policy lasts 30 days.")))
    writer.encrypt("secret", algorithm="AES-256")
    locked = io.BytesIO()
    writer.write(locked)
    refused = upload(locked.getvalue())
    assert refused.status_code == 400
    assert "password" in refused.json()["detail"]

    # One normal page and two scans, of which only the first can be read
    results = iter(["Scanned contract about delivery.", ""])
    monkeypatch.setattr("app.integrations.ocr.read_text", lambda image: next(results, ""))
    mixed = PdfWriter(clone_from=io.BytesIO(make_simple_pdf("Our refund policy lasts 30 days.")))
    mixed.append(PdfReader(io.BytesIO(make_scan("x", pages=2))))
    out = io.BytesIO()
    mixed.write(out)
    assert status(out.getvalue()) == ("ready", "1 of 3 pages could not be read (scanned): 3")

    # Only scans, none readable
    assert status(make_scan("x"))[0] == "failed"
