"""Plain-English findings, auto-fix, impact, compare API, project scans, CLI and warehouses."""

import json
import subprocess
from pathlib import Path

import duckdb
import pytest
from metricguard import cli, project
from metricguard.agent.sources import SAMPLE_DIR
from metricguard.analyzer import analyze
from metricguard.compare import compare
from metricguard.insights import fixed_sql, impact_score, sentence
from metricguard.warehouse import kind, measure, public_host

from api.audit import process

REV = "SELECT SUM(gross_amount) AS revenue FROM orders WHERE is_test = 0"
NET = "SELECT SUM(gross_amount - discount_amount) AS revenue FROM orders"


def pair(a: str, b: str):
    return analyze(a)[0], analyze(b)[0]


@pytest.mark.parametrize(
    ("a", "b", "code", "words"),
    [
        (REV, NET, "D1", "discount_amount"),
        (REV, NET, "D2", "WHERE is_test = 0"),
        ("SELECT COUNT(DISTINCT c) AS n FROM t", "SELECT COUNT(c) AS n FROM t", "D3", "unique"),
        ("SELECT SUM(x) AS n FROM t GROUP BY d", "SELECT SUM(x) AS n FROM t", "D5", "levels"),
        ("SELECT SUM(x) AS n FROM a", "SELECT SUM(x) AS n FROM b", "D5", "tables"),
        ("SELECT SUM(x) AS n FROM t WHERE order_date > 1", "SELECT SUM(x) AS n FROM t WHERE ship_date > 1", "D6", "dates"),
        ("SELECT SUM(COALESCE(x, 0)) AS n FROM t", "SELECT SUM(x) AS n FROM t", "D7", "missing"),
        (REV, NET, "D8", "certified"),
        (REV, NET, "D4", "join"),
        (REV, NET, "D9", "calculated differently"),
    ],
)
def test_plain_sentences(a, b, code, words):
    left, right = pair(a, b)
    assert words in sentence(code, left, right)


def test_findings_carry_plain_text_and_verified_fix():
    left, right = pair(REV, NET)
    result = compare(left, right)
    assert all(f["plain"] for f in result["findings"])
    assert {k: result["fix"][k] for k in ("sql", "verified", "badge")} == {
        "sql": "SELECT\n  SUM(gross_amount) AS revenue\nFROM orders\nWHERE\n  is_test = 0",
        "verified": True,
        "badge": "Fix verified on 10 random datasets",
    }
    assert compare(*pair(REV, REV))["fix"] is None


def test_fix_keeps_grouping_and_falls_back_across_tables():
    left, right = pair(
        "SELECT region, SUM(gross_amount) AS revenue FROM orders WHERE is_test = 0 GROUP BY 1",
        "SELECT region, SUM(gross_amount - discount_amount) AS revenue FROM orders GROUP BY 1",
    )
    assert "GROUP BY" in fixed_sql(left, right)
    joined = analyze(
        "SELECT SUM(o.gross_amount) AS revenue FROM orders o JOIN line_items l ON l.order_id = o.order_id"
    )[0]
    assert "JOIN" not in fixed_sql(left, joined)


def test_impact_score_levels():
    findings = {"findings": [{"id": "x"}], "score": 0.65}
    money = impact_score(findings, {"difference": -500.0, "percentage_difference": -25.0}, "revenue")
    assert (money["level"], money["kind"]) == ("Critical", "money") and "$500.00" in money["summary"]
    people = impact_score(findings, {"difference": 3.0, "percentage_difference": 1.0}, "active_customers")
    assert people["kind"] == "people" and "customers" in people["summary"]
    assert "not measured" in impact_score(findings, None, "orders")["summary"]
    assert impact_score({"findings": [], "score": 0}, None, "x")["score"] == 0


def test_compare_action():
    out = process({"action": "compare", "left": REV, "right": NET})["comparison"]
    assert not out["same"] and out["impact"]["difference"] == pytest.approx(1504.0)
    assert out["impact_score"]["kind"] == "money" and out["fix"]["verified"]
    same = process({"action": "compare", "left": REV, "right": "select sum(o.gross_amount) as revenue from orders o where 0 = o.is_test"})
    assert same["comparison"]["same"]
    for body in [
        {"action": "compare", "left": "", "right": REV},
        {"action": "compare", "left": "SELECT 1 AS a", "right": REV},
        {"action": "compare", "left": REV + ";" + REV, "right": REV},
        {"action": "compare", "left": REV, "right": NET, "dialect": "oracle"},
        {"action": "compare", "left": REV, "right": NET, "warehouse": 5},
        {"action": "compare", "left": REV, "right": NET, "explain": True},
    ]:
        with pytest.raises(ValueError):
            process(body)
    failed = process({"action": "compare", "left": REV, "right": NET, "warehouse": "postgresql://u@localhost/db"})
    assert "Warehouse run failed" in failed["comparison"]["impact_score"]["summary"]


def test_audit_adds_impact():
    groups = process({"queries": [REV + ";" + NET]})["groups"]
    assert groups[0]["comparisons"][0]["impact_score"]["score"] > 0


def test_sample_project_scan_and_lineage():
    result = project.scan(SAMPLE_DIR)
    assert result["kpis"] == 7 and len(result["conflicts"]) == 4
    graph = project.lineage(project.files(SAMPLE_DIR), project.exposures(SAMPLE_DIR))
    kpis = {n["id"]: n for n in graph["nodes"] if n["kind"] == "kpi"}
    assert kpis["kpi:active customers"]["conflict"] and not kpis["kpi:aov"]["conflict"]
    assert ["kpi:total revenue", "dashboard:marketing_weekly"] in [list(e) for e in graph["edges"]]


def test_extract_reads_ctes_and_skips_garbage():
    sql = "with a as (select customer_id, sum(x) as spend from {{ ref('o') }} group by 1) select * from a"
    assert [i.label for i in project.extract(sql)] == ["spend"]
    assert project.extract("not sql at all (((") == []


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "a.sql").write_text("select sum(gross_amount) as revenue from orders")
    (tmp_path / "models" / "b.sql").write_text("select sum(gross_amount) as revenue from orders")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "init")
    git(tmp_path, "checkout", "-qb", "feature")
    (tmp_path / "models" / "b.sql").write_text("select sum(gross_amount - refund_amount) as revenue from orders")
    (tmp_path / "models" / "c.sql").write_text("select count(*) as orders from orders")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "net of refunds")
    return tmp_path


def test_history(repo):
    events = project.history(repo, "models/b.sql")
    assert [e["change"] for e in events] == ["added", "changed"]
    assert "refund_amount" in events[1]["plain"]


def run_cli(capsys, *argv):
    with pytest.raises(SystemExit) as exit_info:
        cli.main(list(argv))
    return exit_info.value.code, capsys.readouterr().out


def test_cli_drift_scan_history_lineage(repo, capsys, tmp_path_factory, monkeypatch):
    summary = tmp_path_factory.mktemp("s") / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    code, out = run_cli(capsys, "drift", str(repo), "--base", "main", "--format", "github", "--fail-on-conflict")
    assert code == 1 and "::notice file=models/b.sql" in out and "::warning" in out
    assert "KPI drift" in summary.read_text()
    code, out = run_cli(capsys, "drift", str(repo), "--base", "main", "--format", "json")
    assert json.loads(out)["changes"][0]["metric"] == "revenue"
    code, out = run_cli(capsys, "drift", str(repo), "--base", "main")
    assert "added" in out
    code, out = run_cli(capsys, "scan", str(repo))
    assert code == 0 and "1 conflict" in out
    for fmt in ("json", "markdown", "github"):
        assert run_cli(capsys, "scan", str(repo), "--format", fmt)[1]
    code, out = run_cli(capsys, "history", str(repo / "models" / "b.sql"))
    assert "changed" in out
    assert json.loads(run_cli(capsys, "history", str(repo / "models" / "b.sql"), "--format", "json")[1])
    assert "revenue  [conflict]" in run_cli(capsys, "lineage", str(repo))[1]
    assert json.loads(run_cli(capsys, "lineage", str(repo), "--format", "json")[1])["nodes"]


def test_cli_impact_duckdb(tmp_path, capsys):
    db = tmp_path / "w.db"
    con = duckdb.connect(str(db))
    con.execute("create table orders as select range::int gross_amount, (range % 3)::int discount_amount, 0 is_test from range(10)")
    con.close()
    (tmp_path / "a.sql").write_text(REV)
    (tmp_path / "b.sql").write_text(NET)
    code, out = run_cli(capsys, "impact", str(tmp_path / "a.sql"), str(tmp_path / "b.sql"), "--warehouse", f"duckdb:///{db}")
    assert code == 0 and "difference=-9.0" in out
    _, out = run_cli(capsys, "impact", str(tmp_path / "a.sql"), str(tmp_path / "b.sql"), "--warehouse", f"duckdb:///{db}", "--format", "json")
    assert json.loads(out)["left"] == 45.0
    assert run_cli(capsys, "impact", str(tmp_path / "a.sql"), str(tmp_path / "b.sql"), "--warehouse", "mysql://x")[0] == 2


def test_warehouse_guards():
    assert kind("postgres://x") == "postgres" and kind("bigquery://p") == "bigquery"
    with pytest.raises(ValueError):
        kind("http://x")
    with pytest.raises(ValueError):
        public_host("127.0.0.1")
    with pytest.raises(ValueError):
        measure("duckdb:///x.db", "DELETE FROM orders", REV)
    with pytest.raises(ValueError):
        measure("duckdb:///x.db", REV, REV, hosted=True)


def test_llm_uses_free_gemini_route(monkeypatch):
    from metricguard import llm
    from metricguard.agent import providers

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    seen = {}

    def fake_post(route, body):
        seen["model"] = body["model"]
        return {"choices": [{"message": {"content": '```json\n[{"text": "ok"}]\n```'}}]}

    monkeypatch.setattr(providers.GeminiClient, "_post", staticmethod(fake_post))
    providers.GeminiClient.CACHE.clear()
    assert llm.available()
    assert json.loads(llm.generate("hi")) == [{"text": "ok"}]
    assert seen["model"] == providers.gemini_models()[0]
    monkeypatch.delenv("GEMINI_API_KEY")
    assert not llm.available()
    with pytest.raises(ValueError):
        llm.generate("hi")


def test_open_pull_request(monkeypatch):
    from urllib.error import HTTPError

    from metricguard.agent import github

    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setenv("MG_PR_REPO", "me/demo")
    calls = []

    def fake(method, path, body=None):
        calls.append((method, path))
        if path == "/repos/me/demo":
            return {"default_branch": "main"}
        if "/git/ref/heads/" in path:
            return {"object": {"sha": "abc"}}
        if path.startswith("/repos/me/demo/contents/") and method == "GET":
            raise HTTPError(path, 404, "nf", None, None)  # type: ignore[arg-type]
        if path.endswith("/pulls"):
            return {"html_url": "https://github.com/me/demo/pull/1", "number": 1}
        return {}

    monkeypatch.setattr(github, "_call", fake)
    out = github.open_pull_request("t", "b", [{"path": "m.sql", "content": "x"}], "mg/fix")
    assert out["url"].endswith("/pull/1") and ("PUT", "/repos/me/demo/contents/m.sql") in calls


def test_postgres_runs_read_only(monkeypatch):
    import sys
    import types

    from metricguard import warehouse

    executed = []

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, q):
            executed.append(q)

        def fetchmany(self, n):
            return [(10,)] if len(executed) == 1 else [(12,)]  # first query 10, second 12

    class Conn:
        read_only = False

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def cursor(self):
            return Cursor()

    options = []
    fake = types.SimpleNamespace(connect=lambda url, **kw: (options.append(kw["options"]), Conn())[1])
    monkeypatch.setitem(sys.modules, "psycopg", fake)
    monkeypatch.setattr(warehouse, "public_host", lambda host: None)
    result = warehouse.measure("postgres://u@db.example.com/x", REV, NET, hosted=True)
    assert result["difference"] == 2 and "read_only=on" in options[0]
