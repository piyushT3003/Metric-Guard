from ..signature import Signature
from . import sides

CODE = "D2"
SEVERITY = "medium"
PART = "where"


def detect(a: Signature, b: Signature) -> str | None:
    if a.filters != b.filters:
        return f"Row-selection conditions differ: {sides(a.show(a.filters), b.show(b.filters))}."
    return None
