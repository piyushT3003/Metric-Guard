"""Parse read-only queries and retain offsets in the user's original SQL."""

from dataclasses import dataclass
from typing import cast

from sqlglot import Dialect, exp, parse

from .signature import Signature, build, flatten

DIALECTS = {"postgres", "bigquery", "snowflake", "duckdb", "mysql"}


@dataclass(frozen=True)
class Implementation:
    label: str
    sql: str
    signature: Signature
    spans: dict[str, tuple[int, int]]
    dialect: str

    def evidence(self, part: str) -> dict:
        start, end = self.spans.get(part, self.spans["statement"])
        return {"start": start, "end": end, "text": self.sql[start:end]}


def _locations(sql: str, dialect: str):
    """Use tokenizer offsets so strings, comments and nested commas stay intact."""
    tokens = Dialect.get_or_raise(dialect).tokenize(sql)
    depth = 0
    sections: dict[str, tuple[int, int]] = {}
    outputs: list[tuple[int, int]] = []
    part = ""
    start = 0
    first = 0
    statements = []

    def close(end: int) -> None:
        if part:
            while end > start and sql[end - 1].isspace():
                end -= 1
            if part == "output":
                outputs.append((start, end))
            else:
                sections[part] = (start, end)

    for i, token in enumerate(tokens):
        kind = token.token_type.name
        if kind == "L_PAREN":
            depth += 1
        elif kind == "R_PAREN":
            depth -= 1
        if depth:
            continue
        if kind == "SEMICOLON":
            close(token.start)
            if outputs:
                statements.append(
                    (outputs, dict(sections, statement=(first, token.start)))
                )
            outputs, sections, part = [], {}, ""
            first = token.end + 1
        elif kind == "SELECT" or (part == "output" and kind == "COMMA"):
            close(token.start)
            part = "output"
            start = tokens[i + 1].start if i + 1 < len(tokens) else len(sql)
        elif kind in {
            "FROM",
            "JOIN",
            "WHERE",
            "GROUP_BY",
            "HAVING",
            "ORDER_BY",
            "LIMIT",
            "QUALIFY",
        }:
            close(token.start)
            part, start = kind.lower(), token.start
    close(len(sql))
    if outputs:
        statements.append((outputs, dict(sections, statement=(first, len(sql)))))
    return statements


def analyze(sql: str, dialect: str = "postgres") -> list[Implementation]:
    if dialect not in DIALECTS:
        raise ValueError("Unsupported SQL dialect")
    statements = [stmt for stmt in parse(sql, read=dialect) if stmt is not None]
    if not statements or any(not isinstance(stmt, exp.Select) for stmt in statements):
        raise ValueError("Supply one or more SELECT statements")
    locations = _locations(sql, dialect)
    if len(locations) != len(statements):
        raise ValueError("Cannot align SQL evidence with the SELECT statements")
    result = []
    for stmt, (outputs, clauses) in zip(statements, locations):
        query = flatten(cast(exp.Select, stmt))
        if len(query.expressions) != len(outputs):
            raise ValueError(
                "Use explicit aggregate output columns instead of SELECT *"
            )
        for pos, projection in enumerate(query.expressions):
            expr = projection.this if isinstance(projection, exp.Alias) else projection
            if expr.find(exp.AggFunc) is not None:
                label = stmt.expressions[pos].alias_or_name or expr.sql()
                result.append(
                    Implementation(
                        label,
                        sql,
                        build(query, expr),
                        dict(clauses, output=outputs[pos]),
                        dialect,
                    )
                )
    return result
