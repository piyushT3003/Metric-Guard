import pytest

from bench import llm_baseline, run_benchmark


def test_failed_calls_are_counted_not_scored():
    rows = [{"labels": ["D1"]}, {"labels": []}, {"labels": ["D2"]}]
    answers = iter([{"D1"}, set()])

    def judge(row):
        if row["labels"] == ["D2"]:
            raise RuntimeError("quota")
        return next(answers)

    out = llm_baseline.judged(rows, judge)
    assert out["answered"] == 2 and out["errors"] == 1
    assert out["precision"] == 1.0 and out["recall"] == 1.0


def test_baseline_refuses_to_run_without_a_key(monkeypatch):
    monkeypatch.setattr(llm_baseline, "available", lambda: False)
    with pytest.raises(SystemExit, match="GEMINI_API_KEY"):
        llm_baseline.run(delay=0)


def test_benchmark_copies_a_recorded_baseline_without_calling_a_model():
    recorded = {
        "unseen_families": {"f1": 0.5, "answered": 100, "errors": 8},
        "blind": None,
        "guard_repair": {"status": "1 of 30 questions reached ALLOW within 3 attempts"},
    }
    out = run_benchmark.extra_splits(recorded)
    assert out["unseen_families"]["LLM"] == recorded["unseen_families"]
    assert out["guard"]["repair"] == recorded["guard_repair"]
    assert run_benchmark.extra_splits(None)["unseen_families"]["LLM"] is None
