"""Dependency-light schema shared by API and validated YAML models."""

import json
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path


def label_key(label: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", label.casefold()))


class SqlDefinition:
    name: str
    expression: str
    allowed_tables: list[str]
    required_filters: list[str]

    def canonical_sql(self) -> str:
        label = self.name.replace('"', '""')
        sql = f'SELECT {self.expression} AS "{label}" FROM {self.allowed_tables[0]}'
        return sql + (
            " WHERE " + " AND ".join(self.required_filters)
            if self.required_filters
            else ""
        )


class Matching:
    metrics: list

    def match(self, label):
        key = label_key(label)
        candidates = []
        for metric in self.metrics:
            names = [label_key(s) for s in [metric.name, *metric.aliases]]
            if key in names:
                return metric
            candidates.append(
                (max(SequenceMatcher(None, key, n).ratio() for n in names), metric)
            )
        candidates.sort(key=lambda c: c[0], reverse=True)
        if candidates and candidates[0][0] >= 0.88 and (
            len(candidates) == 1 or candidates[0][0] - candidates[1][0] > 0.04
        ):
            return candidates[0][1]
        return None


@dataclass
class Definition(SqlDefinition):
    name: str
    aliases: list[str]
    owner: str
    description: str
    grain: str
    expression: str
    required_filters: list[str]
    allowed_tables: list[str]
    allowed_columns: list[str]
    time_field: str
    unit: str
    status: str


@dataclass
class Catalog(Matching):
    metrics: list[Definition]

    @classmethod
    def read(cls, data=None):
        if data is None:
            data = json.loads(Path(__file__).with_name("metrics.yaml").read_text())
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("metrics"), list)
            or len(data["metrics"]) > 100
        ):
            raise ValueError("Expected a dictionary containing up to 100 metrics")
        metrics = []
        seen = set()
        for obj in data["metrics"]:
            if not isinstance(obj, dict) or set(obj) != set(Definition.__annotations__):
                raise ValueError("Metric fields do not match the dictionary schema")
            for key, val in obj.items():
                if key in {
                    "aliases",
                    "required_filters",
                    "allowed_tables",
                    "allowed_columns",
                }:
                    if not isinstance(val, list) or not all(
                        isinstance(s, str) and s.strip() for s in val
                    ):
                        raise ValueError(f"Invalid list: {key}")
                elif not isinstance(val, str) or not val.strip():
                    raise ValueError(f"Missing text: {key}")
            if (
                not obj["allowed_tables"]
                or not obj["allowed_columns"]
                or obj["status"] not in {"draft", "certified"}
            ):
                raise ValueError("Check status and allowed sources")
            for label in [obj["name"], *obj["aliases"]]:
                key = label_key(label)
                if not key or key in seen:
                    raise ValueError(f"Ambiguous metric label: {label}")
                seen.add(key)
            metrics.append(Definition(**obj))
        return cls(metrics)
