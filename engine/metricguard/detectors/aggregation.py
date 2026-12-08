from ..signature import Signature

CODE = "D3"
SEVERITY = "high"
PART = "output"


def detect(a: Signature, b: Signature) -> str | None:
    if a.aggregates != b.aggregates:
        return f"Aggregate functions differ: {a.aggregates} versus {b.aggregates}."
    return None
