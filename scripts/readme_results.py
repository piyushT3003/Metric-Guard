"""Render the evaluation table between the README markers."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "README.md"
before, middle = path.read_text(encoding="utf-8").split("<!-- results:start -->")
_, after = middle.split("<!-- results:end -->")
source = ROOT / "bench/results/results.json"
table = "Run the benchmark"
if source.exists():
    r = json.loads(source.read_text())
    lines = [
        f"Held-out synthetic pairs: {r['pairs_tested']} of {r['corpus_pairs']}.",
        "",
        "| Method | Precision | Recall | F1 | Equivalent FP rate |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, v in r["models"].items():
        cells = (
            ["Not run"] * 4
            if v is None
            else [
                "Unavailable" if v[k] is None else f"{v[k]:.3f}"
                for k in ("precision", "recall", "f1", "false_positive_rate")
            ]
        )
        lines.append("| " + " | ".join([name, *cells]) + " |")
    table = "\n".join(lines)
path.write_text(
    before + "<!-- results:start -->\n\n" + table + "\n\n<!-- results:end -->" + after,
    encoding="utf-8",
)
