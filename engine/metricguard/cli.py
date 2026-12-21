import argparse
import json
import sys
from pathlib import Path

from .dictionary import load


def render(value, fmt):
    if fmt == "json":
        return json.dumps(value, indent=2)
    if fmt == "markdown":
        return (
            "# MetricGuard report\n\n```json\n" + json.dumps(value, indent=2) + "\n```"
        )
    if isinstance(value, dict):
        return "\n".join(f"{k}: {v}" for k, v in value.items())
    return "\n\n".join(render(item, "text") for item in value)


def proof_line(fix: dict | None) -> str:
    """One line on whether the suggested fix was proven by execution."""
    from .proof import badge

    if not fix:
        return "Fix: none needed"
    proof = fix.get("proof") or {}
    if badge(proof):
        return "Fix: " + str(badge(proof)) + f" (matches {proof['reference_kind']} on every dataset)"
    if proof.get("status") == "mismatch":
        ce = proof["counterexample"]
        return (
            f"Fix: NOT verified, differs from {proof['reference_kind']} on "
            f"{proof['datasets'] - proof['fixed_matches']} of {proof['datasets']} datasets; "
            f"minimal counterexample: {len(ce['orders'])} order(s) {ce['orders']}"
        )
    return f"Fix: not executed ({proof.get('reason', proof.get('status', 'unknown'))})"


def compare_text(result: dict) -> str:
    lines = [
        f"Metric: {result['metric']}",
        "Verdict: " + ("same definition" if not result["findings"] else f"{len(result['findings'])} difference(s)"),
    ]
    for f in result["findings"]:
        lines.append(f"  {f['code']} [{f['severity']}] {f['plain']}")
    if result.get("fix"):
        lines += ["Suggested SQL:", result["fix"]["sql"]]
    lines.append(proof_line(result.get("fix")))
    if result.get("impact"):
        lines.append(f"Demo impact: {result['impact']}")
    return "\n".join(lines)


def guard_main(args) -> int:
    """Exit 0 for allow (and warn unless --strict), 1 for block."""
    from .catalog import Catalog
    from .guard import Guard

    sql = Path(args.sql[1:]).read_text(encoding="utf-8") if args.sql.startswith("@") else args.sql
    catalog = load(args.dictionary) if args.dictionary else Catalog.read()
    result = Guard(catalog, args.dialect).validate_metric(sql, args.question)
    if args.format == "json":
        print(json.dumps(result.to_dict(), indent=2))
    elif args.format == "feedback":
        print(result.to_llm_feedback())
    else:
        print(f"Verdict: {result.verdict.upper()}" + (f" ({result.metric})" if result.metric else ""))
        for f in result.findings:
            print(f"  {f.code} [{f.severity}] {f.message}")
        if result.suggested_sql:
            print("Suggested SQL:\n" + result.suggested_sql)
    if result.verdict == "block" or (args.strict and result.verdict == "warn"):
        return 1
    return 0


def main(argv=None):
    from . import __version__

    parser = argparse.ArgumentParser(prog="metricguard")
    parser.add_argument("--version", action="version", version=f"metricguard {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    audit_cmd = commands.add_parser("audit")
    audit_cmd.add_argument("path")
    compare_cmd = commands.add_parser("compare")
    compare_cmd.add_argument("left", type=Path)
    compare_cmd.add_argument("right", type=Path)
    compare_cmd.add_argument("--demo-impact", action="store_true")
    validate = (
        commands.add_parser("dict").add_subparsers(required=True).add_parser("validate")
    )
    validate.add_argument("path", type=Path, nargs="?")
    for cmd in (audit_cmd, compare_cmd, validate):
        cmd.add_argument(
            "--format", choices=["text", "json", "markdown"], default="text"
        )
        cmd.add_argument("--dialect", default="postgres")
    commands.add_parser("bench")
    guard_cmd = commands.add_parser(
        "guard", help="Validate LLM-written analytics SQL against the certified dictionary"
    )
    guard_cmd.add_argument("sql", help="The SQL text, or @file.sql")
    guard_cmd.add_argument("--question", help="The natural-language question the SQL answers")
    guard_cmd.add_argument("--dictionary", type=Path, help="Metric dictionary YAML (default: bundled)")
    guard_cmd.add_argument("--format", choices=["text", "json", "feedback"], default="text")
    guard_cmd.add_argument("--dialect", default="postgres")
    guard_cmd.add_argument("--strict", action="store_true", help="Exit 1 on warn as well as block")
    scan_cmd = commands.add_parser("scan", help="Find KPI conflicts across a dbt/SQL project")
    scan_cmd.add_argument("path", type=Path, nargs="?", default=Path("."))
    scan_cmd.add_argument("--all", action="store_true", help="Include grain/null-only differences")
    drift_cmd = commands.add_parser("drift", help="KPI definitions changed since a git ref (for PRs)")
    drift_cmd.add_argument("path", type=Path, nargs="?", default=Path("."))
    drift_cmd.add_argument("--base", default="origin/main")
    lineage_cmd = commands.add_parser("lineage", help="Source -> model -> KPI -> dashboard graph")
    lineage_cmd.add_argument("path", type=Path, nargs="?", default=Path("."))
    history_cmd = commands.add_parser("history", help="How KPIs in one file changed in git")
    history_cmd.add_argument("file", type=Path)
    impact_cmd = commands.add_parser("impact", help="Measure the gap on a read-only warehouse")
    impact_cmd.add_argument("left", type=Path)
    impact_cmd.add_argument("right", type=Path)
    impact_cmd.add_argument("--warehouse", required=True, help="duckdb:///file.db, postgresql://... or bigquery://project")
    for cmd in (scan_cmd, drift_cmd, lineage_cmd, history_cmd, impact_cmd):
        cmd.add_argument(
            "--format", choices=["text", "json", "markdown", "github"], default="text"
        )
        cmd.add_argument("--dialect", default="postgres")
    for cmd in (scan_cmd, drift_cmd):
        cmd.add_argument("--fail-on-conflict", action="store_true", help="Exit 1 when anything is found")
    args = parser.parse_args(argv)
    if args.command == "guard":
        try:
            raise SystemExit(guard_main(args))
        except (ValueError, OSError) as exc:
            parser.exit(2, f"metricguard: {exc}\n")
    if args.command in {"scan", "drift", "lineage", "history", "impact"}:
        try:
            from .project_cli import run

            code = run(args)
        except (ValueError, OSError) as exc:
            parser.exit(2, f"metricguard: {exc}\n")
        raise SystemExit(code)
    try:
        if args.command == "dict":
            result = {"validated": len(load(args.path).metrics)}
        elif args.command == "audit":
            from .compare import audit

            sql = (
                sys.stdin.read()
                if args.path == "-"
                else Path(args.path).read_text(encoding="utf-8")
            )
            result = audit([sql], args.dialect)
        elif args.command == "compare":
            from .analyzer import analyze
            from .compare import compare

            a, b = [f.read_text(encoding="utf-8") for f in (args.left, args.right)]
            left, right = analyze(a, args.dialect), analyze(b, args.dialect)
            if len(left) != 1 or len(right) != 1:
                raise ValueError("Compare requires exactly one metric per file")
            result = compare(left[0], right[0])
            if args.demo_impact:
                from .impact import demo, impact

                with demo() as db:
                    result["impact"] = impact(db, a, b)
        else:
            import runpy

            try:
                runpy.run_module("bench.run_benchmark", run_name="__main__")
            except ImportError:
                parser.exit(2, "metricguard: the benchmark runs from a source checkout (make benchmark)\n")
            return
        if args.command == "compare" and args.format == "text":
            print(compare_text(result))
        else:
            print(render(result, args.format))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"metricguard: {exc}\n")


if __name__ == "__main__":
    main()
