"""Write shields.io endpoint badges for test count and coverage after `make test`."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "badges"


def badge(name: str, label: str, message: str, color: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    body = {"schemaVersion": 1, "label": label, "message": message, "color": color}
    (OUT / f"{name}.json").write_text(json.dumps(body) + "\n", encoding="utf-8")


def main() -> None:
    cover = json.loads((ROOT / ".coverage.json").read_text())["totals"]["percent_covered"]
    badge("coverage", "coverage", f"{cover:.0f}%", "brightgreen" if cover >= 85 else "yellow")
    suite = ET.parse(ROOT / ".pytest.xml").getroot()
    suite = suite if suite.tag == "testsuite" else suite[0]
    total = int(suite.get("tests", 0)) - int(suite.get("skipped", 0))
    failed = int(suite.get("failures", 0)) + int(suite.get("errors", 0))
    badge("tests", "tests", f"{total - failed} passed" + (f", {failed} failed" if failed else ""), "red" if failed else "brightgreen")


if __name__ == "__main__":
    main()
