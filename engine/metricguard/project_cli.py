"""CLI commands for whole projects: scan, drift (PR check), lineage, history, impact.

``--format github`` prints workflow annotations (they appear on the pull
request's changed lines) and writes a Markdown summary to GITHUB_STEP_SUMMARY.
"""

import json
import os
import subprocess
from pathlib import Path

from . import project


def _annotate(level: str, path: str, title: str, message: str) -> str:
    clean = message.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    return f"::{level} file={path},title={title}::{clean}"


def _summary(markdown: str) -> None:
    target = os.getenv("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(markdown + "\n")


def _conflict_lines(conflicts: list[dict], fmt: str, prefix: str = "") -> list[str]:
    lines = []
    for c in conflicts:
        plain = " ".join(f["plain"] for f in c["findings"])
        if fmt == "github":
            lines.append(
                _annotate(
                    "warning",
                    prefix + c["right"]["path"],
                    f"MetricGuard: '{c['metric']}' is defined differently",
                    f"{plain}\nOther definition: {c['left']['path']}: {c['left']['expression']}"
                    + (f"\nSuggested SQL:\n{c['fix']['sql']}" if c.get("fix") else ""),
                )
            )
        else:
            codes = " ".join(f.get("code", f["detector"]) for f in c["findings"])
            tag = (
                f" [MG-P parallel implementation: {c['parallel_reason']}]"
                if c.get("classification") == "parallel_implementation"
                else ""
            )
            lines.append(
                f"- {c['metric']}: {c['left']['path']} vs {c['right']['path']} ({codes}){tag}\n  {plain}"
            )
    return lines


def _markdown(title: str, conflicts: list[dict]) -> str:
    if not conflicts:
        return f"### {title}\n\nNo KPI definition conflicts found. ✅"
    rows = "\n".join(
        f"| {c['metric']} | `{c['left']['path']}` | `{c['right']['path']}` | "
        + " ".join(f["plain"] for f in c["findings"]).replace("|", "\\|")
        + " |"
        for c in conflicts
    )
    return (
        f"### {title}\n\n{len(conflicts)} KPI definition conflict(s).\n\n"
        "| KPI | Definition A | Definition B | What differs |\n|---|---|---|---|\n" + rows
    )


def scan(args) -> int:
    result = project.scan(args.path, strong_only=not args.all)
    conflicts = result["conflicts"]
    if args.format == "json":
        print(json.dumps(result, indent=2))
    elif args.format in {"markdown", "github"}:
        md = _markdown("MetricGuard scan", conflicts)
        if args.format == "github":
            print("\n".join(_conflict_lines(conflicts, "github")))
            _summary(md)
        else:
            print(md)
    else:
        print(
            f"{result['sql_files']} SQL files, {result['kpis']} KPI outputs, "
            f"{result['conflicting_pairs']} conflicting pair(s) in {result['conflicting_kpis']} KPI(s), "
            f"{result['parallel_pairs']} parallel-implementation pair(s) (MG-P)"
        )
        print("\n".join(_conflict_lines(conflicts, "text")))
    return 1 if result["conflicting_pairs"] and args.fail_on_conflict else 0


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout


def drift(args) -> int:
    """KPIs whose definition changed versus --base, plus conflicts the change creates."""
    root = Path(_git(args.path, "rev-parse", "--show-toplevel").strip())
    scope = args.path.resolve().relative_to(root).as_posix()
    scope = "" if scope == "." else scope + "/"
    changed = [
        p
        for p in _git(root, "diff", "--name-only", f"{args.base}...HEAD").splitlines()
        if p.endswith(".sql") and p.startswith(scope)
    ]
    changes = []
    for path in changed:
        try:
            before = project.extract(_git(root, "show", f"{args.base}:{path}"))
        except subprocess.CalledProcessError:
            before = []
        file = root / path
        after = project.extract(file.read_text(encoding="utf-8")) if file.exists() else []
        old = {project.label_key(i.label): i for i in before}
        for impl in after:
            prior = old.get(project.label_key(impl.label))
            if prior is None:
                changes.append({"path": path, "metric": impl.label, "change": "added", "plain": "New KPI definition.", "after": impl.evidence("output")["text"]})
            elif prior.signature != impl.signature:
                result = project.compare(prior, impl, fix=False)
                plain = " ".join(f["plain"] for f in result["findings"]) or "The calculation changed."
                changes.append({"path": path, "metric": impl.label, "change": "changed", "plain": plain, "before": prior.evidence("output")["text"], "after": impl.evidence("output")["text"]})
    conflicts = [
        c
        for c in project.scan(args.path)["conflicts"]
        if scope + c["right"]["path"] in changed or scope + c["left"]["path"] in changed
    ]
    if args.format == "json":
        print(json.dumps({"changed_files": changed, "changes": changes, "conflicts": conflicts}, indent=2))
    else:
        md = "### MetricGuard: KPI drift in this pull request\n\n"
        md += (
            "\n".join(f"- **{c['metric']}** ({c['change']}) in `{c['path']}`: {c['plain']}" for c in changes)
            or "No KPI definitions changed."
        )
        md += "\n\n" + _markdown("Conflicts with other definitions", conflicts)
        if args.format == "github":
            for c in changes:
                if c["change"] == "changed":
                    print(_annotate("notice", c["path"], f"KPI '{c['metric']}' changed", f"{c['plain']}\nBefore: {c['before']}\nAfter: {c['after']}"))
            print("\n".join(_conflict_lines(conflicts, "github", scope)))
            _summary(md)
        else:
            print(md)
    return 1 if conflicts and args.fail_on_conflict else 0


def lineage(args) -> int:
    sources = project.files(args.path)
    graph = project.lineage(sources, project.exposures(args.path))
    if args.format == "json":
        print(json.dumps(graph, indent=2))
        return 0
    names = {n["id"]: n for n in graph["nodes"]}
    for kpi in (n for n in graph["nodes"] if n["kind"] == "kpi"):
        flag = "  [conflict]" if kpi.get("conflict") else ""
        print(f"{kpi['label']}{flag}")
        for d in kpi["definitions"]:
            ups = [names[a]["label"] for a, b in graph["edges"] if b == "model:" + d["model"]]
            downs = [names[b]["label"] for a, b in graph["edges"] if a == "model:" + d["model"] and b.startswith("dashboard:")]
            print(f"  {', '.join(ups) or '?'} -> {d['model']} -> {', '.join(downs) or '(no dashboard)'}")
            print(f"      {d['expression']}")
    return 0


def history(args) -> int:
    root = Path(_git(args.file.parent, "rev-parse", "--show-toplevel").strip())
    path = args.file.resolve().relative_to(root).as_posix()
    events = project.history(root, path)
    if args.format == "json":
        print(json.dumps(events, indent=2))
        return 0
    for e in events:
        print(f"{e['date']} {e['commit'][:7]} {e['change']:8} {e['metric']}: {e['subject']}")
        if e["change"] == "changed":
            print(f"    - {e['before']}\n    + {e['after']}\n    {e['plain']}")
    return 0


def impact(args) -> int:
    from .warehouse import measure

    result = measure(
        args.warehouse,
        args.left.read_text(encoding="utf-8"),
        args.right.read_text(encoding="utf-8"),
        args.dialect,
    )
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        pct = result["percentage_difference"]
        print(
            f"{result['source']}: left={result['left']} right={result['right']} "
            f"difference={result['difference']}"
            + (f" ({pct:+.2f}%)" if pct is not None else "")
        )
    return 0


def run(args) -> int:
    return {"scan": scan, "drift": drift, "lineage": lineage, "history": history, "impact": impact}[args.command](args)
