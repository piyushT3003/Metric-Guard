"""Step 4: guard for LLM-written analytics SQL (Python API, CLI, API, retry loop)."""

import json

import pytest
from metricguard import cli
from metricguard.catalog import Catalog
from metricguard.guard import Guard, extract_sql, llm_retry_loop

from api.audit import process
from bench import splits

GOOD = "SELECT SUM(gross_amount) AS gross_revenue FROM orders WHERE is_test = 0"


@pytest.fixture(scope="module")
def guard():
    return Guard()


@pytest.mark.parametrize(
    ("sql", "question", "verdict", "metric", "code"),
    [
        (GOOD, "What is gross revenue?", "allow", "Gross Revenue", None),
        (GOOD + " AND order_date >= '2024-03-01'", "Gross revenue in March", "allow", "Gross Revenue", None),
        ("SELECT SUM(gross_amount) AS gross_revenue FROM orders", None, "block", "Gross Revenue", "MG-G4"),
        ("SELECT COUNT(order_id) AS orders FROM orders WHERE is_test = 0", "How many orders?", "block", "Orders", "MG-D3"),
        ("SELECT SUM(gross_cents) AS gross_revenue FROM orders WHERE is_test = 0", None, "block", "Gross Revenue", "MG-D7"),
        ("SELECT SUM(spend) AS total_revenue FROM campaigns", None, "block", "Gross Revenue", "MG-G3"),
        ("UPDATE orders SET is_test = 0", "fix revenue", "block", None, "MG-G1"),
        ("SELECT 1 AS one FROM orders", None, "block", None, "MG-G1"),
        ("SELECT ((", None, "block", None, "MG-G1"),
        ("SELECT SUM(gross_amount) AS revenue FROM orders WHERE is_test = 0", "What's revenue?", "warn", None, "MG-G2"),
        (GOOD + " AND cancelled = 0", None, "warn", "Gross Revenue", "MG-G5"),
        (GOOD + " AND ship_date >= '2024-03-01'", None, "warn", "Gross Revenue", "MG-D6"),
        ("SELECT customer_id, COUNT(DISTINCT order_id) AS orders FROM orders WHERE is_test = 0 GROUP BY 1", "How many orders?", "warn", "Orders", "MG-D5"),
        ("SELECT customer_id, COUNT(DISTINCT order_id) AS orders FROM orders WHERE is_test = 0 GROUP BY 1", "Orders per customer", "allow", "Orders", None),
        (GOOD, "What is net revenue?", "block", "Net Revenue", "MG-D1"),
    ],
)
def test_verdicts(guard, sql, question, verdict, metric, code):
    result = guard.validate_metric(sql, question)
    assert (result.verdict, result.metric) == (verdict, metric), result.to_dict()
    if code:
        assert code in result.codes
    else:
        assert result.codes == []


def test_result_shapes_and_feedback(guard):
    blocked = guard.validate_metric("SELECT SUM(gross_amount - refund_amount) AS gross_revenue FROM orders", "Gross revenue")
    data = blocked.to_dict()
    assert data["verdict"] == "block" and data["certified_sql"].startswith("SELECT SUM(gross_amount)")
    assert {"MG-D1", "MG-G4"} <= {f["code"] for f in data["findings"]}
    assert all(f["name"] for f in data["findings"])
    feedback = blocked.to_llm_feedback()
    assert "BLOCK" in feedback and "[MG-G4" in feedback and "Certified definition:" in feedback
    assert blocked.suggested_sql and "is_test = 0" in blocked.suggested_sql
    allowed = guard.validate_metric(GOOD, "gross revenue")
    assert allowed.to_llm_feedback().startswith("MetricGuard verdict: ALLOW")
    assert "Name the output column" in guard.validate_metric("SELECT SUM(x) AS foo FROM t").to_llm_feedback()


def test_draft_metric_and_multiple_outputs_warn():
    data = json.loads(json.dumps({"metrics": [vars(m) for m in Catalog.read().metrics]}))
    data["metrics"][0]["status"] = "draft"
    guard = Guard(Catalog.read(data))
    result = guard.validate_metric(GOOD + "", "gross revenue")
    assert result.verdict == "warn" and "MG-G2" in result.codes
    two = Guard().validate_metric(
        "SELECT SUM(gross_amount) AS gross_revenue, COUNT(*) AS n FROM orders WHERE is_test = 0", "gross revenue"
    )
    assert two.verdict == "allow" and any(f.severity == "info" for f in two.findings)
    with pytest.raises(ValueError):
        Guard(dialect="oracle")


def test_extract_sql():
    assert extract_sql("Here:\n```sql\nSELECT 1;\n```") == "SELECT 1"
    assert extract_sql("SELECT 2;") == "SELECT 2"


def test_llm_retry_loop_repairs_with_feedback():
    prompts = []

    def model(prompt: str) -> str:
        prompts.append(prompt)
        if "MG-G4" in prompt:
            return "```sql\n" + GOOD + "\n```"
        return "SELECT SUM(gross_amount) AS gross_revenue FROM orders"

    run = llm_retry_loop(model, "What is gross revenue?")
    assert run["accepted"] and run["verdict"] == "allow" and len(run["attempts"]) == 2
    assert run["attempts"][0]["codes"] == ["MG-G4"] and "Certified metrics:" in prompts[0]
    stubborn = llm_retry_loop(lambda p: "SELECT SUM(gross_cents) AS gross_revenue FROM orders", "gross revenue")
    assert not stubborn["accepted"] and len(stubborn["attempts"]) == 3


def test_cli_guard(capsys, tmp_path):
    with pytest.raises(SystemExit) as ok:
        cli.main(["guard", GOOD, "--question", "gross revenue"])
    assert ok.value.code == 0 and "ALLOW" in capsys.readouterr().out
    (tmp_path / "q.sql").write_text("SELECT SUM(gross_amount) AS gross_revenue FROM orders")
    with pytest.raises(SystemExit) as bad:
        cli.main(["guard", "@" + str(tmp_path / "q.sql"), "--format", "json"])
    assert bad.value.code == 1 and json.loads(capsys.readouterr().out)["verdict"] == "block"
    with pytest.raises(SystemExit) as warn:
        cli.main(["guard", GOOD + " AND cancelled = 0", "--strict", "--format", "feedback"])
    assert warn.value.code == 1 and "WARN" in capsys.readouterr().out
    with pytest.raises(SystemExit) as missing:
        cli.main(["guard", "@/no/such/file.sql"])
    assert missing.value.code == 2


def test_api_guard_action():
    out = process({"action": "guard", "sql": GOOD, "question": "gross revenue"})
    assert out["guard"]["verdict"] == "allow" and out["feedback"].startswith("MetricGuard verdict: ALLOW")
    with pytest.raises(ValueError):
        process({"action": "guard", "sql": ""})


def test_guard_split_is_scored_from_the_frozen_cases():
    result = splits.guard_split()
    assert result["cases"] == 30
    assert sum(v["expected"] for v in result["by_verdict"].values()) == 30
    assert result["repair"] is None
    assert 0 <= result["verdict_accuracy"] <= 1


def test_readme_guard_example_is_true():
    result = Guard().validate_metric(
        "SELECT SUM(gross_amount) AS gross_revenue FROM orders WHERE order_date >= '2024-01-01'",
        question="Gross revenue this year",
    )
    assert (result.verdict, result.metric, result.codes) == ("block", "Gross Revenue", ["MG-G4"])
