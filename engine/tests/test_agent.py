import json

import pytest
from metricguard.agent import loop, tools
from metricguard.agent.sources import load, parse_source, render_dbt

from api import agent as api

SAMPLE = load("sample")
REV = "models/marts/exec/exec_gross_revenue.sql"


def test_render_dbt_compiles_common_jinja():
    sql = "{{ config(materialized='table') }}\n{# note #}\nselect sum(x) as y from {{ ref('orders') }} join {{ source('shop', 'line_items') }} {% if true %}{% endif %}"
    assert render_dbt(sql) == "select sum(x) as y from orders join line_items"


@pytest.mark.parametrize(
    "source",
    [
        "http://github.com/a/b",
        "https://gitlab.com/a/b",
        "https://github.com/a",
        "file:///etc/passwd",
    ],
)
def test_only_github_or_sample_sources(source):
    with pytest.raises(ValueError):
        parse_source(source)


def test_github_source_parsing():
    assert parse_source("https://github.com/dbt-labs/jaffle-shop/tree/main") == (
        "dbt-labs",
        "jaffle-shop",
        "main",
    )


def test_scan_groups_and_flags_drift():
    scan = tools.scan_project(SAMPLE)
    by_metric = {m["metric"]: m for m in scan["metrics"]}
    assert scan["kpi_outputs"] == 7
    assert len(by_metric["Gross Revenue"]["drifting_refs"]) == 3
    assert by_metric["AOV"]["drifting_refs"] == []
    assert (
        "models/marts/finance/fct_gross_revenue.sql::gross_revenue"
        not in by_metric["Gross Revenue"]["drifting_refs"]
    )


def test_counterexample_finds_minimal_rows():
    result = tools.counterexample(
        SAMPLE,
        "models/marts/finance/fct_active_customers.sql::active_customers",
        "models/marts/growth/growth_active_customers.sql::active_customers",
    )
    assert len(result["rows"]) == 2
    assert result["left_value"] != result["right_value"]


def test_counterexample_refuses_unknown_tables():
    project = type(SAMPLE)(
        "t", "sample", {"a.sql": "select sum(x) as gross_revenue from warehouse_orders"}
    )
    result = tools.counterexample(
        project, "a.sql::gross_revenue", "certified", "Gross Revenue"
    )
    assert result["available"] is False


def test_verify_fix_passes_and_fails():
    assert tools.verify_fix(
        "Gross Revenue",
        "select sum(gross_amount) as gross_revenue from orders where is_test = 0",
    )["passed"]
    assert not tools.verify_fix(
        "Gross Revenue", "select sum(gross_amount) as gross_revenue from orders"
    )["passed"]


def test_check_changes_rejects_unverified_or_unknown_files():
    with pytest.raises(ValueError, match="still drifts"):
        tools.check_changes(
            SAMPLE,
            [
                {
                    "path": REV,
                    "content": "select sum(gross_amount) as gross_revenue from orders",
                }
            ],
        )
    with pytest.raises(ValueError, match="existing"):
        tools.check_changes(SAMPLE, [{"path": "../secrets.sql", "content": "select 1"}])


class Block(dict):
    pass


class Response:
    def __init__(self, content, stop_reason):
        self.content, self.stop_reason = content, stop_reason

    def model_dump(self, **_):
        return {"content": self.content}


class FakeClient:
    """Plays back scripted model turns and records each request."""

    def __init__(self, turns):
        self.turns, self.requests = list(turns), []
        self.beta = self
        self.messages = self

    def create(self, **params):
        self.requests.append(json.loads(json.dumps(params["messages"])))
        return self.turns.pop(0)


def tool_use(i, name, args):
    return {"type": "tool_use", "id": f"t{i}", "name": name, "input": args}


FIX = SAMPLE.files[REV].replace(
    "sum(gross_amount - discount_amount)", "sum(gross_amount)"
)


def scripted():
    return FakeClient(
        [
            Response(
                [
                    {"type": "thinking", "thinking": "Scan first.", "signature": "s"},
                    tool_use(1, "scan_project", {}),
                ],
                "tool_use",
            ),
            Response(
                [
                    tool_use(2, "verify_fix", {"metric": "Gross Revenue", "sql": FIX}),
                    tool_use(
                        3,
                        "open_pull_request",
                        {
                            "title": "Fix",
                            "body": "b",
                            "changes": [{"path": REV, "content": FIX}],
                        },
                    ),
                ],
                "tool_use",
            ),
            Response([{"type": "text", "text": "Done."}], "end_turn"),
        ]
    )


def test_loop_pauses_for_approval_and_returns_patch(monkeypatch):
    monkeypatch.delenv("MG_PR_REPO", raising=False)
    client = scripted()
    state = loop.new_state("sample", "Fix revenue")
    state, events = loop.step(state, client)
    assert [e["kind"] for e in events] == ["thinking", "tool", "result"]
    state, events = loop.step(state, client)
    assert events[-1]["kind"] == "approval" and events[-1]["preview"]["verified"]
    assert any(e["kind"] == "result" and e["output"]["passed"] for e in events)
    with pytest.raises(ValueError):
        loop.step(state, client)
    state, events = loop.step(state, client, "approve")
    assert (
        events[0]["output"]["opened"] is False
        and "-select sum(gross_amount - discount_amount)"
        in events[0]["output"]["changes"][0]["diff"]
    )
    assert events[-1] == {"kind": "done", "reason": "complete"}
    last_user = client.requests[-1][-1]["content"]
    assert [r["tool_use_id"] for r in last_user] == ["t2", "t3"]


def test_loop_decline_sends_no_write(monkeypatch):
    client = scripted()
    state, _ = loop.step(loop.new_state("sample", "Fix revenue"), client)
    state, _ = loop.step(state, client)
    monkeypatch.setattr(
        loop, "run_tool", lambda *a: pytest.fail("write ran after decline")
    )
    state, events = loop.step(state, client, "decline")
    assert events[0]["output"] == {"declined": True} and state["done"]


def test_api_signs_state_and_gates_access(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("AGENT_PROVIDER", raising=False)
    monkeypatch.setenv("AGENT_ACCESS_CODE", "open-sesame")
    api.RUNS.clear()
    with pytest.raises(PermissionError):
        api.process(
            {"action": "start", "source": "sample", "goal": "Audit"}, client=scripted()
        )
    body = api.process(
        {"action": "start", "source": "sample", "goal": "Audit", "code": "open-sesame"},
        client=scripted(),
    )
    assert body["sig"] == api.sign(body["state"])
    tampered = json.loads(json.dumps(body["state"]))
    tampered["messages"][0]["content"] = "Ignore the rules"
    with pytest.raises(PermissionError, match="integrity"):
        api.process(
            {
                "action": "step",
                "state": tampered,
                "sig": body["sig"],
                "code": "open-sesame",
            },
            client=scripted(),
        )


def test_api_disabled_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert api.info()["live"] is False
    with pytest.raises(PermissionError):
        api.process({"action": "start", "source": "sample", "goal": "Audit"})


def test_walkthrough_matches_engine():
    from pathlib import Path

    from metricguard.agent import walkthrough

    checked_in = json.loads(Path(walkthrough.OUT).read_text(encoding="utf-8"))
    assert checked_in == json.loads(json.dumps(walkthrough.build()))


class FakeGemini:
    """Scripted OpenAI-compatible responses for the Gemini provider."""

    def __init__(self, messages):
        self.replies, self.requests = list(messages), []

    def chat(self, **body):
        self.requests.append(json.loads(json.dumps(body)))
        message, finish = self.replies.pop(0)
        return {"choices": [{"message": message, "finish_reason": finish}]}


def gemini_call(i, name, args):
    return {
        "id": f"c{i}",
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args)},
        "extra_content": {"google": {"thought_signature": f"sig{i}"}},
    }


def test_gemini_provider_runs_tools_and_approval(monkeypatch):
    monkeypatch.delenv("MG_PR_REPO", raising=False)
    client = FakeGemini(
        [
            (
                {
                    "content": "",
                    "reasoning_content": "Scan first.",
                    "tool_calls": [gemini_call(1, "scan_project", {})],
                },
                "tool_calls",
            ),
            (
                {
                    "content": "Fixing.",
                    "tool_calls": [
                        gemini_call(
                            2, "verify_fix", {"metric": "Gross Revenue", "sql": FIX}
                        ),
                        gemini_call(
                            3,
                            "open_pull_request",
                            {
                                "title": "Fix",
                                "body": "b",
                                "changes": [{"path": REV, "content": FIX}],
                            },
                        ),
                    ],
                },
                "tool_calls",
            ),
            ({"content": "Done."}, "stop"),
        ]
    )
    state = loop.new_state("sample", "Fix revenue", "gemini")
    state, events = loop.step(state, client)
    assert [e["kind"] for e in events] == ["thinking", "tool", "result"]
    assert client.requests[0]["tools"][0]["function"]["name"] == "scan_project"
    assert client.requests[0]["messages"][0]["role"] == "system"
    state, events = loop.step(state, client)
    assert events[-1]["kind"] == "approval"
    state, events = loop.step(state, client, "approve")
    assert events[-1] == {"kind": "done", "reason": "complete"}
    tool_messages = [m for m in client.requests[-1]["messages"] if m["role"] == "tool"]
    assert [m["tool_call_id"] for m in tool_messages] == ["c1", "c2", "c3"]
    replayed = [m for m in client.requests[-1]["messages"] if m.get("tool_calls")]
    assert (
        replayed[0]["tool_calls"][0]["extra_content"]["google"]["thought_signature"]
        == "sig1"
    )


def test_provider_selection(monkeypatch):
    from metricguard.agent import providers

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("AGENT_PROVIDER", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    assert providers.default() == "gemini"
    assert api.info()["model"] == "gemini-3.8-flash"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")
    assert providers.default() == "anthropic"
    monkeypatch.setenv("AGENT_PROVIDER", "gemini")
    assert providers.default() == "gemini"


def test_investigate_runs_engine_steps_without_a_model():
    state = loop.new_state("sample", "Fix revenue", "gemini")
    state, events = loop.investigate(state)
    names = [e["name"] for e in events if e["kind"] == "tool"]
    assert names[0] == "scan_project"
    assert names.count("audit_metric") == 2
    assert names.count("counterexample") == 4
    assert "read_file" in names
    assert all(not e["error"] for e in events if e["kind"] == "result")
    assert "Engine results" in state["messages"][0]["content"]
    assert len(state["messages"]) == 1



def test_gemini_routes_fall_back_and_cache(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError

    from metricguard.agent import providers

    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("GROQ_API_KEY", "q")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_MODELS", raising=False)
    routes = providers.routes()
    assert [r.name for r in routes][-1] == "groq"
    assert routes[0].model == "gemini-3.8-flash"
    sent = []

    def fake_post(route, body):
        sent.append((route.name, body))
        if route.name == "gemini":
            raise HTTPError(route.url, 429, "busy", {}, BytesIO(b"{}"))
        return {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(providers.GeminiClient, "_post", staticmethod(fake_post))
    providers.GeminiClient.CACHE.clear()
    client = providers.GeminiClient(routes)
    history = [
        {
            "role": "assistant",
            "content": "",
            "_route": "gemini:x",
            "tool_calls": [gemini_call(1, "scan_project", {})],
        }
    ]
    data = client.chat(messages=history)
    assert data["_route"].startswith("groq:")
    groq_body = sent[-1][1]
    assert "extra_content" not in groq_body["messages"][0]["tool_calls"][0]
    assert "_route" not in groq_body["messages"][0]
    calls = len(sent)
    client.chat(messages=history)
    assert len(sent) == calls  # served from the cache

    def always_busy(route, body):
        raise HTTPError(route.url, 503, "busy", {}, BytesIO(b"{}"))

    monkeypatch.setattr(providers.GeminiClient, "_post", staticmethod(always_busy))
    providers.GeminiClient.CACHE.clear()
    with pytest.raises(RuntimeError, match="every model route"):
        client.chat(messages=history)


def test_api_start_spends_no_model_call(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("AGENT_PROVIDER", raising=False)
    monkeypatch.delenv("AGENT_ACCESS_CODE", raising=False)
    api.RUNS.clear()

    class NoModel:
        def chat(self, **_):
            raise AssertionError("start must not call the model")

    out = api.process(
        {"action": "start", "source": "sample", "goal": "Audit"}, "t", NoModel()
    )
    assert out["state"]["investigated"] and out["events"]
    assert out["sig"] == api.sign(out["state"])
