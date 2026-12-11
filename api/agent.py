"""HTTP entry point for MetricGuard Agent runs.

The run state travels with the browser between steps and is HMAC-signed here,
so a client cannot forge tool results or pending approvals.
"""

import hashlib
import hmac
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

from metricguard.agent import github, loop

MAX_BYTES = 2_000_000
RUNS: dict[str, list[float]] = {}


def live() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY")) and os.getenv("AGENT_DISABLED") != "1"


def info() -> dict:
    return {
        "live": live(),
        "access_code_required": bool(os.getenv("AGENT_ACCESS_CODE")),
        "pull_requests": github.target() is not None,
        "model": loop.MODEL,
    }


def _secret() -> bytes:
    secret = os.getenv("AGENT_STATE_SECRET") or os.getenv("ANTHROPIC_API_KEY", "")
    return hashlib.sha256(("metricguard-agent:" + secret).encode()).digest()


def sign(state: dict) -> str:
    raw = json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(_secret(), raw, hashlib.sha256).hexdigest()


def _limit(ip: str) -> None:
    per_hour = int(os.getenv("AGENT_RUNS_PER_HOUR", "6"))
    now = time.time()
    recent = [t for t in RUNS.get(ip, []) if now - t < 3600]
    if len(recent) >= per_hour:
        raise PermissionError(
            "Run limit reached for this hour. Try the walkthrough instead."
        )
    RUNS[ip] = [*recent, now]


def _client():
    import anthropic

    return anthropic.Anthropic(max_retries=2, timeout=280)


def process(data: dict, ip: str = "local", client=None) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")  # noqa: TRY004 - mapped to HTTP 400
    if not live():
        raise PermissionError("Live agent runs are not enabled on this deployment")
    code = os.getenv("AGENT_ACCESS_CODE")
    if code and not hmac.compare_digest(
        str(data.get("code", "")).encode(), code.encode()
    ):
        raise PermissionError("Enter the access code to run the live agent")
    action = data.get("action")
    if action == "start":
        _limit(ip)
        state = loop.new_state(str(data.get("source", "")), data.get("goal", ""))
        decision = None
    elif action == "step":
        state = data.get("state")
        if not isinstance(state, dict) or not hmac.compare_digest(
            str(data.get("sig", "")), sign(state)
        ):
            raise PermissionError("Run state failed its integrity check")
        decision = data.get("decision")
    else:
        raise ValueError("Unknown action")
    state, events = loop.step(state, client or _client(), decision)
    return {"state": state, "sig": sign(state), "events": events}


class handler(BaseHTTPRequestHandler):
    def send_json(self, status, body):
        raw = json.dumps(body, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.send_json(200, info())

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BYTES:
                self.send_json(413, {"error": "Missing or oversized request body"})
                return
            data = json.loads(self.rfile.read(size))
            ip = (
                (self.headers.get("x-forwarded-for") or self.client_address[0])
                .split(",")[0]
                .strip()
            )
            self.send_json(200, process(data, ip))
        except PermissionError as exc:
            self.send_json(403, {"error": str(exc)})
        except (ValueError, TypeError, KeyError) as exc:
            self.send_json(400, {"error": str(exc)[:300]})
        except Exception as exc:  # noqa: BLE001 - never leak a traceback to the browser
            name = type(exc).__name__
            message = (
                "The model is busy. Try again in a minute."
                if "RateLimit" in name or "Overloaded" in name
                else "The agent could not complete this step"
            )
            self.send_json(502, {"error": message})
