"""Request handling shared by the HTTP API (api/audit.py) and the in-browser
engine (Pyodide). Everything here is deterministic; execution against DuckDB
or a warehouse and AI text are injected by the caller, so the browser build can
run the same code without them."""

import json
from collections.abc import Callable

from .analyzer import DIALECTS, analyze
from .catalog import Catalog
from .compare import audit, compare
from .insights import impact_score

Measure = Callable[[dict, "str | None", str], dict]


def unmeasured(comparison: dict, warehouse: str | None = None, dialect: str = "postgres") -> dict:
    """Severity-only impact score when no database is available (in-browser engine)."""
    comparison["impact"] = None
    comparison["impact_score"] = impact_score(comparison, None, comparison["metric"])
    if comparison["findings"]:
        comparison["impact_score"]["summary"] = "Gap not measured: the in-browser engine does not run SQL."
    return comparison


class Service:
    def __init__(self, measure: Measure = unmeasured, ai: bool = False, generate=None, explain=None):
        self.measure = measure
        self.ai = ai
        self.generate = generate
        self.explain = explain

    def _need_ai(self) -> None:
        if not self.ai:
            raise ValueError("AI is unavailable")

    def compare_pair(self, data, catalog):
        dialect = data.get("dialect", "postgres")
        left, right = data.get("left"), data.get("right")
        if dialect not in DIALECTS:
            raise ValueError("Select a supported dialect")
        if not all(isinstance(q, str) and 0 < len(q.strip()) <= 16000 for q in (left, right)):
            raise ValueError("Paste one query in each box")
        a, b = analyze(left, dialect), analyze(right, dialect)
        if not a or not b:
            raise ValueError("Each box needs a query with an aggregate KPI, such as SUM(...)")
        if len(a) > 1 or len(b) > 1:
            raise ValueError("Paste exactly one KPI query in each box")
        result = compare(a[0], b[0])
        metric = catalog.match(a[0].label) or catalog.match(b[0].label)
        result["certified_sql"] = (
            metric.canonical_sql() if metric and metric.status == "certified" else None
        )
        result["same"] = not result["findings"] and result["equivalent_signature"]
        warehouse = data.get("warehouse") or None
        if warehouse is not None and (not isinstance(warehouse, str) or len(warehouse) > 500):
            raise ValueError("Invalid warehouse URL")
        if data.get("explain"):
            self._need_ai()
            return {"explanations": self.explain(result["findings"]) if result["findings"] else []}
        return {"comparison": self.measure(result, warehouse, dialect)}

    def process(self, data):
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")  # noqa: TRY004 - callers map ValueError to HTTP 400
        catalog = Catalog.read(data.get("dictionary"))
        action = data.get("action", "audit")
        if action == "validate":
            for metric in catalog.metrics:
                if len(analyze(metric.canonical_sql())) != 1:
                    raise ValueError("Each definition must yield one aggregate")
            return {"valid": True}
        if action == "draft":
            self._need_ai()
            description = data.get("description")
            if not isinstance(description, str) or not 1 <= len(description) <= 1500:
                raise ValueError("Supply a short definition")
            example = vars(Catalog.read().metrics[0])
            proposal = json.loads(
                self.generate(
                    "Draft one JSON metric definition matching this schema: "
                    + json.dumps(example)
                    + "\nUser request: "
                    + description
                )
            )
            proposal["status"] = "draft"
            Catalog.read({"metrics": [proposal]})
            return {"draft": proposal}
        if action == "compare":
            return self.compare_pair(data, catalog)
        if action == "guard":
            from .guard import Guard

            sql, question = data.get("sql"), data.get("question")
            if not isinstance(sql, str) or not 0 < len(sql) <= 16000:
                raise ValueError("Supply the SQL to check")
            if question is not None and (not isinstance(question, str) or len(question) > 1000):
                raise ValueError("Invalid question")
            result = Guard(catalog, data.get("dialect", "postgres")).validate_metric(sql, question)
            return {"guard": result.to_dict(), "feedback": result.to_llm_feedback()}
        if action not in {"audit", "explain"}:
            raise ValueError("Unknown action")
        queries = data.get("queries")
        dialect = data.get("dialect", "postgres")
        if (
            dialect not in DIALECTS
            or not isinstance(queries, list)
            or not 1 <= len(queries) <= 12
        ):
            raise ValueError("Select a supported dialect and supply up to twelve queries")
        if not all(isinstance(q, str) and 0 < len(q) <= 16000 for q in queries):
            raise ValueError("Empty or oversized SQL input")
        if sum(len(analyze(q, dialect)) for q in queries) > 24:
            raise ValueError("Too many aggregate implementations")
        groups = audit(queries, dialect, catalog)
        if action == "explain":
            self._need_ai()
            findings = [f for g in groups for p in g["comparisons"] for f in p["findings"]]
            return {"explanations": self.explain(findings)}
        for group in groups:
            for comparison in group["comparisons"]:
                self.measure(comparison, None, dialect)
        return {"groups": groups, "ai": self.ai}


def browser(payload: str) -> str:
    """Entry point for the in-browser engine: JSON in, JSON out, errors as {"error": ...}."""
    try:
        out = Service().process(json.loads(payload))
        out["engine"] = "browser"
    except Exception as exc:  # noqa: BLE001 - every failure is shown to the user as text
        out = {"error": str(exc)[:300]}
    return json.dumps(out)
