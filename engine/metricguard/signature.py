"""Canonical semantic features derived from a parsed SELECT."""

from dataclasses import dataclass, field
from enum import Enum

from sqlglot import exp
from sqlglot.optimizer.merge_subqueries import merge_subqueries


@dataclass(frozen=True)
class Signature:
    expression: str
    aggregates: tuple[str, ...]
    columns: tuple[str, ...]
    tables: tuple[str, ...]
    joins: tuple[str, ...]
    filters: tuple[str, ...]
    grain: tuple[str, ...]
    time: tuple[str, ...]
    windows: tuple[str, ...]
    # canonical key -> readable SQL. Not part of equality: display only.
    labels: tuple[tuple[str, str], ...] = field(default=(), compare=False, repr=False)

    def show(self, items) -> list[str]:
        """Readable SQL for canonical keys, independent of the parser's internals."""
        names = dict(self.labels)
        return [names.get(item, item) for item in items]


SEMANTIC = ("expression", "aggregates", "columns", "tables", "joins", "filters", "grain", "time", "windows")


def readable(sig: Signature) -> dict[str, object]:
    """Signature fields as people read them (used in API output and reasons)."""
    out: dict[str, object] = {}
    for name in SEMANTIC:
        value = getattr(sig, name)
        out[name] = sig.show([value])[0] if name == "expression" else sig.show(value)
    return out


def raw(sig: Signature) -> dict[str, object]:
    """Canonical keys, for debugging only."""
    return {name: getattr(sig, name) for name in SEMANTIC}


def _plain(val: object) -> str:
    """Scalar AST arguments without Python or SQLGlot enum reprs."""
    if isinstance(val, Enum):
        return str(val.name).lower()
    if isinstance(val, str):
        return repr(val)
    return str(val).lower()


def canonical(node: exp.Expression, aliases: dict[str, str]) -> str:
    """Encode an AST while retaining operand direction for asymmetric operators."""
    if isinstance(node, (exp.Paren, exp.Alias, exp.Where)):
        return canonical(node.this, aliases)
    if isinstance(node, exp.Column):
        table = aliases.get(node.table.lower(), node.table.lower())
        if not table and len(set(aliases.values())) == 1:
            table = next(iter(aliases.values()))
        return ".".join(filter(None, (table, node.name.lower())))
    if isinstance(node, exp.Identifier):
        return node.name if node.args.get("quoted") else node.name.lower()
    if isinstance(node, exp.Literal):
        return node.sql()
    if isinstance(node, exp.Filter):
        agg = node.this
        if isinstance(agg, exp.AggFunc):
            return f"{agg.key}(if({canonical(node.expression, aliases)},{canonical(agg.this, aliases)}))"
    if isinstance(node, exp.Case) and not node.this and len(node.args["ifs"]) == 1:
        default = node.args.get("default")
        if default is None or isinstance(default, exp.Null):
            branch = node.args["ifs"][0]
            return f"if({canonical(branch.this, aliases)},{canonical(branch.args['true'], aliases)})"
    if isinstance(node, (exp.Add, exp.Mul, exp.EQ, exp.And, exp.Or)):
        operands = sorted(
            canonical(child, aliases) for child in (node.this, node.expression)
        )
        return f"{node.key}({','.join(operands)})"
    if isinstance(node, exp.AggFunc) and {
        k for k, v in node.args.items() if v is not None
    } == {"this"}:
        return f"{node.key}({canonical(node.this, aliases)})"
    fields = []
    for key, val in sorted(node.args.items()):
        if val is None or val is False or val == []:
            continue
        if isinstance(val, exp.Expression):
            value = canonical(val, aliases)
        elif isinstance(val, list):
            value = ",".join(canonical(item, aliases) for item in val)
        else:
            value = _plain(val)
        fields.append(f"{key}={value}")
    return f"{node.key}({','.join(fields)})"


def flatten(query: exp.Select) -> exp.Select:
    result = merge_subqueries(query.copy())
    if not isinstance(result, exp.Select):
        raise ValueError("Expected a SELECT")  # noqa: TRY004 - analyzer callers catch ValueError
    return result


def build(query: exp.Select, output: exp.Expression) -> Signature:
    tables = list(query.find_all(exp.Table))
    aliases = {
        table.alias_or_name.lower(): table.sql().split(" AS ")[0].lower()
        for table in tables
    }
    labels: dict[str, str] = {}

    def key(node: exp.Expression, prefix: str = "") -> str:
        name = prefix + canonical(node, aliases)
        labels.setdefault(name, node.sql())
        return name

    joins = []
    for join in query.args.get("joins") or []:
        mode = " ".join(filter(None, (join.side, join.kind))) or "INNER"
        on = join.args.get("on")
        predicate = canonical(on, aliases) if on is not None else join.sql()
        target = "" if mode == "INNER" else canonical(join.this, aliases)
        joined = f"{mode} {target} {predicate}"
        labels.setdefault(joined, join.sql())
        joins.append(joined)
    predicates: list[str] = []
    for clause in ("where", "having", "qualify"):
        wrapper = query.args.get(clause)
        if wrapper is not None:
            predicate = wrapper.this
            conditions = (
                list(predicate.flatten())
                if isinstance(predicate, exp.And)
                else [predicate]
            )
            for c in conditions:
                name = key(c, clause + ":")
                if clause != "where":
                    labels[name] = f"{clause.upper()} {c.sql()}"
                predicates.append(name)
    group = query.args.get("group")
    dates = sorted(
        {
            c.name.lower()
            for c in query.find_all(exp.Column)
            if any(
                word in c.name.lower() for word in ("date", "fiscal", "calendar", "_at")
            )
        }
    )
    return Signature(
        key(output),
        tuple(
            sorted(
                a.key + (" distinct" if isinstance(a.this, exp.Distinct) else "")
                for a in output.find_all(exp.AggFunc)
            )
        ),
        tuple(sorted({c.name.lower() for c in output.find_all(exp.Column)})),
        tuple(sorted(aliases.values())),
        tuple(sorted(joins)),
        tuple(sorted(predicates)),
        (
            tuple(sorted(key(c) for c in group.expressions))
            if group
            else ()
        ),
        tuple(dates),
        tuple(sorted(key(w) for w in output.find_all(exp.Window))),
        tuple(sorted(labels.items())),
    )
