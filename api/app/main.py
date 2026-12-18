import os
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from app.db.vault import cipher
from app.routes import accounts, admin, health, questions, recovery, statements
from app.services.metrics import count, tracking

app = FastAPI()
origin = (
    os.getenv("WEB_ORIGIN")
    or os.getenv("RENDER_EXTERNAL_URL")
    or "http://localhost:3000"
)
origin = origin.rstrip("/")
if os.getenv("DATABASE_URL"):
    cipher()
if os.getenv("LEDGER_PRODUCTION") == "1" and (
    not os.getenv("DATABASE_URL") or not origin.startswith("https://")
):
    raise RuntimeError("Production requires PostgreSQL and an HTTPS WEB_ORIGIN")
app.state.origin = origin
app.state.maintenance = False
if os.getenv("LEDGER_PRODUCTION") == "1" and os.getenv("NEON_DATABASE_URL"):
    from app.db.neon import preflight

    preflight()
    app.state.maintenance = True


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/account/"):
        return JSONResponse({"detail": "Invalid account details."}, status_code=422)
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def protect(request: Request, call_next):
    if app.state.maintenance:
        if request.url.path == "/health":
            return JSONResponse({"status": "maintenance"})
        return JSONResponse(
            {"detail": "Naira Ledger is upgrading storage. Please try again shortly."},
            status_code=503,
            headers={"Retry-After": "120", "Cache-Control": "no-store"},
        )
    source = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and (
        (source is not None and source != app.state.origin)
        or (
            not source
            and request.cookies.get("ledger")
            and request.headers.get("x-ledger") != "1"
        )
    ):
        return JSONResponse({"detail": "Invalid request origin"}, status_code=403)
    started = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
    finally:
        if tracking():
            event = {
                "/upload": "upload",
                "/account/register": "registration",
                "/ask": "chat",
            }.get(request.url.path)
            if event and request.method == "POST":
                outcome = (
                    getattr(request.state, "chat_outcome", "ok")
                    if status < 400
                    else str(status)
                )
                await run_in_threadpool(count, event, outcome, started)
            elif status >= 400 and not request.url.path.startswith("/admin"):
                await run_in_threadpool(count, "other", str(status), started)
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization", "X-Ledger"],
)
app.include_router(admin.router)
app.include_router(recovery.router)
app.include_router(accounts.router)
app.include_router(health.router)
app.include_router(statements.router)
app.include_router(questions.router)


def mount_site(application: FastAPI, directory: str) -> None:
    application.mount("/", StaticFiles(directory=directory, html=True), name="site")


if site := os.getenv("LEDGER_SITE"):
    mount_site(app, site)
