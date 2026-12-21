"""Step 1: parallel implementations, clean user-facing strings, real history changes."""

import json
import re
import subprocess
from pathlib import Path

import pytest
from metricguard import codes, project
from metricguard.analyzer import analyze
from metricguard.compare import compare

INTERNALS = re.compile(r"this=|expression=|<Type|Type\.|datatype\(")


def kpi(path: str, sql: str) -> project.Kpi:
    return project.Kpi(path, analyze(sql)[0])


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        (
            kpi("models/graphql/int_shopify_gql__daily.sql", "SELECT SUM(price_shop_amount) AS shipping FROM t"),
            kpi("models/rest/int_shopify__daily.sql", "SELECT SUM(shipping) AS shipping FROM t"),
            "sibling model variants",
        ),
        (
            kpi("models/a/orders.sql", "SELECT SUM(x) AS n FROM t"),
            kpi("models/b/orders.sql", "SELECT SUM(y) AS n FROM t"),
            "same model file name",
        ),
        (
            kpi("models/x.sql", "SELECT SUM(COALESCE(o.total_discount_shop_amount, 0)) AS d FROM o"),
            kpi("models/y.sql", "SELECT SUM(o.total_discount) AS d FROM o"),
            "currency-set column",
        ),
    ],
)
def test_parallel_implementations(left, right, expected):
    assert expected in project.parallel(left, right)


def test_unrelated_models_stay_true_conflicts():
    a = kpi("models/daily_orders.sql", "SELECT SUM(gross) AS sales FROM orders")
    b = kpi("models/order_lines.sql", "SELECT SUM(gross - discount) AS sales FROM lines")
    assert project.parallel(a, b) is None
    # the same calculation without any renamed column is not "parallel"
    c = kpi("models/a.sql", "SELECT COUNT(DISTINCT id) AS n FROM t WHERE x = 1")
    d = kpi("models/b.sql", "SELECT COUNT(DISTINCT id) AS n FROM t")
    assert project.parallel(c, d) is None


def test_conflicts_are_classified_and_counted_separately():
    found = [
        kpi("models/graphql/rev_gql.sql", "SELECT SUM(gross_shop_amount) AS revenue FROM o"),
        kpi("models/rest/rev.sql", "SELECT SUM(gross - discount) AS revenue FROM o"),
        kpi("models/finance.sql", "SELECT SUM(gross - refund) AS revenue FROM o"),
    ]
    pairs = project.conflicts(found)
    kinds = sorted(p["classification"] for p in pairs)
    assert kinds == ["parallel_implementation", "true_conflict", "true_conflict"]
    counts = project.summarize(pairs)
    assert counts == {
        "conflicting_kpis": 1,
        "conflicting_pairs": 2,
        "parallel_kpis": 0,
        "parallel_pairs": 1,
    }
    only_parallel = project.summarize([p for p in pairs if p["parallel_reason"]])
    assert only_parallel["parallel_kpis"] == 1 and only_parallel["conflicting_kpis"] == 0


def test_findings_carry_stable_codes():
    a, b = analyze("SELECT SUM(x) AS n FROM t")[0], analyze("SELECT AVG(x) AS n FROM t")[0]
    finding = compare(a, b)["findings"][0]
    assert finding["code"] == "MG-D3" and finding["id"].startswith("MG-D3-")
    assert set(codes.CATALOG) >= {f"MG-D{i}" for i in range(1, 9)} | {"MG-P"}
    assert codes.code("D4") == "MG-D4" and codes.name("D7") == "Units and nulls"


def test_user_facing_strings_hide_parser_internals():
    a = analyze(
        "SELECT SUM(gross_amount) AS r FROM orders WHERE order_id >= 3 AND order_date >= DATE '2024-02-14'",
        "duckdb",
    )[0]
    b = analyze(
        "SELECT SUM(gross_amount) AS r FROM orders WHERE order_id >= 3 AND ship_date >= DATE '2024-02-14' "
        "GROUP BY CAST(order_date AS DATE)",
        "duckdb",
    )[0]
    result = compare(a, b)
    visible = json.dumps({k: v for k, v in result.items() if k != "debug"})
    assert not INTERNALS.search(visible), INTERNALS.search(visible)
    assert "CAST('2024-02-14' AS DATE)" in visible
    # the raw canonical form survives only under "debug", without enum reprs
    assert "debug" in result and "filters" in result["debug"]
    assert "<" not in json.dumps(result["debug"])


def test_benchmark_results_have_no_parser_internals():
    path = Path(__file__).resolve().parents[2] / "bench/results/results.json"
    data = json.loads(path.read_text())

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key != "debug":
                    yield from walk(value)
        elif isinstance(node, list):
            for value in node:
                yield from walk(value)
        elif isinstance(node, str):
            yield node

    assert not [s for s in walk(data) if INTERNALS.search(s)]


def _commit(repo: Path, sql: str, message: str) -> None:
    (repo / "models").mkdir(exist_ok=True)
    (repo / "models/orders.sql").write_text(sql)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", message],
        check=True,
    )


def test_history_keeps_only_real_definition_changes(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    _commit(tmp_path, "select sum(amount) as revenue from orders", "add")
    _commit(tmp_path, "SELECT\n  SUM(amount)   AS revenue\nFROM orders\n", "reformat only")
    _commit(tmp_path, "SELECT SUM(amount) AS revenue FROM orders WHERE status = 'paid'", "paid only")
    events = project.history(tmp_path, "models/orders.sql")
    changed = [e for e in events if e["change"] == "changed"]
    assert [e["subject"] for e in changed] == ["paid only"]
    assert changed[0]["codes"] == ["MG-D2"]
    assert changed[0]["clauses"] == [{"clause": "where", "before": "", "after": "WHERE status = 'paid'"}]


def test_history_drops_identical_normalized_scope():
    a = analyze("SELECT SUM(amount) AS r FROM orders")[0]
    b = analyze("select sum(AMOUNT) as r from ORDERS")[0]
    assert project.normalized(a) == project.normalized(b)
