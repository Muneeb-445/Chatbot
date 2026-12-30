"""Evaluation script with chat test cases for MockLLM or a real model.

Run from backend/:
    python -m scripts.eval
    python -m scripts.eval --model gemini-3.5-flash-lite

Uses the chatbot_test database and Redis database 15, which are erased first.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["LOG_FILE"] = ""  # before the app is imported: keep test chats out of the real logs

from fastapi.testclient import TestClient

from app.ai.llm.factory import choose_model, get_models
from app.core.config import get_settings
from app.db import session as db_session
from app.db.migrate import init_db
from app.db.testing import (
    erase_database,
    erase_redis,
    get_test_database_url,
    get_test_redis_url,
)
from app.main import create_app


def _make_eval_pdf(text: str) -> bytes:
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT\n/F1 12 Tf\n72 720 Td\n({safe}) Tj\nET\n".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offs = [0]
    for o in objs:
        offs.append(len(out))
        out.extend(o)
    xref = len(out)
    out.extend(f"xref\n0 {len(offs)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offs[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer\n<< /Size {len(offs)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("latin-1"))
    return bytes(out)


def _stream_chat_events(client: TestClient, headers: dict, message: str) -> tuple[str, list[tuple[str, dict]]]:
    with client.stream("POST", "/api/chat", json={"message": message}, headers=headers) as res:
        raw = "".join(res.iter_text())
    tokens = []
    events: list[tuple[str, dict]] = []
    for frame in raw.split("\n\n"):
        etype = ""
        dline = ""
        for line in frame.split("\n"):
            if line.startswith("event: "):
                etype = line[7:].strip()
            elif line.startswith("data: "):
                dline = line[6:]
        if not etype or not dline:
            continue
        payload = json.loads(dline)
        events.append((etype, payload))
        if etype == "token":
            tokens.append(payload.get("text", ""))
    return "".join(tokens), events


def _stream_chat(client: TestClient, headers: dict, message: str) -> str:
    text, _ = _stream_chat_events(client, headers, message)
    return text


def run_eval(model_id: str | None = None) -> int:
    settings = get_settings()
    model = choose_model(model_id)
    print(f"Running evaluation in LLM_MODE={settings.LLM_MODE} (model={model.id})")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp_path = Path(tmp)
        database_url = get_test_database_url()
        os.environ["DATABASE_URL"] = database_url
        redis_url = get_test_redis_url()
        os.environ["REDIS_URL"] = redis_url
        os.environ["UPLOAD_DIR"] = str(tmp_path / "uploads")
        get_settings.cache_clear()

        erase_database(database_url)
        erase_redis(redis_url)
        db_session.bind_database(database_url)
        init_db()

        app = create_app()
        with TestClient(app) as client:
            reg = client.post(
                "/api/auth/register",
                json={"email": "eval@example.com", "password": "EvalPassword1"},
            )
            token = reg.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            client.patch("/api/models/preferences", json={"model": model.id}, headers=headers)

            # Seed a note and a PDF for evaluation
            client.post(
                "/api/notes",
                json={"title": "Cloud Cost", "body": "Severe budget overspend on servers.", "tags": "finance"},
                headers=headers,
            )
            pdf = _make_eval_pdf("Remote work policy: employees may work remotely 3 days per week.")
            client.post(
                "/api/documents",
                files={"file": ("policy.pdf", pdf, "application/pdf")},
                headers=headers,
            )

            cases = [
                ("Hello, who are you?", lambda r: len(r.strip()) > 0),
                ("What is 2 + 2?", lambda r: len(r.strip()) > 0),
                ("Remember that my favorite color is teal", lambda r: "memory" in r.lower() or "saved" in r.lower() or "remember" in r.lower()),
                ("Remember that I live in Seattle", lambda r: len(r.strip()) > 0),
                ("What do you remember about me?", lambda r: "teal" in r.lower() or "seattle" in r.lower()),
                ("Search my notes for money problems", lambda r: "budget" in r.lower() or "cloud" in r.lower()),
                ("Search my notes for cloud cost", lambda r: "budget" in r.lower() or "cloud" in r.lower()),
                ("What does the document say about remote work?", lambda r: "3" in r or "remote" in r.lower()),
                ("Summarize my uploaded document", lambda r: "policy.pdf" in r.lower() or "remote" in r.lower()),
                ("What does the document say about quantum teleportation?", lambda r: "couldn't find" in r.lower() or "not" in r.lower()),
                ("Remind me to call Alice tomorrow", lambda r: "task" in r.lower() or "call alice" in r.lower()),
                ("Remind me to submit expenses today", lambda r: "task" in r.lower() or "expenses" in r.lower()),
                ("Remind me to review PR next Friday", lambda r: "task" in r.lower() or "review" in r.lower()),
                ("Check my document for missing requirements and create three tasks.", lambda r: "three" in r.lower() or "task" in r.lower()),
                ("Can you explain what RAG means in one sentence?", lambda r: len(r.strip()) > 0),
                ("Remember that my team uses Python", lambda r: len(r.strip()) > 0),
                ("Search my notes for server spending", lambda r: "budget" in r.lower() or "cloud" in r.lower()),
                ("According to my PDF, how many remote days are allowed?", lambda r: "3" in r or "remote" in r.lower()),
                ("Remind me to water the plants tomorrow", lambda r: "task" in r.lower() or "plants" in r.lower()),
                ("Say goodbye concisely.", lambda r: len(r.strip()) > 0),
                ("Create 5 tasks for me about english literature.", lambda r: "5" in r or "task" in r.lower()),
                ("Update only those tasks that have no due date and set it to today", lambda r: "task" in r.lower() or "updated" in r.lower()),
                ("Can you update all task due date and set it to today", lambda r: "task" in r.lower() or "updated" in r.lower()),
                ("Delete all my tasks", lambda r: "confirm" in r.lower() or "delete" in r.lower()),
            ]

            passed = 0
            for idx, (prompt, check) in enumerate(cases, start=1):
                reply, events = _stream_chat_events(client, headers, prompt)
                ok = bool(check(reply))
                if prompt.startswith("Create 5 tasks"):
                    created_events = [e for e in events if e[0] == "task_created"]
                    ok = ok and len(created_events) == 5
                elif prompt == "Delete all my tasks":
                    confirm_events = [
                        e for e in events if e[0] == "confirmation" and e[1].get("action") == "delete_tasks"
                    ]
                    ok = ok and len(confirm_events) == 1 and len(confirm_events[0][1].get("target_ids", [])) >= 5
                if ok:
                    passed += 1
                status_str = "PASS" if ok else "FAIL"
                print(f"[{idx:02d}/{len(cases)}] {status_str} | {prompt}")

            rate = (passed / len(cases)) * 100
            print(f"\nEvaluation complete: {passed}/{len(cases)} passed ({rate:.1f}%)")
            return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ask a model the test questions.")
    parser.add_argument("--model", choices=[model.id for model in get_models()])
    sys.exit(run_eval(parser.parse_args().model))
