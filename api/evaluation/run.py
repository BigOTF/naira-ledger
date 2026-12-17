import argparse
import json
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from app import llm
from app.db.storage import StatementStore
from app.schemas.questions import Question
from app.services.ingest import parse_csv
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
        "first": correct and result.retries == 0,
        "final": correct,
        "retries": result.retries,
        "status": result.status,
    }


def summarise(records: list[dict]) -> dict:
    count = len(records)
    return {
        "questions": count,
        "first_accuracy": sum(r["first"] for r in records) / count,
        "final_accuracy": sum(r["final"] for r in records) / count,
        "average_retries": sum(r["retries"] for r in records) / count,
        "failures": [r for r in records if not r["final"]],
    }


def evaluate(store: StatementStore, provider: str) -> dict:
    last = None

    def generate(prompt: str) -> str:
        nonlocal last
        if last is not None:
            time.sleep(max(0, 13 - (time.monotonic() - last)))
        last = time.monotonic()
        return llm.generate_sql(prompt, provider=provider)

    groups = {}
    for name in sorted({c.fixture for c in CASES}):
        key = store.save(parse_csv((FIXTURES / f"{name}.csv").read_bytes()))
        groups[name] = []
        for case in CASES:
            if case.fixture == name:
                request = Question(statement_id=key, question=case.question)
                groups[name].append(score(case, request, store, generate))
    return {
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
        print(json.dumps(report, indent=2))
