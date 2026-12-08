from ..signature import Signature

CODE = "D8"
SEVERITY = "medium"
PART = "statement"


def detect(a: Signature, b: Signature) -> str | None:
    if a != b:
        return "The implementation signature differs from the certified SQL shown on the left."
    return None
