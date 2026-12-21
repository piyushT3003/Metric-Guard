"""Extra evaluation splits: unseen families, the external blind set and
human labels for real-world pairs. Each loader returns None when its data
does not exist, so results never contain invented numbers."""

import csv
import hashlib
import json
import random
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODES = [f"D{i}" for i in range(1, 9)]
BLIND = ROOT / "blind"
LABELS = ROOT / "realworld_labels.csv"
SAMPLE = ROOT / "realworld_label_sample.csv"
PAIRS = ROOT / "results" / "realworld_pairs.jsonl"
HUMAN = {"true_conflict", "parallel_implementation", "false_alarm"}
SAMPLE_SIZE = 100
SAMPLE_SEED = 20261221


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


def frozen(name: str) -> list[dict]:
    payload = (ROOT / "corpus" / f"{name}.jsonl").read_text().replace("\r\n", "\n")
    digest = hashlib.sha256(payload.encode()).hexdigest()
    if digest != (ROOT / "corpus" / f"{name}.sha256.txt").read_text().strip():
        raise ValueError(f"Frozen {name} checksum mismatch")
    return [json.loads(line) for line in payload.splitlines()]


def score(
    rows: list[dict],
    predict: Callable[[dict], set[str]],
    judge: Callable[[dict], set[str] | None] | None = None,
) -> dict:
    """Binary and per-detector rates plus every misclassification."""
    truths = [set(r["labels"]) for r in rows]
    preds = [predict(r) for r in rows]
    binary = [bool(t) for t in truths]
    out = {
        "pairs": len(rows),
        "equivalents": binary.count(False),
        "families": sorted({r.get("family", "") for r in rows} - {""}),
        "MetricGuard": rates(binary, [bool(p) for p in preds]),
        "per_detector": {d: rates([d in t for t in truths], [d in p for p in preds]) for d in CODES},
        "attribution_accuracy": (
            sum(t == p for t, p in zip(truths, preds) if t) / sum(1 for t in truths if t)
            if any(truths)
            else None
        ),
        "failures": [
            {
                "id": r["id"],
                "family": r.get("family"),
                "expected": sorted(t),
                "observed": sorted(p),
                "left": r["left"],
                "right": r["right"],
            }
            for r, t, p in zip(rows, truths, preds)
            if t != p
        ],
        "per_family": {},
        "LLM": None,
    }
    for fam in out["families"]:
        idx = [i for i, r in enumerate(rows) if r.get("family") == fam]
        out["per_family"][fam] = {
            "pairs": len(idx),
            "labels": sorted(truths[idx[0]]),
            "exact": sum(truths[i] == preds[i] for i in idx),
            "binary_correct": sum(binary[i] == bool(preds[i]) for i in idx),
        }
    if judge is not None:
        answers = []
        for r in rows:
            try:
                answers.append(judge(r))
            except Exception:  # noqa: BLE001 - a failed model call is recorded, not scored
                answers.append(None)
        ok = [(b, bool(a)) for b, a in zip(binary, answers) if a is not None]
        out["LLM"] = {
            **rates([b for b, _ in ok], [a for _, a in ok]),
            "answered": len(ok),
            "errors": len(rows) - len(ok),
        }
    return out


def blind_rows() -> list[dict] | None:
    """Rows from bench/blind/*.jsonl, validated against bench/blind/README.md."""
    files = sorted(BLIND.glob("*.jsonl"))
    if not files:
        return None
    rows = []
    for f in files:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            where = f"{f.name}:{n}"
            if not isinstance(row, dict) or not {"id", "left", "right", "labels"} <= set(row):
                raise ValueError(f"{where}: needs id, left, right and labels")
            if not set(row["labels"]) <= set(CODES):
                raise ValueError(f"{where}: labels must be drawn from D1..D8")
            row.setdefault("family", "blind")
            row["source_file"] = f.name
            rows.append(row)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Blind ids must be unique")
    return rows


def realworld_pairs() -> list[dict]:
    if not PAIRS.exists():
        return []
    return [json.loads(line) for line in PAIRS.read_text(encoding="utf-8").splitlines() if line]


def sample_for_labeling(pairs: list[dict]) -> list[dict]:
    """Every calculation-level pair plus a seeded random fill of grain/null-only
    pairs, SAMPLE_SIZE in all. The engine's own label is left out of the sheet
    so labelers are not anchored by it."""
    calc = sorted((p for p in pairs if p["kind"] == "calculation"), key=lambda p: p["pair_id"])
    rest = sorted((p for p in pairs if p["kind"] != "calculation"), key=lambda p: p["pair_id"])
    fill = random.Random(SAMPLE_SEED).sample(rest, max(0, min(len(rest), SAMPLE_SIZE - len(calc))))
    return sorted(calc[:SAMPLE_SIZE] + fill, key=lambda p: p["pair_id"])


def human_labels() -> list[dict]:
    if not LABELS.exists():
        return []
    with LABELS.open(encoding="utf-8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if (r.get("human_label") or "").strip()]
    for r in rows:
        r["human_label"] = r["human_label"].strip()
        if r["human_label"] not in HUMAN:
            raise ValueError(f"{r['pair_id']}: human_label must be one of {sorted(HUMAN)}")
    return rows


def realworld_precision() -> dict:
    """Real-world precision from labeled rows only. Unlabeled rows are never guessed."""
    pairs = {p["pair_id"]: p for p in realworld_pairs()}
    labeled = human_labels()
    unknown = [r["pair_id"] for r in labeled if r["pair_id"] not in pairs]
    if unknown:
        raise ValueError(f"Labels for unknown pair ids: {unknown[:3]}")
    base = {
        "pairs_available": len(pairs),
        "sample_size": len(sample_for_labeling(list(pairs.values()))) if pairs else 0,
        "labeled": len(labeled),
    }
    if not labeled:
        return {**base, "status": "not labeled yet"}
    rows = [(pairs[r["pair_id"]], r["human_label"]) for r in labeled]
    flagged = [(p, h) for p, h in rows if p["kind"] == "calculation"]
    true_flags = [(p, h) for p, h in flagged if p["engine_label"] == "true_conflict"]
    parallel = [(p, h) for p, h in flagged if p["engine_label"] == "parallel_implementation"]

    def share(items, wanted):
        return sum(h in wanted for _, h in items) / len(items) if items else None

    return {
        **base,
        "status": "partial" if len(labeled) < base["sample_size"] else "complete",
        "flag_precision": share(flagged, {"true_conflict", "parallel_implementation"}),
        "flag_labeled": len(flagged),
        "true_conflict_precision": share(true_flags, {"true_conflict"}),
        "true_conflict_labeled": len(true_flags),
        "parallel_agreement": share(parallel, {"parallel_implementation"}),
        "parallel_labeled": len(parallel),
        "grain_or_null_only": {
            label: sum(1 for p, h in rows if p["kind"] != "calculation" and h == label)
            for label in sorted(HUMAN)
        },
    }


def guard_split(repair_model: Callable[[str], str] | None = None) -> dict:
    """Score the frozen text-to-SQL guard cases (verdict, metric and codes)."""
    from metricguard.guard import Guard, llm_retry_loop

    cases = frozen("guard")
    guard = Guard()
    results = [guard.validate_metric(c["sql"], c["question"]) for c in cases]
    expected = [c["expected_verdict"] for c in cases]
    observed = [r.verdict for r in results]
    failures = [
        {
            "id": c["id"],
            "question": c["question"],
            "sql": c["sql"],
            "expected": c["expected_verdict"],
            "observed": r.verdict,
            "expected_metric": c["expected_metric"],
            "observed_metric": r.metric,
            "codes": r.codes,
            "missing_codes": sorted(set(c["expected_codes"]) - set(r.codes)),
        }
        for c, r in zip(cases, results)
        if r.verdict != c["expected_verdict"]
        or r.metric != c["expected_metric"]
        or not set(c["expected_codes"]) <= set(r.codes)
    ]
    repair = None
    if repair_model is not None:
        runs = []
        for c in cases:
            try:
                runs.append(llm_retry_loop(repair_model, c["question"], guard))
            except Exception:  # noqa: BLE001 - a failed model call is recorded as not accepted
                runs.append({"accepted": False, "attempts": []})
        repair = {
            "status": f"{sum(r['accepted'] for r in runs)} of {len(runs)} questions reached ALLOW within 3 attempts",
            "accepted": sum(r["accepted"] for r in runs),
            "first_try": sum(bool(r["attempts"]) and r["attempts"][0]["verdict"] == "allow" for r in runs),
            "questions": len(runs),
        }
    return {
        "cases": len(cases),
        "description": "Hand-written questions with SQL an LLM might write. Labels were frozen before the guard was written, but by the same author, so this is a specification check rather than an independent evaluation.",
        "verdict_accuracy": sum(e == o for e, o in zip(expected, observed)) / len(cases),
        "metric_accuracy": sum(r.metric == c["expected_metric"] for c, r in zip(cases, results)) / len(cases),
        "code_recall": sum(set(c["expected_codes"]) <= set(r.codes) for c, r in zip(cases, results)) / len(cases),
        "block": rates([e == "block" for e in expected], [o == "block" for o in observed]),
        "by_verdict": {
            v: {"expected": expected.count(v), "correct": sum(e == o == v for e, o in zip(expected, observed))}
            for v in ("allow", "warn", "block")
        },
        "confusion": {
            f"{e}->{o}": sum(1 for x, y in zip(expected, observed) if (x, y) == (e, o))
            for e in ("allow", "warn", "block")
            for o in ("allow", "warn", "block")
        },
        "failures": failures,
        "repair": repair,
    }
