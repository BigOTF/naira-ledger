import json
from time import perf_counter

from app.db.storage import StatementStore
from app.services import metrics
from evaluation import run
from evaluation.dashboard import build


def test_private_dashboard(tmp_path, monkeypatch):
    monkeypatch.setattr(metrics, "ROOT", tmp_path)
    monkeypatch.delenv("LEDGER_METRICS", raising=False)
    metrics.record("google", "answered", perf_counter(), 300, False, 0)
    assert not (tmp_path / "counts.db").exists()
    assert "Unmeasured" in build(tmp_path).read_text(encoding="utf-8")
    monkeypatch.setenv("LEDGER_METRICS", "1")
    for _ in range(2):
        metrics.record("google", "answered", perf_counter(), 300, True, 1)
    assert metrics.totals(tmp_path)[0][5:] == (600, 2, 2)

    def fake(prompt, *, provider, observe):
        observe(11)
        return "SELECT COUNT(*) AS n FROM transactions"

    monkeypatch.setattr(run.llm, "generate_sql", fake)
    monkeypatch.setattr(run.time, "sleep", lambda _: None)
    report = run.evaluate(StatementStore(tmp_path / "synthetic"), "groq")
    assert report["overall"]["tokens"] == 231
    report["model"] = "<script>secret</script>"
    (tmp_path / "run-1.json").write_text(json.dumps(report), encoding="utf-8")
    document = build(tmp_path).read_text(encoding="utf-8")
    assert "<script>" not in document and "&lt;script&gt;" in document
    assert "250000" in document and "COUNT(*)" not in document
    assert "600" in document and "Unmeasured" not in document
