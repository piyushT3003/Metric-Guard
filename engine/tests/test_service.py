"""Step 5: the request service shared by the HTTP API and the in-browser engine."""

import json

from metricguard.service import Service, browser, unmeasured

REV = "SELECT SUM(gross_amount) AS revenue FROM orders WHERE is_test = 0"
NET = "SELECT SUM(gross_amount - discount_amount) AS revenue FROM orders"


def test_browser_entry_point_runs_without_a_database():
    out = json.loads(browser(json.dumps({"action": "compare", "left": REV, "right": NET})))
    assert out["engine"] == "browser"
    pair = out["comparison"]
    assert [f["code"] for f in pair["findings"]] == ["MG-D1", "MG-D2"]
    assert pair["impact"] is None and "in-browser" in pair["impact_score"]["summary"]


def test_browser_entry_point_reports_errors_as_text():
    assert json.loads(browser("{")) ["error"]
    assert json.loads(browser(json.dumps({"action": "explain", "queries": [REV]}))) == {"error": "AI is unavailable"}
    assert "Unknown action" in json.loads(browser(json.dumps({"action": "nope"})))["error"]


def test_service_audit_and_guard_match_the_api_shapes():
    service = Service()
    groups = service.process({"queries": [REV + ";\n" + NET]})["groups"]
    assert groups[0]["comparisons"][0]["impact_score"]["score"] > 0
    assert service.process({"action": "validate"}) == {"valid": True}
    assert service.process({"action": "guard", "sql": REV})["guard"]["verdict"] in {"allow", "warn", "block"}
    same = unmeasured({"metric": "m", "findings": [], "score": 0})
    assert same["impact_score"]["summary"] == "Both versions agree."
