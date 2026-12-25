# AI Personal Assistant with Document Intelligence

A full-stack personal AI assistant built with **FastAPI**, **SQLAlchemy (SQLite)**, **ChromaDB**, **sentence-transformers**, **Groq API**, and a minimalist vanilla **HTML/CSS/JS** frontend.

## Core Features

- **Authentication:** Email/password registration and sign-in with bcrypt password hashing, JWT authentication and token revocation, login rate limiting, and account deletion.
- **Streaming Chat:** Server-Sent Events (SSE) responses with persistent conversation history, automatic titles, and bounded context with running summaries.
- **Long-Term Memory:** Save, list, and delete personal facts and preferences, with filtering for sensitive values such as passwords and API keys.
- **Notes & Semantic Search:** Create, edit, and search notes by meaning using local `all-MiniLM-L6-v2` embeddings and ChromaDB.
- **PDF Intelligence (RAG):** Upload PDFs (up to 20 MB), extract and chunk text with page numbers, retrieve relevant passages, and summarize documents with page citations.
- **Tasks:** Create and manage tasks manually or through natural-language chat requests, including relative due dates such as `"tomorrow"`.
- **Multi-Step Tool-Calling Agent:** The assistant can invoke tools and use their results in later steps, up to a maximum of eight steps per request.
- **Destructive-Action Confirmation:** Chat-initiated task deletion asks for confirmation before deleting.
- **Offline Mock Mode:** `LLM_MODE=mock` runs without an LLM API key or external LLM calls; its pattern-based replies are intended for development and testing.
- **Groq Integration:** Switch to real LLM responses by configuring Groq in `.env`.

---

## Quick Start (Mock Mode — No API Key Required)

### 1. Create a virtual environment and install dependencies

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables (optional)

The app defaults to `LLM_MODE=mock`, so no `.env` file or Groq API key is needed for this quick start. To use Groq, create a `.env` file in the project root as described below. Keep this file local; it may contain secrets.

### 3. Run the application

```bash
cd backend
uvicorn app.main:app --reload
```

Open **http://localhost:8000** in your browser, create an account, and start chatting.

*(Optional)* Seed a demo user (`demo@example.com` / `DemoUser123`) with sample notes and tasks:
```bash
cd backend
python -m scripts.seed
```

---

## Switching to Real AI (Groq API)

1. Create a free API key in the [Groq Console](https://console.groq.com/).
2. Check Groq's current model list and choose a model that supports **tool use** (for example `llama-3.3-70b-versatile`).
3. Create or edit `.env` in the project root:
   ```env
   LLM_MODE=groq
   GROQ_API_KEY=gsk_your_actual_key_here
   GROQ_MODEL=llama-3.3-70b-versatile
   ```
4. Restart `uvicorn app.main:app --reload`. No code changes are needed.

---

## Running Tests and Evaluation

Run the full `pytest` suite (uses `MockLLM`, no network or API key required):
```bash
pytest -v
```

Run the 24-case evaluation script (works in `mock` mode or `groq` mode):
```bash
cd backend
python -m scripts.eval
```

## Database Migrations

This project uses Alembic. Migration commands run from the repository root:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic revision -m "describe schema change"
.\venv\Scripts\python.exe -m alembic downgrade -1
.\venv\Scripts\python.exe -m alembic current
```

Use `upgrade head` for a new or unmigrated database. For an existing database whose
tables were created earlier by `Base.metadata.create_all()`, stamp the baseline once:

```powershell
.\venv\Scripts\python.exe -m alembic stamp 20261214_001
.\venv\Scripts\python.exe -m alembic current
```

The application applies pending migrations during startup. Existing databases originally
created with `Base.metadata.create_all()` are stamped as the initial schema on first
migration startup.

---

## Troubleshooting

- **Invalid API key:** If you see `"Groq API key is invalid"`, verify `GROQ_API_KEY` in `.env` has no extra spaces or quotes, and restart the server.
- **Rate limit (HTTP 429):** Groq's free tier has per-minute token/request limits. The backend automatically retries up to 3 times with backoff; if it still fails, wait a moment and click **Retry**.
- **Model not found:** If Groq returns a model error, check the active model IDs in the Groq Console and update `GROQ_MODEL` in `.env`.
- **Model does not support tools:** Some smaller or preview models on Groq do not support OpenAI-style `tools` function calling. Choose a tool-capable model such as `llama-3.3-70b-versatile`.
