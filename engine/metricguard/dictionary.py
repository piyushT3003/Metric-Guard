"""Certified metric definitions and deterministic label resolution."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


from .catalog import Matching, SqlDefinition, label_key


class Metric(BaseModel, SqlDefinition):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1)
    aliases: list[str]
    owner: str = Field(min_length=1)
    description: str = Field(min_length=1)
    grain: str
    expression: str = Field(min_length=1)
    required_filters: list[str]
    allowed_tables: list[str] = Field(min_length=1)
    allowed_columns: list[str] = Field(min_length=1)
    time_field: str
    unit: str
    status: Literal["certified", "draft"]

class Dictionary(BaseModel, Matching):
    metrics: list[Metric]

    @model_validator(mode="after")
    def unique_labels(self):
        seen: set[str] = set()
        for metric in self.metrics:
            for label in [metric.name, *metric.aliases]:
                key = label_key(label)
                if not key or key in seen:
                    raise ValueError(f"Ambiguous or empty metric label: {label}")
                seen.add(key)
        return self

def load(path: Path | None = None) -> Dictionary:
    raw = (path or Path(__file__).with_name("metrics.yaml")).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        from importlib import import_module

        yaml = import_module("yaml")
        data = yaml.safe_load(raw)
    return Dictionary.model_validate(data)
