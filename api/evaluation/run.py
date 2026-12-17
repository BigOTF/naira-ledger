import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from app import llm
from app.db.storage import StatementStore
from app.schemas.questions import Question
from app.services.ingest import parse_csv
from app.services.metrics import ROOT
from app.services.questions import ask
from evaluation.cases import CASES, Case

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def score(
    case: Case, request: Question, store: StatementStore, generate: llm.Generator
) -> dict:
    result = ask(store, request, generate)
    value = None
    if len(result.rows) == 1 and len(result.rows[0]) == 1:
        value = next(iter(result.rows[0].values()))
    correct = type(value) is int and value == case.expected
    return {
        "question": case.question,
        "expected": case.expected,
        "actual": value if type(value) is int else None,
        "first": correct and result.retries == 0,
        "final": correct,
        "retries": result.retries,
        "status": result.status,
    }


def summarise(records: list[dict]) -> dict:
    count = len(records)
    tokens = [r.get("tokens") for r in records]
    return {
        "tokens": sum(tokens) if None not in tokens else None,
        "mean_ms": round(sum(r.get("elapsed_ms", 0) for r in records) / count),
        "retry_rate": sum(r["retries"] > 0 for r in records) / count,
        "questions": count,
        "first_accuracy": sum(r["first"] for r in records) / count,
        "final_accuracy": sum(r["final"] for r in records) / count,
        "average_retries": sum(r["retries"] for r in records) / count,
        "failures": [r for r in records if not r["final"]],
    }


def evaluate(store: StatementStore, provider: str) -> dict:
    last = None
    tokens = []
    elapsed = 0.0

    def generate(prompt: str) -> str:
        nonlocal last, elapsed
        if last is not None:
            time.sleep(max(0, 13 - (time.monotonic() - last)))
        last = time.monotonic()
        try:
            return llm.generate_sql(prompt, provider=provider, observe=tokens.append)
        finally:
            elapsed += time.monotonic() - last

    groups = {}
    for name in sorted({c.fixture for c in CASES}):
        key = store.save(parse_csv((FIXTURES / f"{name}.csv").read_bytes()))
        groups[name] = []
        for case in CASES:
            if case.fixture == name:
                request = Question(statement_id=key, question=case.question)
                tokens.clear()
                elapsed = 0.0
                record = score(case, request, store, generate)
                record["tokens"] = (
                    sum(tokens) if tokens and None not in tokens else None
                )
                record["elapsed_ms"] = round(elapsed * 1000)
                groups[name].append(record)
    return {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "provider": provider,
        "model": llm.model_name(provider),
        "overall": summarise([record for group in groups.values() for record in group]),
        "datasets": {k: summarise(v) for k, v in groups.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=["groq", "google"])
    with TemporaryDirectory() as directory:
        try:
            report = evaluate(
                StatementStore(Path(directory)), parser.parse_args().provider
            )
        except llm.ModelUnavailable as error:
            raise SystemExit(str(error)) from None
        ROOT.mkdir(mode=0o700, exist_ok=True)
        output = ROOT / f"run-{time.time_ns()}.json"
        output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
