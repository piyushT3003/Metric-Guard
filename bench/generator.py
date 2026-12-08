"""Build the labeled split without importing the auditor."""

import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEED = 61537


def span(sql, fragment):
    start = sql.index(fragment)
    return {"start": start, "end": start + len(fragment), "text": fragment}


def pair(family, index):
    threshold = index + 1
    condition = f"orders.order_id >= {threshold}"
    value = "orders.gross_amount"
    label = "basket_value"
    expr = f"SUM({value})"
    base = f"SELECT {expr} AS {label} FROM orders"
    a = base + " WHERE " + condition
    b = a
    labels = []
    piece = expr
    oracle = None
    if family == "alias":
        b = a.replace("orders.", "o.").replace("FROM orders", "FROM orders o")
    elif family == "cte":
        a = f"WITH q AS (SELECT gross_amount FROM orders WHERE {condition}) SELECT SUM(gross_amount) AS {label} FROM q"
        b = f"SELECT SUM(gross_amount) AS {label} FROM (SELECT gross_amount FROM orders WHERE {condition}) q"
    elif family == "conditional":
        a = f"SELECT SUM(CASE WHEN {condition} THEN {value} END) AS {label} FROM orders"
        b = f"SELECT SUM({value}) FILTER(WHERE {condition}) AS {label} FROM orders"
    elif family == "join_order":
        j = "orders.customer_id = customers.customer_id"
        a = base + f" JOIN customers ON {j} WHERE {condition}"
        b = (
            base.replace("FROM orders", "FROM customers")
            + f" JOIN orders ON {j} WHERE {condition}"
        )
    elif family == "format":
        b = a.replace("SELECT ", "select\n  ").replace(" WHERE ", "\nwhere ")
    elif family == "D1":
        piece = "orders.gross_amount - orders.discount_amount"
        b = a.replace(value, piece)
        labels = ["D1"]
        oracle = "discount"
    elif family == "D2":
        piece = "is_test = 0"
        b += " AND " + piece
        labels = ["D2"]
        oracle = "test"
    elif family == "D3":
        piece = f"AVG({value})"
        b = a.replace(expr, piece)
        labels = ["D3"]
        oracle = "average"
    elif family == "D4":
        piece = "JOIN line_items ON orders.order_id = line_items.order_id"
        b = a.replace(" WHERE ", f" {piece} WHERE ")
        labels = ["D4"]
        oracle = "fanout"
    elif family == "D5":
        piece = "GROUP BY customer_id"
        b += " " + piece
        labels = ["D5"]
    elif family == "D6":
        date = f"DATE '2024-02-{index%28+1:02d}'"
        a += f" AND order_date >= {date}"
        piece = "ship_date"
        b = a.replace("order_date", piece)
        labels = ["D2", "D6"]
    elif family == "D7":
        piece = "COALESCE(orders.gross_amount, 0)"
        b = a.replace(value, piece)
        labels = ["D7"]
        oracle = "zero"
    elif family == "D8":
        a = 'SELECT SUM(gross_amount) AS "Gross Revenue" FROM orders WHERE is_test = 0'
        piece = f"gross_amount * {threshold + 1}"
        b = a.replace("SUM(gross_amount)", f"SUM({piece})")
        labels = ["D8"]
    return {
        "id": f"{family}-{index:03d}",
        "family": family,
        "left": a,
        "right": b,
        "labels": labels,
        "spans": [dict(detector=d, **span(b, piece)) for d in labels],
        "oracle": oracle,
        "threshold": threshold,
    }


def generate():
    rng = random.Random(SEED)
    rows = []
    for family in [
        "alias",
        "cte",
        "conditional",
        "join_order",
        "format",
        *(f"D{i}" for i in range(1, 9)),
    ]:
        indices = list(range(30))
        rng.shuffle(indices)
        for position, index in enumerate(indices):
            rows.append(
                dict(
                    pair(family, index),
                    split=(
                        "train" if position < 18 else "dev" if position < 24 else "test"
                    ),
                )
            )
    return rows


if __name__ == "__main__":
    folder = ROOT / "corpus"
    folder.mkdir(exist_ok=True)
    payload = "".join(
        json.dumps(row, sort_keys=True) + "\n" for row in generate()
    ).encode()
    path = folder / "pairs.jsonl"
    if path.exists() and path.read_text().splitlines() != payload.decode().splitlines():
        raise SystemExit("Refusing to replace different frozen labels")
    path.write_bytes(payload)
    (folder / "sha256.txt").write_text(hashlib.sha256(payload).hexdigest() + "\n")
    print("Frozen corpus:", len(generate()), "pairs")
