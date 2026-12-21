"""Build the "unseen-families" held-out split without importing the auditor.

Every transformation family and the whole schema here are absent from the
train/dev/test corpus in bench/corpus/pairs.jsonl (e-commerce orders with the
families alias, cte, conditional, join_order, format and one planted drift per
D1 to D8). This split uses a SaaS billing schema (invoices, invoice_lines,
accounts, subscriptions, monthly_billing) and new rewrites and drifts.

Labels are assigned by construction from the drift taxonomy in docs/RULES.md,
before the engine is run, and the file is frozen by checksum like the main
corpus. Changing a label after seeing a score is not allowed: regenerate only
with a new seed and say so in docs/DECISIONS.md.

    python -m bench.unseen     # writes bench/corpus/unseen.jsonl and unseen.sha256.txt
"""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INSTANCES = 6

# Families whose two queries return the same value on every database state that
# respects the schema notes below (label: no drift).
EQUIVALENT = [
    "between",
    "in_or",
    "not_negation",
    "bool_negation",
    "count_star_one",
    "pk_distinct",
    "date_cast",
    "commuted_comparison",
]
# Families with planted drift and their taxonomy labels.
DRIFT = {
    "tax_inclusive": ["D1"],
    "gross_net_swap": ["D1"],
    "status_set": ["D2"],
    "threshold_operator": ["D2"],
    "distinct_accounts": ["D3"],
    "left_join_count_fanout": ["D4"],
    "pre_aggregated_source": ["D5"],
    "fiscal_calendar": ["D2", "D6"],
    "fx_conversion": ["D7"],
    "nullif_division": ["D7"],
}
SCHEMA_NOTES = {
    "pk_distinct": "invoices.invoice_id is the primary key (unique, never NULL).",
    "bool_negation": "invoices.is_internal is BOOLEAN.",
}


def pair(family: str, i: int) -> dict:
    k = 50 * (i + 1)
    day = f"2025-0{i % 9 + 1}-1{i % 9}"
    base = "SELECT SUM(amount) AS billed_amount FROM invoices"
    labels: list[str] = DRIFT.get(family, [])
    if family == "between":
        a = f"{base} WHERE issued_at BETWEEN DATE '{day}' AND DATE '2025-12-31'"
        b = f"{base} WHERE issued_at >= DATE '{day}' AND issued_at <= DATE '2025-12-31'"
    elif family == "in_or":
        a = f"{base} WHERE status IN ('paid', 'open') AND amount > {k}"
        b = f"{base} WHERE (status = 'paid' OR status = 'open') AND amount > {k}"
    elif family == "not_negation":
        a = f"{base} WHERE NOT (amount < {k})"
        b = f"{base} WHERE amount >= {k}"
    elif family == "bool_negation":
        a = f"{base} WHERE is_internal = FALSE AND amount > {k}"
        b = f"{base} WHERE NOT is_internal AND amount > {k}"
    elif family == "count_star_one":
        a = f"SELECT COUNT(*) AS invoice_count FROM invoices WHERE amount > {k}"
        b = f"SELECT COUNT(1) AS invoice_count FROM invoices WHERE amount > {k}"
    elif family == "pk_distinct":
        a = f"SELECT COUNT(DISTINCT invoice_id) AS invoice_count FROM invoices WHERE amount > {k}"
        b = f"SELECT COUNT(invoice_id) AS invoice_count FROM invoices WHERE amount > {k}"
    elif family == "date_cast":
        a = f"{base} WHERE issued_at >= DATE '{day}'"
        b = f"{base} WHERE issued_at >= CAST('{day}' AS DATE)"
    elif family == "commuted_comparison":
        a = f"{base} WHERE amount > {k}"
        b = f"{base} WHERE {k} < amount"
    elif family == "tax_inclusive":
        a = f"{base} WHERE amount > {k}"
        b = f"SELECT SUM(amount + tax_amount) AS billed_amount FROM invoices WHERE amount > {k}"
    elif family == "gross_net_swap":
        a = f"SELECT SUM(gross_total) AS billed_amount FROM invoices WHERE amount > {k}"
        b = f"SELECT SUM(net_total) AS billed_amount FROM invoices WHERE amount > {k}"
    elif family == "status_set":
        a = f"{base} WHERE status IN ('paid') AND amount > {k}"
        b = f"{base} WHERE status IN ('paid', 'open') AND amount > {k}"
    elif family == "threshold_operator":
        a = f"{base} WHERE amount > {k}"
        b = f"{base} WHERE amount >= {k}"
    elif family == "distinct_accounts":
        a = f"SELECT COUNT(DISTINCT account_id) AS paying_accounts FROM invoices WHERE amount > {k}"
        b = f"SELECT COUNT(account_id) AS paying_accounts FROM invoices WHERE amount > {k}"
    elif family == "left_join_count_fanout":
        a = f"SELECT COUNT(accounts.account_id) AS account_total FROM accounts WHERE accounts.seats > {i}"
        b = (
            "SELECT COUNT(accounts.account_id) AS account_total FROM accounts "
            "LEFT JOIN subscriptions ON accounts.account_id = subscriptions.account_id "
            f"WHERE accounts.seats > {i}"
        )
    elif family == "pre_aggregated_source":
        a = f"SELECT SUM(amount) AS billed_amount FROM invoices WHERE issued_at >= DATE '{day}'"
        b = f"SELECT SUM(amount) AS billed_amount FROM monthly_billing WHERE issued_at >= DATE '{day}'"
    elif family == "fiscal_calendar":
        a = f"{base} WHERE issued_at >= DATE '202{i % 4}-01-01'"
        b = f"{base} WHERE fiscal_year >= 202{i % 4}"
    elif family == "fx_conversion":
        a = f"{base} WHERE amount > {k}"
        b = f"SELECT SUM(amount * fx_rate) AS billed_amount FROM invoices WHERE amount > {k}"
    elif family == "nullif_division":
        a = (
            "SELECT SUM(amount) / NULLIF(COUNT(invoice_id), 0) AS avg_invoice "
            f"FROM invoices WHERE amount > {k}"
        )
        b = f"SELECT SUM(amount) / COUNT(invoice_id) AS avg_invoice FROM invoices WHERE amount > {k}"
    else:
        raise ValueError(family)
    return {
        "id": f"unseen-{family}-{i:02d}",
        "family": family,
        "schema": "saas_billing",
        "left": a,
        "right": b,
        "labels": labels,
        "schema_note": SCHEMA_NOTES.get(family),
        "split": "unseen",
    }


def generate() -> list[dict]:
    return [pair(f, i) for f in [*EQUIVALENT, *DRIFT] for i in range(INSTANCES)]


def main() -> None:
    folder = ROOT / "corpus"
    payload = "".join(json.dumps(row, sort_keys=True) + "\n" for row in generate())
    path = folder / "unseen.jsonl"
    if path.exists() and path.read_text() != payload:
        raise SystemExit("Refusing to replace different frozen unseen labels")
    path.write_text(payload)
    (folder / "unseen.sha256.txt").write_text(hashlib.sha256(payload.encode()).hexdigest() + "\n")
    print("Frozen unseen-families split:", len(generate()), "pairs")


if __name__ == "__main__":
    main()
