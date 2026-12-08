from ..signature import Signature

CODE = "D4"
SEVERITY = "high"
PART = "join"


def detect(a: Signature, b: Signature) -> str | None:
    if a.joins == b.joins:
        return None
    relations = {
        ("orders", "line_items", "order_id"),
        ("customers", "orders", "customer_id"),
    }
    for sig in (a, b):
        for parent, child, key in sorted(relations):
            if (
                {parent, child} <= set(sig.tables)
                and any(
                    f"{parent}.{key}" in j and f"{child}.{key}" in j for j in sig.joins
                )
                and any(f"{parent}.{c}" in sig.expression for c in sig.columns)
            ):
                if any(fn in {"sum", "count", "avg"} for fn in sig.aggregates):
                    return f"The {child} join can repeat {parent} values before aggregation."
    return None
