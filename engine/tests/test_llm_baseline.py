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
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("LLM_API_KEY", "paid-key")
    monkeypatch.setenv("MODEL_NAME", "paid-model")
    with pytest.raises(SystemExit, match="GEMINI_API_KEY"):
        llm_baseline.run(delay=0)


def test_baseline_refuses_models_outside_the_free_flash_tier(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GEMINI_MODELS", "gemini-flash-latest,gemini-pro-latest")
    with pytest.raises(SystemExit, match="free-tier Flash"):
        llm_baseline.free_routes()


def test_quota_error_stops_the_run_and_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("GEMINI_MODELS", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(llm_baseline, "OUT", tmp_path / "llm.json")
    calls = []

    def exhausted(prompt):
        calls.append(prompt)
        raise llm_baseline.QuotaStop("RateLimit error from every model route")

    monkeypatch.setattr(llm_baseline, "model", exhausted)
    with pytest.raises(SystemExit, match="quota"):
        llm_baseline.run(delay=0)
    assert len(calls) == 1 and not (tmp_path / "llm.json").exists()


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
