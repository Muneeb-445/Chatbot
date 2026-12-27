# CLAUDE.md

AI personal assistant: streaming chat with a tool-calling agent, long-term memories, notes, tasks, and PDF question answering (RAG). FastAPI + SQLAlchemy + PostgreSQL (pgvector) backend, vanilla HTML/CSS/JS frontend. See `README.md` for setup and features.

## Commands

Run from the repository root with the virtual environment active, unless noted.

```powershell
docker compose up -d --wait                        # start PostgreSQL (5434) and Redis (6379); needed by everything below
pytest                                             # all tests (MockLLM, chatbot_test database, Redis database 15)
python -m alembic upgrade head                     # apply migrations
python -m alembic revision -m "describe change"    # new migration
cd backend; uvicorn app.main:app --reload          # run the app on http://localhost:8000
cd backend; python -m scripts.eval                 # evaluation script
cd backend; python -m scripts.eval_search          # PDF search quality (local questions in backend/data/)
cd backend; python -m scripts.log_report --hours 24 # times, tokens and Groq errors from the log files
cd backend; python -m scripts.seed                 # demo user with sample data
```

## Structure

Layered, with one file per feature in each layer.

```text
ChatBot/
├── backend/
│   ├── app/
│   │   ├── main.py                 # app creation only
│   │   ├── core/                   # config, security, logging_config, log_tables, exceptions, rate_limit, redis_client
│   │   ├── api/                    # router / controller layer
│   │   │   ├── deps.py             # get_db, get_current_user
│   │   │   ├── errors.py           # maps app exceptions to HTTP status codes
│   │   │   ├── middleware.py       # request logging, security headers
│   │   │   └── routers/            # auth, chat, conversations, documents, health, memories, notes, tasks
│   │   ├── schemas/                # Pydantic request/response shapes, per feature
│   │   ├── services/               # business layer: rules, permissions, transactions
│   │   ├── repositories/           # database access: queries only, per feature
│   │   ├── db/
│   │   │   ├── base.py             # Base, utcnow
│   │   │   ├── session.py          # engine, SessionLocal, bind_database
│   │   │   ├── migrate.py          # init_db(): runs Alembic at startup
│   │   │   ├── testing.py          # erases and locates the test PostgreSQL and Redis databases
│   │   │   └── models/             # SQLAlchemy tables, per feature
│   │   ├── ingestion/              # data ingestion layer
│   │   │   ├── pipeline.py         # clean -> chunk -> embed, mark references
│   │   │   ├── cleaner.py          # characters, split words, headers/footers, paragraphs
│   │   │   ├── chunker.py          # recursive: paragraph -> sentence -> word
│   │   │   ├── references.py       # finds lists of sources, which search leaves out
│   │   │   └── loaders/            # base.py, pdf.py, pdf_tables.py, registry.py (file extension -> loader)
│   │   ├── ai/
│   │   │   ├── agent.py            # tool-calling loop
│   │   │   ├── prompts.py          # system prompt
│   │   │   ├── trace.py            # steps, times and tokens of one answer, for the logs
│   │   │   ├── llm/                # base.py, mock.py, groq.py, factory.py
│   │   │   └── tools/              # registry + thin wrappers over services
│   │   └── integrations/           # embeddings.py, reranker.py, ocr.py, file_storage.py
│   ├── data/                       # runtime data, git-ignored
│   └── scripts/                    # seed.py, eval.py, eval_search.py, reprocess_documents.py, log_report.py
├── alembic/
├── docker/postgres/init/           # runs once, when the database volume is created
├── docker-compose.yml              # PostgreSQL + pgvector, Redis
├── frontend/
│   ├── index.html
│   ├── css/styles.css
│   └── js/                         # ES modules, no build step; main.js is the entry point
├── tests/
│   ├── conftest.py                 # isolated_db, db and client fixtures
│   ├── helpers.py
│   ├── unit/
│   └── integration/                # API tests
└── requirements.txt
```

## Layer rules

```text
Router  ──┐
          ├──> Service ──> Repository ──> Database
AI tool ──┘       │
                  └──> ai / ingestion / integrations
```

`tests/unit/test_architecture.py` enforces the import rules.

- **Routers** handle HTTP only: read the request, call a service, return a schema. No queries or business rules. Write routes as `def`, not `async def`: services are synchronous and would block every other request.
- **Services** hold business rules and decide when to commit. They never import FastAPI. They raise errors from `core/exceptions.py`, which `api/errors.py` maps to HTTP responses.
- **Repositories** only run queries. Queries on user-owned data are always filtered by `user_id`. They do not commit.
- **Schemas and models** stay separate; endpoints that return stored data declare a `response_model`.
- **AI tools** call the same services as routers, so each rule is written once. Document tools search through `services/documents.py`.
- **Ingestion** turns files into embedded chunks and has no database access; `services/documents.py` stores and searches them.
- **Integrations** are the only place that calls the embedding, reranker or OCR models, or reads and writes uploaded files. Vector queries are ordinary database queries and belong in repositories.
- Lower layers never import from higher ones.
- Use `db_session.SessionLocal` through the module (`from app.db import session as db_session`), so tests can rebind the database.

## Where to add things

- **Feature:** model + migration, repository, service, schema, router (register it in `main.py`), then an AI tool if chat needs it.
- **File type:** a loader in `ingestion/loaders/`, registered in `registry.py`, plus upload validation in `services/documents.py`.
- **LLM provider:** a `BaseLLM` subclass in `ai/llm/`, selected in `factory.py`.
- **AI tool:** arguments, schema and handler in `ai/tools/`, registered in `registry.py`, with a label in `ai/agent.py`.
- **Log event:** `log_event(...)` with a new event name, plus its row in `core/log_tables.py` (a test checks this).
- **Frontend view:** a module in `frontend/js/` with an `init...()` function called from `main.js`; use `onViewOpen` to load its data.

## Data and safety

- PostgreSQL (`DATABASE_URL`, required) holds all tables, including `notes.embedding` and `document_chunks`. Original PDFs are in `UPLOAD_DIR` (`backend/data/uploads/<user_id>/`).
- Never run `docker compose down -v`; it deletes the database. Ports 5432 and 5433 belong to other projects.
- Never commit `data/` or `.env`. Never read `X-Forwarded-For` in code; it can be faked.
- Redis (`REDIS_URL`) holds only expiring rate limit counters. The app must keep working without it.
- Chunks are removed by `ON DELETE CASCADE`; `services/documents.py` also deletes the document's file.
- The embedding model ignores text past 256 tokens, so chunks are limited to 150 (`ingestion/chunker.py`). After changing ingestion or search, run `scripts.eval_search`, then `scripts.reprocess_documents` for stored PDFs (back up first).
- PDF processing must stay light: one PDF at a time, `MAX_CPU_THREADS` (2), pdfplumber only on pages with a grid, OCR only on scanned pages (`MAX_OCR_PAGES`, 30). PDFium is not thread-safe; use it only inside `process_document`.
- Document search is hybrid: `services/documents.py` takes keyword (BM25 in SQL) and vector results in turn, then `integrations/reranker.py` picks the best 8 of 40. The reranker takes 1.5-2 s per search, can be turned off (`RERANK_ENABLED`), and is off in tests. Search must keep working without it. The system prompt (`ai/prompts.py`) makes the chat search before answering about documents; without that rule it often answers from general knowledge. Tune it on the `old` questions of `scripts.eval_search` only; `new` is the final check.
- Embeddings are `vector(384)`. Changing the model needs a migration and re-embedding. Consider an HNSW index at tens of thousands of vectors.
- Logs: tables in the terminal, JSON in `backend/data/logs/app.log`. Never log user text (questions, answers, notes, search words, file names) or raw error bodies. Fields with "token" in their name are hidden, except whole numbers in fields ending in `_tokens`. Tests and `scripts.eval` set `LOG_FILE` to empty.
- Groq limits: `ai/llm/groq.py` does all retries itself (the library's own are off, because they hide waits from the logs) and announces each wait with a `waiting` chunk. Every agent step sends the whole conversation again, so an AI tool must handle several items in one call when users may ask for that. Tool descriptions are sent every time too: prefer one tool for one or many items (`update_notes`) over a single and a bulk version. Tools never delete notes or tasks themselves; they return `needs_confirmation`, and the page's Confirm button calls the API.
- Resolve `documents.file_path` with `file_storage.resolve()`; older rows use other path formats.

## Known gaps

- The chat can repeat document searches until Groq's token limit stops the answer; there is no limit per question.
- PDFs are processed in FastAPI `BackgroundTasks`, so a crash leaves them stuck in `processing`. Planned fix: a worker that takes jobs from the `documents` table.
- Deleting an account leaves the user's PDFs on disk.
- `SECRET_KEY` falls back to a public default when it is not set.

## Deliberately left out

- Microservices.
- Abstract interfaces for classes with a single implementation; keep them for real alternatives such as LLM providers.
- Feature modules (`modules/tasks/router.py`, ...). Reconsider at roughly 15+ features or several teams.
