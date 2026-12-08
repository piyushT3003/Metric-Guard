import pytest
from metricguard.analyzer import DIALECTS, analyze
from metricguard.compare import audit, compare


def impl(sql, dialect="postgres"):
    return analyze(sql, dialect)[0]


@pytest.mark.parametrize("dialect", sorted(DIALECTS))
@pytest.mark.parametrize(
    "left,right",
    [
        (
            "SELECT SUM(x) AS total FROM orders",
            "select SUM(o.x) AS sales from orders o",
        ),
        ("SELECT SUM(x+y) FROM orders", "SELECT SUM(y+x) FROM orders"),
        (
            "SELECT COUNT(*) FROM orders WHERE a=1 AND b=2",
            "SELECT COUNT(*) FROM orders WHERE 2=b AND 1=a",
        ),
        (
            "SELECT SUM(x) FROM (SELECT x FROM orders) q",
            "WITH q AS (SELECT x FROM orders) SELECT SUM(x) FROM q",
        ),
        (
            "SELECT SUM(CASE WHEN paid=1 THEN x END) FROM orders",
            "SELECT SUM(x) FILTER(WHERE paid=1) FROM orders",
        ),
        (
            "SELECT SUM(o.x) FROM orders o JOIN customers c ON o.customer_id=c.customer_id",
            "SELECT SUM(o.x) FROM customers c JOIN orders o ON c.customer_id=o.customer_id",
        ),
    ],
)
def test_equivalent(left, right, dialect):
    assert impl(left, dialect).signature == impl(right, dialect).signature


@pytest.mark.parametrize(
    "code,left,right",
    [
        ("D1", "SUM(gross_amount)", "SUM(gross_amount-discount_amount)"),
        ("D3", "COUNT(order_id)", "COUNT(DISTINCT order_id)"),
        ("D7", "SUM(amount)", "SUM(COALESCE(amount,0))"),
    ],
)
def test_expression_drift(code, left, right):
    a, b = [impl(f"SELECT {expr} AS sales FROM orders") for expr in (left, right)]
    report = compare(a, b)
    evidence = next(f for f in report["findings"] if f["detector"] == code)
    span = evidence["right"]
    assert b.sql[span["start"] : span["end"]] == span["text"]
    assert right in span["text"]


@pytest.mark.parametrize(
    "code,tail",
    [
        ("D2", " WHERE is_test=0"),
        ("D4", " JOIN line_items li ON orders.order_id=li.order_id"),
        ("D5", " GROUP BY customer_id"),
        ("D6", " WHERE order_date > '2024-03-01'"),
    ],
)
def test_clause_drift(code, tail):
    sql = "SELECT SUM(orders.gross_amount) AS sales FROM orders"
    assert code in {
        f["detector"] for f in compare(impl(sql), impl(sql + tail))["findings"]
    }


def test_dictionary_reference():
    report = audit(["SELECT AVG(gross_amount) AS total_revenue FROM orders"])[0]
    assert report["metric"] == "Gross Revenue"
    assert "D8" in [f["detector"] for f in report["comparisons"][0]["findings"]]


def test_multi_statement_spans():
    query = "SELECT SUM(x) AS a, AVG(y) AS b FROM t; SELECT COUNT(*) AS c FROM u"
    assert [i.evidence("output")["text"] for i in analyze(query)] == [
        "SUM(x) AS a",
        "AVG(y) AS b",
        "COUNT(*) AS c",
    ]


@pytest.mark.parametrize("sql", ["DELETE FROM orders", "DROP TABLE orders", ""])
def test_nonselect_rejected(sql):
    with pytest.raises(ValueError):
        analyze(sql)
