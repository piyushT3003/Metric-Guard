"""Score the frozen test split. Null means a denominator was unavailable."""

import hashlib
import json
import os
from pathlib import Path
from statistics import mean

from metricguard.compare import audit
from metricguard.impact import demo, impact

from .baselines import llm_judge, text_diff
from .map_demo import satellites

ROOT = Path(__file__).resolve().parent
CODES = [f"D{i}" for i in range(1, 9)]


def rates(truth, predictions):
    tp = sum(a and b for a, b in zip(truth, predictions))
    fp = sum(not a and b for a, b in zip(truth, predictions))
    fn = sum(a and not b for a, b in zip(truth, predictions))
    negatives = truth.count(False)
    return {
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        "false_positive_rate": fp / negatives if negatives else None,
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def run():
    payload = (ROOT / "corpus/pairs.jsonl").read_text().replace("\r\n", "\n")
    digest = hashlib.sha256(payload.encode()).hexdigest()
    if digest != (ROOT / "corpus/sha256.txt").read_text().strip():
        raise ValueError("Frozen corpus checksum mismatch")
    rows = [json.loads(line) for line in payload.splitlines()]
    test = [r for r in rows if r["split"] == "test"]
    truths, predictions, texts, judges = [], [], [], []
    errors, failures, demos = [], [], []
    with demo() as db:
        map_rows = satellites(db)
        orders = db.execute(
            "SELECT order_id,gross_amount,discount_amount,is_test FROM orders"
        ).fetchall()
        for r in test:
            group = audit([r["left"], r["right"]], "duckdb")[0]
            pair = group["comparisons"][0]
            pred = {f["detector"] for p in group["comparisons"] for f in p["findings"]}
            truth = set(r["labels"])
            truths.append(truth)
            predictions.append(pred)
            text = text_diff(r["left"], r["right"])
            texts.append(text)
            if os.getenv("LLM_API_KEY"):
                judges.append(llm_judge(r))
            for model, failed, observed in [
                ("MetricGuard", pred != truth, sorted(pred)),
                ("Normalized text", text != bool(truth), text),
                (
                    "LLM",
                    bool(judges) and judges[-1] != truth if judges else False,
                    sorted(judges[-1]) if judges else None,
                ),
            ]:
                if failed:
                    failures.append(
                        {
                            "id": r["id"],
                            "model": model,
                            "expected": sorted(truth),
                            "observed": observed,
                            "analysis": (
                                "Text changed under an equivalent rewrite."
                                if model == "Normalized text" and not truth
                                else f"Review the {r['family']} transformation against the attributed categories."
                            ),
                            "left": r["left"],
                            "right": r["right"],
                        }
                    )
            try:
                result = impact(db, r["left"], r["right"])
            except ValueError:
                result = None
            if result and r["oracle"]:
                sample = [o for o in orders if o[0] >= r["threshold"]]
                total = sum(o[1] for o in sample)
                expected = {
                    "discount": -sum(o[2] for o in sample),
                    "test": -sum(o[1] for o in sample if o[3]),
                    "average": total / len(sample) - total,
                    "fanout": total,
                    "zero": 0,
                }[r["oracle"]]
                errors.append(abs(result["difference"] - expected))
            if r["family"] not in {d["family"] for d in demos}:
                demos.append(
                    {
                        "family": r["family"],
                        "id": r["id"],
                        "metric": group["metric"],
                        "impact": result,
                        "canonical_sql": group["canonical_sql"],
                        **pair,
                        "reference_checks": group["comparisons"][1:],
                    }
                )
    binary = list(map(bool, truths))
    results = {
        "corpus_sha256": digest,
        "corpus_pairs": len(rows),
        "pairs_tested": len(test),
        "equivalents": binary.count(False),
        "synthetic": True,
        "models": {
            "MetricGuard": rates(binary, list(map(bool, predictions))),
            "Normalized text": rates(binary, texts),
            "LLM": rates(binary, list(map(bool, judges))) if judges else None,
        },
        "per_detector": {
            d: rates([d in y for y in truths], [d in p for p in predictions])
            for d in CODES
        },
        "attribution_accuracy": mean(t == p for t, p in zip(truths, predictions) if t),
        "impact_mae": mean(errors),
        "impact_cases": len(errors),
        "failures": failures,
        "demos": demos,
        "map": map_rows,
    }
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/results.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )
    (ROOT / "failures.md").write_text(
        "# Held-out misclassifications\n\n"
        + "\n".join(
            f"- {r['id']} ({r['model']}) expected {r['expected']}, observed {r['observed']}. {r['analysis']}"
            for r in failures
        )
        + "\n"
    )
    print(
        json.dumps(
            {k: v for k, v in results.items() if k not in {"demos", "failures", "map"}},
            indent=2,
        )
    )
    return results


if __name__ == "__main__":
    run()
