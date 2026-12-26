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
cd backend; python -m scripts.seed                 # demo user with sample data
```

## Structure

Layered, with one file per feature in each layer.

```text
ChatBot/
├── backend/
│   ├── app/
│   │   ├── main.py                 # app creation only
│   │   ├── core/                   # config, security, logging_config, exceptions, rate_limit, redis_client
│   │   ├── api/                    # router / controller layer
│   │   │   ├── deps.py             # get_db, get_current_user
│   │   │   ├── errors.py           # maps app exceptions to HTTP status codes
│   │   │   ├── middleware.py       # request logging, security headers
│   │   │   └── routers/            # auth, chat, conversations, documents, memories, notes, tasks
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
│   │   │   ├── pipeline.py         # chunk -> embed
│   │   │   ├── chunker.py
│   │   │   └── loaders/            # base.py, pdf.py, registry.py (file extension -> loader)
│   │   ├── ai/
│   │   │   ├── agent.py            # tool-calling loop
│   │   │   ├── prompts.py          # system prompt
│   │   │   ├── llm/                # base.py, mock.py, groq.py, factory.py
│   │   │   └── tools/              # registry + thin wrappers over services
│   │   └── integrations/           # embeddings.py, file_storage.py
│   ├── data/                       # runtime data, git-ignored
│   └── scripts/                    # seed.py, eval.py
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

- **Routers** handle HTTP only: read the request, call a service, return a schema. No queries or business rules.
- **Services** hold business rules and decide when to commit. They never import FastAPI. They raise errors from `core/exceptions.py`, which `api/errors.py` maps to HTTP responses.
- **Repositories** only run queries. Queries on user-owned data are always filtered by `user_id`. They do not commit.
- **Schemas and models** stay separate; endpoints always declare a `response_model`.
- **AI tools** call the same services as routers, so each rule is written once. Document tools search through `services/documents.py`.
- **Ingestion** turns files into embedded chunks and has no database access; `services/documents.py` stores and searches them.
- **Integrations** are the only place that calls the embedding model or reads and writes uploaded files. Vector queries are ordinary database queries and belong in repositories.
- Lower layers never import from higher ones.
- Use `db_session.SessionLocal` through the module (`from app.db import session as db_session`), so tests can rebind the database.

## Where to add things

- **Feature:** model + migration, repository, service, schema, router (register it in `main.py`), then an AI tool if chat needs it.
- **File type:** a loader in `ingestion/loaders/`, registered in `registry.py`, plus upload validation in `services/documents.py`.
- **LLM provider:** a `BaseLLM` subclass in `ai/llm/`, selected in `factory.py`.
- **AI tool:** arguments, schema and handler in `ai/tools/`, registered in `registry.py`, with a label in `ai/agent.py`.
- **Frontend view:** a module in `frontend/js/` with an `init...()` function called from `main.js`; use `onViewOpen` to load its data.

## Data storage

| Data | Setting | Location |
|---|---|---|
| All tables, including `notes.embedding` and `document_chunks` | `DATABASE_URL` (required) | PostgreSQL in Docker, volume `chatbot_postgres_data` |
| Original PDFs | `UPLOAD_DIR` | `backend/data/uploads/<user_id>/` |

- Never commit `data/` or `.env`.
- Redis (`REDIS_URL`) holds only rate limit counters, which expire by themselves. Keep it optional at runtime: chat is allowed and sign-in uses per-process limits while it is down.
- Never read `X-Forwarded-For` in application code; it can be faked. Uvicorn's `--forwarded-allow-ips` handles trusted proxies.
- Never run `docker compose down -v`; it deletes the database. Ports 5432 and 5433 belong to other PostgreSQL servers.
- Deleting a document or user removes its chunks through `ON DELETE CASCADE`. `services/documents.py` also deletes a document's file.
- Embeddings are `vector(384)`, searched exactly with cosine distance. Changing the model needs a migration and re-embedding. Consider an HNSW index at tens of thousands of vectors.
- `documents.file_path` stores a key relative to `UPLOAD_DIR`, e.g. `12/<uuid>_report.pdf`. Older rows hold absolute paths or paths relative to `backend/`. Always go through `file_storage.resolve()`.

## Deliberately left out

- Microservices.
- Abstract interfaces for classes with a single implementation; keep them for real alternatives such as LLM providers.
- Feature modules (`modules/tasks/router.py`, ...). Reconsider at roughly 15+ features or several teams.
