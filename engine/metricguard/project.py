"""Scan whole dbt or SQL projects: KPIs inside CTEs, cross-file conflicts,
lineage (source -> model -> KPI -> dashboard) and definition history in git.

Real dbt models compute KPIs inside CTEs and end with ``select * from final``,
so every SELECT scope that has an aggregate output is analysed on its own.
"""

import itertools
import logging
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from sqlglot import exp, parse
from sqlglot.errors import SqlglotError

from .agent.sources import render_dbt
from .analyzer import Implementation, analyze
from .catalog import label_key
from .compare import compare

STRONG = {"D1", "D2", "D3", "D4"}
SKIP = {"integration_tests", "dbt_packages", "dbt_modules", "target", "macros", "tests", "analysis", "analyses", "seeds", "snapshots"}
REF = re.compile(r"\{\{-?\s*(ref|source)\s*\(([^)]*)\)\s*-?\}\}")


@dataclass(frozen=True)
class Kpi:
    path: str
    impl: Implementation

    @property
    def label(self) -> str:
        return label_key(self.impl.label)

    @property
    def expression(self) -> str:
        return self.impl.evidence("output")["text"]


def extract(sql: str, dialect: str = "postgres") -> list[Implementation]:
    """Every aggregate KPI output in the file, including ones inside CTEs."""
    logging.getLogger("sqlglot").setLevel(logging.ERROR)
    text = render_dbt(sql)
    try:
        statements = [s for s in parse(text, read=dialect) if s is not None]
    except (SqlglotError, RecursionError):
        return []
    found: list[Implementation] = []
    for statement in statements:
        for select in statement.find_all(exp.Select):
            if not any(p.find(exp.AggFunc) for p in select.expressions):
                continue
            scope = select.copy()
            scope.set("with", None)
            try:
                found.extend(analyze(scope.sql(dialect=dialect, pretty=True), dialect))
            except (ValueError, SqlglotError, RecursionError, KeyError):
                continue
    return found


def files(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in sorted(root.rglob("*.sql"))
        if not SKIP.intersection(p.relative_to(root).parts[:-1])
        and not any(part.startswith(".") for part in p.relative_to(root).parts)
    }


def kpis(sources: dict[str, str]) -> list[Kpi]:
    return [Kpi(path, impl) for path, sql in sources.items() for impl in extract(sql)]


def conflicts(found: list[Kpi], strong_only: bool = True) -> list[dict]:
    """Same KPI name in two files, calculated differently."""
    groups: dict[str, list[Kpi]] = {}
    for k in found:
        groups.setdefault(k.label, []).append(k)
    out = []
    for label, items in sorted(groups.items()):
        for a, b in itertools.combinations(items, 2):
            if a.path == b.path:
                continue
            result = compare(a.impl, b.impl)
            kept = [
                f for f in result["findings"] if not strong_only or f["detector"] in STRONG
            ]
            if kept:
                out.append(
                    {
                        "metric": label,
                        "left": {"path": a.path, "expression": a.expression},
                        "right": {"path": b.path, "expression": b.expression},
                        "findings": [
                            {k: f[k] for k in ("id", "detector", "severity", "reason", "plain")}
                            for f in kept
                        ],
                        "fix": result["fix"],
                        "score": result["score"],
                    }
                )
    return out


def scan(root: Path, strong_only: bool = True) -> dict:
    sources = files(root)
    found = kpis(sources)
    return {
        "sql_files": len(sources),
        "kpis": len(found),
        "kpi_names": len({k.label for k in found}),
        "conflicts": conflicts(found, strong_only),
    }


def _refs(sql: str) -> list[str]:
    out = []
    for kind, args in REF.findall(sql):
        names = re.findall(r"['\"]([^'\"]+)['\"]", args)
        if names:
            out.append(("source:" if kind == "source" else "") + names[-1])
    return out


def lineage(sources: dict[str, str], exposures: list[dict] | None = None) -> dict:
    """Nodes and edges: source tables -> models -> KPIs -> dashboards."""
    models = {Path(p).stem: p for p in sources}
    nodes: dict[str, dict] = {}
    edges: set[tuple[str, str]] = set()

    def node(nid: str, kind: str, label: str, **extra) -> str:
        nodes.setdefault(nid, {"id": nid, "kind": kind, "label": label, **extra})
        return nid

    for path, sql in sources.items():
        model = node("model:" + Path(path).stem, "model", Path(path).stem, path=path)
        for ref in _refs(sql):
            if ref.startswith("source:"):
                edges.add((node(ref, "source", ref.split(":", 1)[1]), model))
            elif ref in models:
                edges.add(("model:" + ref, model))
            else:
                edges.add((node("source:" + ref, "source", ref), model))
        for impl in extract(sql):
            kpi = node(
                "kpi:" + label_key(impl.label),
                "kpi",
                impl.label,
            )
            nodes[kpi].setdefault("definitions", []).append(
                {"model": Path(path).stem, "expression": impl.evidence("output")["text"]}
            )
            edges.add((model, kpi))
    for exposure in exposures or []:
        dash = node("dashboard:" + exposure["name"], "dashboard", exposure.get("label", exposure["name"]), owner=exposure.get("owner", ""))
        for ref in exposure.get("depends_on", []):
            model = "model:" + ref
            if model in nodes:
                edges.add((model, dash))
                for src, dst in list(edges):
                    if src == model and dst.startswith("kpi:"):
                        edges.add((dst, dash))
    for item in (n for n in nodes.values() if n["kind"] == "kpi"):
        exprs = {d["expression"].lower().split(" as ")[0] for d in item["definitions"]}
        item["conflict"] = len(exprs) > 1
    return {
        "nodes": sorted(nodes.values(), key=lambda n: (n["kind"], n["id"])),
        "edges": sorted(edges),
    }


def exposures(root: Path) -> list[dict]:
    """dbt exposures (dashboards) from any *.yml under the project."""
    import yaml

    out = []
    for p in sorted(root.rglob("*.yml")):
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except (yaml.YAMLError, OSError):
            continue
        for item in data.get("exposures", []) if isinstance(data, dict) else []:
            deps = [m for d in item.get("depends_on", []) for m in re.findall(r"ref\(['\"]([^'\"]+)", d)]
            owner = item.get("owner", {})
            out.append(
                {
                    "name": item["name"],
                    "label": item.get("label") or item["name"],
                    "owner": owner.get("name", "") if isinstance(owner, dict) else "",
                    "depends_on": deps,
                }
            )
    return out


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout


def history(root: Path, path: str, limit: int = 200) -> list[dict]:
    """How each KPI defined in one file changed across its git history."""
    log = _git(root, "log", f"-n{limit}", "--follow", "--format=%H%x09%as%x09%s", "--", path)
    commits = [line.split("\t", 2) for line in reversed(log.strip().splitlines()) if line]
    events: list[dict] = []
    previous: dict[str, Implementation] = {}
    for sha, date, subject in commits:
        try:
            sql = _git(root, "show", f"{sha}:{path}")
        except subprocess.CalledProcessError:
            continue
        current = {label_key(i.label): i for i in extract(sql)}
        for label, impl in current.items():
            before = previous.get(label)
            expression = impl.evidence("output")["text"]
            if before is None:
                kind, plain, detail = "added", "", []
            elif before.signature != impl.signature:
                result = compare(before, impl, fix=False)
                kind = "changed"
                detail = [f["detector"] for f in result["findings"]]
                plain = (
                    result["findings"][0]["plain"]
                    if result["findings"]
                    else f"The calculation inside {impl.label.replace('_', ' ')} changed."
                )
            else:
                continue
            events.append(
                {
                    "commit": sha,
                    "date": date,
                    "subject": subject[:140],
                    "metric": label,
                    "change": kind,
                    "before": before.evidence("output")["text"] if before else None,
                    "after": expression,
                    "detectors": detail,
                    "plain": plain,
                }
            )
        for label in previous.keys() - current.keys():
            events.append(
                {
                    "commit": sha,
                    "date": date,
                    "subject": subject[:140],
                    "metric": label,
                    "change": "removed",
                    "before": previous[label].evidence("output")["text"],
                    "after": None,
                    "detectors": [],
                    "plain": "",
                }
            )
        previous = current
    return events
