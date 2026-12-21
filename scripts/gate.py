"""Fail when a benchmark score regresses beyond the stated tolerance.

    python scripts/gate.py      # exit 1 on regression (run by `make benchmark` and CI)

Thresholds live in bench/gate.json. The gate reads bench/results/results.json,
so it checks exactly the numbers the README and web page show.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def current(results: dict) -> dict[str, float | None]:
    unseen = results["splits"]["unseen_families"]["MetricGuard"]
    guard = results["splits"]["guard"]
    return {
        "in_family.f1": results["models"]["MetricGuard"]["f1"],
        "in_family.false_positive_rate": results["models"]["MetricGuard"]["false_positive_rate"],
        "unseen_families.f1": unseen["f1"],
        "unseen_families.false_positive_rate": unseen["false_positive_rate"],
        "guard.verdict_accuracy": guard["verdict_accuracy"],
        "guard.block_recall": guard["block"]["recall"],
    }


def check(results: dict, gate: dict) -> list[str]:
    now = current(results)
    tolerance = gate["tolerance"]
    problems = []
    for key, rule in gate["baseline"].items():
        value = now.get(key)
        if value is None:
            problems.append(f"{key}: missing from results")
            continue
        worse = rule["value"] - value if rule["higher_is_better"] else value - rule["value"]
        status = "FAIL" if worse > tolerance + 1e-12 else "ok"
        print(f"{status:4} {key}: {value:.3f} (baseline {rule['value']:.3f}, tolerance {tolerance})")
        if status == "FAIL":
            problems.append(f"{key} regressed to {value:.3f} from {rule['value']:.3f}")
    return problems


def main() -> int:
    results = json.loads((ROOT / "bench/results/results.json").read_text())
    gate = json.loads((ROOT / "bench/gate.json").read_text())
    problems = check(results, gate)
    for p in problems:
        print("::error title=Benchmark regression::" + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
