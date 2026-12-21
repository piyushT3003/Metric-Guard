"""Prove a suggested fix by execution, not just by signature.

The original query, the fixed query and the reference definition (the
certified SQL, or query A in a pairwise comparison) run on several randomized,
seeded DuckDB datasets that include the edge cases KPIs usually break on:
NULL amounts and keys, duplicated order rows, refunds, cancelled and test
orders, orders without line items and orders with several.

* ``verified``: the fixed query returned exactly the reference's rows on every
  dataset. Only this status earns the "fix verified on N random datasets" badge.
* ``mismatch``: some dataset disagrees; a minimal counterexample (the fewest
  orders that still disagree, found by greedy deletion) is attached.
* ``not_comparable``: the two queries return different shapes (for example a
  grouped fix against a scalar reference), so equality is not defined.
* ``not_run``: a query reads a table outside the sandbox schema, or the engine
  cannot execute it here (for example in the in-browser build without DuckDB).

Randomness is seeded, so the same inputs always give the same verdict.
"""

from __future__ import annotations

import copy
import random
import threading
from decimal import Decimal
from functools import lru_cache

from sqlglot import exp, parse_one, transpile
from sqlglot.errors import SqlglotError

SEEDS = 10
TABLES = {"orders", "line_items", "customers", "sessions", "campaigns"}
_lock = threading.Lock()


def _rows(seed: int) -> dict[str, list[tuple]]:
    rng = random.Random(1_000_003 * (seed + 1))
    n = rng.randint(6, 28)
    customers = max(2, n // 3)
    orders = []
    for order_id in range(1, n + 1):
        cancelled = int(rng.random() < 0.15)
        orders.append(
            (
                order_id,
                None if rng.random() < 0.08 else rng.randint(1, customers),
                None if rng.random() < 0.1 else rng.randint(0, 300),
                None if rng.random() < 0.1 else rng.randint(0, 40),
                rng.choice([0, 0, 0, rng.randint(1, 80)]),
                int(rng.random() < 0.15),
                cancelled,
                rng.randint(0, 360),
            )
        )
    # duplicated order rows (a common real-world ingestion bug)
    for _ in range(rng.randint(0, 2)):
        orders.append(rng.choice(orders))
    lines = [
        (o[0], rng.randint(1, 4)) for o in orders[:n] for _ in range(rng.choice([0, 1, 1, 2, 3]))
    ]
    return {"orders": orders, "line_items": lines}


def _load(db, schema: str, data: dict[str, list[tuple]]) -> None:
    db.execute(f"CREATE SCHEMA {schema}")
    db.execute(
        f"CREATE TABLE {schema}.seed(order_id INTEGER, customer_id INTEGER, gross_amount INTEGER,"
        "discount_amount INTEGER, refund_amount INTEGER, is_test INTEGER, cancelled INTEGER, day INTEGER)"
    )
    if data["orders"]:
        db.executemany(f"INSERT INTO {schema}.seed VALUES (?,?,?,?,?,?,?,?)", data["orders"])
    db.execute(
        f"""CREATE TABLE {schema}.orders AS SELECT order_id, customer_id, gross_amount, discount_amount,
            refund_amount, is_test, cancelled, gross_amount - discount_amount AS net_amount,
            gross_amount // 2 AS cost_amount, (refund_amount > 0)::INT AS refunded,
            DATE '2024-01-01' + day AS order_date, DATE '2024-01-03' + day AS ship_date,
            CASE WHEN cancelled = 1 THEN 'cancelled' ELSE 'paid' END AS status,
            gross_amount * 100 AS gross_cents FROM {schema}.seed"""
    )
    db.execute(f"CREATE TABLE {schema}.li(order_id INTEGER, quantity INTEGER)")
    if data["line_items"]:
        db.executemany(f"INSERT INTO {schema}.li VALUES (?,?)", data["line_items"])
    db.execute(
        f"""CREATE TABLE {schema}.line_items AS SELECT li.order_id, o.order_date, li.quantity
            FROM {schema}.li li JOIN (SELECT DISTINCT order_id, order_date FROM {schema}.orders) o
            USING (order_id)"""
    )
    _derive(db, schema, "TABLE")


def _derive(db, schema: str, kind: str) -> None:
    """Tables computed from orders (views when shrinking a counterexample)."""
    db.execute(
        f"""CREATE {kind} {schema}.customers AS SELECT customer_id, MIN(order_date) AS signup_date,
            (COUNT(*) > 1)::INT AS repeat_buyer FROM {schema}.orders
            WHERE customer_id IS NOT NULL GROUP BY customer_id"""
    )
    db.execute(
        f"""CREATE {kind} {schema}.sessions AS SELECT order_id AS session_id, order_date AS session_date,
            (order_id % 4 = 0)::INT AS converted FROM {schema}.orders"""
    )
    db.execute(
        f"""CREATE {kind} {schema}.campaigns AS SELECT order_id AS campaign_id, order_date AS campaign_date,
            gross_amount AS spend, order_id % 5 AS new_customers FROM {schema}.orders"""
    )


@lru_cache(maxsize=1)
def _sandbox(seeds: int):
    import duckdb

    db = duckdb.connect(config={"enable_external_access": "false", "threads": "1"})
    for seed in range(seeds):
        _load(db, f"s{seed}", _rows(seed))
    return db


def _tables(sql: str, dialect: str) -> set[str]:
    node = parse_one(sql, read=dialect)
    ctes = {c.alias_or_name.lower() for c in node.find_all(exp.CTE)}
    return {t.name.lower() for t in node.find_all(exp.Table)} - ctes


def _result(cur, sql: str) -> list[tuple]:
    rows = cur.execute(sql).fetchall()

    def clean(v):
        if isinstance(v, (float, Decimal)):
            return round(float(v), 6)
        return v

    return sorted((tuple(clean(v) for v in r) for r in rows), key=repr)


def _shrink(db, seed: int, left: str, right: str) -> list[int]:
    """Greedy delta-debugging: drop orders while the two queries still disagree.

    The seed's rows load once into schema ``b``; schema ``x`` exposes them
    through views filtered by ``x.keep``, so each trial is one DELETE.
    """
    _load(db, "b", _rows(seed))
    db.execute("CREATE SCHEMA x")
    db.execute("CREATE TABLE x.keep AS SELECT DISTINCT order_id AS id FROM b.orders")
    for table in ("orders", "line_items"):
        db.execute(f"CREATE VIEW x.{table} AS SELECT * FROM b.{table} WHERE order_id IN (SELECT id FROM x.keep)")
    _derive(db, "x", "VIEW")
    db.execute("SET schema = 'x'")
    ids = [r[0] for r in db.execute("SELECT id FROM x.keep ORDER BY id").fetchall()]
    kept = list(ids)
    for order_id in ids:
        db.execute("DELETE FROM x.keep WHERE id = ?", [order_id])
        if _result(db, left) != _result(db, right):
            kept.remove(order_id)
        else:
            db.execute("INSERT INTO x.keep VALUES (?)", [order_id])
    return kept


def _example(data: dict[str, list[tuple]]) -> list[dict]:
    keys = ["order_id", "customer_id", "gross_amount", "discount_amount", "refund_amount", "is_test", "cancelled"]
    lines: dict[int, int] = {}
    for order_id, _ in data["line_items"]:
        lines[order_id] = lines.get(order_id, 0) + 1
    return [{**dict(zip(keys, o[:7])), "line_items": lines.get(o[0], 0)} for o in data["orders"]]


def prove(
    original: str,
    fixed: str,
    reference: str,
    dialect: str = "postgres",
    seeds: int = SEEDS,
    reference_kind: str = "reference",
) -> dict:
    """Run the three queries on ``seeds`` random datasets (cached per input)."""
    return copy.deepcopy(_prove(original, fixed, reference, dialect, seeds, reference_kind))


@lru_cache(maxsize=512)
def _prove(
    original: str,
    fixed: str,
    reference: str,
    dialect: str = "postgres",
    seeds: int = SEEDS,
    reference_kind: str = "reference",
) -> dict:
    base = {"datasets": 0, "seeds": seeds, "reference_kind": reference_kind}
    try:
        sqls = {k: transpile(v, read=dialect, write="duckdb")[0] for k, v in
                {"original": original, "fixed": fixed, "reference": reference}.items()}
        outside = set().union(*(_tables(v, "duckdb") for v in sqls.values())) - TABLES
    except (SqlglotError, IndexError, ValueError) as exc:
        return {**base, "status": "not_run", "reason": f"Could not parse for execution: {str(exc)[:120]}"}
    if outside:
        return {
            **base,
            "status": "not_run",
            "reason": "Reads tables outside the sandbox schema: " + ", ".join(sorted(outside)),
        }
    try:
        import duckdb
    except ImportError:
        return {**base, "status": "not_run", "reason": "DuckDB is not available in this runtime."}
    import duckdb

    with _lock:
        cur = _sandbox(seeds).cursor()
    matches, original_diffs, first_bad, first_orig = 0, 0, None, None
    try:
        for seed in range(seeds):
            cur.execute(f"SET schema = 's{seed}'")
            ref, fix, orig = (_result(cur, sqls[k]) for k in ("reference", "fixed", "original"))
            if ref and fix and len(ref[0]) != len(fix[0]):
                return {**base, "status": "not_comparable",
                        "reason": "The fixed query and the reference return different columns."}
            if fix == ref:
                matches += 1
            elif first_bad is None:
                first_bad = seed
            if orig != ref:
                original_diffs += 1
                first_orig = seed if first_orig is None else first_orig
    except duckdb.Error as exc:
        return {**base, "status": "error", "reason": str(exc).splitlines()[0][:200]}
    finally:
        cur.close()

    def counterexample(seed: int, left: str, right: str) -> dict:
        db = duckdb.connect(config={"enable_external_access": "false", "threads": "1"})
        try:
            kept = set(_shrink(db, seed, sqls[left], sqls[right]))
            a, b = _result(db, sqls[left]), _result(db, sqls[right])
        finally:
            db.close()
        rows = _rows(seed)
        small = {
            "orders": [o for o in rows["orders"] if o[0] in kept],
            "line_items": [li for li in rows["line_items"] if li[0] in kept],
        }
        return {"seed": seed, "orders": _example(small), left: a, right: b}

    out = {
        **base,
        "datasets": seeds,
        "fixed_matches": matches,
        "original_mismatches": original_diffs,
        "status": "verified" if matches == seeds else "mismatch",
        "counterexample": None if first_bad is None else counterexample(first_bad, "fixed", "reference"),
        "why_fix_needed": None if first_orig is None else counterexample(first_orig, "original", "reference"),
    }
    return out


def badge(proof: dict | None) -> str | None:
    """The only wording the UI and CLI use for a passed proof."""
    if proof and proof.get("status") == "verified":
        return f"Fix verified on {proof['datasets']} random datasets"
    return None
