"""Deterministic pairwise and certified-reference comparison."""

import hashlib
from itertools import combinations

from .analyzer import Implementation, analyze
from .catalog import Catalog, Matching, label_key
from .codes import code as stable_code
from .detectors import (
    aggregation,
    conformity,
    fanout,
    filters,
    grain,
    revenue,
    time,
    units,
)
from .insights import fixed_sql, sentence
from .signature import raw, readable

RULES = [revenue, filters, aggregation, fanout, grain, time, units]


def finding(code, severity, reason, a, b, part):
    left, right = a.evidence(part), b.evidence(part)
    raw = repr((code, a.sql, b.sql, left, right)).encode()
    return {
        "id": stable_code(code) + "-" + hashlib.sha256(raw).hexdigest()[:16],
        "code": stable_code(code),
        "detector": code,
        "severity": severity,
        "reason": reason,
        "plain": sentence(code, a, b),
        "left": left,
        "right": right,
    }


def statement(impl: Implementation) -> str:
    start, end = impl.spans["statement"]
    return impl.sql[start:end].strip()


def auto_fix(
    a: Implementation, b: Implementation, reference_kind: str = "query A"
) -> dict | None:
    """Corrected SQL for the compared query, re-checked by the engine and,
    where the tables exist in the sandbox, proven by execution (see proof.py)."""
    sql = fixed_sql(a, b)
    if sql is None:
        return None
    try:
        again = analyze(sql, b.dialect)
    except ValueError:
        return None
    if len(again) != 1:
        return None
    remaining = compare(a, again[0], fix=False)["findings"]
    from .proof import badge, prove

    proof = prove(statement(b), sql, statement(a), b.dialect, reference_kind=reference_kind)
    return {
        "sql": sql,
        "verified": not [f for f in remaining if f["detector"] not in {"D5", "D8"}],
        "proof": proof,
        "badge": badge(proof),
    }


def compare(
    a: Implementation, b: Implementation, certified: bool = False, fix: bool = True
) -> dict:
    findings = []
    for rule in [*RULES, *([conformity] if certified else [])]:
        reason = rule.detect(a.signature, b.signature)
        if reason:
            findings.append(finding(rule.CODE, rule.SEVERITY, reason, a, b, rule.PART))
    left, right = raw(a.signature), raw(b.signature)
    shown_left, shown_right = readable(a.signature), readable(b.signature)
    changed = [k for k, v in left.items() if v != right[k]]
    diff = {k: {"left": shown_left[k], "right": shown_right[k]} for k in changed}
    debug = {k: {"left": left[k], "right": right[k]} for k in changed}
    remaining = 1.0
    for f in findings:
        remaining *= 1 - {"high": 0.65, "medium": 0.35, "low": 0.15}[f["severity"]]
    return {
        "metric": a.label,
        "left_sql": a.sql,
        "right_sql": b.sql,
        "left_statement": statement(a),
        "right_statement": statement(b),
        "diff": diff,
        "debug": debug,
        "score": 1 - remaining,
        "findings": findings,
        "equivalent_signature": not diff,
        "fix": (
            auto_fix(a, b, "the certified definition" if certified else "query A")
            if fix and findings
            else None
        ),
    }


def audit(
    queries: list[str], dialect: str = "postgres", dictionary: Matching | None = None
) -> list[dict]:
    catalog = dictionary if dictionary is not None else Catalog.read()
    groups: dict[str, list[Implementation]] = {}
    for query in queries:
        for item in analyze(query, dialect):
            metric = catalog.match(item.label)
            groups.setdefault(
                metric.name if metric else label_key(item.label), []
            ).append(item)
    reports = []
    for label, items in groups.items():
        metric = catalog.match(label)
        fix = (
            metric.canonical_sql() if metric and metric.status == "certified" else None
        )
        pairs = [compare(a, b) for a, b in combinations(items, 2)]
        if fix:
            reference = analyze(fix, "postgres")[0]
            for item in items:
                pairs.append(compare(reference, item, certified=True))
        reports.append({"metric": label, "canonical_sql": fix, "comparisons": pairs})
    return reports
