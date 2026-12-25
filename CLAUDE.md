# CLAUDE.md

AI personal assistant: streaming chat with a tool-calling agent, long-term memories, notes, tasks, and PDF question answering (RAG). FastAPI + SQLAlchemy (SQLite) + ChromaDB backend, vanilla HTML/CSS/JS frontend. See `README.md` for setup and features.

## Commands

Run from the repository root with the virtual environment active, unless noted.

```powershell
pytest                                             # all tests, offline (MockLLM)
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
│   │   ├── core/                   # config, security, logging_config, exceptions, rate_limit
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
│   │   │   └── models/             # SQLAlchemy tables, per feature
│   │   ├── ingestion/              # data ingestion layer
│   │   │   ├── pipeline.py         # chunk -> embed -> store
│   │   │   ├── chunker.py
│   │   │   └── loaders/            # base.py, pdf.py, registry.py (file extension -> loader)
│   │   ├── ai/
│   │   │   ├── agent.py            # tool-calling loop
│   │   │   ├── prompts.py          # system prompt
│   │   │   ├── retrieval.py        # search side of RAG
│   │   │   ├── llm/                # base.py, mock.py, groq.py, factory.py
│   │   │   └── tools/              # registry + thin wrappers over services
│   │   └── integrations/           # embeddings.py, vector_store.py, file_storage.py
│   ├── data/                       # runtime data, git-ignored
│   └── scripts/                    # seed.py, eval.py
├── alembic/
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
- **AI tools** call the same services as routers, so each rule is written once. Document tools read through `ai/retrieval.py`.
- **Ingestion** (slow, background writes) stays separate from **retrieval** (fast reads during chat).
- **Integrations** are the only place that calls ChromaDB, the embedding model, or reads and writes uploaded files.
- Lower layers never import from higher ones.
- Use `db_session.SessionLocal` through the module (`from app.db import session as db_session`), so tests can rebind the database.

## Where to add things

- **Feature:** model + migration, repository, service, schema, router (register it in `main.py`), then an AI tool if chat needs it.
- **File type:** a loader in `ingestion/loaders/`, registered in `registry.py`, plus upload validation in `services/documents.py`.
- **LLM provider:** a `BaseLLM` subclass in `ai/llm/`, selected in `factory.py`.
- **AI tool:** arguments, schema and handler in `ai/tools/`, registered in `registry.py`, with a label in `ai/agent.py`.
- **Frontend view:** a module in `frontend/js/` with an `init...()` function called from `main.js`; use `onViewOpen` to load its data.

## Data storage

Default locations, overridable in `.env`:

| Data | Setting | Default |
|---|---|---|
| Users, tasks, notes, document details | `DATABASE_URL` | `backend/data/chatbot.db` |
| Vectors and chunk text | `CHROMA_PATH` | `backend/data/chroma/` |
| Original PDFs | `UPLOAD_DIR` | `backend/data/uploads/<user_id>/` |

- Never commit `data/` or `.env`.
- Deleting a document must clean up all three places; `services/documents.py` does this.
- `documents.file_path` stores a key relative to `UPLOAD_DIR`, e.g. `12/<uuid>_report.pdf`. Older rows hold absolute paths or paths relative to `backend/`. Always go through `file_storage.resolve()`.

## Deliberately left out

- Microservices.
- Abstract interfaces for classes with a single implementation; keep them for real alternatives such as LLM providers.
- Feature modules (`modules/tasks/router.py`, ...). Reconsider at roughly 15+ features or several teams.
