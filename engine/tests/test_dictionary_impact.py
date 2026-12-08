import pytest
from metricguard.dictionary import Dictionary, load
from metricguard.impact import demo, impact
from pydantic import ValidationError

catalog = load()


@pytest.fixture(scope="module")
def db():
    with demo() as connection:
        yield connection


@pytest.mark.parametrize("metric", catalog.metrics, ids=lambda m: m.name)
def test_certified_sql_runs(db, metric):
    sql = metric.canonical_sql()
    result = impact(db, sql, sql)
    assert result["left"] is not None
    assert result["absolute_difference"] == 0


@pytest.mark.parametrize("metric", catalog.metrics, ids=lambda m: m.name)
def test_alias_lookup(metric):
    for alias in metric.aliases:
        assert catalog.match(alias.upper().replace(" ", "_")) == metric


@pytest.mark.parametrize("metric", catalog.metrics, ids=lambda m: m.name)
def test_duplicate_rejected(metric):
    with pytest.raises(ValidationError):
        Dictionary(metrics=[metric, metric])


@pytest.mark.parametrize(
    "a,b,delta,pct",
    [(0, 5, 5, None), (5, 0, 5, -100), (-2, 2, 4, 200), (None, 2, None, None)],
)
def test_deltas(db, a, b, delta, pct):
    result = impact(
        db, "SELECT " + str(a if a is not None else "NULL"), "SELECT " + str(b)
    )
    assert result["absolute_difference"] == delta
    assert result["percentage_difference"] == pct


@pytest.mark.parametrize(
    "query",
    ["DROP TABLE orders", "SELECT 1;SELECT 2", "SELECT * FROM orders", "SELECT 'abc'"],
)
def test_impact_rejects(db, query):
    with pytest.raises(ValueError):
        impact(db, query, "SELECT 1")
