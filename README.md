# Naira Ledger

**[Open the live demo](https://naira-ledger-theta.vercel.app/)** | [Architecture](#architecture) | [SQL guard tests](api/tests/security/test_sql_guard.py) | [Local setup](#start-locally)

Import a Nigerian bank statement as a CSV or PDF to explore spending by category, review unusual transactions and ask questions in plain English.

**Try the sample statement.** Open the demo, choose **Try a sample statement** and review the transport transactions. Ask how much you spent on transport in October 2025, then compare the answer with the transaction list. Use synthetic data in the public demo.

## How a question becomes an answer

1. FastAPI normalises the statement and stores amounts in kobo.
2. [The question service](api/app/services/questions.py) uses LangGraph to turn a question into a proposed SQL query.
3. [The SQL guard](api/app/security/sql_guard.py) checks the query before SQLite runs it against the selected statement. The backend formats the result for the dashboard.

You can import and review transactions locally without model credentials. The question feature requires a configured model.

## Start locally

Install Python tooling through uv and use Node.js 24 with npm. From the repository
root, open two terminals. Start the API in the first.

```sh
cd api
uv sync --locked
uv run uvicorn app.main:app --reload
```

In the second, start the Next.js client.

```sh
cd web
npm ci
npm run dev
```

Open [the dashboard](http://localhost:3000) or [FastAPI docs](http://localhost:8000/docs).
Use the localhost hostname for the dashboard. CORS allows that origin on port 3000.
The API URL defaults to http://localhost:8000. Set NEXT_PUBLIC_API_URL in
`web/.env.local` before starting or building if the API address changes.

For live questions, copy `api/.env.example` to `api/.env` if absent. Set
`LLM_PROVIDER=groq` and `GROQ_API_KEY`, or `LLM_PROVIDER=google` and
`GOOGLE_API_KEY`. Restart FastAPI. Model names are configurable with
`GROQ_MODEL` and `GOOGLE_MODEL`. Check your provider's quota and billing settings.
Keep credentials out of frontend variables and Git.

## Try it

1. Choose `api/tests/fixtures/signed.csv` and select **Analyse statement**.
   Six transactions total ₦52,000.00 in and ₦11,010.75 out.
2. Select **Flagged only**. The second ₦1,500 ride has the same time, direction,
   description and amount as the first. Both remain in the totals.
3. With a model key configured, open **Ask your statement** and ask “How much did I spend on transport in October 2025?”
   The expected total is ₦3,000.00. Table filters affect only the displayed rows.
4. Select **Upload another statement** and choose `split.csv`. Chat history resets.
   The same question now has an expected total of ₦2,500.00.

## PDF statements

Select **Analyse statement** with a text-based PDF. If the file requires an opening
password, enter it in the masked field and select **Unlock and analyse**. A wrong
password clears the field and keeps your file selected. The synthetic two-page
example [locked.pdf](api/tests/fixtures/locked.pdf) uses `demo-only` and should
show three transactions with ₦261.00 in debits.

The API accepts a multipart file and optional `password` form field at `POST /upload`.
It returns HTTP 422 with `detail.code = pdf_password` when a password is needed or
incorrect. The API opens the PDF in memory. It does not store the password or send
the file to a model. The imported transaction data is stored **unencrypted** in SQLite.
Only use a trusted local API or HTTPS.

The limit is 2 MiB per file and 100 pages per PDF. Use statements with selectable
text, a ruled or aligned table and a header on each transaction page. The parser
can skip a clearly labelled opening summary without transaction rows. It recognises
headings such as Trans. Date, Remarks, Debits and Credits, as well as Posting Date,
Particulars, Money In and Money Out. It prefers the transaction date over the value
date. Scans and unsupported layouts may require a CSV export.
Compare the imported counts and totals with your original statement, especially
when the bank uses a new layout.

## Architecture

```mermaid
flowchart LR
    UI[Next.js] -->|POST /upload| CSV[FastAPI CSV and PDF ingestion]
    CSV --> Rules[Normalisation and categories]
    Rules --> DB[(SQLite per statement)]
    UI -->|GET /transactions and /flags| Review[Review and flag rules]
    Review --> DB
    UI -->|POST /ask| Graph[LangGraph]
    Graph --> Gateway[LangChain model gateway]
    Gateway --> Guard[SQL validation]
    Guard -->|Read-only SELECT| DB
    Guard -->|Error feedback up to three retries| Graph
    DB --> Format[Local answer formatting]
    Format --> UI
```

- The parser expects UTF-8 CSV up to 2 MiB with an optional preamble, date,
  description and either signed amount or debit and credit. Balance is optional.
  Supported dates are DD/MM/YYYY and DD-Mon-YYYY with optional local times.
  A malformed transaction rejects the upload. Money is integer kobo. The UI
  uses lossless JSON parsing and BigInt for statement amounts.
- Ordered narration rules assign categories. Flags identify possible duplicates,
  fees over ₦500 and non-fee debits over three times the category median when
  there are at least five debits. These heuristics can miss issues or flag valid payments.
- Chat shows the last two exchanges. LangGraph sends SQL through sqlglot and SQLite
  restrictions on every attempt. Queries use a single transactions table with
  restricted functions, a work budget and a 1,000-row limit. The chat displays up
  to ten rows. A valid query can still answer the wrong question.

## Live demo

[Open Naira Ledger](https://naira-ledger-theta.vercel.app) and choose **Try a sample statement**.
Vercel serves the [Next.js frontend](https://github.com/BigOTF/naira-ledger/tree/vercel-web/web). Render hosts the FastAPI service, which may take a moment to wake up. Neon hosts PostgreSQL. The local benchmark report stays private.
For the opt-in public smoke test, run
`npm exec -- playwright test --config=playwright.live.config.ts` in `web/`.
It creates fresh guest sessions and removes the synthetic statements it imports.

The Blueprint creates one Free web service. Set NEON_DATABASE_URL to a direct
Neon connection string with pooling disabled. Production startup uses it as
DATABASE_URL for both Alembic and the API, with certificate and hostname checks.
Local Compose continues to use DATABASE_URL. Keep STATEMENT_KEY unchanged and
back it up securely. Losing it makes saved statements unreadable.
The previous Render database is a stale snapshot after cutover. Never point
the app back at it without reconciling newer writes. Use synthetic data for demos.
Render supplies RENDER_EXTERNAL_URL.
For a custom domain set WEB_ORIGIN to the exact HTTPS origin.

With LEDGER_DEMO=1 the four suggested questions run guarded queries locally.
For free-form chat set LLM_PROVIDER to groq or google and add GROQ_API_KEY or
GOOGLE_API_KEY to the web service environment. Save and deploy. Do not commit
credentials, upload a complete local environment file or expose keys to Next.js.

## Single-service container

For local Docker Compose, set POSTGRES_PASSWORD to a random hex value and
STATEMENT_KEY to a different, persistent 64-character random hex key in the
shell. Run `docker compose up --build` from the root and open
`http://localhost:8000`. Keep both secrets for subsequent starts. PostgreSQL
uses a named volume. The container runs migrations on startup and serves the
Next.js export and API together. GitHub Actions checks the application, browser
flows and Compose health on pushes and pull requests.

## PostgreSQL setup

Run from `api/` with a new private PostgreSQL database. Keep `DATABASE_URL`
and `STATEMENT_KEY` (64 random hex characters) outside Git. Generate the key
once with `uv run python -c "import secrets; print(secrets.token_hex(32))"`
and back it up separately. Losing the key loses access to encrypted statements.
Use verified TLS for remote database connections. Set `WEB_ORIGIN` to the
exact frontend origin. Set `LEDGER_PRODUCTION=1` for HTTPS deployments and
serve frontend and API on the same site. PostgreSQL sessions use Secure cookies.
Never put database credentials or the key in a NEXT_PUBLIC variable.

1. Back up existing data and pause writes. Run `uv sync` and
   `uv run alembic upgrade head` against the new database.
2. Optionally run `uv run python -m app.db.import_legacy` once. It copies
   registered users and statements from SQLite to an empty target in one
   transaction. Sessions, guests and unowned files stay behind. Local files
   remain unencrypted. Verify imports before retiring the originals.
3. Restart the API and sign in again. For a separate disposable server test
   run `uv run --with pgserver python -m pytest tests/db/test_postgres.py`.

Statement snapshots use AES-256-GCM with owner and statement ID as associated
data. Generated queries run against one statement in memory. Account names,
IDs and expiration metadata remain visible to database administrators. Enable
storage and backup encryption with your database host.

## Privacy and limits

Use **Sign up** or **Sign in** before uploading. Use **Sign out** in the header
to end the session. Local development defaults to SQLite in `api/statements/accounts.db`.
Open **History** and choose a
saved date range to reopen it. Usernames are case insensitive. The server stores
salted password verifiers. Sessions last 12 hours and sign-out revokes the
current token. The browser uses a SameSite Strict, HttpOnly session cookie. Guest uploads
use a separate random tab credential. Closing the tab can lose access without
deleting the files. Signing in leaves guest history separate.

Save the single-use recovery code shown on signup or first legacy login in a
password manager. Use **Forgot password?** to set a new password, invalidate all
sessions and get a replacement code. To enable email, configure RESEND_API_KEY
and RECOVERY_FROM (an address on a verified Resend domain) on the server.
In History, add an email with your current password and verify the emailed code.
Verification retires the saved recovery code. Forgot password sends a single-use
15-minute code to the verified address for that username. Avoid disabling mail
once accounts depend on it. Authentication is
limited to ten attempts per client IP per fixed ten-minute window. API clients
must retain cookies and send X-Ledger: 1 on authenticated writes without Origin.
Local SQLite data stays unencrypted under `api/statements/<owner>/`. Older unowned
files remain on disk outside account history. Re-upload originals to import them.
Use **Privacy & deletion** to delete a statement now or schedule removal after
1, 7 or 30 days. Cleanup runs on the next statement request after expiry.
Deletion removes the database and local cached chat. It cannot erase screenshots,
backup copies, previously rendered tabs or questions already sent to providers.

The dashboard uses all transactions, including transfers. Select a bar to inspect
spending or switch to monthly totals when multiple months are present. Recurring
payments are estimates based on matching descriptions, intervals and debit
amounts. Select **Edit categories** to unlock row labels. Each change saves
immediately. **Finish editing** locks them again. The category filter only
changes which rows are visible. Corrections refresh totals and flags for that
statement. For an interactive chat chart try “Chart my spending by category”.
Charts require distinct group labels and at least two nonnegative totals.

LangGraph keeps up to three questions per client IP and statement in memory.
The API caches up to 128 sessions and ignores history after 30 minutes of inactivity.
Requests send the current question and up to two previous questions, schema,
category names and date bounds to the
selected provider. Repairs also send generated SQL and error feedback. Raw CSV
rows and query results are not sent as model context. Avoid sensitive details in
questions and check the provider's data policy.

Select multiple entries in History to compare statements. Check candidate
overlaps and same-day matching transfer amounts before excluding either from
the combined totals. Open one statement for chat, edits and PDF or Excel
exports. Excel money cells are text to preserve kobo. Dismissing a flag only
affects the open view. Downloads include all flags and are your responsibility
to remove.

The last successful SQL is cached in its statement session for an exact repeat
of the same prompt. Every reuse passes validation and reads current data again.
No rows are cached. To allow automatic failover, set `LLM_FALLBACK_PROVIDER`
in api/.env to the other configured provider (groq or google) and restart.
Leave it unset for single-provider use. A provider error can send the same
prompt to the fallback, consuming another reservation. Chat shows the remaining
daily allowance as a percentage after the latest answer.

Questions are limited to 320 characters and each SQL generation to 256 output
tokens. The API reserves one unit per UTF-8 prompt byte plus 64 for framing and
256 for output on every attempt, including up to three repairs. The daily limit
is 24,000 units per IP across statements. This conservative estimate differs from
provider token counts. People sharing an IP share the limit. Each API process
tracks usage separately and resets it at midnight UTC or on restart.

## Accuracy evaluation

### Owner dashboard

Set ADMIN_PASSWORD in the Render web service to a unique random password of at
least 16 characters. Save and deploy, then open /admin on the site. Access is
disabled (404) without this setting. Use the owner password separately from your
customer login. Sign out when finished. Sessions expire after 15 minutes.
Changing ADMIN_PASSWORD invalidates existing owner sessions.

Production PostgreSQL records daily UTC totals from deployment onward. Choose
today, 7 days or 30 days to review registrations, uploads, HTTP errors, chat
outcomes and provider calls. Token totals cover reported usage only. Retry and
fallback calls count separately. Presets and cache hits can answer without a
provider. Live call success does not measure accuracy. Historical benchmark
results and the private local report are separate from these counters.

### Private developer dashboard

From `api/`, run `uv run python -m evaluation.dashboard` and open
`.private-reports/index.html` locally. The report is a static snapshot.
Rebuild it to refresh. There is no customer-facing URL or web navigation item.
Before the first local benchmark, the Google card identifies the documented
historical result. Missing measures stay unavailable.

Completed benchmark runs save JSON files under `.private-reports/` with exact
synthetic misses, first and final accuracy, retries, mean provider time excluding
intentional pauses and reported token totals. The benchmark uses paid or
free-tier quota and bypasses the interactive per-IP limit. It does not run
when you open or rebuild the dashboard.

Set `LEDGER_METRICS=1` in the API environment and restart to collect optional
local daily chat totals by provider path and outcome. They include latency,
reserved units, cache hits and retries. No questions, SQL, statement data or
user identifiers are written to the runtime counters. Reports are ignored
by Git. Keep the directory private. Local counters do not automatically survive
ephemeral hosting or aggregate across servers.

### Live benchmarks

From `api/`, run each configured provider separately.

```sh
uv run python -m evaluation.run groq
uv run python -m evaluation.run google
```

The harness asks 21 fixed questions across three synthetic statements. It compares
a single returned integer with the hand-calculated count or kobo amount. It reports
first-attempt accuracy, final accuracy, average retries and failures overall and
per fixture. A provider error stops the run. Requests are paced at least 13 seconds
apart, so allow several minutes per provider.

| Check | Outcome |
| --- | --- |
| Reference values independently checked against fixture rows | 21 of 21 passed |
| Groq first / final accuracy | Unmeasured, key pending |
| Google first / final accuracy | 15/21 (71.4%) first and final |

### Live run on 17 December 2026

Google `gemini-3.1-flash-lite` produced executable SQL for every question.
Mean retries were 0.0 across all three fixtures. Each first answer was therefore
also the final answer. The six misses illustrate a limitation of retrying only
on validation or execution errors.

| Fixture | Correct | Questions missed |
| --- | --- | --- |
| preamble.csv | 4/7 | Combined airtime and data, final balance, total spending |
| signed.csv | 6/7 | Biggest debit |
| split.csv | 5/7 | Refund amount, closing balance |

Reference checks verify the answer key. Only live evaluation measures model accuracy.
These questions cover scalar answers on a small synthetic dataset.

## Verification

In `api/` run `uv run pytest` and `uv run ruff check .`. For an isolated check run
`uv run --isolated --locked pytest`. In `web/` run the following commands.

```sh
npm test
npm run lint
npm run build
npm run test:e2e
```

Stop local servers on ports 3100 and 8100 before the browser suite. Use the default
API URL for the build. Playwright launches the production Next.js server and a test
FastAPI process with temporary SQLite storage. Playwright routes the default API
requests to the test process on port 8100. It uses installed Microsoft Edge by
default. To use Chromium run `npm exec -- playwright install chromium` and set
`BROWSER_CHANNEL=chromium` in your shell. The test model deliberately returns a
bad column first and then a fixed October transport query. This checks error
feedback and isolation without provider credentials or external requests.
