"""Write the offline data the website shows for the bundled sample dbt project.

Run by `make benchmark`; CI fails if the checked-in file drifts.
"""

import json
from pathlib import Path

from metricguard import project
from metricguard.agent.sources import SAMPLE_DIR

OUT = Path(__file__).resolve().parents[1] / "bench" / "results" / "lineage.json"


def main() -> None:
    sources = project.files(SAMPLE_DIR)
    data = {
        "project": "shop_analytics (sample dbt project)",
        "lineage": project.lineage(sources, project.exposures(SAMPLE_DIR)),
        "scan": project.scan(SAMPLE_DIR),
    }
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
