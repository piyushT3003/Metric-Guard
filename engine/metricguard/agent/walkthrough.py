"""Build the scripted walkthrough shown when live runs are off.

The narration is scripted, but every tool output is produced here by the real
engine on the bundled sample project, and CI fails if the checked-in file drifts.
Run: python -m metricguard.agent.walkthrough
"""

import json
import re
from pathlib import Path

from . import loop
from .sources import SAMPLE, load

OUT = Path(__file__).resolve().parents[3] / "web" / "app" / "agent-walkthrough.json"
GOAL = (
    "Audit every KPI in this project, prove each conflict with a counterexample, "
    "fix what drifts from the certified dictionary and open one pull request."
)


def _fixed(path: str, old: str, new: str) -> dict:
    text = load(SAMPLE).files[path]
    assert old in text, (path, old)
    return {"path": path, "content": text.replace(old, new)}


def build() -> dict:
    counter = 0
    events: list[dict] = []

    def say(text: str) -> None:
        events.append({"kind": "say", "text": text})

    def think(text: str) -> None:
        events.append({"kind": "thinking", "text": text})

    def call(name: str, args: dict, into: list[dict] | None = None) -> dict:
        nonlocal counter
        counter += 1
        target = events if into is None else into
        tool_id = f"toolu_walkthrough_{counter:02d}"
        target.append({"kind": "tool", "id": tool_id, "name": name, "input": args})
        output = loop.run_tool(SAMPLE, name, args)
        target.append(
            {
                "kind": "result",
                "id": tool_id,
                "name": name,
                "output": output,
                "error": False,
            }
        )
        return output

    think(
        "Start with a full scan so every KPI output is grouped by metric before judging anything."
    )
    scan = call("scan_project", {})
    drifting = {m["metric"]: m for m in scan["metrics"] if m["drifting_refs"]}
    say(
        f"I found {scan['kpi_outputs']} KPI outputs across {scan['sql_files']} SQL files. "
        f"{len(drifting)} metrics have implementations that drift from the certified dictionary: "
        + " and ".join(drifting)
        + ". AOV matches its certified definition."
    )
    call("audit_metric", {"metric": "Gross Revenue"})
    say(
        "Gross Revenue has three different calculations. The executive tile subtracts discounts, "
        "marketing forgot to exclude test orders, and operations joins line items, which repeats each order."
    )
    rev = "models/marts/exec/exec_gross_revenue.sql::gross_revenue"
    mkt = "models/marts/marketing/mkt_total_revenue.sql::total_revenue"
    ops = "models/marts/ops/ops_gross_revenue.sql::gross_revenue"
    for ref in (rev, mkt, ops):
        call(
            "counterexample",
            {"left_ref": "certified", "right_ref": ref, "metric": "Gross Revenue"},
        )
    say(
        "Each conflict now has a concrete counterexample. One order is enough to move the executive and "
        "operations numbers, and a single test order inflates the marketing total."
    )
    call("audit_metric", {"metric": "Active Customers"})
    call(
        "counterexample",
        {
            "left_ref": "models/marts/finance/fct_active_customers.sql::active_customers",
            "right_ref": "models/marts/growth/growth_active_customers.sql::active_customers",
        },
    )
    say(
        "The growth team counts orders instead of distinct customers, so a customer with two orders counts twice."
    )

    fixes = [
        _fixed(
            rev.split("::")[0],
            "sum(gross_amount - discount_amount)",
            "sum(gross_amount)",
        ),
        _fixed(
            mkt.split("::")[0],
            "from {{ ref('orders') }}\n",
            "from {{ ref('orders') }}\nwhere is_test = 0\n",
        ),
        _fixed(
            ops.split("::")[0],
            "select sum(orders.gross_amount) as gross_revenue\nfrom {{ ref('orders') }} as orders\n"
            "join {{ ref('line_items') }} as line_items\n  on orders.order_id = line_items.order_id\n"
            "where orders.is_test = 0",
            "select sum(gross_amount) as gross_revenue\nfrom {{ ref('orders') }}\nwhere is_test = 0",
        ),
        _fixed(
            "models/marts/growth/growth_active_customers.sql",
            "count(customer_id)",
            "count(distinct customer_id)",
        ),
    ]
    think(
        "Draft the smallest edit for each file, then let the engine check every one before proposing it."
    )
    for fix, metric in zip(
        fixes, ["Gross Revenue", "Gross Revenue", "Gross Revenue", "Active Customers"]
    ):
        result = call("verify_fix", {"metric": metric, "sql": fix["content"]})
        assert result["passed"], fix["path"]
    say(
        "All four fixes pass verification against the certified dictionary. Opening one pull request for review."
    )

    pr_args = {
        "title": "Align revenue and customer KPIs with the certified dictionary",
        "body": "MetricGuard found four KPI models that drift from the certified dictionary. "
        "Each change below was re-checked by the engine and has a counterexample in the audit.",
        "changes": fixes,
    }
    counter += 1
    pr_id = f"toolu_walkthrough_{counter:02d}"
    events.append(
        {"kind": "tool", "id": pr_id, "name": "open_pull_request", "input": pr_args}
    )
    events.append(
        {
            "kind": "approval",
            "id": pr_id,
            "name": "open_pull_request",
            "input": pr_args,
            "preview": {
                **loop.preview(SAMPLE, pr_args),
                "target": "patch download (walkthrough)",
            },
        }
    )
    approved_output = loop.run_tool(SAMPLE, "open_pull_request", pr_args)
    approved_output["reason"] = (
        "This walkthrough does not write to GitHub, so the verified patch is returned instead"
    )
    summary = (
        "Summary: I checked 7 KPI outputs in 8 SQL files. Gross Revenue had three drifting versions "
        "(discounts subtracted, test orders included, and a fan-out join that doubled every order) and "
        "Active Customers was counted per order in the growth model. Each conflict has a counterexample "
        "from the seeded sandbox. All four fixes pass the engine's check against the certified dictionary."
    )
    return {
        "kind": "scripted",
        "source": SAMPLE,
        "goal": GOAL,
        "events": events,
        "after_approve": [
            {
                "kind": "result",
                "id": pr_id,
                "name": "open_pull_request",
                "output": approved_output,
                "error": False,
            },
            {"kind": "say", "text": summary + " The patch is ready to apply."},
            {"kind": "done", "reason": "complete"},
        ],
        "after_decline": [
            {
                "kind": "result",
                "id": pr_id,
                "name": "open_pull_request",
                "output": {"declined": True},
                "error": False,
            },
            {
                "kind": "say",
                "text": summary
                + " You declined the pull request, so nothing was changed.",
            },
            {"kind": "done", "reason": "complete"},
        ],
    }


def main() -> None:
    text = json.dumps(build(), indent=1, sort_keys=True) + "\n"
    OUT.write_text(re.sub(r"[ \t]+\n", "\n", text), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
