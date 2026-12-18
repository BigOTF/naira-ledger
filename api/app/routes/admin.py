"""Private, server-rendered operational totals. No customer session grants access."""

import os
from datetime import UTC, datetime, timedelta
from hmac import compare_digest
from secrets import token_hex
from time import time

import sqlalchemy as sa
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.db.accounts import digest
from app.db.engine import activity, sessions, users
from app.routes.dependencies import Auth
from app.services.metrics import tracking

router = APIRouter(prefix="/admin", include_in_schema=False)
COOKIE = "ledger_owner"
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "same-origin",
}


def secret():
    value = os.getenv("ADMIN_PASSWORD", "")
    if len(value.strip()) < 16:
        raise HTTPException(404)
    return value


def key(value, token):
    return "admin:" + digest(value + ":" + token)


def page(content, status=200):
    return HTMLResponse(
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Owner · Naira Ledger</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6fc;color:#102045;font:16px/1.5 system-ui}
main{max-width:1040px;margin:auto;padding:5vw 20px}header,article,section{display:flex;gap:14px;align-items:center;justify-content:space-between}
header{color:#3456d7;font-weight:750}h1{letter-spacing:-.04em;margin-bottom:0}h2{font-size:19px}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
article,aside{background:white;border:1px solid #dce4f6;padding:22px;border-radius:20px;margin-top:16px;overflow:auto}
article{display:block;border-top:4px solid #4264ef}strong{display:block;font-size:32px}
p,small,th{color:#506285}table{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap}
td,th{padding:12px;border-bottom:1px solid #edf0f7}td:first-child,th:first-child{text-align:left}
button,input{font:inherit;padding:10px 16px;border:1px solid #c3ceef;border-radius:12px}
button{cursor:pointer;color:white;background:#284ee5}input{display:block;width:100%;margin:10px 0 20px}
.login{max-width:430px;margin:10vh auto}a{color:#284ee5}
</style><main>"""
        + content
        + "</main></html>",
        status_code=status,
        headers=HEADERS,
    )


def login(error=""):
    return page(
        f"""<aside class="login"><header>Naira Ledger · Owner</header>
    <h1>Private dashboard</h1><p>{error or "Your session lasts 15 minutes."}</p>
    <form method="post" action="/admin"><label>Owner password<input name="password" type="password" autocomplete="current-password" required></label>
    <button>Sign in</button></form></aside>""",
        401 if error else 200,
    )


@router.post("")
def enter(request: Request, auth: Auth, password: str = Form("")):
    expected = secret()
    if request.headers.get("origin") != request.app.state.origin:
        raise HTTPException(403)
    if not auth.allowed(
        "admin:" + (request.client.host if request.client else "local")
    ):
        raise HTTPException(429)
    if not compare_digest(digest(password), digest(expected)):
        return login("Incorrect password.")
    token = token_hex(32)
    with auth.db.begin() as db:
        db.execute(sessions.delete().where(sessions.c.expires <= int(time())))
        db.execute(
            sessions.insert().values(
                hash=key(expected, token), owner="admin", expires=int(time()) + 900
            )
        )
    response = RedirectResponse("/admin", 303)
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        secure=request.app.state.origin.startswith("https://"),
        samesite="strict",
        path="/admin",
        max_age=900,
    )
    return response


@router.post("/logout")
def leave(request: Request, auth: Auth):
    with auth.db.begin() as db:
        db.execute(
            sessions.delete().where(
                sessions.c.hash == key(secret(), request.cookies.get(COOKIE, ""))
            )
        )
    response = RedirectResponse("/admin", 303)
    response.delete_cookie(COOKIE, path="/admin")
    return response


@router.get("")
def dashboard(request: Request, auth: Auth, days: int = 7):
    session = key(secret(), request.cookies.get(COOKIE, ""))
    if days not in (1, 7, 30):
        raise HTTPException(400)
    since = datetime.now(UTC).date() - timedelta(days=days - 1)
    with auth.db.connect() as db:
        if not db.scalar(
            sa.select(sessions.c.hash).where(
                sessions.c.hash == session, sessions.c.expires > int(time())
            )
        ):
            return login()
        accounts = db.scalar(sa.select(sa.func.count()).select_from(users))
        rows = db.execute(
            sa.select(activity).where(activity.c.day >= since.isoformat())
        ).all()

    def hits(event, outcome="ok"):
        return sum(r.hits for r in rows if r.event == event and r.outcome == outcome)

    body = f"""<header>Naira Ledger · Owner<form method="post" action="/admin/logout"><button>Sign out</button></form></header>
    <h1>Activity overview</h1><p>From {since} · UTC · {accounts:,} registered accounts overall</p>
    <nav><a href="?days=1">Today</a> &nbsp; <a href="?days=7">7 days</a> &nbsp; <a href="?days=30">30 days</a></nav>"""
    if not tracking():
        body += "<p>Live monitoring is disabled.</p>"
    errors = sorted((r.event, r.outcome, r.hits) for r in rows if r.outcome.isdigit())
    body += "<section>"
    for label, n in [
        ("New accounts", hits("registration")),
        ("Uploads", hits("upload")),
        ("Chats answered", hits("chat", "answered")),
        ("HTTP errors", sum(n for _, _, n in errors)),
    ]:
        body += f"<article>{label}<strong>{n:,}</strong></article>"
    body += """</section><aside><h2>AI provider comparison</h2>
    <table><thead><tr><th>Provider</th><th>Calls</th><th>Failures</th><th>Mean time</th><th>Tokens</th><th>Usage reports</th></tr></thead><tbody>"""
    for provider, label in [("groq", "Groq"), ("google", "Gemini")]:
        group = [r for r in rows if r.event == provider]
        calls = sum(r.hits for r in group)
        reports = sum(r.reported for r in group)
        duration = f"{sum(r.elapsed for r in group) // calls:,} ms" if calls else "—"
        tokens = f"{sum(r.tokens for r in group):,}" if reports else "—"
        body += f"<tr><td>{label}</td><td>{calls}</td><td>{hits(provider, 'failed')}</td><td>{duration}</td><td>{tokens}</td><td>{reports}/{calls}</td></tr>"
    body += f"""</tbody></table><p>Calls include retries and fallback attempts. Tokens include only reported usage. Cached and suggested answers can skip the model.</p>
    <p>Chat outcomes · {hits("chat", "failed")} failed · {hits("chat", "clarify")} needed clarification</p>
    <small>Historical accuracy on 21 synthetic questions · Gemini 15/21 · Groq unmeasured. Live responses are not graded.</small></aside>
    <aside><h2>HTTP errors</h2>"""
    groups = {
        "registration": "Registration",
        "upload": "Upload",
        "chat": "Chat",
        "other": "Other",
    }
    for event, status in sorted({(e, s) for e, s, _ in errors}):
        body += f"<p>{groups.get(event, 'Other')} · HTTP {int(status)} · {hits(event, status):,} requests</p>"
    return page(
        body
        + ("" if errors else "<p>No errors recorded for this period.</p>")
        + "</aside>"
    )
