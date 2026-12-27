# PDF Ingestion Plan

Improve how uploaded PDFs become searchable text: better extraction, a real cleaning step, and chunks that fit the embedding model.

**Status:** implemented (2026-12-26).

**Conditions:** open source tools only, 16 GB RAM, no dedicated graphics card, limited disk space, and the current embedding model (`all-MiniLM-L6-v2`, 384 dimensions).

## The problems

| Problem | Effect |
|---|---|
| Chunks are 500 words, but the model reads at most 256 tokens | About 60% of the text in our 127-page PDF is ignored by search |
| Tables become plain text | `Basic $10 5 GB`: empty cells disappear and columns no longer line up |
| Line breaks are removed before chunking | Headings and paragraphs are lost |
| Headers, footers and characters such as `oﬃce` are not cleaned | Noise in the chunks |
| Scanned pages are skipped silently | A partly scanned PDF is marked `ready` without a warning |
| Password-protected PDFs pass the upload check | They fail later with an unclear message |

## Target pipeline

```text
PDF -> extract (text, tables, OCR) -> clean -> recursive chunks -> current model -> PostgreSQL
```

| Part | Choice | Why |
|---|---|---|
| Text and headings | `pypdfium2` (comes with pdfplumber) | About 12 times less CPU time than `pypdf`, keeps line breaks, and provides font sizes |
| Tables | `pdfplumber` | Finds tables, but is slow, so it only runs on pages with a grid of lines |
| Scanned pages | `RapidOCR` (Apache 2.0) | Runs without a graphics card; about 160 MB on disk with OpenCV |
| Chunking | Our own recursive chunker | Little code, so LangChain is not needed |

Not used: Docling (heavy AI models without a graphics card), PyMuPDF (AGPL or paid license), and an LLM for chunking (slow, or sends documents to an outside service).

## Why recursive chunking with 150 tokens

Tested on our 127-page PDF: 5 sets of 468 short passages, checking whether search returns the right page.

| Method | Max tokens | Right page in top 5 | Time |
|---|---|---|---|
| Current (500 words) | none | 46% | 12 s |
| Sentence | 220 | 65% | 39 s |
| Recursive | 220 | 64% | 41 s |
| Semantic | 220 | 68% | 183 s |
| Sentence | 150 | 70% | 41 s |
| **Recursive** | **150** | **70%** | 45 s |

- Chunk size mattered more than the method. Semantic chunking was about 4 times slower and no better than the others at a similar chunk size.
- Recursive and sentence chunking scored the same because few headings and paragraphs were detected in this PDF. Recursive should help more on well-structured documents, but that is not proven yet.
- This was one PDF and text fragments, not real questions. Step 1 checks the choice properly.

## Steps

### Step 1: measure first

- [x] Write 20-30 real questions with the correct document and page.
- [x] Add `backend/scripts/eval_search.py`, which reports how often the right page and the answer itself are in the top 5.
- [x] Record the result of the current pipeline (below). Run the script again after steps 2, 3 and 4.

Questions about private documents must not be committed; keep them in `backend/data/search_questions.json`, which git ignores.

Result with 28 questions, 25 about the 127-page PDF and 3 about a CV. The current pipeline is the number to beat; the other rows are a trial of plain sentence chunks, before any extraction or cleaning work.

| Chunks | Right page first | Right page in top 5 | Answer text in top 5 | Characters given to the chat |
|---|---|---|---|---|
| **Current (500 words)** | **15** | **19** | **17** | 11,857 |
| Sentence, 220 tokens | 16 | 21 | 21 | 4,014 |
| Sentence, 150 tokens | 21 | 24 | 22 | 2,857 |
| Sentence, 100 tokens | 20 | 22 | 22 | 1,893 |

- 150 tokens stays the choice. With 28 questions, a difference of one or two is not meaningful.
- With 10 results instead of 5, 150-token chunks reach 26 right pages and 23 answers, still with less than half of today's text (5,433 characters).

### Step 2: extraction (`ingestion/loaders/`)

- [x] Mark headings with `# ` and write table rows as separate paragraphs, so pages stay simple strings.
- [x] Find headings by font size, bold text and section numbers.
- [x] Write each table row with its column names: `Plan: Basic | Price: $10`. Empty cells are left out. The same table is not repeated as plain text.
- [x] Use OCR only on pages with almost no text. Load it only when needed, one page at a time.
- [x] Reject password-protected PDFs at upload with a clear message.
- [x] Report unreadable pages, for example "3 of 10 pages had no readable text". The Documents page already shows `error_message` for any status, so no new column is needed.
- [x] Measure the time and memory of `pdfplumber` and OCR on this laptop before keeping them.
- [x] Limit the load: one PDF at a time, 2 CPU threads (`MAX_CPU_THREADS`), and OCR for at most 30 pages per PDF (`MAX_OCR_PAGES`).

Measured on this laptop:

| What | Result |
|---|---|
| Text of all 127 pages | about 1 s of CPU time (`pypdf`: about 12 s) |
| Tables on 15 pages | about 8 s of CPU time |
| Whole 127-page PDF with embeddings | 57 s, using 2 of 12 CPU threads |
| OCR | 10-18 s per page with 2 threads, 99.8% of words right on a normal page, about 700 MB of memory |

Search result: right page first 19/28, right page in top 8 26/28, answer text in top 8 25/28. The total did not change, but both questions about a table are now answered.

### Step 3: cleaning (new `ingestion/cleaner.py`)

- [x] Replace special characters with plain ones (`oﬃce` -> `office`), using Unicode NFKC only for characters whose meaning does not change. `x²` and `¼` stay.
- [x] Remove invisible and control characters, including NUL, which PostgreSQL cannot store.
- [x] Join words split across lines (`reim-` + `bursement`), but keep real hyphens such as `non-refundable`.
- [x] Remove page numbers and repeated headers and footers. The first copy of a header stays, and short documents only lose clear page numbers such as `Page 1 of 2`.
- [x] Rebuild paragraphs from line ends, bullets, section numbers and wide spaces.
- [x] Remove dotted lines from tables of contents.
- [x] Stay fast on strange input, so a PDF cannot block processing.

Result: right page first 19/28, right page in top 8 26/28, answer text in top 8 25/28.

`pypdf` returns most pages of the 127-page PDF as one long line. The cleaner now finds 580 paragraphs in it, but headings cannot be told apart from text. Step 2 should fix this with font sizes.

### Step 4: recursive chunking (`ingestion/chunker.py`)

- [x] Split by paragraph, then sentence, then word, only going smaller when a piece is too long.
- [x] Start a new chunk at each heading, and repeat the heading in every chunk of a long section.
- [x] Limit chunks to 150 tokens, counted with the embedding model's own tokenizer through `integrations/embeddings.py`.
- [x] Join very small neighbouring pieces.
- [x] Repeat one sentence between chunks when a long paragraph is split.
- [x] Never split a table row unless it is longer than the limit by itself.
- [x] Keep chunks within one page, so citations stay correct.
- [x] Give the chat enough text: return 8 results instead of 5. Adding neighbouring chunks was not tried.
- [x] Update `summarize_documents` in `services/documents.py`: at most 30 excerpts, spread evenly over the document. Short documents are included in full.

Result: right page first 20/28, right page in top 8 25/28, answer text in top 8 23/28, 4,379 characters given to the chat. Limits of 120 and 180 tokens scored about the same.

### Step 5: process existing PDFs again

- [x] Back up the database.
- [x] Add `backend/scripts/reprocess_documents.py`, which processes stored PDFs again. Replace a document's old chunks in one transaction, only when the new ones are ready.
- [x] No migration was needed: the vector size stays 384.

Result: all 5 PDFs replaced, 171 -> 866 chunks.

### Step 6: tests

- [x] Unit tests for the cleaner and the chunker, including the token limit.
- [x] Small test PDFs: normal, table, repeated headers, scanned, mixed and password-protected.
- [x] Run all tests and the evaluation script, then try an upload and a question in the app.
- [x] Update `CLAUDE.md` (keep the directory structure and add the new file), `README.md` and `requirements.txt`.

## Done when

- No chunk is longer than the model's 256-token limit.
- The real questions find the right page more often than today.
- Every PDF ends as `ready`, `ready` with a clear warning, or `failed` with a clear reason.
- All tests pass.

## Risks

| Risk | What we do |
|---|---|
| Large PDFs take minutes, so a restart is more likely to leave one stuck in `processing` | Known gap. Fix it with the background worker before going online |
| OCR uses too much memory | One page at a time; measure in step 2 |
| Cleaning removes real content | Only remove lines that repeat on most pages, and test it |
| New chunks are worse for some documents | Compare the step 1 results before processing existing PDFs again |

## Later, only if needed

- Combine vector search with PostgreSQL keyword search, for names, codes and numbers.
- Semantic chunking for long text without headings, such as transcripts.
- A stronger embedding model, which needs a migration and processing every document again.
