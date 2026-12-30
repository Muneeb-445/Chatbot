# Model Switching and Usage Plan

**Status:** Part 1 done (steps 1 to 4, 2026-12-28). Part 2 waits for your decision

**Goal:** choose between Groq and Gemini models in the chat. Later also see how many of today's tokens are used, and get a warning before they run out. More models and services can be added easily.

The design is [chat-models-and-usage-limits.pdf](design/chat-models-and-usage-limits.pdf) (9 pages); "design p. 2" means a page of that PDF. Each step can be done on its own: "Do step N, then stop".

### Part 1: model switching

| Step | Result | Needs the Gemini key |
|---|---|---|
| [1](#step-1-list-of-services-and-models) | One list of services and models; both Groq models can answer | No |
| [2](#step-2-gemini) | Both Gemini models answer, with tools | **Yes** |
| [3](#step-3-model-menu) | Model menu in the message box | No |
| [4](#step-4-used-up-models-and-check-of-part-1) | A used-up model offers another one; Part 1 is checked and complete | **Yes** |

**Then stop and use the app for a few days.** Part 1 is complete without Part 2. Afterwards you decide if you still want Part 2.

### Part 2: usage and warnings

| Step | Result | Needs the Gemini key |
|---|---|---|
| [5](#step-5-count-the-tokens) | The backend knows how many tokens are used and left | No |
| [6](#step-6-usage-panel-and-warnings) | "62% left", usage panel, warnings | No |
| [7](#step-7-waiting-and-automatic-switching) | "Answer now with ...", automatic switching | No |
| [8](#step-8-final-check) | Compared with the design, tested with both real services | **Yes** |

| | After Part 1 | After Part 2 |
|---|---|---|
| Choose a model | Yes | Yes |
| When a model is used up | You see it when the service refuses | You are warned before |
| Percent left | No | Yes |
| Switching | You press a button | Also automatic, if you turn it on |

## The models

| Service | Name in the app | Model ID | Tokens per day | Tokens per minute | Text in the menu |
|---|---|---|---|---|---|
| Groq | GPT-OSS 120B | `openai/gpt-oss-120b` | 200,000 ([Groq's limit](https://console.groq.com/docs/rate-limits)) | 8,000 | Careful answers and long documents |
| Groq | GPT-OSS 20B | `openai/gpt-oss-20b` | 200,000 (Groq's limit) | 8,000 | Quick replies to everyday questions |
| Gemini | Gemini 3.5 Flash-Lite | `gemini-3.5-flash-lite` | **1,000,000 (our assumption)** | 250,000 | Long chats and many questions |
| Gemini | Gemini 3.1 Flash-Lite | `gemini-3.1-flash-lite` | **1,000,000 (our assumption)** | 250,000 | A second opinion |

- Each model has its own limit, so using one does not use up the others.
- Gemini 3.1 Flash-Lite may be [shut down from May 7, 2027](https://ai.google.dev/gemini-api/docs/deprecations). Removing it then is one entry in the list.
- A service without an API key in `.env` is not shown.

## Adding more models later

Everything about services and models is in **one file**, `ai/llm/models.py`. The menu, and in Part 2 the usage, warnings and automatic switching, read this list, so they need no change.

```python
PROVIDERS = [
    Provider(id="groq", name="Groq", base_url="...", key_setting="GROQ_API_KEY", llm=GroqLLM),
    Provider(id="gemini", name="Gemini", base_url="...", key_setting="GEMINI_API_KEY", llm=GeminiLLM),
]

MODELS = [
    Model(
        id="gemini-3.5-flash-lite",
        provider_id="gemini",
        name="Gemini 3.5 Flash-Lite",
        description="Long chats and many questions",
        # Part 2 adds:
        tokens_per_day=1_000_000,
        tokens_per_day_is_estimate=True,
        tokens_per_minute=250_000,
    ),
    ...
]
```

| You want to add | What to do |
|---|---|
| Another Groq or Gemini model | One entry in `MODELS` |
| A new service with an OpenAI-compatible API (many have one) | One entry in `PROVIDERS` with its address, its key in `config.py` and `.env`, and its models |
| A service with its own format | Also a small class in `ai/llm/` that translates it |

A new model must support tools (function calling). Test it with `scripts.eval` first.

## Decisions

| Topic | Choice | Why |
|---|---|---|
| Order | Switching first, usage later | Switching works without counting tokens, because a service says itself when its limit is reached |
| Models | Two from Groq, two from Gemini | Your choice |
| Percent | From tokens per day | Your choice |
| Gemini's daily tokens | 1 million, changed in one place | Your choice; Google's list shows no daily token limit |
| Gemini free plan | No notice in the app | You know and accept that Google may use the data. Worth adding if other people use the app |
| Shared code | One base class for OpenAI-compatible services; Groq and Gemini only add their differences | New services need little code |
| Gemini connection | Google's [OpenAI-compatible address](https://ai.google.dev/gemini-api/docs/openai) with the `openai` package | Same message format as Groq, so the agent and tools stay as they are |
| Where counts are kept (Part 2) | New PostgreSQL table `model_calls` | Our Redis forgets everything on restart |
| Your choices (model, warning, automatic switching) | On the user in PostgreSQL | Stay after sign-out, and are the same on the phone |
| Automatic switching (Part 2) | Off at first, as in the design | |

`model_calls` holds the model, time and tokens, never any user text. Rows older than 7 days are removed. The limits belong to the API key, so all users of the app share them and see the same percent.

## What the page needs from the backend

| Request | Part 1 | Part 2 adds |
|---|---|---|
| `GET /api/models` | Models and your saved choice | Tokens used and left, when they are full again |
| `PATCH /api/models/preferences` | Save the model | Save warning level and automatic switching |
| `POST /api/chat` with `model` | Which model answers this question. Without it: your saved model | |
| Chat events | `model_used_up`: which model, when it works again, which model to use instead | `waiting` and `model` (the app has switched) |

# Part 1: model switching

## Step 1: List of services and models

- [x] `ai/llm/models.py` with `PROVIDERS` and `MODELS`, as above
- [x] Base class for OpenAI-compatible services: move streaming, tool calls, retries, waiting and logs out of `groq.py`. It uses the `openai` package, also for Groq, so the `groq` package is no longer needed
- [x] `get_llm(model_id)` in `factory.py`; only models in the list are accepted
- [x] `GROQ_MODEL` in `.env` stays the model for users who have not chosen one
- [x] `LLM_MODE=live` means real models; `groq` keeps working with the same meaning, so your `.env` does not break
- [x] `model` in `ChatRequest`, and the model that answered in the saved message's metadata
- [x] Migration: the chosen model on the user. Router `models.py`, service, schema
- [x] Status on the Settings page checks the chosen model
- [x] Tests: unknown model, missing key, default model, and a made-up new service that is added with list entries only

**You can see:** the same question answered by both Groq models.

## Step 2: Gemini

**Before this step:** create a key in [Google AI Studio](https://aistudio.google.com/apikey) and write it into `.env` as `GEMINI_API_KEY=...`. Do not send it in the chat.

- [x] First, a small test of both models with the real key: text, one tool, several tools at once, streaming, token counts. If something does not work, we decide before building more
- [x] `ai/llm/gemini.py` with only the differences from the base class
- [x] Keep Gemini's *thought signature*. It comes with tool calls and must be sent back unchanged, or Gemini 3 models can [refuse the next request](https://discuss.ai.google.dev/t/openai-api-compatibility-broken-due-to-thought-signature-on-gemini-3-pro-preview/109823). Groq must not receive it
- [x] Gemini's errors in simple words: limit per minute, limit per day, wrong key
- [x] Logs name the service; `scripts.log_report` shows both
- [x] `scripts.eval --model ...` to compare models with the same questions
- [x] Tests with a fake Gemini; no test uses the real service

**You can see:** both Gemini models creating tasks and answering from a PDF.

**Result (2026-12-28), `scripts.eval` with the real services:**

| Model | Passed | Notes |
|---|---|---|
| Gemini 3.5 Flash-Lite | 24 of 24 | Two waits of almost a minute for the limit of 15 requests per minute |
| Gemini 3.1 Flash-Lite | 23 of 24 | Google's model was overloaded: 11 refusals (503) and 6 requests that hung. Two of the passed answers broke off after the work was done |

The app now gives up a request that is silent for 30 seconds and tries again.

## Step 3: Model menu

Design p. 1, 6 (light) and 7 (phone).

- [x] Shared component `Popover` (from the bottom on phones), also on `/dev/ui`
- [x] Button with the model's name next to "Attach PDF"; on phones "Attach PDF" becomes only the icon
- [x] Menu: name, description, check mark. The percent comes in step 6. It scrolls when there are many models
- [x] The choice counts from the next question; a running answer keeps its model
- [x] Works with the keyboard and a screen reader
- [x] The hint "Shift + Enter for a new line" is removed, as in the design
- "Switch when one runs out" is added in step 7, when it works

**You can see:** switching between all four models in the chat.

The Settings page now names the chosen model and shows its status.

## Step 4: Used-up models, and check of Part 1

Design p. 5 and 9 (phone).

- [x] When a service refuses because of its daily limit, show the red message: "GPT-OSS 120B is used up for now. Try again in about 19 min", with "Use Gemini 3.5 Flash-Lite"
- [x] The time comes from the service. Without one, the message says only "used up for today"
- [x] The button changes the model and answers the same question again, without saving it twice
- [x] The model offered is from the other service if possible, because its limit is separate
- [x] If the assistant had already changed something, such as creating tasks, the question is not answered again; the button only changes the model
- [x] Limits per minute stay as today: the app waits and says so
- [x] Tests with fake refusals; no need to use up your real limit
- [x] Compare design p. 1, 5, 6, 7 and 9: dark, light, phone
- [x] Older bug on very narrow phones (320 px): in the task card, "2 tasks created" overlaps "Undo all"
- [x] Same questions with all four real models: tasks, notes, PDF question, long chat
- [x] All tests, lint and build
- [x] README (with "How to add a model"), `.env.example` and CLAUDE.md updated

**Result (2026-12-28):** the same four questions (3 tasks, 2 notes, a PDF, a chat with 20 messages) were answered correctly by all four real models. A real daily limit was not reached during the tests: the message was checked with a made-up refusal, and Groq's daily refusal in the logs has the expected format. For Gemini only the limit per minute was seen for real.

**You can see:** the finished Part 1. Use it for a few days before deciding about Part 2.

# Part 2: usage and warnings

Start this only after Part 1 is finished and you want it.

## How usage is shown (Part 2)

Everything is based on **tokens used today** out of **tokens per day**:

```text
percent left = (tokens per day - tokens used today) / tokens per day

Example, GPT-OSS 120B:  (200,000 - 76,000) / 200,000 = 62% left
```

| Place | Design | App |
|---|---|---|
| Next to Send | 62 left | 62% left |
| Model menu | 94 left | 94% left |
| Usage panel | 62 of 100 requests left today | 76K of 200K tokens used today |
| Warn me at | Off, 20 left, 10 left | Off, 30%, 20%, 10% |
| Warning | 8 requests left today | 8% of today's tokens left |

### Where the numbers come from

| Number | Groq | Gemini |
|---|---|---|
| Tokens of each answer | Sent by Groq | Sent by Gemini |
| Tokens left this minute | Sent by Groq | Counted by the app |
| Tokens per day, total | On Groq's limits page | Our assumption: 1 million |
| Tokens used today | **Counted by the app** | **Counted by the app** |
| When it is full again | Calculated: Groq gives tokens back bit by bit, about 8,300 per hour | [Midnight Pacific time](https://ai.google.dev/gemini-api/docs/rate-limits) |

Groq sends the used tokens per day only when the limit is reached ("Limit 200000, Used 198555"). Until then the app must add them up. When Groq does send that number, the app corrects its own count with it.

So the number can be slightly wrong if the same API key is also used outside this app.

### What about limits on requests?

The services also limit requests per day: 100 on Groq and 500 on Gemini. The page does not show these, because tokens normally run out first. Your GPT-OSS 120B requests used about 3,170 tokens on average:

| | Token limit is reached after | Request limit |
|---|---|---|
| Groq | about 63 requests | 100 |
| Gemini, with 1 million | about 315 requests | 500 |

With many very short questions the request limit could come first. The service then refuses, and the app shows the model as used up, whatever the percent says.

### When Gemini's 1 million is used up

It is our number, not Google's, so Gemini may still answer. The app shows "0% left" and suggests another model, but **you can still send**. Send is turned off only when Google really refuses. For Groq, Send is turned off at 0%, because that limit is real.

## Step 5: Count the tokens

- [ ] Migration: `model_calls`
- [ ] Save the tokens of every request (question and answer), and tokens per minute from Groq's headers
- [ ] Groq: used tokens go down over time, as Groq gives them back. Correct the count when Groq reports the real number
- [ ] Gemini: start at 0 at midnight Pacific time; count tokens per minute ourselves
- [ ] A "daily limit reached" refusal marks the model as used up until it is free again
- [ ] A stopped answer may never report its tokens: use an estimate from the length of the text
- [ ] If counting fails, the chat still answers
- [ ] Tests: percent, a new day, Groq's correction, refusals, stopped answers

**You can see:** used tokens and percent in `GET /api/models`, compared with the Groq console and AI Studio.

## Step 6: Usage panel and warnings

Design p. 2, 3 and 8 (phone).

- [ ] Migration: warning level on the user
- [ ] "62% left" with a small ring next to Send, and the percent of each model in the menu
- [ ] Panel: "76K of 200K tokens used today", "Full again in 9 h 7 min", tokens this minute, the other models, "Warn me at"
- [ ] For Gemini the panel says "about 1M", because it is an estimate
- [ ] Heading and link follow the chosen model's service: "Groq Free plan", "Raise your limits on Groq"
- [ ] Yellow message at your warning level: "8% of today's tokens left on GPT-OSS 120B", with "Switch model"
- [ ] The red message from step 4 now also appears before you send, and Send is turned off as described above. Your text stays
- [ ] All models used up: the message says when the first one can be used again
- [ ] Numbers are loaded again after each answer and when you come back to the page

**You can see:** all messages, with made-up numbers in the tests and on `/dev/ui`. No need to use up your real limit.

## Step 7: Waiting and automatic switching

Design p. 4.

- [ ] While waiting: "Lots at once. I'll answer in 14 s." with a countdown, and "Answer now with Gemini 3.5 Flash-Lite"
- [ ] That button is shown only if the assistant has not changed anything yet. Otherwise starting again could create the same tasks twice
- [ ] The server stops waiting soon after you press Stop or change the model
- [ ] Shared component `Switch`. "Switch when one runs out" in the model menu, saved on the user: a used-up model is replaced by the one with the highest percent left, from either service, and the chat says which
- [ ] If a model runs out in the middle of an answer: continue with another model without repeating finished work. Test this between Groq and Gemini in both directions; if Gemini refuses it, only switch between questions
- [ ] Tests: nothing is created twice, used-up models are never chosen

**You can see:** the chat continuing with another model when one is used up.

## Step 8: Final check

- [ ] The remaining design pages compared (p. 2, 3, 4, 8): dark, light, phone
- [ ] Token numbers compared with the Groq console and AI Studio
- [ ] Automatic switching tried between both real services
- [ ] All tests, lint and build
- [ ] README and CLAUDE.md updated

# Not in this plan

- Limits for each user (needed only if other people use your API keys)
- Users entering their own API keys
- Adding or changing models on a page in the app; it is done in the list in the code
