"""Optional LLM baseline, kept apart from the deterministic benchmark.

Model answers change between runs, so CI never regenerates this file. It uses
only free-tier Gemini Flash models through GEMINI_API_KEY (no paid providers,
no Groq or other fallbacks) and stops on the first quota error instead of
retrying elsewhere, so an exhausted free quota ends the run with nothing written:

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

from . import splits
from .baselines import llm_judge
from .splits import rates

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results/llm_baseline.json"


class QuotaStop(RuntimeError):
    """A free-tier quota ran out: stop the whole run rather than fall back."""


def free_routes() -> list:
    """Gemini Flash routes only; anything else could be a paid model."""
    from metricguard.agent.providers import gemini_models, routes

    found = [r for r in routes() if r.name == "gemini"]
    paid = [m for m in gemini_models() if "flash" not in m]
    if paid:
        raise SystemExit(f"Refusing non-Flash Gemini models {paid}: the baseline runs on free-tier Flash models only.")
    return found


def model(prompt: str) -> str:
    from metricguard.agent.providers import GeminiClient

    try:
        data = GeminiClient(free_routes()[:1]).chat(
            messages=[{"role": "user", "content": prompt}], max_tokens=1200
        )
    except RuntimeError as exc:
        if "RateLimit" in str(exc) or "429" in str(exc):
            raise QuotaStop(str(exc)) from exc
        raise
    text = data["choices"][0]["message"]["content"] or ""
    return text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")


def routes() -> list[str]:
    return [f"{r.name}:{r.model}" for r in free_routes()[:1]]


def paced(fn, delay: float):
    """Space calls out so free-tier rate limits are not the thing being measured."""

    stopped: list[str] = []

    def call(*args):
        if stopped:
            raise QuotaStop(stopped[0])
        time.sleep(delay)
        try:
            return fn(*args)
        except QuotaStop as exc:
            stopped.append(str(exc))
            raise

    call.stopped = stopped  # type: ignore[attr-defined]
    return call


def judged(rows: list[dict], judge) -> dict:
    answers = []
    for r in rows:
        try:
            answers.append(judge(r))
        except QuotaStop:
            raise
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
    if not free_routes():
        raise SystemExit(
            "No GEMINI_API_KEY in this environment. Set it (free tier) and run again."
        )
    delay = float(os.getenv("LLM_BASELINE_DELAY", "4")) if delay is None else delay
    judge = paced(lambda row: llm_judge(row, model), delay)
    ask = paced(model, delay)
    rows = [json.loads(line) for line in (ROOT / "corpus/pairs.jsonl").read_text().splitlines()]
    test = [r for r in rows if r["split"] == "test"]
    unseen = splits.frozen("unseen")
    blind = splits.blind_rows()
    try:
        guard_repair = None
        test_rates = judged(test, judge)
        unseen_rates = judged(unseen, judge)
        blind_rates = judged(blind, judge) if blind else None
        guard_repair = splits.guard_split(ask)["repair"]
        if ask.stopped:  # the repair loop swallows errors, so check after it
            raise QuotaStop(ask.stopped[0])
    except QuotaStop as exc:
        raise SystemExit(f"Stopped: free-tier quota reached, nothing written. {exc}") from exc
    result = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%d"),
        "routes": routes(),
        "note": "Single run of a non-deterministic free-tier model; only the first listed Flash model is called, with no fallback.",
        "test": test_rates,
        "unseen_families": unseen_rates,
        "blind": blind_rates,
        "guard_repair": guard_repair,
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "note"}, indent=2))
    return result


if __name__ == "__main__":
    run()
