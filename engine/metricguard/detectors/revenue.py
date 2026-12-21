from ..signature import Signature
from . import listing

CODE = "D1"
SEVERITY = "high"
PART = "output"


def detect(a: Signature, b: Signature) -> str | None:
    terms = {"discount", "refund", "tax", "shipping", "net", "gross"}

    def adjustments(s):
        return {c for c in s.columns if terms.intersection(c.split("_"))}

    left, right = adjustments(a), adjustments(b)
    if left != right:
        return f"Revenue components differ: {listing(sorted(left))} versus {listing(sorted(right))}."
    return None
