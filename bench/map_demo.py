"""Create map satellites from certified entries using actual comparisons."""

from metricguard.catalog import Catalog
from metricguard.analyzer import analyze
from metricguard.compare import compare
from metricguard.impact import impact


def satellites(db):
    rows = []
    for m in Catalog.read().metrics:
        sql = m.canonical_sql()
        variants = [("Certified implementation", sql)]
        if m.required_filters:
            variants.append(("Unfiltered dashboard", sql.split(" WHERE ")[0]))
        if m.name == "Gross Revenue":
            variants.append(
                (
                    "Discount-adjusted dashboard",
                    sql.replace(
                        "SUM(gross_amount)", "SUM(gross_amount-discount_amount)"
                    ),
                )
            )
        for name, other in variants:
            pair = compare(analyze(sql)[0], analyze(other)[0], certified=True)
            rows.append(
                dict(
                    pair,
                    id=f"{m.name}/{name}",
                    family=name,
                    canonical_sql=sql,
                    impact=impact(db, sql, other),
                    reference_checks=[],
                )
            )
    return rows
