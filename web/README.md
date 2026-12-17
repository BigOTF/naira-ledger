# Naira Ledger upload UI

Start FastAPI from `api/` with `uv run uvicorn app.main:app --reload`.
In a second terminal, run `npm ci` and `npm run dev` from `web/`.
Open http://localhost:3000 and select a CSV from `api/tests/fixtures/`.

The form sends one file up to 2 MiB to `POST /upload` and shows the transaction count.
The API stores parsed data in `api/statements/`. Use synthetic examples for local testing.
Model keys belong in `api/.env` only. Uploads work without them.

The default API URL is http://localhost:8000. If necessary, set
`NEXT_PUBLIC_API_URL` in `web/.env.local` before starting or building the frontend.

From `web/` run `npm test`, `npm run lint` and `npm run build` to verify the app.
