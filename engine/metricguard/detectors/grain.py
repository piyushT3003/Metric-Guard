from ..signature import Signature
from . import listing

CODE = "D5"
SEVERITY = "medium"
PART = "group_by"


def detect(a: Signature, b: Signature) -> str | None:
    if a.grain != b.grain:
        return f"Grouping keys differ: {listing(a.show(a.grain))} versus {listing(b.show(b.grain))}."
    if a.tables != b.tables and not a.joins and not b.joins:
        return f"Base relations have different source grains: {listing(a.tables)} versus {listing(b.tables)}."
    return None
