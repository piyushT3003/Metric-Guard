from ..signature import Signature

CODE = "D6"
SEVERITY = "medium"
PART = "statement"


def detect(a: Signature, b: Signature) -> str | None:
    if a.time != b.time or a.windows != b.windows:
        return f"Time fields or analytic windows differ: {(a.time, a.windows)} versus {(b.time, b.windows)}."
    if a.time and a.filters != b.filters:
        changed = set(a.filters).symmetric_difference(b.filters)
        if any(t in predicate for t in a.time for predicate in changed):
            return "The date-field filter uses a different time interval."
    return None
