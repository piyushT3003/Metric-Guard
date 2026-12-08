import pytest

from metricguard.analyzer import analyze
from metricguard.compare import compare
from metricguard.dictionary import load
from metricguard.explain import explain


def test_conformance_accepts_certified_definition():
    item = analyze(load().metrics[0].canonical_sql())[0]
    assert compare(item, item, certified=True)["findings"] == []


@pytest.mark.parametrize(
    "expr,expected",
    [
        ("order_date >= '2024-02-01' AND is_test=0", {"D6", "D2"}),
        ("order_date >= '2024-01-01' AND is_test=1", {"D2"}),
    ],
)
def test_time_filter_attribution(expr, expected):
    sql = "SELECT SUM(x) FROM orders WHERE "
    original = analyze(sql + "order_date >= '2024-01-01' AND is_test=0")[0]
    changed = analyze(sql + expr)[0]
    assert {f["detector"] for f in compare(original, changed)["findings"]} == expected


def test_changed_join_without_known_fanout():
    a = analyze(
        "SELECT SUM(o.x) FROM orders o JOIN customers c ON c.customer_id=o.customer_id"
    )[0]
    b = analyze(
        "SELECT SUM(o.x) FROM orders o JOIN customers c ON c.other_id=o.customer_id"
    )[0]
    assert "D4" not in [f["detector"] for f in compare(a, b)["findings"]]


def test_base_grain():
    a, b = [analyze("SELECT SUM(x) FROM " + t)[0] for t in ("orders", "line_items")]
    assert "D5" in [f["detector"] for f in compare(a, b)["findings"]]


@pytest.mark.parametrize(
    "content", ["[]", '[{"text":"why","evidence_ids":["missing"]}]', '["text"]']
)
def test_explanation_rejects_uncited_statements(monkeypatch, content):
    monkeypatch.setattr("metricguard.explain.generate", lambda prompt: content)
    with pytest.raises(ValueError):
        explain([{"id": "existing"}])


def test_explanation_accepts_known_citation(monkeypatch):
    monkeypatch.setattr(
        "metricguard.explain.generate",
        lambda prompt: '[{"text":"why","evidence_ids":["existing"]}]',
    )
    assert explain([{"id": "existing"}])[0]["evidence_ids"] == ["existing"]
