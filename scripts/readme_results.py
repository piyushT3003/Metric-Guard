"""Render every number the README shows from the checked-in results files.

Each block sits between `<!-- name:start -->` and `<!-- name:end -->` markers.
CI re-runs this after `make benchmark` and fails if README.md changes, so the
README can never show a number that the results files do not contain.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
RESULTS = ROOT / "bench/results/results.json"
REALWORLD = ROOT / "bench/results/realworld.json"


def f3(value) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def row(name: str, v: dict | None) -> str:
    if v is None:
        return f"| {name} | Not run | Not run | Not run | Not run |"
    keys = ("precision", "recall", "f1", "false_positive_rate")
    return "| " + " | ".join([name, *(f3(v[k]) for k in keys)]) + " |"


def results_block(r: dict) -> str:
    head = ["| Method | Precision | Recall | F1 | Equivalent FP rate |", "| --- | ---: | ---: | ---: | ---: |"]
    u = r["splits"]["unseen_families"]
    lines = [
        (f"**In-family held-out split** ({r['pairs_tested']} of {r['corpus_pairs']} synthetic pairs; "
        "same template families and schema as train/dev):"),
        "",
        *head,
        *(row(n, v) for n, v in r["models"].items()),
        "",
        (f"**Unseen-families split** ({u['pairs']} pairs, {len(u['families'])} transformation families and a "
        "schema that never appear in train/dev; labels frozen before the first run):"),
        "",
        *head,
        row("MetricGuard", u["MetricGuard"]),
        row("Normalized text", u["Normalized text"]),
        row("LLM", u["LLM"]),
        "",
        (f"Unseen-families exact type attribution: {f3(u['attribution_accuracy'])}; "
        f"{len(u['failures'])} of {u['pairs']} pairs misclassified "
        "([per-family table](https://metric-guard-red.vercel.app/benchmark/))."),
    ]
    blind = r["splits"].get("blind")
    lines.append(
        "",
    )
    lines.append(
        "**Blind set:** not provided yet ([how to contribute](bench/blind/README.md))."
        if blind is None
        else f"**Blind set** ({blind['pairs']} external pairs): F1 {f3(blind['MetricGuard']['f1'])}, "
        f"equivalent FP rate {f3(blind['MetricGuard']['false_positive_rate'])}."
    )
    labels = r.get("realworld_labels") or {}
    lines.append("")
    if not labels.get("labeled"):
        lines.append(
            f"**Real-world precision:** not labeled yet ({labels.get('sample_size', 0)} of "
            f"{labels.get('pairs_available', 0)} real pairs are sampled for labeling in "
            "[bench/realworld_label_sample.csv](bench/realworld_label_sample.csv))."
        )
    else:
        lines.append(
            f"**Real-world precision** ({labels['labeled']} human-labeled pairs, {labels['status']}): "
            f"flag precision {f3(labels.get('flag_precision'))}, true-conflict precision "
            f"{f3(labels.get('true_conflict_precision'))}."
        )
    guard = r["splits"].get("guard")
    if guard:
        lines += [
            "",
            (f"**Text-to-SQL guard split** ({guard['cases']} hand-written cases): verdict accuracy "
            f"{f3(guard['verdict_accuracy'])}, matched-metric accuracy {f3(guard['metric_accuracy'])}, "
            f"block precision {f3(guard['block']['precision'])} and recall {f3(guard['block']['recall'])}."),
        ]
    lines += ["", f"LLM baseline: {r.get('llm_status', 'Not run')}."]
    return "\n".join(lines)


def realworld_block(w: dict) -> str:
    t = w["totals"]
    return (
        f"**Real-world findings**: {t['sql_files']} SQL files from {len(w['projects'])} public dbt projects; "
        f"{t['conflicting_kpis']} KPIs with a true conflict and {t['parallel_kpis']} parallel "
        "implementations (GraphQL vs REST variants, counted apart). Not yet human-verified"
    )


def replace(text: str, name: str, body: str, inline: bool = False) -> str:
    pattern = re.compile(rf"<!-- {name}:start -->.*?<!-- {name}:end -->", re.DOTALL)
    if not pattern.search(text):
        raise SystemExit(f"README is missing the {name} markers")
    sep = "" if inline else "\n\n"
    return pattern.sub(lambda _: f"<!-- {name}:start -->{sep}{body}{sep}<!-- {name}:end -->", text)


def main() -> None:
    text = README.read_text(encoding="utf-8")
    if RESULTS.exists():
        text = replace(text, "results", results_block(json.loads(RESULTS.read_text())))
    if REALWORLD.exists():
        text = replace(text, "realworld", realworld_block(json.loads(REALWORLD.read_text())), inline=True)
    README.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
