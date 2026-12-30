# CLAUDE.md

AI personal assistant: streaming chat with a tool-calling agent, long-term memories, notes, tasks, and PDF question answering (RAG). FastAPI + SQLAlchemy + PostgreSQL (pgvector) backend, React + TypeScript (Vite) frontend. See `README.md` for setup and features.

## Commands

Run from the repository root with the virtual environment active, unless noted.

```powershell
docker compose up -d --wait                        # start PostgreSQL (5434) and Redis (6379); needed by everything below
pytest                                             # all tests (MockLLM, chatbot_test database, Redis database 15)
python -m alembic upgrade head                     # apply migrations
python -m alembic revision -m "describe change"    # new migration
cd backend; uvicorn app.main:app --reload          # run the app on http://localhost:8000 (serves frontend/dist)
cd backend; python -m scripts.eval                 # evaluation script
cd backend; python -m scripts.eval_search          # PDF search quality (local questions in backend/data/)
cd backend; python -m scripts.log_report --hours 24 # times, tokens and AI service errors from the log files
cd frontend; npm run dev                           # frontend with live changes on http://localhost:5173 (needs the backend on 8000)
cd frontend; npm run lint; npm run build; npm test # frontend checks; the build is what port 8000 shows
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
│   │   │   ├── frontend.py         # serves the built React app; its catch-all route must stay last
│   │   │   ├── middleware.py       # request logging, security headers
│   │   │   └── routers/            # assistant, auth, chat, conversations, documents, health, memories, models, notes, tasks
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
│   │   │   ├── llm/                # models.py (all services and models), factory.py, base.py, openai_compatible.py, groq.py, gemini.py, mock.py
│   │   │   └── tools/              # registry + thin wrappers over services
│   │   └── integrations/           # embeddings.py, reranker.py, ocr.py, file_storage.py
│   ├── data/                       # runtime data, git-ignored
│   └── scripts/                    # seed.py, eval.py, eval_search.py, reprocess_documents.py, log_report.py
├── alembic/
├── docker/postgres/init/           # runs once, when the database volume is created
├── docker-compose.yml              # PostgreSQL + pgvector, Redis
├── frontend/                       # React app (Vite, TypeScript); history and decisions: docs/frontend-plan.md
│   ├── dist/                       # build output, git-ignored, served by FastAPI
│   ├── oxlint.config.ts            # import rules: app -> modules -> shared
│   └── src/
│       ├── app/                    # router, providers, layout
│       ├── modules/                # one folder per feature; others import only its index.ts
│       ├── shared/                 # ui, api client and generated types, hooks, lib, styles
│       └── test/                   # test setup, fake API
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
- **AI model:** an entry in `MODELS` in `ai/llm/models.py`; it must support tools. A new service is an entry in `PROVIDERS` plus its key in `core/config.py`. Only a service whose errors or format differ needs a subclass of `OpenAICompatibleLLM` or `BaseLLM`. Plan and next steps: `docs/model-switching-plan.md`.
- **AI tool:** arguments, schema and handler in `ai/tools/`, registered in `registry.py`, with a label in `ai/agent.py`, and in `_READING_TOOLS` there if it changes nothing. After a failed answer, a question is only asked again if nothing was changed.
- **Log event:** `log_event(...)` with a new event name, plus its row in `core/log_tables.py` (a test checks this).
- **React page:** `modules/<name>/pages/`, exported with `lazy()` from the module's `index.ts`, with its address in `app/router.tsx`. Call the API only through `shared/api/client.ts`: it adds the token, turns failures into `ApiError`, and ends the session on 401. Tests open the whole app with `renderSignedIn()` from `test/renderApp.tsx`.
- **React data:** days such as `due_date` are read with `shared/lib/dates.ts`, never `new Date(text)`, which can give the wrong day. Anything kept in the browser for a user goes through `shared/lib/userStorage.ts`, which is emptied at sign-out.
- **React chat:** running answers live in `modules/chat/chatStore.ts`, above the pages, because the server saves an answer only when it is complete. `chatItems.ts` puts them between the saved messages. `{"conversation_id", "retry": true}` answers the last saved question again without saving it twice. Answers are untrusted text: `Markdown.tsx` runs no HTML and loads no pictures.
- **React landing page:** `modules/landing`, at `/`, only for signed-out visitors (`VisitorsOnly`) and always dark. Its examples are made up and call no API; change `agentGoals.ts`, `components/featureDemos.tsx` and `components/BuiltWith.tsx` when features, models or technologies change. Movement goes through `hooks/motion.ts` and `components/Reveal.tsx`; with reduced motion everything is shown finished. The design is `docs/design/landing-page.pdf`.
- **React models:** `modules/models` has the model menu and `useModels()`. `chatStore.ts` sends the chosen model with every question, because saving the choice may not have finished. The menu is exported with `lazy()`, so that it stays out of the start file. When a daily limit is reached, the server sends `model_used_up` with another model to use (`services/models.py`), and `UsedUpNotice.tsx` offers it.
- **React UI:** use `shared/ui/` components and the variables in `shared/styles/tokens.css`, never fixed colours. New shared components also go on `app/dev/DevUi.tsx` (http://localhost:5173/dev/ui, development only). The design is `docs/design/personal-assistant-redesign.pdf`.

## Data and safety

- PostgreSQL (`DATABASE_URL`, required) holds all tables, including `notes.embedding` and `document_chunks`. Original PDFs are in `UPLOAD_DIR` (`backend/data/uploads/<user_id>/`).
- Never run `docker compose down -v`; it deletes the database. Ports 5432 and 5433 belong to other projects.
- Never commit `data/` or `.env`. Never read `X-Forwarded-For` in code; it can be faked.
- Redis (`REDIS_URL`) holds only expiring rate limit counters. The app must keep working without it.
- Chunks are removed by `ON DELETE CASCADE`; `services/documents.py` also deletes the document's file, and `services/auth.py` all files of a deleted account.
- The embedding model ignores text past 256 tokens, so chunks are limited to 150 (`ingestion/chunker.py`). After changing ingestion or search, run `scripts.eval_search`, then `scripts.reprocess_documents` for stored PDFs (back up first).
- PDF processing must stay light: one PDF at a time, `MAX_CPU_THREADS` (2), pdfplumber only on pages with a grid, OCR only on scanned pages (`MAX_OCR_PAGES`, 30). PDFium is not thread-safe; use it only inside `process_document`.
- Document search is hybrid: `services/documents.py` takes keyword (BM25 in SQL) and vector results in turn, then `integrations/reranker.py` picks the best 8 of 40. The reranker takes 1.5-2 s per search, can be turned off (`RERANK_ENABLED`), and is off in tests. Search must keep working without it. The system prompt (`ai/prompts.py`) makes the chat search before answering about documents; without that rule it often answers from general knowledge. Tune it on the `old` questions of `scripts.eval_search` only; `new` is the final check.
- Embeddings are `vector(384)`. Changing the model needs a migration and re-embedding. Consider an HNSW index at tens of thousands of vectors.
- Logs: tables in the terminal, JSON in `backend/data/logs/app.log`. Never log user text (questions, answers, notes, search words, file names) or raw error bodies. Fields with "token" in their name are hidden, except whole numbers in fields ending in `_tokens`. Gemini's error messages can repeat parts of the request, so only its status and limit names are logged. Tests and `scripts.eval` set `LOG_FILE` to empty.
- Cut-off answers: Gemini sometimes stops sending without an error. A stream without a `finish_reason` (or with `length`) becomes a `cut_off` chunk, and its tool calls are dropped. `ai/agent.py` then asks once for the rest: the model writes the last line again, and a `text_replaced` event replaces it on the page. If something was already changed, that request has no tools, so nothing is done twice. Fake streams in tests need a `finish_reason`. An error that a service sends in the middle of a stream (Groq: a tool call that is not valid JSON) is asked again at once, or handled as a cut-off answer when text was already shown.
- AI service limits: `ai/llm/openai_compatible.py` does all retries itself (the library's own are off, because they hide waits from the logs) and announces each wait with a `waiting` chunk. Gemini differs from Groq (`ai/llm/gemini.py`): tool calls have no index and carry a signature (`extra_content`) that must go back with the tool's result, a wrong key is a 400, and the wait is in the error's details. A service that sends nothing for 30 s is given up (`TIMEOUT`); the library would wait 10 minutes. Every agent step sends the whole conversation again, so an AI tool must handle several items in one call when users may ask for that. Tool descriptions are sent every time too: prefer one tool for one or many items (`update_notes`) over a single and a bulk version. Tools never delete notes or tasks themselves; they return `needs_confirmation`, and the page's Confirm button calls the API.
- Resolve `documents.file_path` with `file_storage.resolve()`; older rows use other path formats.

## Known gaps

- The chat can repeat document searches until the AI service's limit stops the answer; there is no limit per question.
- PDFs are processed in FastAPI `BackgroundTasks`, so a crash leaves them stuck in `processing`. Planned fix: a worker that takes jobs from the `documents` table.
- `SECRET_KEY` falls back to a public default when it is not set.

## Deliberately left out

- Microservices.
- Abstract interfaces for classes with a single implementation; keep them for real alternatives such as LLM providers.
- Feature modules (`modules/tasks/router.py`, ...). Reconsider at roughly 15+ features or several teams.
