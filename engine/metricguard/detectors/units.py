from ..signature import Signature

CODE = "D7"
SEVERITY = "high"
PART = "output"


def detect(a: Signature, b: Signature) -> str | None:
    markers = (
        "coalesce(",
        "nullif(",
        "currency",
        "cents",
        "exchange_rate",
        "usd",
        "eur",
    )
    if a.expression != b.expression and any(
        m in a.expression or m in b.expression for m in markers
    ):
        return "Expressions differ in a calculation involving null handling, currency or unit conversion."
    return None
