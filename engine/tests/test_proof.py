"""Step 3: suggested fixes are proven by execution on randomized seeded data."""

import duckdb
from metricguard import cli, proof
from metricguard.analyzer import analyze
from metricguard.compare import compare

CERT = "SELECT SUM(gross_amount) AS revenue FROM orders WHERE is_test = 0"
NET = "SELECT SUM(gross_amount - discount_amount) AS revenue FROM orders"


def test_fix_is_verified_on_every_random_dataset():
    a, b = analyze(CERT)[0], analyze(NET)[0]
    fix = compare(a, b)["fix"]
    assert fix["proof"]["status"] == "verified"
    assert fix["proof"]["fixed_matches"] == fix["proof"]["datasets"] == proof.SEEDS
    assert fix["badge"] == f"Fix verified on {proof.SEEDS} random datasets"
    # the original really is wrong, with a tiny dataset that shows it
    why = fix["proof"]["why_fix_needed"]
    assert fix["proof"]["original_mismatches"] > 0 and 1 <= len(why["orders"]) <= 3
    assert why["original"] != why["reference"]


def test_wrong_fix_reports_a_minimal_counterexample():
    wrong = "SELECT SUM(gross_amount) AS revenue FROM orders WHERE cancelled = 0"
    result = proof.prove(NET, wrong, CERT)
    assert result["status"] == "mismatch" and proof.badge(result) is None
    ce = result["counterexample"]
    assert ce["fixed"] != ce["reference"] and ce["orders"]
    # 1-minimal: dropping any single remaining order makes the two queries agree
    data = {"orders": [], "line_items": []}
    rows = proof._rows(ce["seed"])
    kept = {o["order_id"] for o in ce["orders"]}
    for order_id in kept:
        data = {
            "orders": [o for o in rows["orders"] if o[0] in kept - {order_id}],
            "line_items": [li for li in rows["line_items"] if li[0] in kept - {order_id}],
        }
        db = duckdb.connect()
        proof._load(db, "x", data)
        db.execute("SET schema = 'x'")
        assert proof._result(db, wrong) == proof._result(db, CERT)
        db.close()


def test_datasets_cover_the_edge_cases():
    rows = [o for seed in range(proof.SEEDS) for o in proof._rows(seed)["orders"]]
    ids = [o[0] for o in rows]
    assert any(o[2] is None for o in rows), "NULL amounts"
    assert any(o[1] is None for o in rows), "NULL customer keys"
    assert any(o[4] > 0 for o in rows), "refunds"
    assert any(o[6] == 1 for o in rows), "cancelled orders"
    assert any(o[5] == 1 for o in rows), "test orders"
    assert len(ids) > len(set(ids)), "duplicated order rows"


def test_fix_is_not_executed_outside_the_sandbox_schema():
    result = proof.prove("SELECT SUM(x) AS n FROM shopify_orders", "SELECT SUM(y) AS n FROM shopify_orders", "SELECT SUM(y) AS n FROM shopify_orders")
    assert result["status"] == "not_run" and "shopify_orders" in result["reason"]
    assert proof.badge(result) is None
    assert proof.prove("SELECT (", "x", "y")["status"] in {"not_run", "error"}


def test_shapes_must_match():
    grouped = "SELECT customer_id, SUM(gross_amount) AS revenue FROM orders GROUP BY customer_id"
    assert proof.prove(NET, grouped, CERT)["status"] == "not_comparable"


def test_execution_errors_are_reported():
    bad = "SELECT SUM(no_such_column) AS revenue FROM orders"
    assert proof.prove(NET, bad, CERT)["status"] == "error"


def test_proof_is_deterministic():
    assert proof.prove(NET, CERT, CERT) == proof.prove(NET, CERT, CERT)


def test_cli_shows_the_badge_only_when_it_passed(tmp_path, capsys):
    (tmp_path / "a.sql").write_text(CERT)
    (tmp_path / "b.sql").write_text(NET)
    try:
        cli.main(["compare", str(tmp_path / "a.sql"), str(tmp_path / "b.sql")])
    except SystemExit:
        pass
    out = capsys.readouterr().out
    assert "MG-D1" in out and f"Fix verified on {proof.SEEDS} random datasets" in out
    mismatch = {"proof": proof.prove(NET, "SELECT SUM(gross_amount) AS revenue FROM orders", CERT)}
    assert "NOT verified" in cli.proof_line(mismatch) and "verified on" not in cli.proof_line(mismatch)
    assert "not executed" in cli.proof_line({"proof": {"status": "not_run", "reason": "x"}})
    assert cli.proof_line(None) == "Fix: none needed"
