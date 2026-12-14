"""Run MetricGuard on public open-source dbt projects and record what it finds.

Each project is cloned at a pinned commit so the results can be reproduced:

    python -m bench.realworld            # writes bench/results/realworld.json

Only calculation-level conflicts (detectors D1 to D4) count as findings. Pairs
that differ only in grain (D5), time fields (D6) or null handling (D7) are
reported as a separate count, because roll-ups at another level are usually
intended.
"""

import json
import subprocess
import tempfile
from pathlib import Path

from metricguard import project

OUT = Path(__file__).resolve().parent / "results" / "realworld.json"
PROJECTS = [
    {
        "repo": "fivetran/dbt_shopify",
        "sha": "e67c95872197fac89d26efbacdd58e593059cf1a",
        "about": "Fivetran's open-source Shopify package: order, customer and product KPIs, "
        "with parallel models for Shopify's REST and GraphQL APIs.",
        "history": True,
    },
    {
        "repo": "fivetran/dbt_salesforce",
        "sha": "9980e8e5be29f240b4966c1016750d593fa2a0f2",
        "about": "Fivetran's open-source Salesforce package: pipeline, bookings and "
        "win-rate KPIs by owner and for the whole company.",
        "history": False,
    },
    {
        "repo": "dbt-labs/jaffle-shop",
        "sha": "5beb145b00f5465ec759cfcdd9745e858818cf95",
        "about": "dbt Labs' reference project: customers, orders and lifetime value.",
        "history": False,
    },
]
HISTORY_FILES = 400


def git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


def checkout(repo: str, sha: str | None, into: Path, full: bool) -> str:
    url = f"https://github.com/{repo}"
    git("clone", "-q", *([] if full else ["--depth", "1"]), url, str(into))
    if sha:
        git("checkout", "-q", sha, cwd=into)
    return git("rev-parse", "HEAD", cwd=into)


def run_project(spec: dict, workdir: Path) -> dict:
    root = workdir / spec["repo"].replace("/", "__")
    sha = checkout(spec["repo"], spec["sha"], root, spec["history"])
    sources = project.files(root)
    found = project.kpis(sources)
    strong = project.conflicts(found, strong_only=True)
    weak = project.conflicts(found, strong_only=False)
    by_metric: dict[str, list[dict]] = {}
    for c in strong:
        by_metric.setdefault(c["metric"], []).append(c)
    for c in strong:
        c["left"]["url"] = f"https://github.com/{spec['repo']}/blob/{sha}/{c['left']['path']}"
        c["right"]["url"] = f"https://github.com/{spec['repo']}/blob/{sha}/{c['right']['path']}"
    examples = [
        {**pairs[0], "pairs": len(pairs)}
        for _, pairs in sorted(by_metric.items(), key=lambda kv: -max(p["score"] for p in kv[1]))
    ]
    result = {
        "repo": spec["repo"],
        "sha": sha,
        "about": spec["about"],
        "sql_files": len(sources),
        "kpis": len(found),
        "kpi_names": len({k.label for k in found}),
        "conflicting_kpis": len(by_metric),
        "conflicting_pairs": len(strong),
        "grain_or_null_only_pairs": len(weak) - len(strong),
        "detectors": {
            d: sum(1 for c in strong for f in c["findings"] if f["detector"] == d)
            for d in sorted(project.STRONG)
        },
        "examples": examples,
        "history": [],
    }
    if spec["history"]:
        counted = []
        for path in sources:
            if path.startswith("models/"):
                n = len(git("log", "--oneline", "--follow", "--", path, cwd=root).splitlines())
                counted.append((n, path))
        events = []
        for _, path in sorted(counted, reverse=True)[:HISTORY_FILES]:
            for e in project.history(root, path):
                if e["change"] == "changed":
                    e["path"] = path
                    e["url"] = f"https://github.com/{spec['repo']}/commit/{e['commit']}"
                    events.append(e)
        events.sort(key=lambda e: (e["date"], e["path"], e["metric"]), reverse=True)
        result["history"] = events
        result["history_files"] = min(HISTORY_FILES, len(counted))
    return result


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        projects = [run_project(spec, Path(tmp)) for spec in PROJECTS]
    data = {
        "projects": projects,
        "totals": {
            k: sum(p[k] for p in projects)
            for k in ("sql_files", "kpis", "conflicting_kpis", "conflicting_pairs")
        },
    }
    OUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(data["totals"]))


if __name__ == "__main__":
    main()
