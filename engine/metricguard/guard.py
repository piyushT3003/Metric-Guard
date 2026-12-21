"""Guard for LLM-written analytics SQL.

    >>> from metricguard.guard import Guard
    >>> result = Guard().validate_metric(sql, question="Gross revenue in March")
    >>> result.verdict          # "allow", "warn" or "block"
    >>> result.to_llm_feedback()

The verdict is fully deterministic: it comes from the certified dictionary and
the same detectors as every other MetricGuard check. A model can be asked to
repair its query with ``to_llm_feedback()``, and :func:`llm_retry_loop` wraps
that for any ``Callable[[str], str]`` model, but a model never decides a verdict.

Finding codes (see docs/RULES.md):

* MG-G1 block: not one parseable read-only SELECT with an aggregate KPI.
* MG-G2 warn: no certified metric matches the output alias or the question.
* MG-G3 block when the base table is not allowed, warn for an extra joined table.
* MG-G4 block: a filter the certified definition requires is missing.
* MG-G5 warn: an extra filter beyond the definition and its time field.
* MG-D1, MG-D3, MG-D4 block; MG-D7 block for currency or unit changes and warn
  for null handling; MG-D5 warn unless the question asks for a breakdown;
  MG-D6 warn when a date other than the certified time field is used;
  MG-D8 warn when the expression differs in a way no other rule explains.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from sqlglot import exp, parse
from sqlglot.errors import SqlglotError

from .analyzer import DIALECTS, Implementation, analyze
from .catalog import Catalog, Definition, Matching, label_key
from .codes import CATALOG as CODE_CATALOG
from .compare import compare
from .signature import canonical, flatten

BREAKDOWN = re.compile(
    r"\b(by|per|each|every|breakdown|split|trend|over time|daily|weekly|monthly|quarterly|yearly)\b", re.IGNORECASE
)
UNIT_MARKERS = ("currency", "cents", "exchange_rate", "usd", "eur", "fx_")
RANK = {"block": 2, "warn": 1, "info": 0}


@dataclass
class GuardFinding:
    code: str
    severity: str  # block, warn or info
    message: str

    @property
    def name(self) -> str:
        return CODE_CATALOG.get(self.code, {}).get("name", self.code)


@dataclass
class GuardResult:
    verdict: str
    sql: str
    question: str | None
    metric: str | None
    certified_sql: str | None
    findings: list[GuardFinding] = field(default_factory=list)
    suggested_sql: str | None = None

    def to_dict(self) -> dict:
        data = asdict(self)
        for f in data["findings"]:
            f["name"] = CODE_CATALOG.get(f["code"], {}).get("name", f["code"])
        return data

    @property
    def codes(self) -> list[str]:
        return [f.code for f in self.findings if f.severity != "info"]

    def to_llm_feedback(self) -> str:
        """Plain text a model can use to repair its query."""
        target = f' for the metric "{self.metric}"' if self.metric else ""
        if self.verdict == "allow":
            return f"MetricGuard verdict: ALLOW{target}. The query matches the certified definition; no changes needed."
        lines = [f"MetricGuard verdict: {self.verdict.upper()}{target}."]
        lines.append("Fix these problems and reply with only the corrected SQL:")
        for f in self.findings:
            if f.severity != "info":
                lines.append(f"- [{f.code} {f.name}, {f.severity}] {f.message}")
        if self.certified_sql:
            lines.append(f"Certified definition: {self.certified_sql}")
            lines.append(
                "Keep any grouping and date range the question asks for, but use the certified "
                "expression, tables and required filters."
            )
        else:
            lines.append("Name the output column after the certified metric the question asks for.")
        return "\n".join(lines)


def _strip(text: str) -> str:
    """Canonical predicate without table qualifiers, so `o.is_test` equals `is_test`."""
    return re.sub(r"\b[a-z_][a-z0-9_]*\.(?=[a-z_])", "", text.split(":", 1)[-1])


def _predicates(select: exp.Select) -> list[tuple[str, str, set[str]]]:
    tables = list(select.find_all(exp.Table))
    aliases = {t.alias_or_name.lower(): t.name.lower() for t in tables}
    where = select.args.get("where")
    if where is None:
        return []
    cond = where.this
    parts = list(cond.flatten()) if isinstance(cond, exp.And) else [cond]
    return [
        (_strip(canonical(p, aliases)), p.sql(), {c.name.lower() for c in p.find_all(exp.Column)})
        for p in parts
    ]


class Guard:
    """Validate one analytics query against the certified metric dictionary."""

    def __init__(self, catalog: Matching | None = None, dialect: str = "postgres"):
        if dialect not in DIALECTS:
            raise ValueError("Unsupported SQL dialect")
        self.catalog = catalog if catalog is not None else Catalog.read()
        self.dialect = dialect

    # -- matching ---------------------------------------------------------
    def match_question(self, question: str | None) -> Definition | None:
        if not question:
            return None
        text = f" {label_key(question)} "
        best: tuple[int, Definition] | None = None
        for metric in self.catalog.metrics:
            for name in [metric.name, *metric.aliases]:
                key = label_key(name)
                if key and f" {key} " in text and (best is None or len(key) > best[0]):
                    best = (len(key), metric)
        return best[1] if best else None

    # -- validation -------------------------------------------------------
    def validate_metric(self, sql: str, question: str | None = None) -> GuardResult:
        def done(verdict, findings, metric=None, suggested=None):
            return GuardResult(
                verdict,
                sql,
                question,
                metric.name if metric else None,
                metric.canonical_sql() if metric else None,
                findings,
                suggested,
            )

        try:
            statements = [s for s in parse(sql, read=self.dialect) if s is not None]
        except (SqlglotError, ValueError, RecursionError) as exc:
            return done("block", [GuardFinding("MG-G1", "block", f"The SQL does not parse: {str(exc).splitlines()[0][:160]}")])
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            kind = type(statements[0]).__name__.upper() if statements else "nothing"
            return done(
                "block",
                [GuardFinding("MG-G1", "block", f"Expected exactly one read-only SELECT, got {len(statements)} statement(s) ({kind}).")],
            )
        try:
            impls = analyze(sql, self.dialect)
        except (ValueError, SqlglotError, RecursionError, KeyError) as exc:
            return done("block", [GuardFinding("MG-G1", "block", f"Cannot analyze the query: {str(exc)[:160]}")])
        if not impls:
            return done("block", [GuardFinding("MG-G1", "block", "The query has no aggregate KPI output such as SUM(...) or COUNT(...).")])

        findings: list[GuardFinding] = []
        asked = self.match_question(question)
        impl, by_alias = impls[0], None
        for candidate in impls:
            hit = self.catalog.match(candidate.label)
            if hit is not None:
                impl, by_alias = candidate, hit
                break
        metric = asked or by_alias
        if metric is None:
            return done(
                "warn",
                [
                    GuardFinding(
                        "MG-G2",
                        "warn",
                        f"Neither the output name “{impl.label}” nor the question matches a certified metric, "
                        "so the definition cannot be checked.",
                    )
                ],
            )
        if asked and by_alias and asked is not by_alias:
            findings.append(
                GuardFinding(
                    "MG-G2",
                    "warn",
                    f"The output is named “{impl.label}” ({by_alias.name}) but the question asks for {asked.name}.",
                )
            )
        if metric.status != "certified":
            findings.append(GuardFinding("MG-G2", "warn", f"{metric.name} is only a draft definition."))
        if len(impls) > 1:
            findings.append(GuardFinding("MG-G2", "info", f"{len(impls)} aggregate outputs; checked “{impl.label}”."))
        findings += self._check(impl, metric, question)
        reference = analyze(metric.canonical_sql())[0]
        result = compare(reference, impl, certified=True)
        suggested = result["fix"]["sql"] if result.get("fix") and any(f.severity == "block" for f in findings) else None
        verdict = max((f.severity for f in findings), key=lambda s: RANK[s], default="info")
        return done({"info": "allow"}.get(verdict, verdict), findings, metric, suggested)

    def _check(self, impl: Implementation, metric: Definition, question: str | None) -> list[GuardFinding]:
        out: list[GuardFinding] = []
        reference = analyze(metric.canonical_sql())[0]
        start, end = impl.spans["statement"]
        node = parse(impl.sql[start:end], read=impl.dialect)[0]
        select = flatten(node) if isinstance(node, exp.Select) else None
        allowed = {t.lower() for t in metric.allowed_tables}
        base = None
        if select is not None and select.args.get("from"):
            source = select.args["from"].this
            base = source.name.lower() if isinstance(source, exp.Table) else None
        tables = {t.split(".")[-1].split(" ")[0] for t in impl.signature.tables}
        if base and base not in allowed:
            out.append(GuardFinding("MG-G3", "block", f"Reads {base}, but {metric.name} is defined on {', '.join(sorted(allowed))}."))
        for extra in sorted(tables - allowed - ({base} if base else set())):
            out.append(GuardFinding("MG-G3", "warn", f"Joins {extra}, which the {metric.name} definition does not use."))

        # filters: required ones must be present; extras only on the time field
        have = _predicates(select) if select is not None else []
        need = _predicates(flatten(parse(metric.canonical_sql(), read="postgres")[0]))  # type: ignore[arg-type]
        have_keys = {k for k, _, _ in have}
        for key, text, _ in need:
            if key not in have_keys:
                out.append(GuardFinding("MG-G4", "block", f"Missing the required filter `{text}`."))
        need_keys = {k for k, _, _ in need}
        time_field = metric.time_field.lower()
        for key, text, columns in have:
            if key in need_keys:
                continue
            if columns and columns <= {time_field}:
                out.append(GuardFinding("MG-G5", "info", f"Date range `{text}` on the certified time field."))
            else:
                out.append(GuardFinding("MG-G5", "warn", f"Extra filter `{text}` is not part of the {metric.name} definition."))

        # calculation: reuse the drift detectors against the certified SQL
        result = compare(reference, impl, certified=True, fix=False)
        codes = {f["detector"]: f for f in result["findings"]}
        for code in ("D1", "D3", "D4"):
            if code in codes:
                out.append(GuardFinding("MG-" + code, "block", codes[code]["plain"]))
        if "D7" in codes:
            expressions = (reference.signature.expression + impl.signature.expression).lower()
            unit = any(m in expressions for m in UNIT_MARKERS)
            out.append(GuardFinding("MG-D7", "block" if unit else "warn", codes["D7"]["plain"]))
        if impl.signature.grain and not any(f.code == "MG-G3" and f.severity == "block" for f in out):
            asked = bool(question and BREAKDOWN.search(question))
            out.append(
                GuardFinding(
                    "MG-D5",
                    "info" if asked else "warn",
                    f"Grouped by {', '.join(impl.signature.show(impl.signature.grain))}"
                    + (" as the question asks." if asked else ", which the question does not ask for."),
                )
            )
        other_dates = set(impl.signature.time) - {time_field}
        if other_dates:
            out.append(
                GuardFinding(
                    "MG-D6",
                    "warn",
                    f"Uses {', '.join(sorted(other_dates))}; {metric.name} is defined on {time_field}.",
                )
            )
        if (
            reference.signature.expression != impl.signature.expression
            and not {"D1", "D3", "D7"} & set(codes)
        ):
            out.append(
                GuardFinding("MG-D8", "warn", f"The KPI expression differs from the certified `{metric.expression}`.")
            )
        return out


def extract_sql(text: str) -> str:
    """The SQL in a model reply: a fenced block if there is one, else the whole text."""
    fenced = re.findall(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    return (fenced[0] if fenced else text).strip().rstrip(";").strip()


def prompt_for(question: str, guard: Guard) -> str:
    metrics = "\n".join(
        f"- {m.name} (aliases: {', '.join(m.aliases) or 'none'}): {m.canonical_sql()}"
        for m in guard.catalog.metrics
        if m.status == "certified"
    )
    return (
        "Write one SQL SELECT that answers the question. Use the certified metric definitions below; "
        "name the output column after the metric. Reply with only the SQL.\n"
        f"Certified metrics:\n{metrics}\n\nQuestion: {question}"
    )


def llm_retry_loop(
    model: Callable[[str], str],
    question: str,
    guard: Guard | None = None,
    max_attempts: int = 3,
    accept: tuple[str, ...] = ("allow",),
) -> dict:
    """Ask ``model`` for SQL, validate it, and feed MetricGuard's findings back
    until the verdict is acceptable or ``max_attempts`` is reached. ``model`` is
    any callable from prompt text to reply text (an API client, a local model,
    a test double). The guard, not the model, decides each verdict."""
    guard = guard or Guard()
    base = prompt_for(question, guard)
    prompt, attempts = base, []
    result: GuardResult | None = None
    for _ in range(max_attempts):
        reply = model(prompt)
        sql = extract_sql(reply)
        result = guard.validate_metric(sql, question)
        attempts.append({"sql": sql, "verdict": result.verdict, "codes": result.codes})
        if result.verdict in accept:
            break
        prompt = f"{base}\n\nYour previous SQL:\n{sql}\n\n{result.to_llm_feedback()}"
    assert result is not None
    return {
        "question": question,
        "final_sql": result.sql,
        "verdict": result.verdict,
        "metric": result.metric,
        "attempts": attempts,
        "accepted": result.verdict in accept,
        "result": result.to_dict(),
    }
