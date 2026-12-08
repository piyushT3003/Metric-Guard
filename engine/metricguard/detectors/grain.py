from ..signature import Signature

CODE = "D5"
SEVERITY = "medium"
PART = "group_by"


def detect(a: Signature, b: Signature) -> str | None:
    if a.grain != b.grain:
        return f"Grouping keys differ: {a.grain} versus {b.grain}."
    if a.tables != b.tables and not a.joins and not b.joins:
        return f"Base relations have different source grains: {a.tables} versus {b.tables}."
    return None
