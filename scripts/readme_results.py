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
    llm, ul = r["models"].get("LLM"), u.get("LLM")
    if llm and ul:
        lines[-1] += (
            f" It answered {llm['answered']} of {r['pairs_tested']} held-out pairs and {ul['answered']} of "
            f"{u['pairs']} unseen pairs; failed calls ({llm['errors']} and {ul['errors']}) are left out of its rates."
        )
    repair = (guard or {}).get("repair")
    if repair:
        lines[-1] += f" Guard repair loop: {repair['status']}."
    return "\n".join(lines)


def realworld_block(w: dict) -> str:
    t = w["totals"]
    return (
        f"**Real-world findings**: {t['sql_files']} SQL files from {len(w['projects'])} public dbt projects; "
        f"{t['conflicting_kpis']} KPIs with a true conflict and {t['parallel_kpis']} parallel "
        "implementations (GraphQL vs REST variants, counted apart). Not yet human-verified"
    )


def limits_block(r: dict) -> str:
    """Which unseen families fail, straight from the per-family results."""
    u = r["splits"]["unseen_families"]
    flagged = [f for f, v in u["per_family"].items() if not v["labels"] and v["binary_correct"] < v["pairs"]]
    missed = [f for f, v in u["per_family"].items() if v["labels"] and v["binary_correct"] < v["pairs"]]
    wrong_type = [
        f for f, v in u["per_family"].items() if v["labels"] and v["binary_correct"] == v["pairs"] and v["exact"] < v["pairs"]
    ]
    lines = []
    if flagged:
        lines.append(
            "* On the unseen-families split, equivalent rewrites are still flagged as drift in these families: "
            + ", ".join(f"`{f}`" for f in flagged)
            + f" (equivalent false-positive rate {f3(u['MetricGuard']['false_positive_rate'])})."
        )
    if missed:
        lines.append("* Planted drift is missed in: " + ", ".join(f"`{f}`" for f in missed) + ".")
    if wrong_type:
        lines.append("* Drift is found but mislabeled in: " + ", ".join(f"`{f}`" for f in wrong_type) + ".")
    llm = u.get("LLM")
    if llm and llm.get("f1") is not None and llm["f1"] > (u["MetricGuard"]["f1"] or 0):
        lines.append(
            f"* On the unseen-families split the recorded LLM baseline scores higher (F1 {f3(llm['f1'])}, "
            f"equivalent FP rate {f3(llm['false_positive_rate'])}, on the {llm['answered']} pairs it answered) "
            f"than the engine (F1 {f3(u['MetricGuard']['f1'])}). The engine stays deterministic and explains "
            "and proves each finding, but on unfamiliar rewrites a model judge is currently more accurate."
        )
    guard = r["splits"].get("guard")
    if guard and guard["failures"]:
        lines.append(
            "* The guard gets "
            + f"{len(guard['failures'])} of {guard['cases']} cases wrong: "
            + ", ".join(f"{g['id']} (expected {g['expected']}, got {g['observed']})" for g in guard["failures"])
            + "."
        )
    return "\n".join(lines) or "* No unseen-family failures."


def replace(text: str, name: str, body: str, inline: bool = False) -> str:
    pattern = re.compile(rf"<!-- {name}:start -->.*?<!-- {name}:end -->", re.DOTALL)
    if not pattern.search(text):
        raise SystemExit(f"README is missing the {name} markers")
    sep = "" if inline else "\n\n"
    return pattern.sub(lambda _: f"<!-- {name}:start -->{sep}{body}{sep}<!-- {name}:end -->", text)


PROGRESS = ROOT / "docs/PROGRESS.md"
BADGES = ROOT / "docs/badges"


def status_block(r: dict, w: dict | None) -> str:
    def badge(name: str) -> str:
        path = BADGES / f"{name}.json"
        return json.loads(path.read_text())["message"] if path.exists() else "not run"

    u = r["splits"]["unseen_families"]
    g = r["splits"].get("guard")
    labels = r.get("realworld_labels") or {}
    rows = [
        ("Tests (last `make test`)", badge("tests") + f", coverage {badge('coverage')}"),
        ("In-family held-out F1 / equivalent FP rate", f"{f3(r['models']['MetricGuard']['f1'])} / {f3(r['models']['MetricGuard']['false_positive_rate'])}"),
        ("Unseen-families F1 / equivalent FP rate", f"{f3(u['MetricGuard']['f1'])} / {f3(u['MetricGuard']['false_positive_rate'])}"),
        ("Guard verdict accuracy", f3(g["verdict_accuracy"]) + f" on {g['cases']} cases" if g else "not run"),
        ("Blind set", "not provided yet" if r["splits"].get("blind") is None else f"{r['splits']['blind']['pairs']} pairs"),
        ("Real-world human labels", f"{labels.get('labeled', 0)} of {labels.get('sample_size', 0)} sampled pairs"),
        ("LLM baseline", r.get("llm_status", "Not run")),
    ]
    if w:
        t = w["totals"]
        rows.append(("Real-world scan", f"{t['conflicting_kpis']} KPIs with true conflicts, {t['parallel_kpis']} parallel implementations"))
    return "| Check | Latest |\n| --- | --- |\n" + "\n".join(f"| {a} | {b} |" for a, b in rows)


def main() -> None:
    text = README.read_text(encoding="utf-8")
    if RESULTS.exists():
        results = json.loads(RESULTS.read_text())
        text = replace(text, "results", results_block(results))
        text = replace(text, "limits", limits_block(results))
    if REALWORLD.exists():
        text = replace(text, "realworld", realworld_block(json.loads(REALWORLD.read_text())), inline=True)
    README.write_text(text, encoding="utf-8")
    if RESULTS.exists() and PROGRESS.exists():
        world = json.loads(REALWORLD.read_text()) if REALWORLD.exists() else None
        progress = replace(PROGRESS.read_text(encoding="utf-8"), "status", status_block(results, world))
        PROGRESS.write_text(progress, encoding="utf-8")


if __name__ == "__main__":
    main()
