from app.db.storage import StatementStore
from app.schemas.questions import Question
from app.security.sql_guard import run_query
from app.services.ingest import parse_csv
from evaluation.cases import CASES
from evaluation.run import FIXTURES, score, summarise


def test_reference_answers(tmp_path):
    store = StatementStore(tmp_path)
    ids = {
        name: store.save(parse_csv((FIXTURES / f"{name}.csv").read_bytes()))
        for name in ("signed", "split", "preamble")
    }
    # Independent row selections by ordinal in the original CSV.
    selections = [
        ("amount_kobo", "2"),
        ("amount_kobo", "1"),
        ("COUNT(*)", "2,3,4,5"),
        ("SUM(amount_kobo)", "2,3,4,5"),
        ("amount_kobo", "6"),
        ("balance_kobo", "6"),
        ("amount_kobo", "3"),
        ("SUM(amount_kobo)", "2,3,4"),
        ("amount_kobo", "6"),
        ("COUNT(*)", "2,3"),
        ("MAX(amount_kobo)", "2,3,4,6"),
        ("SUM(amount_kobo)", "1,5"),
        ("amount_kobo", "4"),
        ("SUM(amount_kobo)", "2,3"),
        ("SUM(amount_kobo)", "2,6"),
        ("COUNT(*)", "1,5"),
        ("amount_kobo", "4"),
        ("MIN(amount_kobo)", "2,3,4,6"),
        ("balance_kobo", "6"),
        ("SUM(amount_kobo)", "2,3,4,6"),
        ("amount_kobo", "5"),
    ]
    assert len({(c.fixture, c.question) for c in CASES}) >= 20
    for case, (expr, rows) in zip(CASES, selections, strict=True):
        query = f"SELECT {expr} AS expected FROM transactions WHERE id IN ({rows})"
        assert run_query(store, ids[case.fixture], query) == [
            {"expected": case.expected}
        ]


def test_scoring(tmp_path):
    store = StatementStore(tmp_path)
    key = store.save(parse_csv((FIXTURES / "split.csv").read_bytes()))
    case = CASES[0]
    request = Question(statement_id=key, question=case.question)
    correct = "SELECT amount_kobo FROM transactions WHERE id=2"
    attempts = iter(
        [
            "bad",
            correct,
            correct,
            "SELECT id FROM transactions",
            "DELETE FROM transactions",
        ]
    )
    results = [score(case, request, store, lambda _: next(attempts)) for _ in range(3)]
    results.append(score(case, request, store, lambda _: "DELETE FROM transactions"))
    report = summarise(results)
    assert report["first_accuracy"] == 0.25
    assert report["final_accuracy"] == 0.5
    assert report["average_retries"] == 1
    assert len(report["failures"]) == 2
