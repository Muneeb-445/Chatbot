# Logging Plan

Make the logs easy to read in the terminal, so it is clear what happened, what took time (tools or Groq), and how many tokens were used. Also close six gaps in what we record.

**Status:** implemented (2026-12-27).

**Conditions:** no new program or library, no user text in the logs, and no noticeable slowdown.

## Where we are

The app already logs useful events with a request ID, but each one is a long JSON line:

```text
{"timestamp": "2026-12-27T12:18:44.314087+00:00", "level": "INFO", "logger": "chatbot.llm", "message": "LLM provider request completed", "request_id": "a1b2c3d4e5f6...", "user_id": 1, "conversation_id": 12, "event": "llm_completed", "provider": "groq", "model": "openai/gpt-oss-20b", "attempt": 1, "duration_ms": 1402.11, ...}
```

The other format (`LOG_FORMAT=text`) is shorter but leaves out the time taken, the model and all other details.

### The six gaps

| # | Gap | Effect |
|---|---|---|
| 1 | Token usage is not logged | Cannot see what a question costs or how close we are to Groq's limits |
| 2 | Groq's error message is not logged | "429" can mean a daily limit, a per-minute limit, or a request that is too large |
| 3 | Tools are logged without their time | Cannot tell a slow search from a slow Groq answer |
| 4 | Time to the first word is not logged | This is the wait that users notice |
| 5 | Logs are not saved | They are gone when the terminal closes |
| 6 | `/api/health` never checks anything | It says "ok" while the database is down |

## Target

The same events go to two places:

| Place | Format | For |
|---|---|---|
| **Terminal** | Tables | Reading while the app runs |
| **File** (`backend/data/logs/app.log`) | JSON, one event per line | Looking back, and the report script |

The examples below use made-up numbers.

### 1. One row per event, in fixed columns

Rows appear live. `ID` is the start of the request ID, so rows of the same request can be matched when several run at once.

```text
TIME      LEVEL  ID      AREA    EVENT              TIME TAKEN  RESULT  DETAILS
--------  -----  ------  ------  -----------------  ----------  ------  ------------------------------
17:18:41  INFO   a1b2c3  chat    started                     -  -       user 1, chat 12
17:18:42  INFO   a1b2c3  groq    call                    0.6 s  ok      gpt-oss-20b, 1492 in, 55 out
17:18:44  INFO   a1b2c3  tool    search_documents        2.1 s  ok      8 results
17:18:46  INFO   a1b2c3  groq    call                    1.4 s  ok      gpt-oss-20b, 2890 in, 180 out
17:19:03  WARN   d4e5f6  groq    call                    0.2 s  failed  429: tokens per minute, limit 8000
17:19:10  INFO   0a1b2c  http    GET /api/tasks          0.01 s 200     -
```

### 2. A summary table after every chat answer

This is the main table: it shows where the time and the tokens went.

```text
CHAT a1b2c3 | user 1 | chat 12 | gpt-oss-20b | completed
STEP  WHAT                        TIME   SHARE  TOKENS IN  TOKENS OUT  RESULT
----  -------------------------  ------  -----  ---------  ----------  ---------
1     Groq: choose a tool         0.6 s    14%       1492          55  1 tool
1     Tool: search_documents      2.1 s    50%          -           -  8 results
2     Groq: write the answer      1.4 s    33%       2890         180  answer
-     Other                       0.1 s     2%          -           -  -
----  -------------------------  ------  -----  ---------  ----------  ---------
      TOTAL                       4.2 s   100%       4382         235
      First word after            2.9 s
```

"Other" is the time not covered by a step, so the table always adds up.

### 3. A summary table after every PDF

```text
PDF 6 | user 1 | 127 pages | 832 chunks | ready
STAGE                     TIME   SHARE
---------------------  -------  -----
Read text and tables    21.0 s    52%
Clean, chunk, embed     18.5 s    46%
Save                     0.7 s     2%
---------------------  -------  -----
TOTAL                   40.2 s   100%
```

### 4. A report over many requests

`python -m scripts.log_report --hours 24` reads the log files:

```text
LAST 24 HOURS       COUNT  AVERAGE  SLOWEST  FAILED
------------------  -----  -------  -------  ------
Groq calls             84    1.3 s    6.2 s       3
search_documents       31    2.1 s    4.4 s       0
First word             40    2.8 s    7.9 s       -

TOKENS BY MODEL      CALLS       IN      OUT
------------------  ------  -------  -------
gpt-oss-20b             84   198000    14000

GROQ ERRORS                          COUNT
-----------------------------------  -----
429 requests per day                     2
429 request too large                    1
```

## How existing events change

Every existing event stays in the JSON file with its current name. Only the terminal view changes.

| Area | Existing events | In the terminal |
|---|---|---|
| `chat` | `chat_started`, `chat_completed`, `agent_completed` | One row at the start, then the chat table; `agent_completed` only in the file, as the table replaces it |
| `groq` | `llm_completed`, `llm_rate_limited`, `llm_api_error`, `llm_connection_failed`, `llm_authentication_failed`, `llm_fallback_failed`, `llm_unexpected_error` | One row per call, with tokens or the reason for the failure |
| `tool` | `agent_tool_completed`, `agent_tool_failed` | One row per tool, now with its time |
| `search` | `reranking_completed`, `reranking_failed`, `reranker_loaded`, `reranker_load_failed` | One row |
| `pdf` | `document_processed`, `document_processing_failed`, `ocr_model_loading` | The PDF table, or an error row |
| `http` | `http_request_completed`, `http_request_failed` | One row; successful `/static/` and `/api/health` requests only in the file |
| `app` | `application_started`, `embedding_model_loading`, `embedding_model_loaded`, `rate_limit_redis_unavailable` | One row |

Messages from other libraries keep one row with their own text. Errors keep their full traceback under the row.

Duplicates are removed: uvicorn's access log (we log every request ourselves), the `httpx` line for each Groq request, and the model loading messages of `sentence_transformers`. Progress bars, which break the rows, and harmless font messages from PDFs are turned off too.

## Design

| Part | Choice | Why |
|---|---|---|
| Tables | Our own formatter in `core/`, with plain `-` and spaces | No new library, and the Windows terminal shows it correctly also when the output goes to a file |
| Live rows and summary | Rows as things happen, one table at the end | A full table cannot be drawn while several chats run at the same time |
| Collecting the steps | A small object that travels with the chat turn | Streaming moves between threads, so values stored per thread could be lost or mixed up |
| Token numbers | Read from Groq's last streaming message | Groq already sends them, so no extra request is needed |
| File | Python's `RotatingFileHandler`, 5 files of 5 MB | Built in, and never uses more than about 25 MB |

Settings in `.env`:

| Setting | Values | Default |
|---|---|---|
| `LOG_FORMAT` | `table`, `json`, `text` | `table`; use `json` on a server |
| `LOG_FILE` | A path, or empty for no file | `backend/data/logs/app.log` |

### Privacy

- Never log questions, answers, notes, PDF text, or search words. Tool rows show only the name, time and number of results.
- The filter that hides secrets stays. Today it hides every field with "token" in its name, so token counts would show as `[REDACTED]`. It will let through **whole numbers** in fields ending in `_tokens`, and nothing else.
- Failed database queries no longer show their values, which can contain notes or messages.
- Groq's error text is shortened, its organisation ID is hidden, and the part that can repeat the user's text (`failed_generation`) is never logged.
- The log file is inside `backend/data/`, which git ignores.

## Steps

### Step 1: record what is missing (gaps 1-4)

- [x] `ai/llm/base.py` and `groq.py`: pass on the token counts of each call. A mock reply has none and shows `-`.
- [x] `groq.py`: log the reason for every failure, the time each attempt took, and the wait before a retry separately.
- [x] `core/logging_config.py`: let token counts through the secret filter.
- [x] `ai/agent.py`: time each tool, count its results, and collect the steps of the turn.
- [x] `services/chat.py`: add the first-word time, the token totals and the steps to `chat_completed`. Log failed and interrupted chats too, with their status.
- [x] `services/documents.py`: time each stage of processing a PDF.

### Step 2: tables in the terminal

- [x] Add `core/log_tables.py`: the row layout and the chat and PDF tables.
- [x] Add `LOG_FORMAT=table` and make it the default. Long values are cut, so columns stay straight.
- [x] Use colour only for warnings and errors, and only in a real terminal.
- [x] Remove the duplicate lines and the noise listed above.

### Step 3: save the logs (gap 5)

- [x] Write JSON to `LOG_FILE` and replace the oldest file when the limit is reached.
- [x] If the file cannot be written, warn once and keep running.
- [x] Tests must not write to the real log file.

### Step 4: a real health check (gap 6)

- [x] `/api/health` checks PostgreSQL and Redis, waiting at most about 2 seconds.
- [x] Database down: status 503. Redis down: status 200 with `degraded`, because the app works without it.
- [x] Keep the `llm_mode` field, which the settings page uses. Never show addresses or error details.

### Step 5: report script

- [x] Add `backend/scripts/log_report.py` with the tables above. It skips damaged lines.

### Step 6: check and document

- [x] Ask real questions (about 5 Groq requests) and compare the table with a stopwatch and with Groq's own token numbers.
- [x] Run two chats at once and check that their rows and tables do not mix.
- [x] Search the log file for the text of the test questions; nothing should be found.
- [x] Set `LOG_FORMAT=table` in `.env` and `.env.example` (done with step 2, or the tables would not show).
- [x] Update `README.md` and `CLAUDE.md`.

Results with three real chats (5 Groq requests, `gpt-oss-20b`, test database):

| Chat | Stopwatch | Table | Tokens, Groq | Tokens, table |
|---|---|---|---|---|
| Refund policy PDF | not timed | 3.82 s | 4267 in, 232 out | the same |
| Bluebird handbook PDF | 2.91 s | 2.89 s | 3900 in, 183 out | the same |
| General question | 0.85 s | 0.82 s | 1571 in, 212 out | the same |

The last two ran at the same time and did not mix. No question text was found in the terminal or the file. Groq's refusals were tested with a fake client only, because none happened.

Each step includes its tests and can be used on its own.

## Done when

- One look at the terminal answers: what happened, what was slowest, and how many tokens it used.
- The steps in the chat table add up to the total.
- Every failed Groq call shows its reason.
- Logs are still there after a restart.
- No user text or secret appears in the terminal or the file.

## Not now

| Idea | Why not |
|---|---|
| Grafana and Prometheus | Two more programs for one user. Reconsider when the app is online |
| Tracing with OpenTelemetry | Most useful with several services; we have one |
| A log page in the app | It shows data about all users, so it needs an admin login first |
| Groq's remaining daily requests | Useful, but needs a different way of calling Groq. Can be added later |

## Going back

Set `LOG_FORMAT=json` and `LOG_FILE=` in `.env` to get the earlier output again, without the duplicate lines. The database does not change.

## Added later: waiting for Groq's limit (2026-12-27)

A request for 6 notes took 79 s, and the table showed Groq calls of up to 24 s marked "ok". Groq's library had waited and retried by itself, unseen.

- The library's own retries are off. Our code waits as long as Groq asks (at most 60 s per call), so every refusal is logged.
- The chat table shows `Waiting: limit` as its own row, the page shows "Waiting 14 s for the AI service's usage limit", and the report has a "Waiting for Groq" row.
- The new `create_notes` tool saves several notes in one call: 1 tool call instead of 6.
