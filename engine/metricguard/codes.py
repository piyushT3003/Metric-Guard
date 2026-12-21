"""Stable finding codes shared by the engine, API, CLI, web UI and docs.

The table in docs/RULES.md is generated from CATALOG (see scripts/rules_doc.py),
so the two cannot drift apart.
"""

CATALOG: dict[str, dict[str, str]] = {
    "MG-D1": {
        "name": "Revenue components",
        "severity": "high",
        "summary": "The money columns differ (discounts, refunds, tax, shipping, net or gross).",
    },
    "MG-D2": {
        "name": "Filters",
        "severity": "medium",
        "summary": "WHERE, HAVING or QUALIFY conditions keep different rows.",
    },
    "MG-D3": {
        "name": "Aggregation",
        "severity": "high",
        "summary": "Different aggregate functions or DISTINCT (SUM vs AVG, COUNT vs COUNT DISTINCT).",
    },
    "MG-D4": {
        "name": "Fan-out",
        "severity": "high",
        "summary": "A join to a known child table repeats parent values before aggregation.",
    },
    "MG-D5": {
        "name": "Grain",
        "severity": "medium",
        "summary": "Different GROUP BY keys or base relations at different grains.",
    },
    "MG-D6": {
        "name": "Time",
        "severity": "medium",
        "summary": "Different date fields, date intervals or analytic windows.",
    },
    "MG-D7": {
        "name": "Units and nulls",
        "severity": "high",
        "summary": "Null handling, currency or unit conversion differs in the KPI expression.",
    },
    "MG-D8": {
        "name": "Certified drift",
        "severity": "medium",
        "summary": "The implementation does not match the certified dictionary definition.",
    },
    "MG-P": {
        "name": "Parallel implementation",
        "severity": "info",
        "summary": "Same KPI in sibling model variants (for example GraphQL and REST folders); "
        "counted apart from true conflicts.",
    },
    "MG-G1": {
        "name": "Unparseable or unsafe SQL",
        "severity": "block",
        "summary": "Guard: the query does not parse as one read-only SELECT with an aggregate KPI.",
    },
    "MG-G2": {
        "name": "No certified metric",
        "severity": "warn",
        "summary": "Guard: neither the output alias nor the question matches a certified metric.",
    },
    "MG-G3": {
        "name": "Table not allowed",
        "severity": "block",
        "summary": "Guard: the query reads a table outside the metric's allowed tables.",
    },
    "MG-G4": {
        "name": "Required filter missing",
        "severity": "block",
        "summary": "Guard: a filter the certified definition requires is absent.",
    },
    "MG-G5": {
        "name": "Extra filter",
        "severity": "warn",
        "summary": "Guard: a filter beyond the definition and its time field narrows the rows.",
    },
}


def code(detector: str) -> str:
    """D1 -> MG-D1. Already prefixed codes are returned unchanged."""
    return detector if detector.startswith("MG-") else "MG-" + detector


def name(value: str) -> str:
    return CATALOG.get(code(value), {}).get("name", value)
