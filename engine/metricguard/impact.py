"""Evaluate scalar or grouped SELECT outputs on an isolated synthetic dataset."""

import random
from contextlib import contextmanager
from decimal import Decimal

import duckdb


@contextmanager
def demo(seed: int = 812):
    rng = random.Random(seed)
    db = duckdb.connect(config={"enable_external_access": "false", "threads": "1"})
    try:
        rows = [
            (
                i,
                i // 3,
                rng.randint(10, 200),
                rng.randint(0, 9),
                rng.choice([0, 0, 3]),
                i % 7 == 0,
                i % 11 == 0,
            )
            for i in range(1, 161)
        ]
        db.execute(
            "CREATE TABLE seed(order_id INTEGER,customer_id INTEGER,gross_amount INTEGER,"
            "discount_amount INTEGER,refund_amount INTEGER,is_test INTEGER,cancelled INTEGER)"
        )
        db.executemany("INSERT INTO seed VALUES (?,?,?,?,?,?,?)", rows)
        db.execute(
            """CREATE TABLE orders AS SELECT *, gross_amount-discount_amount AS net_amount,
                   gross_amount//2 AS cost_amount, (refund_amount>0)::INT AS refunded,
                   DATE '2024-01-01'+order_id AS order_date, DATE '2024-01-03'+order_id AS ship_date,
                   CASE WHEN cancelled=1 THEN 'cancelled' ELSE 'paid' END AS status,
                   gross_amount*100 AS gross_cents FROM seed"""
        )
        db.execute(
            "CREATE TABLE line_items AS SELECT order_id,order_date,1 AS quantity FROM orders,range(2)"
        )
        db.execute(
            "CREATE TABLE customers AS SELECT customer_id,MIN(order_date) signup_date,"
            "(COUNT(*)>1)::INT repeat_buyer FROM orders GROUP BY customer_id"
        )
        db.execute(
            "CREATE TABLE sessions AS SELECT order_id session_id,order_date session_date,"
            "(order_id%4=0)::INT converted FROM orders"
        )
        db.execute(
            "CREATE TABLE campaigns AS SELECT order_id campaign_id, order_date campaign_date,"
            "gross_amount spend, order_id%5 new_customers FROM orders"
        )
        yield db
    finally:
        db.close()


def impact(db, left: str, right: str) -> dict:
    def scalar(sql):
        statements = db.extract_statements(sql)
        if len(statements) != 1 or statements[0].type.name != "SELECT":
            raise ValueError("Impact requires one read-only SELECT per input")
        cur = db.execute(statements[0])
        rows = cur.fetchmany(2)
        if len(rows) != 1 or len(rows[0]) != 1:
            raise ValueError("Impact requires comparable scalar outputs")
        val = rows[0][0]
        if val is None:
            return None
        if not isinstance(val, (int, float, Decimal)):
            raise ValueError("Impact requires numeric outputs")  # noqa: TRY004 - CLI and benchmark catch ValueError
        return float(val)

    a, b = scalar(left), scalar(right)
    delta = None if a is None or b is None else b - a
    return {
        "source": "Seeded demo dataset",
        "left": a,
        "right": b,
        "difference": delta,
        "absolute_difference": abs(delta) if delta is not None else None,
        "percentage_difference": (
            100 * delta / abs(a) if delta is not None and a else None
        ),
    }
