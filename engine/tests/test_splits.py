"""Step 2: unseen-families split, blind-set loader and real-world label harness."""

import json
import re
from pathlib import Path

import pytest

from bench import label_sample, splits
from bench.generator import generate as train_corpus

ROOT = Path(__file__).resolve().parents[2]


def tables(sql: str) -> set[str]:
    return set(re.findall(r"(?:FROM|JOIN)\s+([a-z_]+)", sql, re.IGNORECASE))


def test_unseen_split_is_frozen_and_disjoint_from_training():
    unseen = splits.frozen("unseen")
    assert len(unseen) == 108 and {r["split"] for r in unseen} == {"unseen"}
    train = [r for r in train_corpus() if r["split"] in {"train", "dev"}]
    assert not {r["family"] for r in unseen} & {r["family"] for r in train}
    seen_tables = set().union(*(tables(r["left"] + " " + r["right"]) for r in train))
    new_tables = set().union(*(tables(r["left"] + " " + r["right"]) for r in unseen))
    assert not seen_tables & new_tables


def test_frozen_checksum_is_enforced(tmp_path, monkeypatch):
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus/unseen.jsonl").write_text('{"id": "x"}\n')
    (tmp_path / "corpus/unseen.sha256.txt").write_text("0" * 64)
    monkeypatch.setattr(splits, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="checksum"):
        splits.frozen("unseen")


def test_score_reports_failures_and_families():
    rows = [
        {"id": "a", "family": "f", "left": "x", "right": "y", "labels": ["D1"]},
        {"id": "b", "family": "g", "left": "x", "right": "x", "labels": []},
    ]
    out = splits.score(rows, lambda r: {"D1"})
    assert out["MetricGuard"]["fp"] == 1 and out["MetricGuard"]["tp"] == 1
    assert [f["id"] for f in out["failures"]] == ["b"]
    assert out["per_family"]["g"] == {"pairs": 1, "labels": [], "exact": 0, "binary_correct": 0}
    judged = splits.score(rows, lambda r: set(), judge=lambda r: (_ for _ in ()).throw(RuntimeError()))
    assert judged["LLM"]["errors"] == 2 and judged["LLM"]["answered"] == 0


def test_blind_set_is_absent_until_contributed(tmp_path, monkeypatch):
    monkeypatch.setattr(splits, "BLIND", tmp_path)
    assert splits.blind_rows() is None
    (tmp_path / "alice.jsonl").write_text(
        json.dumps({"id": "a1", "left": "SELECT SUM(x) AS n FROM t", "right": "SELECT AVG(x) AS n FROM t", "labels": ["D3"]})
        + "\n"
    )
    rows = splits.blind_rows()
    assert rows and rows[0]["source_file"] == "alice.jsonl"
    (tmp_path / "bad.jsonl").write_text(json.dumps({"id": "b", "left": "", "right": "", "labels": ["X9"]}) + "\n")
    with pytest.raises(ValueError, match="D1..D8"):
        splits.blind_rows()


def test_label_sample_has_every_calculation_pair_and_hides_engine_label():
    pairs = splits.realworld_pairs()
    sample = splits.sample_for_labeling(pairs)
    assert len(sample) == min(100, len(pairs))
    calc = {p["pair_id"] for p in pairs if p["kind"] == "calculation"}
    assert calc <= {p["pair_id"] for p in sample}
    assert sample == splits.sample_for_labeling(list(reversed(pairs)))
    assert "engine_label" not in label_sample.FIELDS


def test_realworld_precision_uses_labeled_rows_only(tmp_path, monkeypatch):
    labels = tmp_path / "labels.csv"
    labels.write_text("pair_id,human_label,note\n")
    monkeypatch.setattr(splits, "LABELS", labels)
    assert splits.realworld_precision()["status"] == "not labeled yet"
    pairs = splits.realworld_pairs()
    true = [p for p in pairs if p["engine_label"] == "true_conflict"][:2]
    par = [p for p in pairs if p["engine_label"] == "parallel_implementation"][:1]
    labels.write_text(
        "pair_id,human_label,note\n"
        f"{true[0]['pair_id']},true_conflict,ok\n"
        f"{true[1]['pair_id']},false_alarm,rollup\n"
        f"{par[0]['pair_id']},parallel_implementation,gql vs rest\n"
        "unlabeled-row,,\n"
    )
    report = splits.realworld_precision()
    assert report["labeled"] == 3 and report["status"] == "partial"
    assert report["true_conflict_precision"] == 0.5
    assert report["flag_precision"] == pytest.approx(2 / 3)
    assert report["parallel_agreement"] == 1.0
    labels.write_text(f"pair_id,human_label,note\n{true[0]['pair_id']},maybe,\n")
    with pytest.raises(ValueError, match="human_label"):
        splits.realworld_precision()


def test_results_file_reports_every_split_honestly():
    r = json.loads((ROOT / "bench/results/results.json").read_text())
    u = r["splits"]["unseen_families"]
    assert u["pairs"] == 108 and u["MetricGuard"]["f1"] is not None
    if not list((ROOT / "bench/blind").glob("*.jsonl")):
        assert r["splits"]["blind"] is None
    if r["llm_status"].startswith("Not run"):
        assert r["models"]["LLM"] is None and u["LLM"] is None
    assert r["realworld_labels"]["labeled"] == len(splits.human_labels())
