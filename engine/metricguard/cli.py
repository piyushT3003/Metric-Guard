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


def main(argv=None):
    parser = argparse.ArgumentParser(prog="metricguard")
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

            runpy.run_module("bench.run_benchmark", run_name="__main__")
            return
        print(render(result, args.format))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"metricguard: {exc}\n")


if __name__ == "__main__":
    main()
