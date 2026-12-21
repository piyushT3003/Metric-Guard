"""Write the labeling sheet for real-world pairs.

    python -m bench.label_sample

Creates bench/realworld_label_sample.csv: every calculation-level pair plus a
seeded random fill of grain/null-only pairs (100 rows), with links to both
files at the pinned commit. The engine's own classification is deliberately
left out. Copy a row's pair_id into bench/realworld_labels.csv with a
human_label of true_conflict, parallel_implementation or false_alarm and a
short note; `make benchmark` then reports precision from labeled rows only.
"""

import csv

from .splits import SAMPLE, realworld_pairs, sample_for_labeling

FIELDS = ["pair_id", "repo", "metric", "left_url", "left_expression", "right_url", "right_expression", "human_label", "note"]


def main() -> None:
    rows = sample_for_labeling(realworld_pairs())
    with SAMPLE.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for p in rows:
            writer.writerow(
                {
                    "pair_id": p["pair_id"],
                    "repo": p["repo"],
                    "metric": p["metric"],
                    "left_url": p["left"]["url"],
                    "left_expression": " ".join(p["left"]["expression"].split()),
                    "right_url": p["right"]["url"],
                    "right_expression": " ".join(p["right"]["expression"].split()),
                    "human_label": "",
                    "note": "",
                }
            )
    print(f"Wrote {len(rows)} pairs to {SAMPLE}")


if __name__ == "__main__":
    main()
