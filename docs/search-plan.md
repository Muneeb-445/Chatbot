# Search Plan

Improve how the assistant finds answers in PDFs: add keyword search next to vector search (hybrid search), then add reranking if measurements show it helps.

**Status:** implemented (2026-12-27).

**Conditions:** open source tools only, 16 GB RAM, no dedicated graphics card, light CPU use, and the current embedding model.

## Where we are

Search uses vectors only: the 8 chunks closest in meaning, minus those scoring below 0.15.

Tested on our 28 questions (841 chunks, in memory). "Combined" is a simple rank formula (RRF):

| Answer found in | Vector (now) | Keyword (BM25) | Combined |
|---|---|---|---|
| Top 1 | 19 | 22 | 24 |
| Top 5 | 25 | 27 | 26 |
| Top 8 | 25 | 27 | 26 |
| Top 30 | 27 | 27 | 27 |

- Vector search misses 3 answers, ranked 9, 15 and 581. Keyword search ranks all three first.
- Keyword search misses 1 answer (rank 480), which vector search ranks first.
- Every answer is in the top 2 of at least one list, but the simple formula pushed one down to 25. How the lists are combined matters.

Limits of this test: it is small, nearly all about one report, and the questions may share the report's wording, which favours keyword search. PostgreSQL also ranks keywords differently from BM25.

## Target

```text
Question ─┬─> vector search  ──┐
          └─> keyword search ──┴─> combine ─> (rerank) ─> best chunks ─> chat
```

| Part | Choice | Why |
|---|---|---|
| Keyword search | PostgreSQL full-text search | Already in our database; no new service or library |
| Combining | Take from each list in turn, skipping duplicates | A top result of either list is never pushed out |
| Reranking (only if needed) | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Small (about 90 MB), English, and runs with the installed `sentence-transformers` |

Not used: Elasticsearch (another heavy service), a paid reranking API (sends documents outside), and larger rerankers such as `bge-reranker-v2-m3` (slow without a graphics card).

## Steps

### Step 1: a better test (done)

- [x] Add 28 new questions from three PDFs: 18 about pages of the report picked at random (skipping pages the old questions use), 7 about a refund policy and 3 about a small handbook.
- [x] Mark the groups `old`, `new` and `none`. Tune on `old` only and use `new` as the final check.
- [x] Add 5 questions that no PDF answers (`none`).
- [x] Extend `eval_search.py`: results per group for the top 1, 3, 5, 8 and 30, time per search, and how many chunks the unanswerable questions return.
- [x] Record the current scores.

The new questions were written by Claude in everyday wording, avoiding the PDF's own words. Questions from real users are still worth adding.

Answers found with the current vector search:

| Group | Top 1 | Top 3 | Top 5 | Top 8 | Top 30 |
|---|---|---|---|---|---|
| Old (28) | 19 | 22 | 25 | 25 | 27 |
| **New (28)** | 17 | 18 | 19 | **20** | 23 |

- Everyday wording is much harder: 20 of 28 instead of 25.
- Of the 8 new answers that are missed, 3 rank 9-30 and 5 rank below 30.
- Every unanswerable question still gets 4-8 chunks, so the 0.15 limit filters very little. Their best scores (0.18-0.50) overlap with those of real answers, so a higher limit alone would not separate them.
- A search takes about 20 ms.

**Reference lists get in the way.** The report's list of sources (pages 98 onward) makes up 284 of all 858 chunks and about a quarter of the results. Leaving it out in a trial raised the old group from 25 to 27 and the new group from 20 to 21.

### Step 2: hybrid search (done)

- [x] Back up the database and test the backup.
- [x] Keep reference lists out of the results (`ingestion/references.py`), measured on its own first. They are recognised by their content, not by page number. The assistant can still search them when the user asks about a document's sources.
- [x] Migration `20261227_003`: `is_reference` and a generated `search_vector` column on `document_chunks`.
- [x] Repository: a keyword query, filtered by `user_id`, that matches any word of the question.
- [x] Service: take results from both lists in turn, without duplicates, and return the best 8.
- [x] Weak matches: vector results need a score of 0.15, and keyword results must contain at least 15% of the question's word weight.
- [x] Tests, and the evaluation below.

Answers found in the top 8:

| Search | Old (28) | New (28) |
|---|---|---|
| Vector only | 25 | 20 |
| Without reference lists | 27 | 21 |
| **Hybrid** | **28** | **22** |

- PostgreSQL's own ranking gives rare words no extra weight, so the query calculates BM25 itself. On the old questions, keyword search alone found 28 in the top 5 this way, against 26 with `ts_rank`.
- The usual rank formula (RRF) put more old answers first (25 against 20) but found one fewer in the top 8. The chat reads all 8, so taking turns was chosen.
- First place got worse for the new questions (8 instead of 17), because the keyword result now often comes first and the answer second. The top 5 improved from 19 to 22.
- Unanswerable questions still get 1-8 chunks.
- A search takes about 0.1 seconds with 858 chunks. The keyword query reads all of the user's chunks, so check this again at tens of thousands.
- Existing PDFs had to be processed again once, to mark their reference lists.

### Step 3: decide on reranking (done)

**Decision: try reranking (step 4), and keep it only if it passes the test there.**

How many answers are in the combined list, by its length:

| Group | Top 8 | Top 20 | Top 30 | Top 40 | Top 60 |
|---|---|---|---|---|---|
| Old (28) | 28 | 28 | 28 | 28 | 28 |
| New (28) | 22 | 23 | 25 | 27 | 28 |

- The 6 missed answers rank 12, 21, 30, 32, 33 and 49. All are found, only too low, which is the problem reranking solves.
- 30 candidates would allow 25 of 28 at most, so step 4 tries 40 and 60.
- The 6 questions use other words than the PDF, such as "mushrooms and molds" for "fungi" or "heavier farming" for "agricultural intensification". A reranker may understand this better, but that is not certain.
- In the app, the chat model writes the search words, and may already use better ones. The evaluation does not cover this.
- The old questions cannot show an improvement in the top 8, only in the top 1-5. The new group has now been looked at closely, so it is less independent than before; fresh questions would be a fairer final check.

### Step 4: reranking (done)

**Result: added with 40 candidates, by choice.** It finds 24 or more new answers (passed) and loses no old ones (passed), but takes longer than the 1-second limit. The better answers were judged worth the wait.

`cross-encoder/ms-marco-MiniLM-L6-v2` (Apache 2.0, 91 MB), 2 threads:

| Search | New, top 1 | New, top 5 | New, top 8 | Old, top 1 | Old, top 8 | Extra time |
|---|---|---|---|---|---|---|
| Hybrid (now) | 8 | 22 | 22 | 20 | 28 | - |
| Reranking 40 | 18 | 25 | **26** | 27 | 28 | 1.4-1.7 s (3.4 s on battery) |
| Reranking 60 | 18 | 26 | **26** | 27 | 28 | not timed (5.1 s on battery) |

- Timed with the charger connected and on battery, where the CPU is much slower. A compressed (int8) model takes about 1.2 s on the charger and 3.2 s on battery, with nearly the same results.
- It missed the 1-second limit even in the best case, by a little. Accepting a longer wait is a choice between speed and quality, so it can be reconsidered.

**Search words written by the chat model** (the free option), new questions in the top 8:

| Model and variant | Hybrid | With reranking 40 |
|---|---|---|
| `gpt-oss-120b`, as the app works now | 22 | **25** |
| `gpt-oss-120b`, asked for technical terms in the field's description | 22 | - |
| `gpt-oss-20b`, separate "other words" field, not used | 19 | 22 |
| `gpt-oss-20b`, separate "other words" field, used in both searches | 23 | - |

- The free option does not reach 24, so it is not added. The larger model could not be tested with the separate field on the new questions (daily limit).
- `gpt-oss-20b` writes weaker searches: it sometimes drops the important word, and once it did not search at all. Its searches were tested with the extra field only.
- Reranking also helps with real chat-written searches: 3 more answers with either model.

**Groq models** (free plan, checked 2026-12-27): `gpt-oss-120b` and `gpt-oss-20b` allow 100 requests per day each, and a PDF question needs at least 2. `qwen/qwen3.8-27b` allows only 1,000 output tokens per minute, so it refuses the app's requests.

**In the app** (`integrations/reranker.py`, plugged in):

| Group | Top 1 | Top 3 | Top 5 | Top 8 |
|---|---|---|---|---|
| Old (28) | 27 | 28 | 28 | 28 |
| New (28) | 18 | 25 | 25 | 26 |

- A whole search takes 1.8-2.2 seconds. The first one after a start also loads the model (about 2 seconds). It uses about 120 MB of memory.
- `RERANK_ENABLED=false` in `.env` turns it off. If the model cannot be loaded or fails, search uses the hybrid order.
- It does not remove results for questions without an answer.

### Step 5: choose the limit and finish (done)

- [x] Compare limits of 5 and 8. **8 stays:** 5 finds one new answer fewer (25 against 26). It would send about 40% less text, so it is an option if tokens become a problem.
- [x] Ask 10 questions in the real chat (`gpt-oss-20b`, test database) and check the written answers.
- [x] Update `README.md` and `CLAUDE.md`.

**Chat answers:** 7 of 10 were good, including both questions that the PDF does not answer. In the other 3 the chat never searched: it answered from general knowledge or said it did not know. The system prompt now requires a search for questions about documents. After that, the 3 questions were asked twice each: all 6 searched, 5 gave an answer from the PDF (one of them incomplete), and 1 failed.

Still open:

- The failed answer searched 5 times until Groq returned an error, probably because the request grew past the limit of 8,000 tokens per minute. A limit on searches per question, set in code, would prevent this.
- The model sometimes adds details, such as "per month" for a price.
- Only 10 questions were asked, with the smaller model. Results vary between runs.

## What to expect

| Stage | Old 28 questions, top 8 |
|---|---|
| Now | 25 (measured) |
| Without reference lists | 27 (measured) |
| Hybrid search | 28 (measured) |
| With reranking | 28 (measured), and 27 of 28 ranked first |

28 of 28 is possible but not the goal: it is easy to tune for 28 known questions and still fail on new ones. The new questions from step 1 (20 of 28 at the start, 26 now) are the real result. Finding the right text also does not guarantee a correct answer, which is why step 5 checks the chat.

## Going back

Search code and the new column are separate from the stored text and vectors. To undo, restore the old code and run `alembic downgrade 20261226_002`; no PDF needs processing again.
