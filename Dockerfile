FROM node:24-bookworm-slim AS ui
WORKDIR /build/web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
ENV LEDGER_EXPORT=1 NEXT_PUBLIC_BUNDLED=1 NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv
WORKDIR /srv/api
ENV UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1 PYTHONDONTWRITEBYTECODE=1 LEDGER_SITE=/srv/site
COPY README.md /srv/
COPY api/pyproject.toml api/uv.lock api/.python-version ./
RUN uv sync --frozen --no-dev --no-install-project && useradd --create-home ledger
COPY api/app ./app
COPY api/migrations ./migrations
COPY api/alembic.ini ./
COPY --from=ui /build/web/out /srv/site
USER ledger
EXPOSE 8000
CMD ["sh","-ec","if [ \"$LEDGER_PRODUCTION\" = 1 ]; then uv run --no-sync python -m app.db.neon; export DATABASE_URL=\"${NEON_DATABASE_URL:?}\"; fi; uv run --no-sync alembic upgrade head && exec uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
