# AI Personal Assistant with Document Intelligence

A full-stack personal AI assistant built with **FastAPI**, **SQLAlchemy**, **PostgreSQL + pgvector**, **Redis**, **sentence-transformers**, the **Groq and Gemini APIs**, and a **React + TypeScript** frontend.

## Core Features

- **Authentication:** Email/password registration and sign-in with bcrypt password hashing, JWT authentication and token revocation, login rate limiting, and account deletion, including the uploaded PDFs.
- **Streaming Chat:** Server-Sent Events (SSE) responses with persistent conversation history, automatic titles, and bounded context with running summaries.
- **Long-Term Memory:** Save, list, and delete personal facts and preferences, with filtering for sensitive values such as passwords and API keys.
- **Notes & Semantic Search:** Create, edit, delete, and search notes by meaning, one by one or several at once in chat, using local `all-MiniLM-L6-v2` embeddings and pgvector.
- **PDF Intelligence (RAG):** Upload PDFs (up to 20 MB), extract text, headings and tables with page numbers, read scanned pages with offline OCR, find passages by keywords and by meaning, and summarize documents with page citations.
- **Tasks:** Create and manage tasks manually or through natural-language chat requests, including relative due dates such as `"tomorrow"`.
- **Multi-Step Tool-Calling Agent:** The assistant can invoke tools and use their results in later steps, up to a maximum of eight steps per request.
- **Destructive-Action Confirmation:** Deleting tasks or notes from chat asks for confirmation first, and tasks created in chat can be undone.
- **Offline Mock Mode:** `LLM_MODE=mock` runs without an LLM API key or external LLM calls; its pattern-based replies are intended for development and testing.
- **Groq and Gemini:** Switch to real LLM responses by adding an API key to `.env`. Every user chooses a model in the message box of the chat.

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

### 2. Configure the environment

Create a `.env` file in the project root. Choose your own password and secret key, and never commit this file:

```env
LLM_MODE=mock
SECRET_KEY=use-a-long-random-value

POSTGRES_USER=chatbot
POSTGRES_PASSWORD=choose-a-password
POSTGRES_DB=chatbot
DATABASE_URL=postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@127.0.0.1:5434/${POSTGRES_DB}
```

`DATABASE_URL` must come after the `POSTGRES_` lines. Use only letters and digits in the password, because it becomes part of a URL. To use real AI models, see below.

### 3. Start PostgreSQL and Redis

With Docker Desktop running, start both from the project root. PostgreSQL with pgvector listens on port **5434**, and Redis, which holds the rate limit counters, on **6379**:

```bash
docker compose up -d --wait
```

Stop them with `docker compose stop`. **Never run `docker compose down -v`: it permanently deletes the database.**

### 4. Build the web app

Install [Node.js](https://nodejs.org/) 22.12 or newer. Then, from the project root:

```bash
cd frontend
npm install
npm run build
```

Run `npm run build` again after every change in `frontend/`, and `npm install` when `package.json` has changed.

### 5. Run the application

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

## Working on the Web App

Use two terminals, so that changes in `frontend/` show at once without a build:

| Terminal | Commands |
|---|---|
| 1 | `cd backend`, then `uvicorn app.main:app --reload` |
| 2 | `cd frontend`, then `npm run dev` |

Open **http://localhost:5173**. All shared buttons, fields and dialogs are on http://localhost:5173/dev/ui.
Check your changes with `npm run lint`, `npm test` and `npm run build`.

---

## Switching to Real AI (Groq and Gemini)

1. Create a free API key in the [Groq Console](https://console.groq.com/), in [Google AI Studio](https://aistudio.google.com/apikey), or both. On Gemini's free plan, Google may use what you send, including notes and PDF text, to improve its products.
2. Create or edit `.env` in the project root:
   ```env
   LLM_MODE=live
   GROQ_API_KEY=gsk_your_actual_key_here
   GEMINI_API_KEY=your_actual_key_here
   GROQ_MODEL=openai/gpt-oss-20b
   ```
   `GROQ_MODEL` is the model for users who have not chosen one in the chat. It can be any model in `backend/app/ai/llm/models.py`.
   The older `LLM_MODE=groq` means the same as `live`.
3. Restart `uvicorn app.main:app --reload`.

### Adding a model

All services and models are in `backend/app/ai/llm/models.py`:

| To add | What to do |
|---|---|
| A model of a service that is already there | One entry in `MODELS`. The model must support **tool use** |
| A service with an OpenAI-compatible API | One entry in `PROVIDERS`, its key in `core/config.py` and `.env`, and its models |
| A service with its own format | Also a `BaseLLM` subclass in `ai/llm/` |

Models of a service without an API key are not offered.

---

## Running Tests and Evaluation

Tests and the evaluation script need both containers to be running. They use a separate `chatbot_test` database and Redis database 15, and erase them each time; your data is not touched.

Run the full `pytest` suite (uses `MockLLM`, no API key required):
```bash
pytest -v
```

Run the 24-case evaluation script (works in `mock` mode or `live` mode):
```bash
cd backend
python -m scripts.eval
python -m scripts.eval --model gemini-3.5-flash-lite   # another model than GROQ_MODEL
```

## PDF Processing

PDFs are processed one at a time with little CPU use. Change these settings in `.env` if needed:

| Setting | Default | Meaning |
|---|---|---|
| `MAX_CPU_THREADS` | 2 | CPU threads for embeddings and OCR |
| `MAX_OCR_PAGES` | 30 | Scanned pages read per PDF; each takes roughly 10-20 seconds |
| `RERANK_ENABLED` | true | Put the best search results first with a small local model (91 MB, downloaded once). Adds about 2 seconds per PDF search, more on battery; set `false` for faster answers |

After changing how PDFs are processed, back up the database (see below) and process stored PDFs again:

```powershell
cd backend
python -m scripts.reprocess_documents
```

## Logs and Health Check

The terminal shows one row per event, and a table after every chat answer and every processed PDF:

```text
CHAT 0e2a4e | user 1 | chat 1 | openai/gpt-oss-20b | completed
STEP  WHAT                      TIME  SHARE  TOKENS IN  TOKENS OUT  RESULT
----  ----------------------  ------  -----  ---------  ----------  ---------
1     Groq: choose a tool     0.51 s    18%       1576          68  1 tool
1     Tool: search_documents  1.61 s    56%          -           -  6 results
2     Groq: write the answer  0.64 s    22%       2324         115  answer
-     Other                   0.13 s     4%          -           -  -
----  ----------------------  ------  -----  ---------  ----------  ---------
      TOTAL                   2.89 s   100%       3900         183
      First word after        2.83 s
```

Rows with the same `ID` belong to the same request. The same events, with more details, are saved as JSON in
`backend/data/logs/app.log`. Logs never contain questions, answers, notes, or PDF text.

| Setting | Default | Meaning |
|---|---|---|
| `LOG_FORMAT` | table | Terminal format: `table`, `json`, or `text`. Use `json` on a server |
| `LOG_FILE` | backend/data/logs/app.log | Log file, at most 5 files of 5 MB; leave empty for no file |
| `LOG_LEVEL` | INFO | Least important level to log |
| `GROQ_DAILY_TOKENS` | 200000 | Groq's daily token limit for each model, used by the report below |

A row such as `Waiting: limit` in the chat table is time spent waiting for the AI service's limit, not work.

Summarize the saved logs (average and slowest times, tokens per model, errors of each AI service, and an estimate of Groq's daily tokens left):

```powershell
cd backend
python -m scripts.log_report --hours 24
```

`GET /api/health` tests PostgreSQL and Redis. It returns `ok`, `degraded` (Redis is down, the app still works), or
`down` with status 503 (the database is down).

## Database Migrations

This project uses Alembic. Migration commands run from the repository root:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m alembic revision -m "describe schema change"
.\venv\Scripts\python.exe -m alembic downgrade -1
.\venv\Scripts\python.exe -m alembic current
```

The application applies pending migrations during startup.

### Back up and restore

```powershell
docker compose exec postgres sh -c 'pg_dump -U $POSTGRES_USER -Fc -f /tmp/chatbot.dump $POSTGRES_DB'
docker compose cp postgres:/tmp/chatbot.dump ./chatbot.dump
```

Copy `backend/data/uploads/` as well; it holds the original PDFs. To restore, copy the dump back into the
container and run `pg_restore -U $POSTGRES_USER -d $POSTGRES_DB --clean --if-exists /tmp/chatbot.dump` there.

---

## Rate Limits

| Limit | Value |
|---|---|
| Chat messages per user | 30 per minute; change it with `CHAT_RATE_LIMIT_PER_MIN` in `.env` |
| Failed sign-ins per email and IP address | 5 per 15 minutes |
| Failed sign-ins per email, from any IP address | 20 per 15 minutes |

The counters are in Redis, so all application instances share them. To use another Redis server, set `REDIS_URL`
(default `redis://127.0.0.1:6379/0`). While Redis is unavailable, chat is not limited, and each instance limits
sign-ins by itself.

### Running behind a proxy

Behind a proxy such as Nginx, tell Uvicorn the proxy's address so it can find each visitor's real IP address:

```bash
uvicorn app.main:app --forwarded-allow-ips="10.0.0.5"
```

Without it, all visitors appear to share the proxy's IP address. Never use `"*"` if the application can be reached
directly, because visitors could then fake their IP address. By default, Uvicorn trusts only `127.0.0.1`, so requests
sent from the same computer can still set `X-Forwarded-For`.

---

## Troubleshooting

- **"The web app is not built yet":** Run the commands from step 4 of the Quick Start.
- **The browser shows an old version of the app:** Run `npm run build` in `frontend/`, then reload the page.
- **Log shows `redis` with the result `failed`:** Redis is not running. Run `docker compose up -d --wait`.
- **Connection refused on port 5434:** The database is not running. Start Docker Desktop, then run `docker compose up -d --wait`.
- **`DATABASE_URL must be set`:** Add the PostgreSQL settings from the Quick Start to `.env`.

- **A model is used up for today:** The chat offers another model with one click. Groq gives its daily tokens back bit by bit; Gemini starts again at midnight Pacific time.
- **"This answer was cut off":** The AI service stopped in the middle of an answer twice. The app asks for the rest once by itself; write "continue" to get more. The log report counts these as `cut off`.
- **Invalid API key:** If you see `"Groq API key is invalid"` or `"Gemini API key is invalid"`, verify the key in `.env` has no extra spaces or quotes, and restart the server.
- **Rate limit (HTTP 429):** The free plans have per-minute token/request limits. The backend waits as long as the service asks, up to a minute per call, and the chat shows the wait; if it still fails, wait a moment and click **Try again**. The log row of the failed call shows which limit was reached; a daily limit takes longer to free up.
- **Model not found:** If Groq returns a model error, check the active model IDs in the Groq Console and update them in `backend/app/ai/llm/models.py`.
- **`GROQ_MODEL` is not one of ...:** Only models from `backend/app/ai/llm/models.py` can be used. Correct `GROQ_MODEL` in `.env`, or add the model there.
- **Model does not support tools:** Some smaller or preview models on Groq do not support OpenAI-style `tools` function calling. Choose a tool-capable model such as `openai/gpt-oss-20b`.
