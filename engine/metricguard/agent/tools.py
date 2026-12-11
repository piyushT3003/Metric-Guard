"""Deterministic tools the agent can call. Every verdict comes from the engine."""

import difflib
import hashlib
import itertools
import threading
from dataclasses import dataclass
from decimal import Decimal

from sqlglot.errors import SqlglotError

from ..analyzer import Implementation, analyze
from ..catalog import Catalog, Matching, label_key
from ..compare import compare
from .sources import Project, render_dbt

DIALECT = "postgres"
ROW_COLUMNS = (
    "order_id",
    "customer_id",
    "gross_amount",
    "discount_amount",
    "refund_amount",
    "is_test",
)
SANDBOX_TABLES = {"orders", "line_items", "customers", "sessions", "campaigns"}


@dataclass(frozen=True)
class Located:
    ref: str
    path: str
    group: str
    certified: bool
    impl: Implementation


def _catalog(definition: dict | None = None) -> Matching:
    return Catalog.read({"metrics": [definition]}) if definition else Catalog.read()


def _parse(sql: str) -> list[Implementation]:
    try:
        return analyze(render_dbt(sql), DIALECT)
    except (ValueError, SqlglotError, RecursionError) as exc:
        raise ValueError(str(exc)[:200]) from exc


def locate(project: Project) -> tuple[list[Located], list[dict]]:
    catalog = _catalog()
    found, skipped = [], []
    for path, text in sorted(project.files.items()):
        try:
            impls = _parse(text)
        except ValueError as exc:
            skipped.append({"path": path, "reason": str(exc)})
            continue
        for impl in impls:
            metric = catalog.match(impl.label)
            group = metric.name if metric else label_key(impl.label)
            certified = bool(metric and metric.status == "certified")
            found.append(Located(f"{path}::{impl.label}", path, group, certified, impl))
    return found, skipped


def _reference(group: str) -> Implementation | None:
    metric = _catalog().match(group)
    if metric is None or metric.status != "certified":
        return None
    return analyze(metric.canonical_sql(), DIALECT)[0]


def _comparison(left_ref: str, right_ref: str, result: dict) -> dict:
    return {
        "left_ref": left_ref,
        "right_ref": right_ref,
        **{k: result[k] for k in ("metric", "left_sql", "right_sql", "score")},
        "equivalent_signature": result["equivalent_signature"],
        "findings": result["findings"],
    }


def _group_comparisons(items: list[Located]) -> list[dict]:
    out = [
        _comparison(a.ref, b.ref, compare(a.impl, b.impl))
        for a, b in itertools.combinations(items, 2)
    ]
    reference = _reference(items[0].group) if items else None
    if reference is not None:
        out.extend(
            _comparison("certified", item.ref, compare(reference, item.impl, True))
            for item in items
        )
    return out


def scan_project(project: Project) -> dict:
    found, skipped = locate(project)
    groups: dict[str, list[Located]] = {}
    for item in found:
        groups.setdefault(item.group, []).append(item)
    metrics = []
    for name, items in sorted(groups.items()):
        pairs = _group_comparisons(items)
        against_reference = [p for p in pairs if p["left_ref"] == "certified"]
        drifting = sorted(
            {
                ref
                for p in (against_reference or pairs)
                if p["findings"]
                for ref in (p["left_ref"], p["right_ref"])
                if ref != "certified"
            }
        )
        metrics.append(
            {
                "metric": name,
                "certified": items[0].certified,
                "implementations": [
                    {"ref": i.ref, "expression": i.impl.evidence("output")["text"]}
                    for i in items
                ],
                "conflicting_pairs": sum(1 for p in pairs if p["findings"]),
                "drifting_refs": drifting,
            }
        )
    return {
        "project": project.name,
        "sql_files": len(project.files),
        "truncated": project.truncated,
        "notes": project.notes,
        "kpi_outputs": len(found),
        "skipped": skipped[:12],
        "skipped_count": len(skipped),
        "metrics": metrics,
    }


def _find(project: Project, ref: str) -> Located:
    found, _ = locate(project)
    for item in found:
        if item.ref == ref:
            return item
    raise ValueError(f"Unknown implementation ref: {ref}")


def audit_metric(project: Project, metric: str) -> dict:
    found, _ = locate(project)
    key = label_key(metric)
    items = [i for i in found if label_key(i.group) == key]
    if not items:
        raise ValueError(f"No implementations of {metric} were found")
    pairs = _group_comparisons(items)
    reference = _reference(items[0].group)
    return {
        "metric": items[0].group,
        "certified_sql": reference.sql if reference else None,
        "comparisons": [
            p for p in pairs if p["findings"] or not p["equivalent_signature"]
        ],
        "consistent_pairs": sum(
            1 for p in pairs if not p["findings"] and p["equivalent_signature"]
        ),
    }


def _sql_for(project: Project, ref: str, metric_hint: str | None = None) -> str:
    if ref == "certified":
        reference = _reference(metric_hint or "")
        if reference is None:
            raise ValueError("No certified definition for this metric")
        return reference.sql
    item = _find(project, ref)
    return render_dbt(project.files[item.path])


class _Sandbox:
    """Seeded DuckDB tables plus a scratch schema that holds a subset of orders."""

    def __init__(self, db):
        self.db = db
        db.execute("CREATE SCHEMA scratch")

    def value(self, sql: str, schema: str) -> float | None:
        self.db.execute(f"SET schema = '{schema}'")
        statements = self.db.extract_statements(sql)
        if len(statements) != 1 or statements[0].type.name != "SELECT":
            raise ValueError("Counterexamples require one read-only SELECT")
        timer = threading.Timer(4.0, self.db.interrupt)
        timer.start()
        try:
            rows = self.db.execute(statements[0]).fetchmany(2)
        finally:
            timer.cancel()
        if len(rows) != 1 or len(rows[0]) != 1:
            raise ValueError("Counterexamples require a single scalar output")
        val = rows[0][0]
        if val is not None and not isinstance(val, (int, float, Decimal)):
            raise ValueError("Counterexamples require numeric outputs")
        return None if val is None else round(float(val), 6)

    def subset(self, order_ids: tuple[int, ...]) -> None:
        ids = ",".join(map(str, order_ids))
        db = self.db
        db.execute("SET schema = 'main'")
        for table in ("orders", "line_items", "sessions", "campaigns", "customers"):
            db.execute(f"DROP TABLE IF EXISTS scratch.{table}")
        db.execute(
            f"CREATE TABLE scratch.orders AS SELECT * FROM orders WHERE order_id IN ({ids})"
        )
        db.execute(
            f"CREATE TABLE scratch.line_items AS SELECT * FROM line_items WHERE order_id IN ({ids})"
        )
        db.execute(
            f"CREATE TABLE scratch.sessions AS SELECT * FROM sessions WHERE session_id IN ({ids})"
        )
        db.execute(
            f"CREATE TABLE scratch.campaigns AS SELECT * FROM campaigns WHERE campaign_id IN ({ids})"
        )
        db.execute(
            "CREATE TABLE scratch.customers AS SELECT customer_id, MIN(order_date) signup_date,"
            " (COUNT(*)>1)::INT repeat_buyer FROM scratch.orders GROUP BY customer_id"
        )

    def rows(self, order_ids: tuple[int, ...]) -> list[dict]:
        self.db.execute("SET schema = 'main'")
        ids = ",".join(map(str, order_ids))
        cur = self.db.execute(
            f"SELECT {','.join(ROW_COLUMNS)} FROM orders WHERE order_id IN ({ids}) ORDER BY order_id"
        )
        return [dict(zip(ROW_COLUMNS, row)) for row in cur.fetchall()]


def _differs(a: float | None, b: float | None) -> bool:
    return a != b and not (a is not None and b is not None and abs(a - b) < 1e-9)


def counterexample(
    project: Project, left_ref: str, right_ref: str, metric: str | None = None
) -> dict:
    """Search the seeded sandbox for the smallest set of orders on which two definitions disagree."""
    hint = metric or next(
        (_find(project, r).group for r in (left_ref, right_ref) if r != "certified"),
        None,
    )
    left, right = _sql_for(project, left_ref, hint), _sql_for(project, right_ref, hint)
    tables: set[str] = set()
    for sql in (left, right):
        for impl in analyze(sql, DIALECT):
            tables.update(t.split(".")[-1].split(" ")[0] for t in impl.signature.tables)
    unknown = sorted(tables - SANDBOX_TABLES)
    if unknown:
        return {
            "available": False,
            "reason": "These tables are not in the seeded sandbox schema: "
            + ", ".join(unknown),
        }
    from ..impact import demo

    with demo() as db:
        box = _Sandbox(db)
        full = (box.value(left, "main"), box.value(right, "main"))
        candidates = list(range(1, 25))
        for size in (1, 2):
            for combo in itertools.combinations(candidates, size):
                box.subset(combo)
                pair = (box.value(left, "scratch"), box.value(right, "scratch"))
                if _differs(*pair):
                    return {
                        "available": True,
                        "left_ref": left_ref,
                        "right_ref": right_ref,
                        "rows": box.rows(combo),
                        "left_value": pair[0],
                        "right_value": pair[1],
                        "full_sandbox": {
                            "left_value": full[0],
                            "right_value": full[1],
                            "orders": 160,
                        },
                    }
        return {
            "available": True,
            "left_ref": left_ref,
            "right_ref": right_ref,
            "rows": [],
            "full_sandbox": {
                "left_value": full[0],
                "right_value": full[1],
                "orders": 160,
            },
            "note": "No disagreement found on one or two seeded orders",
        }


def verify_fix(metric: str, sql: str, definition: dict | None = None) -> dict:
    """Re-run the engine on proposed SQL against the certified (or proposed) definition."""
    catalog = _catalog(definition)
    entry = catalog.match(metric)
    if entry is None:
        raise ValueError(f"No definition matches {metric}; supply one to certify")
    reference = analyze(entry.canonical_sql(), DIALECT)[0]
    impls = [i for i in _parse(sql) if catalog.match(i.label) is entry]
    if len(impls) != 1:
        return {
            "passed": False,
            "metric": entry.name,
            "reason": f"Expected exactly one output named {entry.name} or an alias, found {len(impls)}",
        }
    result = compare(reference, impls[0], certified=True)
    return {
        "passed": not result["findings"],
        "metric": entry.name,
        "certified_sql": reference.sql,
        "comparison": _comparison("certified", "proposed", result),
        "used_proposed_definition": definition is not None,
    }


def check_changes(project: Project, changes: list[dict]) -> list[dict]:
    """Validate proposed file edits before anything is written anywhere."""
    if not 1 <= len(changes) <= 10:
        raise ValueError("Propose between one and ten file changes")
    catalog = _catalog()
    checked = []
    for change in changes:
        path, content = change.get("path"), change.get("content")
        if (
            not isinstance(path, str)
            or path not in project.files
            or not path.endswith(".sql")
        ):
            raise ValueError(
                f"Changes must edit an existing .sql file in the project: {path}"
            )
        if not isinstance(content, str) or not 0 < len(content) <= 64_000:
            raise ValueError(f"Empty or oversized content for {path}")
        for impl in _parse(content):
            entry = catalog.match(impl.label)
            if entry is not None and entry.status == "certified":
                reference = analyze(entry.canonical_sql(), DIALECT)[0]
                findings = compare(reference, impl, certified=True)["findings"]
                if findings:
                    raise ValueError(
                        f"{path} still drifts from certified {entry.name}: {findings[0]['reason']}"
                    )
        diff = "".join(
            difflib.unified_diff(
                project.files[path].splitlines(keepends=True),
                content.splitlines(keepends=True),
                "a/" + path,
                "b/" + path,
            )
        )
        checked.append({"path": path, "content": content, "diff": diff})
    return checked


def branch_name(changes: list[dict]) -> str:
    digest = hashlib.sha256(repr([(c["path"], c["content"]) for c in changes]).encode())
    return "metricguard/fix-" + digest.hexdigest()[:10]
