# PostgreSQL + pgvector Migration Plan

Move all data from SQLite and ChromaDB into one PostgreSQL database with the pgvector extension, running in Docker. Once the new database is connected and verified, SQLite and ChromaDB are removed completely.

**Status:** complete (2026-12-26).

## Decisions

| Topic | Decision |
|---|---|
| Database | PostgreSQL 17 with pgvector, image `pgvector/pgvector:pg17` |
| Host port | **5434** (5432 and 5433 are reserved for other PostgreSQL servers) |
| Driver | `psycopg` 3 |
| Vector size | `vector(384)`, from the `all-MiniLM-L6-v2` model |
| Similarity | Cosine, as today, so scores and the 0.15 cutoff keep their meaning |
| Vector index | None for now. Exact search is fast and accurate at this size. Add HNSW at tens of thousands of vectors |
| SQLite and ChromaDB | Dropped completely after the switch. No support for both |
| FastAPI | Keeps running on the host, not in Docker |
| Uploaded PDFs | Stay on disk in `backend/data/uploads/` |

Out of scope: Redis, running FastAPI in Docker, and changing the embedding model.

## Target setup

```text
FastAPI (host) ──> localhost:5434 ──> Docker container (5432 inside)
                                      PostgreSQL + pgvector
                                      ├── chatbot        # application data
                                      └── chatbot_test   # used only by tests
```

## Data to move

Counted on 2026-12-26. Count again just before the switch.

| Table | Rows | Table | Rows |
|---|---|---|---|
| `users` | 6 | `notes` | 24 |
| `conversations` | 24 | `documents` | 5 |
| `messages` | 211 | `tasks` | 46 |
| `memories` | 4 | `token_blacklist` | 8 |

Plus the note vectors and the document chunks (text and vectors) in ChromaDB.

## Step 1: Start PostgreSQL in Docker

- [x] Start Docker Desktop.
- [x] Add `docker-compose.yml` in the project root with one service, `postgres`:
  - image `pgvector/pgvector:pg17`
  - port `127.0.0.1:5434:5432`, so it is reachable only from this computer
  - a named volume for the data
  - a health check using `pg_isready`
  - user, password and database name read from `.env`
- [x] Add `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` to `.env`. Never commit them.
- [x] Create the `chatbot_test` database with an init script.

**Done when:** the container is healthy, both databases accept connections on port 5434, and data survives a container restart.

## Step 2: Connect the application

- [x] Add `psycopg[binary]` and `pgvector` to `requirements.txt`.
- [x] Confirm the app can connect with `postgresql+psycopg://USER:PASSWORD@localhost:5434/chatbot`.
- [x] Run the existing Alembic migration against the empty database.

Leave `DATABASE_URL` in `.env` on SQLite until step 7.

**Done when:** all current tables exist in PostgreSQL and `alembic current` shows `20261214_001`.

## Step 3: Add the vector schema

- [x] Add a second Alembic migration that:
  - enables the extension with `CREATE EXTENSION IF NOT EXISTS vector`
  - adds a nullable `embedding vector(384)` column to `notes`
  - creates `document_chunks`: `id`, `document_id`, `user_id`, `page`, `chunk_index`, `text`, `embedding vector(384)`
- [x] Give `document_chunks` foreign keys to `documents` and `users` with `ON DELETE CASCADE`, and index both columns.
- [x] Update the SQLAlchemy models to match.

**Done when:** upgrade and downgrade both work, and `alembic check` reports no differences.

## Step 4: Replace the ChromaDB code

The layer rules in `CLAUDE.md` stay as they are: only repositories run queries, and services connect the layers.

- [x] `repositories/notes.py`: search notes by cosine distance, always filtered by `user_id`.
- [x] `repositories/documents.py`: save, search and list chunks, always filtered by `user_id`.
- [x] `ingestion/pipeline.py`: return chunks with their embeddings instead of storing them. `services/documents.py` saves them.
- [x] `ai/retrieval.py`: move chunk search into `services/documents.py`, called by the AI document tools. Keep the 0.15 cutoff.
- [x] `services/notes.py`: save each note and its embedding in one transaction.
- [x] `services/auth.py` and `services/documents.py`: remove the separate vector deletion. The database cascade now does it.
- [x] Delete `integrations/vector_store.py`. Keep `embeddings.py` and `file_storage.py`.

**Done when:** the API is unchanged and no application code uses ChromaDB.

## Step 5: Run the tests on PostgreSQL

Do this together with step 4, because the new code cannot run on SQLite.

- [x] Point the fixtures in `tests/conftest.py` at `chatbot_test` and give every test a clean database.
- [x] Refuse to run if the test database name does not end in `_test`, so tests can never erase real data.
- [x] Update `test_tasks_and_agent.py`, `test_config.py` and `scripts/eval.py`, which use SQLite URLs.
- [x] Add tests for vector search order, isolation between users, and cascade deletion.

Tests will need the Docker container to be running.

**Done when:** the full test suite and the evaluation script pass on PostgreSQL.

## Step 6: Copy the existing data

- [x] Stop the app and back up `backend/data/`.
- [x] Write a one-time script, `backend/scripts/migrate_to_postgres.py`, that:
  - opens SQLite read-only and stops if the PostgreSQL tables are not empty
  - copies tables parents first: users, conversations, messages, memories, notes, documents, tasks, token_blacklist
  - keeps the same IDs, then resets the PostgreSQL ID sequences so new rows do not clash
  - marks all timestamps as UTC, because SQLite does not store the time zone
  - copies note vectors and document chunks from ChromaDB without re-embedding, and reports any whose note or document no longer exists
  - does everything in one transaction, so a failure leaves nothing half copied

**Done when:** the script finishes without errors and prints matching row counts.

## Step 7: Verify and switch

- [x] Compare the row counts of every table, and the number of vectors.
- [x] Compare results and scores for several note and document searches between ChromaDB and pgvector.
- [x] Set `DATABASE_URL` in `.env` to PostgreSQL and start the app.
- [x] Check by hand: sign in with an existing account, open an old conversation, search notes, ask about an existing PDF, upload and delete a new PDF, and create a new task.
- [x] Check one chat with real Groq replies.

**Done when:** everything above works with the real data on PostgreSQL.

**To go back:** restore the previous code and the old `DATABASE_URL`. This is possible until step 8 is finished, but anything created in PostgreSQL after the switch would be lost.

## Step 8: Drop SQLite and ChromaDB

Start only after step 7 is fully complete.

- [x] Remove `chromadb` from `requirements.txt`.
- [x] Remove `CHROMA_PATH` from `core/config.py`, `main.py`, the tests and `.env`.
- [x] Remove SQLite handling from `core/config.py`, `db/session.py`, `alembic/env.py` and `alembic.ini`.
- [x] Make `DATABASE_URL` required, with a clear startup error when it is missing.
- [x] Remove the pre-Alembic stamping in `db/migrate.py` and its test. Only old SQLite databases needed it.
- [x] Delete `scripts/migrate_to_postgres.py`.
- [x] Update `README.md` and `CLAUDE.md`: setup, commands, structure and data storage.
- [x] Move the backup of `chatbot.db` and `chroma/` outside the project.
- [x] Delete `backend/data/chatbot.db` and `backend/data/chroma/`, after a final confirmation. **Keep `backend/data/uploads/`.**

**Done when:** searching the project for `sqlite` and `chroma` finds nothing except this plan, and all tests pass.

## Risks

| Risk | Protection |
|---|---|
| Losing data during the copy | Read-only source, one transaction, and a backup first |
| Tests erasing real data | Separate `chatbot_test` database and a name check |
| `docker compose down -v` deletes the database volume | Never use `-v` on this project. Take regular backups with `pg_dump` |
| One user seeing another's data in vector search | Every query filters by `user_id`, covered by tests |
| New rows failing with duplicate IDs | Sequences reset after the copy, and checked in step 7 |

## Order of work

Commit after each step, with steps 4 and 5 together. The app keeps running on SQLite until step 4. From step 4 until the switch in step 7, use the last commit before step 4 if you need the working app with your real data.
