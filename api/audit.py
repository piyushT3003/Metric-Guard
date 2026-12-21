"""Local and Vercel HTTP entry point. Submitted SQL is parsed only."""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

from metricguard.analyzer import DIALECTS, analyze
from metricguard.catalog import Catalog
from metricguard.compare import audit, compare
from metricguard.explain import explain
from metricguard.impact import demo, impact
from metricguard.insights import impact_score
from metricguard.llm import available, generate
from sqlglot.errors import SqlglotError

MAX_BYTES = 65536


def enabled():
    return available()


def measure(db, comparison: dict, warehouse: str | None = None, dialect="postgres"):
    """Attach the measured gap (demo data or a read-only warehouse) and an impact score."""
    left, right = comparison["left_statement"], comparison["right_statement"]
    measured, error = None, None
    try:
        if warehouse:
            from metricguard.warehouse import measure as run

            measured = run(warehouse, left, right, dialect, hosted=True)
        else:
            measured = impact(db, left, right)
    except Exception as exc:  # noqa: BLE001 - a query that cannot run still gets a severity-based score
        error = str(exc)[:200] if warehouse else None
    comparison["impact"] = measured
    comparison["impact_score"] = impact_score(comparison, measured, comparison["metric"])
    if error:
        comparison["impact_score"]["summary"] = "Warehouse run failed: " + error
    return comparison


def compare_pair(data, catalog):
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
        if not enabled():
            raise ValueError("AI is unavailable")
        return {"explanations": explain(result["findings"]) if result["findings"] else []}
    with demo() as db:
        return {"comparison": measure(db, result, warehouse, dialect)}


def process(data):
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
        if not enabled():
            raise ValueError("AI is unavailable")
        description = data.get("description")
        if not isinstance(description, str) or not 1 <= len(description) <= 1500:
            raise ValueError("Supply a short definition")
        example = vars(Catalog.read().metrics[0])
        proposal = json.loads(
            generate(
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
        return compare_pair(data, catalog)
    if action == "guard":
        from metricguard.guard import Guard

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
        if not enabled():
            raise ValueError("AI is unavailable")
        findings = [f for g in groups for p in g["comparisons"] for f in p["findings"]]
        return {"explanations": explain(findings)}
    with demo() as db:
        for group in groups:
            for comparison in group["comparisons"]:
                measure(db, comparison)
    return {"groups": groups, "ai": enabled()}


class handler(BaseHTTPRequestHandler):
    def send_json(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.send_json(
            200,
            {
                "ai": enabled(),
                "mode": "AI available" if enabled() else "Rule-based mode",
            },
        )

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BYTES:
                self.send_json(413, {"error": "Missing or oversized request body"})
                return
            data = json.loads(self.rfile.read(size))
            self.send_json(200, process(data))
        except (ValueError, TypeError, KeyError, SqlglotError, RecursionError) as exc:
            self.send_json(400, {"error": str(exc)[:300]})
        except Exception:  # noqa: BLE001 - last-resort 502 so the API never leaks a traceback
            self.send_json(
                502, {"error": "Audit service could not complete this request"}
            )


class LocalRouter(handler):
    """Local development server: route /api/agent next to /api/audit."""

    def do_GET(self):
        from api.agent import handler as agent

        (agent.do_GET if self.path.startswith("/api/agent") else handler.do_GET)(self)

    def do_POST(self):
        from api.agent import handler as agent

        (agent.do_POST if self.path.startswith("/api/agent") else handler.do_POST)(self)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8000), LocalRouter).serve_forever()
