"""Optional LLM baseline, kept apart from the deterministic benchmark.

Model answers change between runs, so CI never regenerates this file. Run it
with a key (GEMINI_API_KEY, GROQ_API_KEY, or LLM_API_KEY + MODEL_NAME):

    make llm-baseline && make benchmark

It writes bench/results/llm_baseline.json; `make benchmark` then copies the
recorded numbers into results.json. A failed model call is counted under
"errors" and left out of the rates, never scored as an answer.
"""

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

from metricguard.llm import available, generate

from . import splits
from .baselines import llm_judge
from .splits import rates

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results/llm_baseline.json"


def routes() -> list[str]:
    from metricguard.llm import free_routes

    if os.getenv("LLM_API_KEY") and os.getenv("MODEL_NAME"):
        return [f"{os.getenv('LLM_PROVIDER', 'openai')}:{os.environ['MODEL_NAME']}"]
    return [f"{r.name}:{r.model}" for r in free_routes()]


def paced(fn, delay: float):
    """Space calls out so free-tier rate limits are not the thing being measured."""

    def call(*args):
        time.sleep(delay)
        return fn(*args)

    return call


def judged(rows: list[dict], judge) -> dict:
    answers = []
    for r in rows:
        try:
            answers.append(judge(r))
        except Exception:  # noqa: BLE001 - recorded as an error, not scored
            answers.append(None)
    ok = [(bool(r["labels"]), bool(a)) for r, a in zip(rows, answers) if a is not None]
    return {
        **rates([b for b, _ in ok], [a for _, a in ok]),
        "answered": len(ok),
        "errors": len(rows) - len(ok),
    }


def load() -> dict | None:
    return json.loads(OUT.read_text()) if OUT.exists() else None


def run(delay: float | None = None) -> dict:
    if not available():
        raise SystemExit(
            "No LLM key in this environment. Set GEMINI_API_KEY (free tier) and run again."
        )
    delay = float(os.getenv("LLM_BASELINE_DELAY", "4")) if delay is None else delay
    judge = paced(llm_judge, delay)
    rows = [json.loads(line) for line in (ROOT / "corpus/pairs.jsonl").read_text().splitlines()]
    test = [r for r in rows if r["split"] == "test"]
    unseen = splits.frozen("unseen")
    blind = splits.blind_rows()
    result = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%d"),
        "routes": routes(),
        "note": "Single run of a non-deterministic model; the first configured route answers unless it fails.",
        "test": judged(test, judge),
        "unseen_families": judged(unseen, judge),
        "blind": judged(blind, judge) if blind else None,
        "guard_repair": splits.guard_split(paced(generate, delay))["repair"],
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "note"}, indent=2))
    return result


if __name__ == "__main__":
    run()
