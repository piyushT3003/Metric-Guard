import json
import re

from metricguard.llm import generate


def text_diff(left, right):
    return (
        re.sub(r"\s+", " ", left.strip()).lower()
        != re.sub(r"\s+", " ", right.strip()).lower()
    )


def llm_judge(row, model=generate):
    prompt = (
        "Compare these two SQL implementations. Classify semantic drift with codes "
        "D1 revenue components, D2 filters, D3 aggregation, D4 fan-out, D5 grain, "
        "D6 time, D7 null/currency/unit, D8 certification. Return only a JSON array of codes. "
        + json.dumps([row["left"], row["right"]])
    )
    labels = json.loads(model(prompt))
    if not isinstance(labels, list) or not set(labels) <= {
        f"D{i}" for i in range(1, 9)
    }:
        raise ValueError("Invalid judge labels")
    return set(labels)
