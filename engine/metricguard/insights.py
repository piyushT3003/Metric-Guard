"""Plain-English explanations, auto-fix SQL and impact scores for findings.

Everything here is deterministic: the same inputs always give the same text,
SQL and score, so results can be cited, tested and shared.
"""

import re

from sqlglot import exp, parse_one
from sqlglot.errors import SqlglotError

from .analyzer import Implementation

MONEY = re.compile(r"amount|revenue|price|cost|sales|spend|total|value|gmv|arr|mrr")
PEOPLE = re.compile(r"customer|user|buyer|member|account|visitor|subscriber")
AGG_WORDS = {
    "sum": "adds up",
    "count": "counts every row",
    "count distinct": "counts unique values",
    "avg": "averages",
    "max": "takes the largest value",
    "min": "takes the smallest value",
}


def _words(items) -> str:
    items = [f"“{i}”" for i in items]
    if not items:
        return "nothing"
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _clause(impl: Implementation, part: str) -> str:
    span = impl.spans.get(part)
    if not span:
        return ""
    return " ".join(impl.sql[span[0] : span[1]].split())


def _adjustments(impl: Implementation) -> set[str]:
    terms = {"discount", "refund", "tax", "shipping", "net", "gross"}
    return {c for c in impl.signature.columns if terms.intersection(c.split("_"))}


def sentence(code: str, a: Implementation, b: Implementation) -> str:
    """One plain-English sentence a non-technical reader can act on."""
    metric = a.label.replace("_", " ")
    sa, sb = a.signature, b.signature
    if code == "D1":
        only_b, only_a = _adjustments(b) - _adjustments(a), _adjustments(a) - _adjustments(b)
        parts = []
        if only_b:
            parts.append(f"only the second version uses {_words(sorted(only_b))}")
        if only_a:
            parts.append(f"only the first uses {_words(sorted(only_a))}")
        return (
            f"The two versions of {metric} are built from different money columns "
            f"({' and '.join(parts)}), so their totals will not match."
        )
    if code == "D2":
        left, right = _clause(a, "where") or "no filter", _clause(b, "where") or "no filter"
        return (
            f"They keep different rows ({left} versus {right}), so one version of {metric} "
            "includes records the other leaves out."
        )
    if code == "D3":
        left = " and ".join(AGG_WORDS.get(x, x) for x in sa.aggregates) or "no aggregate"
        right = " and ".join(AGG_WORDS.get(x, x) for x in sb.aggregates) or "no aggregate"
        return (
            f"One version {left} while the other {right}, so repeated or missing "
            f"values change {metric}."
        )
    if code == "D4":
        return (
            f"A join repeats each parent row once per child row, which inflates {metric} "
            "before it is totalled."
        )
    if code == "D5":
        if sa.grain != sb.grain:
            return (
                f"They summarise {metric} at different levels of detail "
                f"(grouped by {_words(sa.show(sa.grain)) if sa.grain else 'nothing'} versus "
                f"{_words(sb.show(sb.grain)) if sb.grain else 'nothing'}), so the rows are not comparable."
            )
        return (
            f"They read {metric} from different tables ({_words(sa.tables)} versus "
            f"{_words(sb.tables)}), which hold data at different levels of detail."
        )
    if code == "D6":
        return (
            f"They use different dates or time windows ({_words(sa.time) if sa.time else 'none'} "
            f"versus {_words(sb.time) if sb.time else 'none'}), so the same period covers "
            "different records."
        )
    if code == "D7":
        return (
            f"One version of {metric} treats missing values, currency or units differently, "
            "which shifts the result."
        )
    if code == "D8":
        return f"This version of {metric} does not match the company's certified definition."
    return f"The two versions of {metric} are calculated differently."


def _projection(select: exp.Select, label: str) -> exp.Expression | None:
    for proj in select.expressions:
        if proj.alias_or_name.lower() == label.lower() and proj.find(exp.AggFunc):
            return proj
    return None


def fixed_sql(reference: Implementation, compared: Implementation) -> str | None:
    """Rewrite the compared query so its KPI math and row filter match the reference.

    The compared query keeps its own label, grouping and time columns, so a
    dashboard can swap the query without breaking. When the two read different
    tables or join, the reference query itself is returned under the compared label.
    """
    try:
        ref_stmt = parse_one(_one(reference), read=reference.dialect)
        cmp_stmt = parse_one(_one(compared), read=compared.dialect)
    except (SqlglotError, ValueError):
        return None
    if not isinstance(ref_stmt, exp.Select) or not isinstance(cmp_stmt, exp.Select):
        return None
    ref_proj = _projection(ref_stmt, reference.label)
    if ref_proj is None:
        return None
    math = (ref_proj.this if isinstance(ref_proj, exp.Alias) else ref_proj).copy()
    alias = exp.alias_(math, compared.label, quoted=not compared.label.isidentifier())
    same_source = set(reference.signature.tables) == set(compared.signature.tables)
    target = _projection(cmp_stmt, compared.label)
    if not same_source or compared.signature.joins or target is None:
        out = ref_stmt.copy()
        out.set("expressions", [alias])
        for clause in ("group", "order", "limit"):
            out.set(clause, None)
        return out.sql(dialect=compared.dialect, pretty=True)
    target.replace(alias)
    where = ref_stmt.args.get("where")
    cmp_stmt.set("where", where.copy() if where else None)
    return cmp_stmt.sql(dialect=compared.dialect, pretty=True)


def _one(impl: Implementation) -> str:
    start, end = impl.spans["statement"]
    return impl.sql[start:end]


def impact_score(comparison: dict, impact: dict | None, label: str) -> dict:
    """0 to 100 score from finding severity and, when measured, the size of the gap."""
    severity = float(comparison.get("score") or 0)
    pct = None if not impact else impact.get("percentage_difference")
    size = min(1.0, abs(pct) / 20) if pct is not None else severity
    score = round(100 * (0.55 * severity + 0.45 * size))
    if not comparison.get("findings"):
        score = 0
    level = (
        "Critical" if score >= 75 else "High" if score >= 50 else "Medium" if score >= 25 else "Low"
    )
    key = label.lower()
    kind = "people" if PEOPLE.search(key) else "money" if MONEY.search(key) else "count"
    summary = "Both versions agree."
    if not comparison.get("findings"):
        pass
    elif impact and impact.get("difference") is not None:
        diff = impact["difference"]
        share = f" ({pct:+.1f}%)" if pct is not None else ""
        if kind == "money":
            summary = f"${abs(diff):,.2f} gap on the 160-order sample{share}."
        elif kind == "people":
            summary = f"{abs(diff):,.0f} {('customers' if 'customer' in key else 'users')} counted differently{share}."
        else:
            summary = f"{abs(diff):,.2f} difference on the sample{share}."
    elif comparison.get("findings"):
        summary = "Gap not measured: the queries use tables outside the demo dataset."
    return {
        "score": score,
        "level": level,
        "kind": kind,
        "percentage": pct,
        "summary": summary,
    }
