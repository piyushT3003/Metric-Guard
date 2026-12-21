from ..signature import Signature
from . import listing

CODE = "D3"
SEVERITY = "high"
PART = "output"


def detect(a: Signature, b: Signature) -> str | None:
    if a.aggregates != b.aggregates:
        return f"Aggregate functions differ: {listing(x.upper() for x in a.aggregates)} versus {listing(x.upper() for x in b.aggregates)}."
    return None
