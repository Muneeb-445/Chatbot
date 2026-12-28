# Frontend Plan: React Redesign

**Status:** all 12 steps done; only the check with your own account is open (2026-12-27)

**Goal:** replace the test frontend (plain HTML/CSS/JS) with a React app that follows the design PDF [personal-assistant-redesign.pdf](design/personal-assistant-redesign.pdf) (37 pages), built from separate feature modules.

"Design p. 5" means page 5 of that PDF. Each step below ends with something you can see and test, and can be done on its own: "Do step N, then stop".

| Step | Result |
|---|---|
| [1](#step-1-set-up-react-with-npm) | Empty React app runs with npm next to the old app |
| [2](#step-2-design-foundation) | Colours, fonts, logo and shared components |
| [3](#step-3-app-shell) | Sidebar, phone navigation, page addresses, API client |
| [4](#step-4-sign-in-and-create-account) | Sign in and Create account pages |
| [5](#step-5-notes) | Notes page |
| [6](#step-6-tasks) | Tasks page |
| [7](#step-7-documents) | Documents page |
| [8](#step-8-settings) | Settings page |
| [9](#step-9-chat-part-1-conversations-and-answers) | Chat: conversations and streaming answers |
| [10](#step-10-chat-part-2-task-cards-confirmations-and-errors) | Chat: task cards, confirmations, errors, PDF attachments |
| [11](#step-11-compare-everything-with-the-design) | Every page checked against the design |
| [12](#step-12-switch-over) | FastAPI serves the new app, the old one is removed |

Chat comes last because it is the hardest page and uses parts of Tasks and Documents.

## Decisions

| Topic | Choice | Why |
|---|---|---|
| Structure | Feature modules | Chosen by you; matches the backend's features |
| Build tool | Vite | Standard, fast, small setup |
| Language | TypeScript | Finds mismatches between page and API before running |
| Page addresses | React Router | Every page and chat gets its own address; Back and refresh work |
| Server data | TanStack Query | Loading, errors, caching and refreshing in one place |
| Styling | CSS Modules + CSS variables | The design has few colours and sizes; no extra framework to learn |
| Menus, dialogs | Radix UI (dialog, dropdown menu) | Keyboard and screen reader support is hard to write by hand |
| Icons | lucide-react | Close to the line icons in the design |
| Markdown | react-markdown + remark-gfm | Replaces our own `markdown.js`; does not run HTML from answers |
| Fonts | `@fontsource-variable/geist` and `geist-mono` | The design's fonts, served by us instead of Google |
| Code checks | Oxlint | Comes with Vite's template instead of ESLint; checks our import rules too |
| API types | openapi-typescript, run with npx | Creates the types from FastAPI, so they cannot drift apart. Not installed in the project, because it does not support TypeScript 7 yet |
| Tests | Vitest, React Testing Library, MSW (fake API) | |

No global state library: server data is in TanStack Query, and the little that remains (session, theme, running answer) fits in React context.

## Directory structure

```text
frontend/
├── package.json
├── vite.config.ts                # includes the /api proxy for development
├── tsconfig.json
├── oxlint.config.ts              # includes the import rules below
├── index.html
├── public/                       # favicon
└── src/
    ├── main.tsx                  # starts the app
    ├── app/
    │   ├── App.tsx
    │   ├── router.tsx            # all page addresses
    │   ├── providers.tsx         # query client, session, toasts, running answer
    │   └── layout/               # AppLayout, Sidebar, PhoneNav
    ├── modules/
    │   ├── auth/                 # sign in, create account, session
    │   ├── chat/                 # conversations, messages, streaming
    │   ├── tasks/
    │   ├── notes/
    │   ├── documents/
    │   └── settings/             # theme, assistant status, memories, account
    ├── shared/
    │   ├── ui/                   # Button, TextField, Dialog, Menu, PageHeader, ...
    │   ├── api/                  # client.ts, errors.ts, schema.d.ts (generated)
    │   ├── hooks/
    │   ├── lib/                  # dates, file sizes
    │   └── styles/               # tokens.css, global.css
    └── test/                     # test setup, fake API
```

Every module has the same shape, with only the folders it needs:

```text
modules/notes/
├── pages/           # NotesPage.tsx: puts the parts together
├── components/      # NoteList.tsx, NoteEditor.tsx, each with its .module.css
├── hooks/           # useNotes.ts, useNoteDraft.ts
├── api/             # notesApi.ts: the only file that calls /api/notes
├── types.ts
└── index.ts         # what other modules and app/ may use
```

### Import rules (checked by Oxlint, `oxlint.config.ts`)

```text
app  ──>  modules  ──>  shared
```

1. `shared` never imports from `modules` or `app`. `modules` never import from `app`.
2. A module uses another module only through its `index.ts`, never a file inside it.
3. No circles. Allowed between modules: `chat → tasks`, `chat → documents`, and any module `→ auth` for the session.
4. Code moves to `shared/` only when a second module needs it.
5. Components never call `fetch`. The path is component → hook → `api/` → `shared/api/client.ts`.
6. Each `index.ts` exports its pages with `lazy()`, so a page's code is loaded only when it is opened.
7. Inside a module, imports are relative (`../hooks/useNotes`); everything else starts with `@/`. A new module is added to the list in `oxlint.config.ts`.
8. Tests are next to the file they test (`NoteList.test.tsx`).

**New feature later:** copy the module shape, add its page to `app/router.tsx` and its link to the navigation. Nothing else changes.

Do not name any folder `data`: `.gitignore` ignores that name everywhere.

## Design values

Measured in the PDF (1280 x 860 screens; phone 390 x 844). They become CSS variables in `shared/styles/tokens.css`; components never use fixed colours.

| Variable | Dark | Light | Used for |
|---|---|---|---|
| `--bg` | `#0a0a0a` | `#ffffff` | page |
| `--panel` | `#111111` | `#fafafa` | sidebar, cards, inputs |
| `--raised` | `#18181b` | `#f4f4f5` | selected item, user message |
| `--border` | `#27272a` | `#e5e7eb` | lines, cards |
| `--border-strong` | `#3f3f46` | `#d4d4d8` | dashed areas, checkboxes |
| `--text` | `#ededed` | `#18181b` | main text |
| `--text-muted` | `#a1a1aa` | `#52525b` | secondary text |
| `--text-faint` | `#8b8b94` | `#6b6b74` | labels, dates |
| `--accent` | `#4a6fc4` | `#3f63b8` | main button, focus |
| `--icon-active` | `#8ca8e8` | `#3f63b8` | icon of the open page |
| `--success` | `#7fb596` | `#3b7355` | Ready, Connected |
| `--warning` | `#c9a66b` | `#8a6116` | Reading (the light colour is our choice, it is not in the design) |
| `--danger` | `#db8a8a` | `#a94444` | errors, Delete |

- **Fonts:** Geist for text; Geist Mono for page numbers, dates, IDs and file sizes.
- **Text sizes:** 12, 13, 14 (default), 15, 16, 18, 22, 28 and 32 px; 60 px for the sign-in headline.
- **Layout:** sidebar 240 px, header 64 px (phone 56 px), phone navigation 64 px, chat column about 750 px, note list 320 px.
- **Controls:** buttons and inputs 35-43 px high; phone buttons at least 43 px.

## What the design needs from the backend

The API already covers most of it. These parts are missing. Each is done in the step of its page, with backend tests.

| # | Design | Today | Change | Step |
|---|---|---|---|---|
| B1 | "Try again" on a failed PDF (p. 20) | No way to process a PDF again | `POST /api/documents/{id}/retry`, only for status `failed` | 7 |
| B2 | "Connected" / "Not connected" (p. 8, 23) | `/api/health` only says which mode is set, not if Groq answers | `GET /api/assistant/status`, signed-in users only: asks Groq for its model list (no tokens), remembers a good result for 60 s and a failure for 5 s, so that "Try again" really asks again | 8 |
| B3 | "Removes your ... documents" (p. 8) | The PDF files stay on the disk (known gap) | Delete the user's files with the account | 8 |
| B4 | "Try again" in chat (p. 11) | Sending again saves the question twice | A retry option in `POST /api/chat` that answers the last saved question | 10 |
| B5 | "No tasks were created" (p. 11) | True when the server sends an error, unknown when the connection breaks | No API change; different text per case (step 10) | 10 |
| B6 | Page addresses such as `/notes` | Only `/` returns the page | Return `index.html` for page addresses, but keep 404 for unknown `/api/...` | 12 |

No database migration is needed.

## Parts the design does not show

The app needs these, so I suggest a solution in the same style. **Tell me if you want something different; otherwise I will use the suggestion.**

| # | Missing in the design | Suggestion |
|---|---|---|
| Q1 | **Overdue tasks.** The groups are Today, Upcoming, No date | An "Overdue" group above Today, date in red. Without it, late tasks would disappear |
| Q2 | **Password when deleting the account** (p. 22 has only "Delete forever") | Keep asking for it, in a field next to the buttons. The API requires it, and it protects an unlocked laptop |
| Q3 | **Confirm deleting tasks or notes from chat** | A card under the answer: the question, the titles, Cancel and Delete |
| Q4 | **Steps and waiting** ("Searching your documents", "Waiting 14 s for the AI service's usage limit") | One grey line above the loading bars of p. 10 |
| Q5 | **Stopping an answer** | Send becomes Stop while an answer is being written, as today |
| Q6 | **Tags on notes** | A small line under the title. Chat can change tags, so they should be visible |
| Q7 | **Saving a note** (no Save button) | Save by itself one second after typing stops, with "Saving" / "Edited 27 Dec" / "Not saved" |
| Q8 | **New task and Edit task forms** | A dialog with title, description and date |
| Q9 | **What a click on a day does** (p. 5) | Show only that day's tasks; a second click shows all again |
| Q10 | **Attached PDF in chat** | A small label in the message box: file name and "Reading", then "Ready" |
| Q11 | **Phone: open note, recent chats** (clock icon, p. 31) | The note opens full screen with a back arrow; the clock opens a list with "New chat" |
| Q12 | **Small messages** ("Note deleted") | Toasts at the bottom |
| Q13 | **PDF with some unreadable pages** (status Ready with a warning) | An amber line on the card |

The light theme is shown for 6 screens and the phone only in dark. The other combinations follow from the colour variables.

---

## Step 1: Set up React with npm

**Result:** http://localhost:5173 shows an empty React page. The old app still works at http://localhost:8000.

- [x] Check that everything is committed
- [x] Rename `frontend/` to `frontend-old/` with `git mv`, and change `FRONTEND_DIR` in `backend/app/main.py`. The new app then has its final place from the start
- [x] Create the app with Vite's `react-ts` template and remove its sample code
- [x] Install the packages from [Decisions](#decisions)
- [x] Forward `/api` to `http://localhost:8000` in `vite.config.ts`, so no CORS change is needed
- [x] Create the folders, and add the `@/` shortcut for `src/`
- [x] Set up Oxlint with the import rules, and Vitest
- [x] Ignore `node_modules/` and `dist/` in `frontend/.gitignore`; keep `package-lock.json` in Git

The commands, run from the project folder:

```powershell
npm create vite@latest frontend -- --template react-ts
```

```powershell
cd frontend; npm install react-router @tanstack/react-query @radix-ui/react-dialog @radix-ui/react-dropdown-menu lucide-react react-markdown remark-gfm @fontsource-variable/geist @fontsource-variable/geist-mono
```

```powershell
cd frontend; npm install -D vitest jsdom @testing-library/react @testing-library/dom @testing-library/user-event @testing-library/jest-dom msw
```

Scripts in `package.json`:

| Command | Does |
|---|---|
| `npm run dev` | Runs the app with instant updates |
| `npm run build` | Checks the types and builds into `dist/` |
| `npm run lint` | Checks code and import rules |
| `npm test` | Runs the tests |
| `npm run api:types` | Creates `shared/api/schema.d.ts` from the running backend |

**Done when:** `dev`, `build`, `lint` and `test` all work, a forbidden import fails `lint`, and the old app still works.

## Step 2: Design foundation

**Design:** p. 1 (logo), colours and text on all pages.

- [x] Copy the PDF to `docs/design/`, so the pages mentioned here stay available
- [x] `tokens.css` with both themes, `global.css` with fonts and base styles
- [x] Theme choice System / Light / Dark. Keep today's saved name (`assistant_theme`), and apply it before the first paint so the page does not flash
- [x] `Logo` as SVG taken from the PDF, plus the version with smiling eyes (p. 12), and the favicon
- [x] Shared components:

| Component | Seen on |
|---|---|
| `Button` (main, outline, plain, danger), `IconButton` | all |
| `TextField`, `PasswordField` with Show, `Checkbox` | p. 2, 3, 5 |
| `Card`, `StatusDot`, `SegmentedControl` | p. 5, 7, 8 |
| `Banner` (red line, text, "Try again") | p. 11, 14, 17, 23, 24 |
| `EmptyState` (logo, title, text) | p. 12, 15, 18 |
| `Skeleton` (loading bars) | p. 10, 13, 16, 19 |
| `Menu` ("..."), `Dialog`, `ConfirmDialog`, `ToastProvider` with `useToast` | p. 4-7, Q8, Q12 |

- [x] A page at `/dev/ui`, only in development, that shows every component in both themes

**Done when:** `/dev/ui` looks like the design in both themes, and all components work with the keyboard.

## Step 3: App shell

**Design:** sidebar and header of p. 4-8, bottom navigation of p. 31-35.

| Address | Page |
|---|---|
| `/login`, `/register` | Sign in, Create account |
| `/` | Goes to `/chat` |
| `/chat`, `/chat/:id` | New chat, one conversation |
| `/tasks` | Tasks |
| `/notes`, `/notes/:id` | Notes, one note open |
| `/documents` | Documents |
| `/settings` | Settings |

- [x] `shared/api/client.ts`: adds the token, reads JSON, turns failures into one `ApiError` (status and text). FastAPI sends a list instead of a text for invalid input (422), so convert that too
- [x] Session in `modules/auth`: keep the token in `sessionStorage` under today's name; ask `/api/auth/me` at the start
- [x] When the server answers 401: stop a running answer, remove the token, **empty the query cache**, and go to `/login`. Otherwise the next user could see the previous user's data
- [x] After signing in, return to the page that was asked for (only addresses inside the app)
- [x] `AppLayout` with `Sidebar`: navigation, "Recent" with "+", e-mail link to Settings
- [x] `PhoneNav` below 768 px; the sidebar is hidden there
- [x] Load each page's code only when it is opened
- [x] A friendly page for unknown addresses and for crashes

**Done when:** every address opens an empty page in the right layout, Back and refresh work, and signed-out visitors land on `/login`.

## Step 4: Sign in and Create account

**Design:** p. 2, 3, 24, 30 (light), 36, 37 (phone).
**API:** `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me`
**Module:** `auth/`: `LoginPage`, `RegisterPage`, `AuthLayout`, `AuthPreview` (the example chat), `PasswordRules`

- [x] `AuthLayout`: left side with dots, headline, example chat and three benefits; on the phone only logo and headline
- [x] Sign in with e-mail, password and Show
- [x] Create account with the three password rules; "-" becomes a tick while typing. Same rules as the server: 8 characters, a letter, a number
- [x] Correct `autocomplete` values, so password managers work
- [x] Signed-in users who open `/login` go to `/chat` (done in step 3)

| Situation | What the user sees |
|---|---|
| Wrong e-mail or password (401) | "That email and password don't match. Check both and try again." |
| Too many attempts (429) | The server's text, which says to wait |
| E-mail already used, invalid input | The server's text at the top of the form |
| Passwords differ | Text under "Confirm password" |
| Sending | Button disabled, no double click |
| No connection | "Can't reach the server. Check your connection and try again." |

**Done when:** both pages match the design, and all rows of the table have a test.

## Step 5: Notes

**Design:** p. 6, 15 (empty), 16 (loading), 17 (search fails), 27 (light), 33 (phone).
**API:** `GET/POST /api/notes`, `PATCH/DELETE /api/notes/{id}`, `GET /api/notes/search?q=`
**Module:** `notes/`: `NotesPage`, `NotesPanel` (search and list), `NoteList`, `NoteEditor`, and `NoteDraft`: the text being edited and its saving. It is outside the components, so saving goes on after the note is closed

- [x] List with title, date and first line; the open note is highlighted and has its own address
- [x] Editor for title, text and tags, with "..." → Delete (asks first)
- [x] Saving by itself (Q7): one second after typing stops, and at once when another note is opened or the page is left. Only one save at a time, so an old one cannot overwrite a new one
- [x] "New note" opens an empty editor. The note is created with the first text; without a title it is called "Untitled note", because the server requires one
- [x] Search by meaning, 300 ms after typing stops; ignore answers to older searches
- [x] Phone: list first, then the note full screen with a back arrow

| State | What the user sees |
|---|---|
| Loading | Bars, p. 16 |
| No notes | "Write it down. Find it later.", p. 15 |
| Nothing found | "No notes matched your search." |
| Search fails | Banner and all notes, p. 17 |
| Saving fails | "Not saved" and "Try again"; the text stays in the editor |

**Done when:** a note can be created, changed, found and deleted, and quick typing followed by opening another note loses nothing (test).

## Step 6: Tasks

**Design:** p. 5, 12 (empty), 13 (loading), 14 (saving fails), 26 (light), 32 (phone).
**API:** `GET/POST /api/tasks`, `PATCH/DELETE /api/tasks/{id}`
**Module:** `tasks/`: `TasksPage`, `WeekStrip`, `TaskGroup`, `TaskItem`, `TaskDialog`, `groupTasks.ts`

- [x] Header with today's date and "1 due today, 3 to come." ("to come" counts later dates and tasks without a date, as in the design)
- [x] Open / Done switch with counts
- [x] Seven days from today, with a dot on days that have open tasks; click as in Q9
- [x] Groups: Overdue (Q1), Today, Upcoming, No date; empty groups are hidden
- [x] Tick a task: it changes at once. It goes back only if the server refuses it, such as for a deleted task; without a connection it stays (below)
- [x] "..." → Edit, Delete; "New task" opens the dialog (Q8)
- [x] Read dates such as `2026-12-27` as local dates. JavaScript reads them as UTC, which shows the wrong day in some countries
- [x] Update "today" when the page stays open past midnight

**Saving fails (p. 14):** the design promises "Your last change is kept on this device". The change stays visible and is stored in the browser until "Try again" works. Stored changes belong to one user and are removed at sign-out. This is for ticks (`taskTicks.ts`); when New task or Edit fails, the dialog stays open with the text.

**Done when:** all states match the design, and the grouping has tests for yesterday, today, tomorrow, no date and the end of the year.

## Step 7: Documents

**Design:** p. 7, 18 (empty), 19 (loading), 20 (all states), 28 (light), 34 (phone).
**API:** `GET/POST /api/documents`, `DELETE /api/documents/{id}`, **new:** `POST /api/documents/{id}/retry`
**Module:** `documents/`: `DocumentsPage`, `DocumentCard`, `DocumentArt` (the drawn pages), `UploadArea`, `useUploadDocument`

Backend first:

- [x] B1: the retry endpoint. It sets the status to `processing` and starts the same background job as an upload. Tests: another user's PDF, a PDF that is not `failed`, and two clicks at once
- [x] Shorten the stored message for scans to "No readable text found", as in the design

Then the page:

- [x] Cards in 3 columns, 1 on the phone, with a drawing (the same for every PDF, not a real preview)
- [x] Upload with the button, the dashed area, or by dropping a file; check type and 20 MB before sending
- [x] Check the status every 1.5 s, only while a PDF is being processed
- [x] "Ask about this" opens a new chat with a prepared question that the user can change before sending. The question is sent along as `NewChatState` (`shared/lib/newChat.ts`); showing it is part of step 9
- [x] "..." → Delete (asks first)

| Server status | On the card |
|---|---|
| `uploading`, `processing` | Amber "Reading", "You can ask once it's ready" |
| `ready` | Green "Ready", "Ask about this" |
| `ready` with a message | The same, plus an amber line (Q13) |
| `failed` | Red message, "Try again" |

A PDF can stay on "Reading" forever if the server stops while processing it (known gap). This plan does not fix that; the user can delete the PDF and upload it again.

**Done when:** all four rows match p. 20, and a real PDF goes from upload to "Ask about this".

## Step 8: Settings

**Design:** p. 8, 21 (memories), 22 (delete), 23 (Groq not reachable), 29 (light), 35 (phone).
**API:** `GET/DELETE /api/memories`, `DELETE /api/memories/{id}`, `POST /api/auth/logout`, `DELETE /api/auth/account`, **new:** `GET /api/assistant/status`
**Module:** `settings/`: `SettingsPage`, `AccountHeader`, `ThemePicker`, `AssistantStatus`, `MemoryList`, `DeleteAccount`

Backend first:

- [x] B2: `GET /api/assistant/status` returns `connected`, `not_connected` or `mock`. It never returns the key or Groq's error text. Short time limit, so the page does not hang
- [x] B3: delete the user's PDF files with the account. The database goes first; a file that cannot be deleted is logged and does not stop the deletion

Then the page:

- [x] E-mail with first letter, Sign out
- [x] Three theme cards with a small preview
- [x] Assistant status with a dot; in mock mode "Offline test mode" instead of the Groq text
- [x] Memories with Forget, and Clear all (asks first)
- [x] Delete account in two steps with the password (Q2)

The banner on p. 23 says "Chat is paused until it reconnects". I suggest **not** blocking the chat: the status can be up to 60 s old, and a blocked chat would be worse than one failed message. Text: "Tasks and notes still work. Chat may not answer until it reconnects."

**Done when:** all states match the design, and a wrong Groq key shows "Not connected".

## Step 9: Chat, part 1: conversations and answers

**Design:** p. 9 (new chat), 10 (waiting), 4 and 25 (answer), 31 (phone).
**API:** `GET /api/conversations`, `GET/PATCH/DELETE /api/conversations/{id}`, `POST /api/chat` (stream)
**Module:** `chat/`: `ChatPage`, `NewChat`, `MessageList`, `UserMessage`, `AssistantMessage`, `Citations`, `Composer`, `ConversationMenu`, `RecentChats`, `streamChat.ts`, `ChatStreamProvider`

- [x] Put the question from "Ask about this" (`NewChatState`) into the message box, without sending it
- [x] New chat with the greeting and three cards. A card fills in the message box instead of sending at once, because "Plan my week" needs the user's own words
- [x] "Chat" in the navigation returns to the last open chat; "+" starts a new one
- [x] Recent chats in the sidebar (list done in step 3); "..." in the header → Rename, Delete. On the phone, the clock opens the list (Q11)
- [x] Message box: Enter sends, Shift + Enter makes a new line (on phones Enter makes a new line, because they have no Shift + Enter), grows with the text, up to 8,000 characters
- [x] `streamChat.ts` reads the stream and has its own tests: events cut in the middle, several events at once, special characters cut in half
- [x] Loading bars until the first word, with the current step above them (Q4)
- [x] Answers as Markdown; code, tables and long links must not break the layout
- [x] Sources grouped by file with sorted page numbers: "Company_Policy_Manual.pdf p. 2, 4, 5, 8"
- [x] Stop button (Q5)
- [x] Follow the text while it is written, unless the user has scrolled up

| Event from the server | What the page does |
|---|---|
| `conversation` | Shows the title, changes the address to `/chat/:id`, refreshes Recent |
| `status`, `step` | Shows the current step or wait |
| `token` | Adds text |
| `task_created`, `confirmation` | Step 10 |
| `error` | Step 10 |
| `done` | Shows the sources, refreshes the data that may have changed |

Two details that are easy to get wrong:

1. **Opening another page must not stop the answer.** The server saves an answer only when it is complete. So the running answer lives in `ChatStreamProvider` (`chatStore.ts`), above the pages, as in the old app where the chat was only hidden.
2. **Changing the address from `/chat` to `/chat/:id` must not restart the page**, or the running answer disappears.

**Done when:** a real question about a PDF is answered with sources, also after switching to Tasks and back while it is written.

## Step 10: Chat, part 2: task cards, confirmations and errors

**Design:** p. 4 (tasks created), 11 (no reply), 31 (phone).
**API:** `DELETE /api/tasks/{id}`, `POST /api/tasks/bulk-delete`, `POST /api/notes/bulk-delete`, `POST /api/documents`, **changed:** `POST /api/chat`

Backend first:

- [x] B4: retry in `POST /api/chat`. It answers the last question of the conversation without saving it again, and is refused when that question already has an answer

Then the page:

- [x] One card for all tasks of an answer: "4 tasks created", Undo for each, Undo all, View tasks
- [x] A task that is already gone counts as undone. This happens when an old chat is opened again
- [x] Confirm card for deleting tasks and notes (Q3). Closed after a page reload, because the tasks and notes may have changed since
- [x] After an answer, refresh tasks, notes and memories, so the other pages are up to date
- [x] Attach PDF (Q10), with the upload from the `documents` module. Send waits until the PDF is read, and its name is added to the question, because the assistant sees only text
- [x] "No reply came back" with "Try again":

| Situation | Text | "Try again" does |
|---|---|---|
| The server sent `error` | "Your message is saved and no tasks were created." plus the reason, such as the daily limit | Retry (B4) |
| The connection broke during the answer | "The connection was lost. Some changes may already be saved." | Reloads the chat first, then retries if there is still no answer. Only for the last question of a chat |
| Refused before saving (429, no connection) | "Your message was not sent." | Sends it again |

**Done when:** "create 4 tasks", Undo, Undo all, and "delete all my notes" work with real Groq, and a retry never saves the question twice (test).

## Step 11: Compare everything with the design

- [x] Every PDF page next to a screenshot at the same size: 1280 x 860 and 390 x 844
- [x] All pages in dark and light, and at 768 px, 1024 px and 1920 px, which the design does not show
- [x] Every page with the keyboard only, visible focus, and readable contrast
- [x] Long content: 100 chats, 200 tasks, a 20,000 character note, a very long file name
- [x] Two users one after the other in the same browser: nothing of the first is visible to the second
- [x] List all remaining differences for you to decide

Text positions, sizes and colours were measured in the app and in the PDF. Most are now within 2 px, a few on phones within 4 px. Differences that stay, on purpose:

| Page | Design | App | Why |
|---|---|---|---|
| Notes | No tags | "Add tags" line, so the text starts 17 px lower | Notes have tags |
| Delete account | Two buttons | Also asks for the password | Q2 |
| Sidebar | All chats grey | The open chat is brighter | Shows where you are |
| Chat, waiting | "Send" | "Stop" | An answer can be stopped |
| Settings, Groq not reachable | "Chat is paused until it reconnects" | "Chat may not answer until it reconnects" | Chat is not blocked |
| Documents | "Upload PDF" in 13 px | 14 px | Like "New task" and "New note" |
| Phone | Input text 14 or 15 px | 16 px | iPhones zoom in on smaller text |
| Every page | - | "Skip to content" with the first Tab | With 100 chats, the keyboard needs over 100 steps through the sidebar |

## Step 12: Switch over

- [x] B6: FastAPI serves `frontend/dist`: files from `/assets/`, and `index.html` for page addresses. Unknown `/api/...` addresses still return a JSON 404
- [x] Caching: `index.html` is always checked again; files in `/assets/` have unique names and can be kept
- [x] Hide `/assets/` in the terminal log, as `/static/` is today (`core/log_tables.py` and its test)
- [x] Clear message when `dist/` does not exist: "Run npm run build"
- [x] Check with real Groq and a real PDF
- [ ] Check with your own account (only you can sign in)
- [x] Delete `frontend-old/`
- [x] Update `README.md` (Node.js, `npm install`, `npm run build`, development with two terminals) and `CLAUDE.md` (structure, import rules, commands)

**Going back:** the old frontend is in Git, in the folder `frontend/` of commit `98e15bc`.

## Not part of this plan

- Choosing the Groq model in Settings (set aside earlier). The "Assistant" part of Settings has room for it.
- Staying signed in after the browser closes. As today, every new tab needs a sign-in, which is more noticeable now that pages have their own addresses.
- PDFs stuck on "Reading" after a server crash.
