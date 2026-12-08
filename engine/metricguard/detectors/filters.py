from ..signature import Signature

CODE = "D2"
SEVERITY = "medium"
PART = "where"


def detect(a: Signature, b: Signature) -> str | None:
    if a.filters != b.filters:
        return f"Row-selection conditions differ: {a.filters} versus {b.filters}."
    return None
