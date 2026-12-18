# Bank Statement Analyzer

This file is the single source of truth for scope, workflow, plan and status.

## Scope

Build a portfolio-grade app for Nigerian bank CSV and PDF statements. Users upload a statement,
inspect normalised and categorised transactions, review unusual activity and ask questions
such as “How much did I spend on transport in October?” Generate SQL, validate it,
execute it and feed errors back to the model for bounded retries. Measure answer accuracy
against known results. Ship a working web UI, automated tests and a reproducible demo.

Handle junk lines before headers, DD/MM/YYYY and DD-Mon-YYYY with optional times,
currency symbols and thousands separators, separate debit and credit columns or a signed
amount. Expect noisy NIP, USSD, POS, WEB, TRF, airtime, stamp duty, SMS and maintenance
fee narrations. Preserve original narrations for review.

## Repo layout and stack

- Root holds `AGENTS.md`, `README.md` and `.gitignore`. Never create `src/`, put Python
  files at the root or put frontend files in `api/`.
- `api/` is the Python 3.12 uv project. Code lives in `api/app/` and tests in `api/tests/`.
  Run all Python commands from `api/`. Use uv only, including `uv sync`, `uv add` and
  `uv run`. Never invoke pip or venv directly.
- Backend uses FastAPI, Uvicorn, Pydantic, pandas, SQLite (stdlib sqlite3), sqlglot,
  LangChain and LangGraph for the agent, pytest, httpx and Ruff. PostgreSQL uses
  SQLAlchemy, psycopg and Alembic. Keep generated SQL isolated in SQLite snapshots.
- Create `web/` only at the frontend step. From the root run
  `npx create-next-app@latest web --ts --app --eslint --tailwind --no-src-dir --use-npm --yes`.
  Never hand-write the scaffold. Run all subsequent frontend commands from `web/` with npm.
- Keep `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `*.db`, `node_modules/`,
  `.next/` and `.env` ignored.

### Backend packages

- Keep `api/app/main.py` for application assembly. Put HTTP handlers and FastAPI
  dependencies in `routes/`, response schemas in `schemas/` and domain types in `models/`.
- Put business logic in `services/`, field helpers in `utils/`, SQLite storage in `db/`
  and SQL validation and guarded execution in `security/`.
- Keep configurable thresholds in `constants/limits.py` and private patterns beside their logic.
  Mirror these packages in `api/tests/` and share CSVs from `api/tests/fixtures/`.

## Constraints

- All money is NGN. Parse text exactly and store integer kobo. Never use floats for money.
- Route all model calls through `api/app/llm.py`. Never call an LLM SDK elsewhere.
- Validate every generated query in `api/app/security/sql_guard.py`, including retries. Require one
  read-only SELECT over the allow-listed table and execute only on a read-only connection
  scoped to the selected statement. Reject unsupported SQL before execution.
- Use synthetic data for fixtures and demos. Keep secrets and raw statements out of logs.

## Working rules

1. On “next”, do exactly the first pending step and stop. Check the repo against Status.
   Trust the repo, correct discrepancies here and tell the user. If asked to change the
   plan, edit it here and report what changed.
2. Before coding, mark the step in progress and expand its Plan entry with files to create
   or change, signatures, data shapes, edge cases, tests and exact verification commands.
   Check existing files and exports first. Follow local naming and stay within the step.
3. If the user implemented or edited the step, review against its outline, run checks and
   suggest minimal fixes. Do not redo their work.
4. Every step ships with tests. From `api/` run `uv run pytest` and `uv run ruff check .`.
   Once `web/` exists also run `npm test` and `npm run lint` there. Run step-specific
   checks too. Leave the box open if any required check fails.
5. After success tick the step, add one Log line, refresh Status and record meaningful
   decisions one per line. End with what changed, how to test and what comes next.
   Wait for “next” before starting another step.

## Plan

- [x] **Backend organisation (after step 8).** Group modules under `api/app/` by responsibility
  and mirror them under `api/tests/`. Extract existing Amount, Transaction, StoredTransaction,
  Flag, Receipt and Page types, shared limits and route dependencies without changing
  signatures, data shapes or HTTP paths. Keep `app.main:app` and CSV locations stable.
  Test default storage location and OpenAPI routes in addition to existing behaviour.
  From `api/` run `uv run pytest` and `uv run ruff check .`.

- [x] 0. **Monorepo foundation.** Verify the uv project, dependencies and health endpoint under `api/`. Check layout, ignore rules, uv sync, pytest and Ruff.
- [x] 1. **Statement examples.** Create three synthetic CSVs covering split columns, signed amounts and junk headers. Test fixture structure and independently calculated counts and kobo totals.
  - Add UTF-8 files under `api/tests/fixtures/` with six transactions each. Use date,
    narration, debit and credit in `split.csv`, date, description and signed amount in
    `signed.csv`, and three preamble lines before split columns in `preamble.csv`.
    End each row with a running balance. Opening balances are zero.
  - Include blank opposite columns, quoted commas, ₦, fractional naira, optional times,
    both date formats, noisy narration and a month boundary.
  - Add `api/tests/test_fixtures.py` with test-only `_kobo(value: str) -> int` for
    fixed two-decimal literals and `test_statement_fixture(name: str) -> None`.
    Check exact headers, preamble, widths, counts, debit and credit totals in integer
    kobo and every running balance against independent expectations. No application parser.
  - From `api/` run `uv run pytest tests/test_fixtures.py`, `uv run pytest` and `uv run ruff check .`.
- [x] 2. **Field normalisation.** Parse dates, amounts, direction and balance. Test symbols, commas, blanks, conflicting columns, invalid dates and sub-kobo precision.
  - Create `api/app/utils/normalise.py` for individual CSV cells. Leave headers and rows to step 3.
  - `parse_date(value: str) -> datetime` accepts both day-first formats with optional
    HH:MM or HH:MM:SS. Preserve local time and use midnight for dates alone.
  - `parse_kobo(value: str) -> int` validates grouping, optional sign and ₦ or NGN,
    then converts digits directly. Reject invalid fields with ValueError, never round.
    `parse_balance(value: str | None) -> int | None` preserves negatives and zero, blanks become None.
  - `parse_amount(*, amount: str | None = None, debit: str | None = None, credit: str | None = None) -> Amount`
    returns a named tuple with positive integer amount_kobo and direction (debit or credit).
    Require one signed nonzero amount or one positive split side. Allow a blank or zero
    opposite side. Reject mixed layouts, negative split values and missing movements.
  - In `api/tests/utils/test_normalise.py` test valid and invalid dates, times, exact kobo,
    malformed grouping, excess precision, optional balances and all direction conflicts.
    From `api/` run `uv run pytest tests/test_normalise.py`, `uv run pytest` and `uv run ruff check .`.
- [x] 3. **CSV ingestion.** Detect headers, map aliases and return typed rows with source lines and errors. Compare all fixtures with expected rows and test malformed files.
  - Add `api/app/services/ingest.py` with `parse_csv(data: bytes) -> list[Transaction]`.
  - Transaction carries source_line, date (datetime), original description, amount_kobo,
    direction and optional balance_kobo. Reject the whole file on a line-specific error.
  - In `api/tests/services/test_ingest.py` check all fixture movements, BOM, quoted lines,
    missing or ambiguous headers, bad encoding, malformed rows and invalid fields.
  - Verify from `api/` with `uv run pytest` and `uv run ruff check .`.
- [x] 4. **Statement storage.** Persist each upload in isolated SQLite storage with stable transaction IDs. Test exact round trips, rollback and separation between uploads.
  - Add `api/app/db/storage.py` with `StatementStore(root: Path)`, `save(rows: list[Transaction]) -> UUID`,
    `read(statement_id: UUID) -> list[StoredTransaction]` and `connect(statement_id: UUID) -> Connection`.
  - Preserve transaction fields and add a one-based id in input order. Write atomically,
    read by UUID only and reject missing statements without creating databases.
  - In `api/tests/db/test_storage.py` verify exact fields, stable IDs, isolation, empty input,
    failed inserts, missing IDs and read-only connections.
  - Verify from `api/` with `uv run pytest` and `uv run ruff check .`.
- [x] 5. **Categorisation.** Apply ordered narration rules with an explicit unknown category. Test noisy labels, overlapping matches, transfers, fees and unknowns.
  - Add `api/app/services/categorise.py` with `categorise(description: str) -> str`. Match
    case-insensitive whole words, prioritising fees and refunds over merchant or channel.
  - Update `api/app/db/storage.py` and `api/tests/db/test_storage.py` to persist category text
    at import while preserving narration. Use unknown for unrecognised descriptions.
  - Cover noisy punctuation, overlaps, fee and transfer labels, false substrings and
    category round trips in `api/tests/services/test_categorise.py` and the storage suite.
  - Verify from `api/` with `uv run pytest` and `uv run ruff check .`.
- [x] 6. **Unusual activity.** Explain possible duplicates, spending outliers and unusual fees. Test known flags, normal transactions, small samples and boundary amounts.
  - Add `api/app/services/flags.py` with `find_flags(rows: list[StoredTransaction]) -> list[Flag]`.
    Each Flag includes transaction_id, kind and reason. Keep input order.
  - Flag later matches by timestamp, normalised narration, direction and amount.
    Flag fees above ₦500 and other debits above three times their category median
    with at least five observations. Use integer comparisons even for even samples.
  - Test the repeated fixture ride, near matches, normal spending, credits, sample size,
    fee and median boundaries in `api/tests/services/test_flags.py`.
  - Verify from `api/` with `uv run pytest` and `uv run ruff check .`.
- [x] 7. **Statement API.** Connect upload, analysis, transaction listing and flags. Test full fixture uploads, pagination, invalid files, size limits and unknown IDs with FastAPI.
  - Add `api/app/routes/statements.py` and register its router in `api/app/main.py`.
    Add python-multipart through uv in `api/pyproject.toml` and `api/uv.lock`.
  - `upload(file: UploadFile) -> Receipt` at POST /upload returns statement_id and
    transaction_count. Reject files above 2 MiB, empty data and malformed CSVs.
  - GET /transactions uses `transactions(statement_id: UUID, offset=0, limit=50) -> Page`
    with items and total. GET /flags uses `flags(statement_id: UUID) -> list[Flag]`.
  - Test all three uploads, isolation, pagination bounds, flags, unknown IDs and rejected
    files in `api/tests/routes/test_statements.py` using temporary storage.
  - Verify from `api/` with `uv run pytest` and `uv run ruff check .`.
- [x] 8. **Read-only SQL.** Validate SQL structure and table references with sqlglot and enforce SQLite read-only execution. Test valid aggregates, forbidden tables, nested references, writes and multiple statements.
  - Add `api/app/security/sql_guard.py` with `validate_sql(sql: str) -> str` for a single
    SQLite SELECT from transactions. Allow common projections, filters, grouping,
    sorting and integer aggregates. Reject joins, subqueries, CTEs and unsupported functions.
  - `run_query(store: StatementStore, statement_id: UUID, sql: str) -> list[dict]`
    validates before opening the selected read-only connection. Restrict SQLite actions,
    query work and returned rows. Reject invalid queries with ValueError.
  - In `api/tests/security/test_sql_guard.py` cover totals, date filters, statement isolation,
    forbidden tables and nested references, writes, multiple statements, functions
    and independent SQLite enforcement.
  - Verify from `api/` with `uv run pytest` and `uv run ruff check .`.
- [x] 9. **Question answering.** Build the model gateway and LangGraph generation, validation, execution and answer loop. Test with a fake model for error feedback, retry limits, ambiguous dates, empty results and exact totals.
  - Add api/app/llm.py for LangChain generation, services/questions.py for LangGraph,
    schemas/questions.py for Question(statement_id, question) and Answer(status, answer,
    rows, retries). Register routes/questions.py in main.py for POST /ask.
  - ask(store, request, generate) -> Answer uses statement date bounds, asks for
    clarification across years and formats exact kobo locally. Never send statement rows.
  - Test retry feedback, isolation, provider failure, ambiguous dates, empty and exact
    results in api/tests/routes/test_questions.py. From api/ run uv run pytest and uv run ruff check .
- [ ] 10. **Accuracy evaluation.** Create at least 20 questions with independently verified answers. Test scoring and report real first-attempt and final answer accuracy, retries and failures by model and dataset. Keep live runs separate from offline tests.
  - Add api/evaluation/{cases.py,run.py} and api/tests/test_evaluation.py.
    Cases contain a fixture, question and hand-calculated scalar in kobo or units.
  - evaluate(store, provider) runs guarded questions and reports first and final accuracy,
    average retries and failures per model and fixture. Keep provider errors distinct.
  - Check expected values with independent SQL, retries, wrong shapes and errors.
    From api/ run uv run pytest and uv run ruff check . After keys are added run
    uv run python -m evaluation.run groq and uv run python -m evaluation.run google.
- [x] 11. **Web foundation and upload.** Generate Next.js, configure test and lint scripts, connect the API and scope CORS. Test file selection, upload success and errors, allowed origins and production build.
  - Generate web/ with the root scaffold command. Update app/layout.tsx, page.tsx,
    globals.css, package.json and lockfile. Add components/upload.tsx, its tests and
    lib/statements.ts with uploadStatement(file: File) -> Promise<Receipt>.
  - Submit multipart file and display transaction_count. Test invalid files, selection,
    upload, server errors and retry. Add scoped CORS in api/app/main.py and test
    localhost:3000 and rejected origins in api/tests/routes/test_cors.py.
  - From api/ run uv run pytest and uv run ruff check . From web/ run npm test,
    npm run lint and npm run build.
- [x] 12. **Statement review.** Display transactions, categories, NGN amounts and explained flags. Test formatting, filtering, empty states and switching statements.
  - Update web/app/page.tsx, globals.css, components/upload.tsx and lib/statements.ts.
    Add components/review.tsx and review.test.tsx. Use lossless-json via npm for large integers.
  - loadReview(id, signal) returns all paginated transactions and flags. Format bigint kobo
    with money(value). Review filters by description, category and flag and pages the results.
  - Test exact values, no matches, flag reasons, failed loads and switching IDs. Run
    uv run pytest and uv run ruff check . in api/, npm test and npm run lint in web/.
- [x] 13. **Question UI.** Add statement-scoped chat with loading, answer and error states. Test submission, failure recovery and stale answers after changing statements.
  - Add web/components/chat.tsx and chat.test.tsx. Mount Chat({id}) from upload.tsx,
    style in globals.css and add askStatement(id, question, signal) in lib/statements.ts.
  - POST one question at a time. Show answer, clarification, retries, loading state and
    recoverable errors. Abort in-flight requests and reset history on statement change.
  - Test blank input, exact payload, retry after errors and late answers. From api/ run
    uv run pytest and uv run ruff check . From web/ run npm test and npm run lint.
- [x] 14. **End-to-end demo and documentation.** Exercise upload through review and questions in a browser. Document setup, architecture, privacy, limitations and measured results in README. Verify clean setup, browser tests, both suites, lint and production build.
  - Add api/tests/browser_server.py with a temporary StatementStore and deterministic
    generate(prompt: str) -> str. Keep all HTTP, graph, SQL validation and storage real.
  - Add web/playwright.config.ts, e2e/statement.spec.ts and an npm test:e2e script.
    Verify upload, flags, exact answers after SQL repair and statement isolation in Edge.
  - Update both READMEs with clean setup, demo, architecture, privacy, scoring and limitations.
    Run uv run --isolated --locked pytest, uv run pytest and uv run ruff check . in api/.
    In web/ run npm ci, npm test, npm run lint, npm run build and npm run test:e2e.
    Record actual model measurements only if credentials are present.
- [x] 15. **PDF statements.** Accept text PDFs and password-protected PDFs alongside CSV.
  - Add api/app/services/pdf.py with parse_pdf(data: bytes, password: str) -> list[Transaction].
    Reuse ingest.py field mapping and validation. Update routes/statements.py, dependencies
    and limits. Return a password challenge on missing or wrong passwords. Never persist them.
  - Update web upload, statements client, page copy and README. Support retry without
    reselecting the file. Reject unreadable or scanned documents and invalid rows.
  - Test synthetic plain, multipage and encrypted PDFs, wrong passwords and input changes
    in API, component and browser tests. From api/ run uv run pytest and uv run ruff check .
    From web/ run npm test, npm run lint, npm run build and npm run test:e2e.

- [x] 16. **Interface redesign.** Refresh the upload, review and chat in web/app and
  web/components. Add a synthetic demo via the existing uploadStatement(File) API,
  an accessible guide and a spending chart computed from integer kobo.
  Preserve locked PDFs, errors, filtering, empty states and statement resets.
  Verify with component tests, desktop and mobile browser checks, npm test,
  npm run lint, npm run build and npm run test:e2e in web/, plus uv run pytest
  and uv run ruff check . in api/.

- [x] 17. **PDF header recognition.** Update api/app/services/pdf.py and README.md.
  Share map_header(row) and parse_kobo(value) changes in api/app/services/ingest.py
  and api/app/utils/normalise.py. Test transaction vs value date, wrapped remarks,
  fractional amounts and alternate bank layouts with synthetic records only.
  Keep parse_pdf(data, password) -> list[Transaction]. Recognise alternate date,
  narration and amount labels and a clearly marked leading summary. Reject unknown
  transaction pages and ambiguous columns. Test synthetic layouts and incomplete
  imports in api/tests/services/test_pdf.py. From api/ run uv run pytest and
  uv run ruff check . From web/ run npm test and npm run lint.

- [x] 18. **Bounded statement chat.** Update api/app/{llm.py,constants/limits.py,
  routes/questions.py,schemas/questions.py,services/questions.py}. Add services
  for chat memory, budget and local answer formatting. Keep ask(store, request,
  generate) stateless for evaluations. Add optional session context for POST /ask.
  Limit to three questions, cap each generation and charge retries per client.
  Format integer kobo, local dates and masked transaction details without another call.
  Replace the sidebar with a floating dialog in web/components/chat.tsx, upload.tsx
  and app/globals.css. Keep four visible messages and isolate statement changes.
  Test limits, memory, formatting, dialog focus and retries in API, component and
  Edge tests. Run uv run pytest and uv run ruff check . from api/ and npm test,
  npm run lint, npm run build and npm run test:e2e from web/. Update README.md.

- [x] 19. **Financial dashboard.** Add web/components/dashboard.tsx and dashboard.test.tsx, integrate review.tsx and globals.css. Test summarize(rows: Transaction[]) for net kobo, savings proxy without income, fees, ranked payees, daily totals and monthly comparison.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 20. **Category corrections.** Extend api/app/services/categorise.py, db/storage.py and routes/statements.py with set_category(UUID, int, str) and POST /category. Add web/lib/statements.ts and components/review.tsx controls. Test merchant aliases, invalid categories, isolation and persistence in api/tests/routes/test_statements.py.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 21. **Recurring payments and salary.** In web/components/dashboard.tsx and dashboard.test.tsx test recurring(rows: Transaction[]) returning label, latest kobo and cadence. Reject duplicates and irregular intervals. Allow variable salary and month ends.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 22. **Automatic financial insights.** Add insights(rows: Transaction[]): string[] in web/components/dashboard.tsx. Test category share, negative flow, peak day and no spending in dashboard.test.tsx. Use integer kobo and no model calls.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 23. **Interactive chat charts.** Update api/app/services/questions.py and schemas/questions.py with chart points [label, kobo string] for grouped results. Render Bars in web/components/chat.tsx via lib/statements.ts. Test exact values, repeated labels and interactive selection in api/tests/routes/test_questions.py and chat.test.tsx.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 24. **Statement privacy controls.** Add delete(UUID), schedule(UUID, days) and purge() in api/app/db/storage.py with POST routes in routes/statements.py and chat eviction in services/chat_memory.py. Add confirmation and optional expiry in web/components/upload.tsx and lib/statements.ts. Test isolation, expiry and repeated deletion in api/tests/routes/test_statements.py.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 25. **Accounts and statement history.** Add api/app/db/accounts.py, routes/accounts.py, dependencies.py and main.py for register/login/logout, scoped Store and GET /history returning receipts with dates. Add web/components/account.tsx, page.tsx, upload.tsx and lib/statements.ts for guest access, session and reopening. Test bad passwords, expiry, logout, ownership and browser flow in tests/routes/test_accounts.py, tests/browser_server.py and web/e2e/statement.spec.ts. Update README. Run npm run build and npm run test:e2e.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 25a. **Motion controls.** Add web/components/picker.tsx (label, value, options, onChange), integrate review.tsx and globals.css, npm dependencies and keyboard/scroll tests in review.test.tsx and e2e/statement.spec.ts. Respect reduced motion. Run uv run pytest and uv run ruff check . in api/, npm test and npm run lint in web/.

- [x] 26. **Multiple statement analysis.** Add web/components/combined.tsx and combined.test.tsx, wire account.tsx, review.tsx and app/page.tsx. Test combine(groups) mapping statement IDs to distinct rows, overlap counts, matched transfers and exact read-only totals.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 27. **Advanced activity flags.** Update api/app/services/flags.py, constants/limits.py and tests/services/test_flags.py for rapid transfers, overnight activity and large first-seen recipients via find_flags(rows). Skip midnight placeholders. Test thresholds, order and dismiss/restore in web/components/review.tsx and review.test.tsx.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 28. **PDF and Excel reports.** Add api/app/services/reports.py report(rows, kind) -> bytes and GET /report in routes/statements.py. Update uv dependencies and web/lib/statements.ts, components/upload.tsx. Verify exports, exact amounts, monthly totals, flags and formula safety in api/tests/routes/test_statements.py.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 29. **AI caching, fallback and usage.** Update api/app/services/chat_memory.py, routes/questions.py and schemas/questions.py. Cache last successful SQL by prompt digest in Session, run through guard again, reserve each fallback and return usage counters. Show in web/components/chat.tsx via lib/statements.ts. Test cache isolation, guarded refresh, provider limits and counters in api/tests/routes/test_questions.py and chat.test.tsx. Update README and run npm run build and npm run test:e2e.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 29a. **Dashboard and account controls.** Update web/components/{account,review,dashboard}.tsx, app/globals.css and README. Keep filters separate from explicit editing, expose sign in/up/out, fit Bars(points) on mobile and test transfer labels in dashboard.test.tsx. Verify account and editing flows in e2e/statement.spec.ts with npm run build and npm run test:e2e.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 30A. **Customer experience cleanup.** Update api/app/{schemas,routes}/questions.py and web/components/chat.tsx, lib/statements.ts, chat.test.tsx. Test daily allowance percentage, zero budget and friendly failures without exposing model or cache details.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 30B. **PostgreSQL and session security.** Add SQLAlchemy engine, Alembic migrations and encrypted statement store in api/app/db/, api/migrations/, with explicit legacy importer. Keep local SQLite compatibility. Update routes, main, security and web account/API client for HttpOnly cookies, CSRF checks, throttling and single-use recovery. Test owner(UUID), read-only query snapshots, expiry, wrong key, isolation and reset via tests/db and tests/routes, run PostgreSQL integration, npm run build and npm run test:e2e.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 30C. **Private AI evaluation and monitoring.** Update api/evaluation/run.py, add evaluation/dashboard.py, app/services/metrics.py, llm.py and questions route instrumentation. Render local HTML from synthetic evaluation history plus opt-in aggregate runtime counts. Test latency, usage, errors, escaping and privacy in tests/test_evaluation.py and tests/test_llm.py. Update README and .gitignore. Run uv run python -m evaluation.dashboard.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 30D. **Docker and continuous integration.** Add Dockerfile, Compose, .dockerignore, .github workflows, Dependabot, web/next.config.ts static build and same-origin client. Mount exported files after API routes in api/app/main.py. Test route precedence and API origin in tests/routes/test_bundle.py and run npm run build with LEDGER_EXPORT=1. Keep private files out of image.
  Run `uv run pytest` and `uv run ruff check .` in api/, then `npm test` and `npm run lint` in web/.

- [x] 30E. **Free Render deployment.** Add render.yaml, adapt api/app/main.py and db/vault.py to the Render origin and generated key. Add built-in query templates for key-free demos in routes/questions.py, web/components/chat.tsx and upload.tsx. Test guarded answers and key parsing in api/tests/routes, validate blueprint, deploy and check /health.
  Run uv run pytest and uv run ruff check . in api/, then npm test, npm run lint and npm run build in web/ with LEDGER_EXPORT=1 and NEXT_PUBLIC_BUNDLED=1.

- [x] 30F. **Live site verification.** Add web/playwright.live.config.ts and web/live/demo.spec.ts. Test demo upload, exact answers, chart, report downloads and removal of only the new synthetic statements on desktop and mobile. Run npm exec -- playwright test --config=playwright.live.config.ts in web/. Document live URL and limits in README.
  Run uv run pytest and uv run ruff check . in api/, then npm test, npm run lint and npm run build in web/ with LEDGER_EXPORT=1 and NEXT_PUBLIC_BUNDLED=1.

- [x] 30G. **Password length and recovery guidance.** Update Credentials.password (SecretStr, 10–128 characters) in api/app/routes/accounts.py and the shared form in web/components/account.tsx. Explain single-use reset. Test 9/10 boundaries across register, login and reset in api/tests/routes/test_accounts.py. In api/ run uv run pytest, uv run ruff check . and uv run python -m evaluation.dashboard. In web/ run npm test and npm run lint.

- [x] 30H. **Email recovery.** Add db/engine.py tables and migration 002, db/accounts.py reset checks, routes/recovery.py and services/mail.py. Bind a verified address using a signed-in session, current password and expiring challenge. POST username to request a single-use reset. Test expiry, invalidation and generic responses in tests/routes/test_email.py. Integrate web/components/account.tsx and recovery.tsx, document configuration.
- [x] 30I. **Account guidance.** Explain guest isolation and saved history in web/app/page.tsx and components/account.tsx. Verify guide content in web/e2e/statement.spec.ts with npm run test:e2e.
- [x] 30J. **Private dashboard.** Add migration 003 and daily aggregate counters in db/engine.py, services/metrics.py, main.py and routes/questions.py. Render GET /admin behind separate password authentication in routes/admin.py. Test access, counts, missing usage and privacy in tests/routes/test_admin.py. Document settings.

For each step run `uv run pytest` and `uv run ruff check .` in api/, `npm test` and `npm run lint` in web/.

- [x] 30K. **Guide scrolling.** In web/app/page.tsx and globals.css bind useScroll to the guide body, keep the heading visible and respect reduced motion. Verify keyboard scrolling and progress on short screens in web/e2e/statement.spec.ts. Run npm run build and npm run test:e2e in web/ along with both suites and linters.

- [x] 30L. **Guide dismissal.** In web/app/page.tsx close the guide on clicks beyond its bounds. Test inside padding, backdrop, focus restoration and close button in web/e2e/statement.spec.ts. Run uv run pytest and uv run ruff check . in api/, npm test, npm run lint, npm run build and npm run test:e2e in web/.

- [x] 30M. **Neon migration tooling.** Add api/app/db/neon.py with copy_database(source, target) for an empty direct TLS destination, verifying schema, ordered rows and encrypted snapshots before commit. Test rollback, nonempty targets and exact copies in api/tests/db/test_neon.py. Run uv run --with pgserver pytest tests/db, uv run pytest and uv run ruff check . in api/, npm test and npm run lint in web/.

- [x] 30N. **Live Neon cutover.** Pause writes on Render, migrate internally, verify the live service and preserve the old database and statement key. Update Dockerfile, render.yaml and README for external PostgreSQL.
  - Stage a temporary maintenance response in api/app/main.py only after app/db/neon.py preflight verifies direct TLS and empty public schema. Check /health and HTTP 503 in tests/routes/test_cutover.py. Deploy the transfer once, then remove the transition code and prefer the verified Neon URL at startup. Avoid copying twice on restart. Run uv run pytest and uv run ruff check . in api/, npm test and npm run lint in web/, and verify a synthetic guest upload and deletion on the live site.

## Status

- **Done** — Steps 0–9, 11–29 and 30A–30N. Step 10 has offline checks and historical Gemini results.
- **In progress** — None.
- **Up next** — Step 10 Groq evaluation remains unmeasured. Production uses Neon. The previous Render database expires 2027-01-17.
- **Handoff notes** — The Next.js upload client uses localhost:3000 and the API uses
  localhost:8000. Store provider keys only in ignored `api/.env` (see `api/.env.example`).
  Set LLM_PROVIDER to groq or google. Gemini scored 15/21 on the live run.
  Run step 10 for Groq when its key is configured. The browser suite uses a test model.

## Log

- 2026-12-18 — 30N migrated to Neon, verified all rows, and tested live upload, read, preset answer and deletion. Both suites and lint passed.

- 2026-12-18 — 30M rehearsed verified Neon transfer and rollback on isolated PostgreSQL. Both suites, PostgreSQL checks and lint passed.

- 2026-12-18 — 30L enabled outside-click guide dismissal. Both suites, lint, build and four browser checks passed.

- 2026-12-18 — 30K added guide scroll progress. Both suites, lint, build and four browser checks passed.

- 2026-12-18 — 30J Add a password-protected owner dashboard and daily provider metrics. Both suites and linters passed.

- 2026-12-18 — 30I Explain saved history and guest access before upload. Both suites and linters passed.

- 2026-12-18 — 30H Add verified email recovery with expiring single-use codes. Both suites and linters passed.

- 2026-12-18 — Step 30G reduced the password minimum and explained recovery. 173 API and 22 web tests passed, one skipped, both linters passed.

- 2026-12-18 — Step 30F verified the live guest demo at 1280 and 390 pixels with PDF and Excel downloads and cleanup. Both suites, lint and export passed.

- 2026-12-18 — Step 30E deployed e14a4fa on Render. All required local checks and GitHub CI passed. Public /health returned ok.

- 2026-12-18 — Step 30D added container and CI configuration. API, web, lint and static build checks passed locally. Docker verification runs in CI.

- 2026-12-17 — Step 30C completed private ai evaluation and monitoring. Both suites and linters passed.

- 2026-12-17 — Step 30B completed postgresql and session security. Both suites and linters passed.

- 2026-12-17 — Step 30A completed customer experience cleanup. Both suites and linters passed.

- 2026-12-17 — Step 29a completed dashboard and account controls. Both suites and linters passed.

- 2026-12-17 — Step 29 completed ai caching, fallback and usage. Both suites and linters passed.

- 2026-12-17 — Step 28 completed pdf and excel reports. Both suites and linters passed.

- 2026-12-17 — Step 27 completed advanced activity flags. Both suites and linters passed.

- 2026-12-17 — Step 26 completed multiple statement analysis. Both suites and linters passed.

- 2026-12-17 — Step 25a completed motion controls. Both suites and linters passed.

- 2026-12-17 — Step 25 completed accounts and statement history. Both suites and linters passed.

- 2026-12-17 — Step 24 completed statement privacy controls. Both suites and linters passed.

- 2026-12-17 — Step 23 completed interactive chat charts. Both suites and linters passed.

- 2026-12-17 — Step 22 completed automatic financial insights. Both suites and linters passed.

- 2026-12-17 — Step 21 completed recurring payments and salary. Both suites and linters passed.

- 2026-12-17 — Step 20 completed category corrections. Both suites and linters passed.

- 2026-12-17 — Step 19 completed financial dashboard. Both suites and linters passed.

- 2026-12-17 — Step 18 added modal chat, transaction cards, bounded memory and quotas. All 156 API, 13 component and two browser tests passed along with lint and build.

- 2026-12-17 — Step 17 broadened statement headers and fractional amounts. Synthetic grid and aligned layouts passed with 153 API tests, 12 frontend tests and both linters.

- 2026-12-17 — Step 16 redesigned upload, dashboard and chat. 144 backend tests, 12 component tests, both Edge widths, lint and production build passed.

- 2026-12-17 — Step 15 added plain and password-protected PDF imports. 144 API, 10 component and 2 browser tests passed, along with both linters and the web build.

- 2026-12-17 — Step 14 verified clean setup, 137 backend tests, 9 component tests, 2 Edge tests, lint and production build. Gemini scored 15/21 with no retries.

- 2026-12-17 — Step 13 added statement chat with cancellation, clarification and retries. 137 API and 9 web tests, lint and type checks passed.

- 2026-12-17 — Step 12 added searchable transactions, statement totals and explained flags. 137 API and 6 web tests, lint and type checks passed.

- 2026-12-17 — Step 11 added Next.js upload and scoped CORS. 137 backend tests, three frontend tests, both linters and production build passed.

- 2026-12-17 — Step 10 offline work verified 21 expected answers and scoring. 134 tests and Ruff passed. Live Groq and Gemini runs await keys.

- 2026-12-17 — Step 9 added POST /ask, Groq and Gemini adapters and three guarded retries. 132 offline tests and Ruff passed.

- 2026-12-17 — Reorganised backend packages and tests before step 9. All 127 tests and Ruff passed.

- 2026-12-17 — Step 8 completed read-only SQL. Pytest and Ruff passed.
- 2026-12-17 — Step 7 completed statement API. Pytest and Ruff passed.
- 2026-12-17 — Step 6 completed unusual activity. Pytest and Ruff passed.
- 2026-12-17 — Step 5 completed categorisation. Pytest and Ruff passed.
- 2026-12-17 — Step 4 completed statement storage. Pytest and Ruff passed.
- 2026-12-17 — Step 3 completed CSV ingestion. Pytest and Ruff passed.
- 2026-12-17 — Step 2 added date, kobo, balance and direction parsing. All 47 new tests, 51 total tests and Ruff passed.
- 2026-12-17 — Step 1 added three CSV fixtures and verified 18 transactions, running balances and totals. All four tests and Ruff passed.
- 2026-12-16 — Step 0 verified the existing monorepo, synced dependencies, passed one health test and Ruff, and consolidated the plan here.

## Decisions

- Production requires NEON_DATABASE_URL. Keep the old Render database detached to prevent accidental writes to stale data.

- Copy encrypted statement bytes directly between databases inside Render and retain STATEMENT_KEY. Never export live data to a laptop.

- Keep native keyboard and touch scrolling in the guide and hide the animated progress bar for reduced motion.

- Keep owner access independent of customer accounts and store only aggregate operational data.

- Explain guest separation before upload because signing in does not transfer earlier uploads.

- Replace recovery keys only after mailbox verification so existing accounts retain access.

- Use the same 10–128 character password range for signup, login and reset. Keep single-use recovery for accounts without email.

- Keep live smoke tests separate from ordinary CI. Wait for the session request before exercising the exported app.

- Run one free web service and one private-network Free PostgreSQL database. Use no local secrets.

- Serve the Next.js export and FastAPI together for same-origin requests and session cookies.

- Keep evaluation results in an offline HTML report. Runtime counters are opt-in and exclude customer content and identifiers.

- Use owner-bound encrypted PostgreSQL snapshots, read-only SQLite for model queries and single-use recovery codes. Verified migration against disposable PostgreSQL and all three browser flows.

- Show the remaining daily allowance once and keep provider configuration errors out of chat.

- Keep row categories locked by default. Expose account actions independently of History and show up to 31 trend bars per page.

- Cache only the last successful SQL per chat and revalidate on reuse. Require explicit fallback configuration and reserve budget for every attempt.

- Generate exports in memory and use text for exact Excel money and untrusted narration cells.

- Treat activity patterns as review prompts. Keep dismissals local to the open view.

- Combine existing statements in the browser. Require explicit exclusion of potential overlaps and paired transfers.

- Use Radix for keyboard selection and Framer Motion for menu entry, chevrons and scroll progress.

- Keep guests separate from accounts, use revocable 12-hour bearer sessions and leave legacy databases unassigned. Production build and three browser tests passed.

- Keep expiry opt-in and remove expired statement files and cached chat on the next statement request.

- Send grouped chart amounts as decimal strings and calculate Monday weeks locally.

- Compute explanations directly from statement totals to keep insights available offline.

- Label recurring entries as estimates and require matching debit amounts plus regular spacing.

- Use parameterised category edits outside generated SQL and refresh flags after each change.

- Describe retained inflows as a cash flow proxy because credits include transfers.

- Share column aliases across CSV and PDF, prefer transaction over value date and skip only clearly identified introductory summaries.

- Serve fonts locally and send the synthetic sample through the normal upload pipeline. Show statement-wide category amounts and filter the table on selection.

- Parse text PDFs in memory with pdfplumber, require table headers on each page and never persist opening passwords. Keep the 2 MiB limit and cap PDFs at 100 pages.

- Use isolated browser test ports 3100 and 8100, a temporary database and a scripted SQL repair. Report live accuracy separately.

- Show two exchanges and use InMemorySaver for three questions per IP and statement. Keep query results out of prompts.
- Reserve prompt bytes, framing and 256 output tokens per attempt against a daily 24,000-unit budget per IP per process.

- Load all pages before filtering. Preserve integer kobo with lossless JSON parsing and BigInt.

- Use localhost:3000 for the upload client and NEXT_PUBLIC_API_URL for the API origin. Keep all model credentials server-side.

- Evaluate the same synthetic questions separately on each provider. A provider outage aborts the report instead of counting as incorrect SQL.

- Choose groq or google via api/.env. Only the question, schema, date range and repair context go to the provider. Format results locally.

- Keep domain types separate from HTTP schemas and preserve `app.main:app` as the entry point.

- Use a restricted single-table SELECT subset with a SQLite authorizer, read-only mode, strict quoted identifiers, a VM work budget and a 1,000-row result cap.
- Accept up to 2 MiB per CSV, paginate by input order and calculate flags across the entire selected statement.
- Use review heuristics of fees above ₦500 and non-fee debits above 3× the category median for samples of five or more. Flags are not fraud findings.
- Persist the first matching category at import. Refunds and fees take priority over payment channels.
- Publish a UUID-named database only after commit. Open existing statements in SQLite read-only mode.
- Reject invalid statements as a unit and report the starting physical line of a malformed record.
- Preserve local statement times without timezone conversion and use midnight when time is absent.
- Store transaction magnitudes as positive kobo with separate direction. Keep balances signed and distinguish missing balances from zero.
- Keep expected fixture totals independent of application parsing and preserve the repeated ride charge as a potential duplicate.
- Use a separate SQLite database per statement to isolate uploads and scope generated queries.
- Start with deterministic category rules so results are reproducible and unknowns remain visible.
- Allow up to three retries after the initial query and validate every attempt.
- Score answers against expected values so equivalent SQL can receive credit.
- Use the Next.js app directory directly under `web/` to avoid a `src/` tree.
