"""Build a self-contained local dashboard. Never register an HTTP route."""

import json
from html import escape
from pathlib import Path

from app.services.metrics import ROOT, totals


def table(headers, rows):
    def cell(value):
        return escape(str(value)) if value is not None else "—"

    head = "".join(f"<th>{cell(x)}</th>" for x in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell(x)}</td>" for x in row) + "</tr>" for row in rows
    )
    return (
        f"<div><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
    )


def summary(label, data):
    return [
        label,
        data["questions"],
        f"{data['first_accuracy']:.1%}",
        f"{data['final_accuracy']:.1%}",
        f"{data['retry_rate']:.1%}",
        f"{data['average_retries']:.2f}",
        data["mean_ms"],
        data["tokens"],
    ]


def build(root: Path = ROOT) -> Path:
    root.mkdir(mode=0o700, exist_ok=True)
    runs = [
        json.loads(file.read_text(encoding="utf-8"))
        for file in sorted(root.glob("run-*.json"), reverse=True)
    ]
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>Naira Ledger · Model quality</title>
    <style>
    body{background:#f3f6ff;color:#142347;font:15px/1.55 system-ui;margin:4% auto;width:min(92%,1100px)}
    h1{font-size:clamp(32px,5vw,54px);letter-spacing:-.05em;margin:6px 0}
    small{color:#3651c4;font-weight:700;letter-spacing:.12em}p{color:#51607a}
    main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:16px}
    section,details{background:white;border:1px solid #dce3f2;border-radius:18px;padding:22px;margin:14px 0}
    main section{background:#193983;color:white}strong{display:block;font-size:38px}
    progress{width:100%;accent-color:#31d5b9}summary{cursor:pointer;font-weight:650}
    table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
    div{overflow:auto}td,th{border-bottom:1px solid #e2e8f4;padding:12px;text-align:left}
    th{white-space:nowrap;font-size:13px;color:#556380}td:first-child{min-width:125px}
    </style><small>NAIRA LEDGER &nbsp; / &nbsp; PRIVATE · DEVELOPER</small>
    <h1>Model quality</h1><p>Latest completed synthetic benchmarks · final answer accuracy</p><main>"""
    for provider, title in [("google", "Google Gemini"), ("groq", "Groq")]:
        latest = next((r for r in runs if r["provider"] == provider), None)
        html += f"<section>{title}"
        if latest:
            rate = latest["overall"]["final_accuracy"]
            html += f'<strong>{rate:.1%}</strong><progress value="{float(rate)}"></progress>{escape(latest["model"])} · {escape(latest["date"])}'
        elif provider == "google":
            html += '<strong>71.4%</strong><progress value="15" max="21"></progress>15 / 21 · Historical README result · 17 Dec 2026<br>Gemini 3.1 Flash Lite · no local run yet'
        else:
            html += "<strong>Unmeasured</strong>No completed local run"
        html += "</section>"
    html += """</main><h2>Run history</h2>
    <p>First and final accuracy compare exact integers. Retry rate counts questions needing a repair.
    Milliseconds measure mean model time per question including retries, excluding pacing.
    Tokens include input and output. A dash means unavailable.</p>"""
    headings = [
        "Dataset",
        "Cases",
        "First",
        "Final",
        "Retry rate",
        "Mean retries",
        "Mean ms",
        "Tokens",
    ]
    if not runs:
        html += "<section>No local evaluations saved. Run <code>uv run python -m evaluation.run google</code> or use <code>groq</code>, then rebuild this report.</section>"
    for index, run in enumerate(runs):
        title = escape(f"{run['date']} · {run['provider']} / {run['model']}")
        html += f"<details {'open' if index == 0 else ''}><summary>{title}</summary>"
        groups = run["datasets"]
        html += table(
            headings,
            [summary("Overall", run["overall"])]
            + [summary(k, v) for k, v in groups.items()],
        )
        misses = [
            [k, r["question"], r["expected"], r["actual"], r["status"], r["retries"]]
            for k, v in groups.items()
            for r in v["failures"]
        ]
        if misses:
            html += "<h3>Misses · kobo or counts</h3>" + table(
                ["Dataset", "Question", "Expected", "Returned", "Status", "Retries"],
                misses,
            )
        html += "</details>"
    html += "<h2>Chat operations</h2><p>Opt-in daily UTC totals. Reserved budget units are estimates. An answered request can still be incorrect.</p><section>"
    rows = totals(root)
    html += (
        table(
            [
                "Day",
                "Provider path",
                "Outcome",
                "Requests",
                "Mean ms",
                "Units",
                "Cache hits",
                "Retries",
            ],
            rows,
        )
        if rows
        else "No runtime counters recorded."
    )
    output = root / "index.html"
    output.write_text(html + "</section></html>", encoding="utf-8")
    return output


if __name__ == "__main__":
    print(build())
