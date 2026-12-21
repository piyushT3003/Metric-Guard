"""Local and Vercel HTTP entry point. Submitted SQL is parsed only."""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

from metricguard.explain import explain
from metricguard.impact import demo, impact
from metricguard.insights import impact_score
from metricguard.llm import available, generate
from metricguard.service import Service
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


def process(data):
    with demo() as db:
        service = Service(
            measure=lambda comparison, warehouse, dialect: measure(db, comparison, warehouse, dialect),
            ai=enabled(),
            generate=generate,
            explain=explain,
        )
        return service.process(data)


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
