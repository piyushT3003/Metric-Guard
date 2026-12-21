# Blind set: submit query pairs without seeing the rules

The blind set measures MetricGuard on SQL that its authors never saw. It is
empty until outside contributors add pairs; the benchmark page then shows
**"Blind set: not provided yet"**. Nothing in this folder is ever generated.

## How to contribute

1. **Do not read the detector code** (`engine/metricguard/detectors/`), and do
   not run MetricGuard on your pairs before submitting. Label from the
   definitions below only.
2. Write pairs of SQL queries that compute **the same named KPI** (same output
   alias), each a single `SELECT` with one aggregate output. Any schema, any
   business domain. Real (anonymised) queries are best.
3. Label every pair with the drift categories that apply. An empty list means
   the two queries return the same value on every valid database state.
4. Save them as one JSON object per line in `bench/blind/<your-name>.jsonl`
   and open a pull request. One file per contributor; ids must be unique.

## Schema (one JSON object per line)

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique string, e.g. `"alice-007"` |
| `left` | yes | First SQL query |
| `right` | yes | Second SQL query, same KPI alias |
| `labels` | yes | List drawn from `D1`..`D8` below; `[]` for equivalent pairs |
| `dialect` | no | `postgres` (default), `bigquery`, `snowflake`, `duckdb` or `mysql` |
| `family` | no | Your own short name for the kind of rewrite or drift |
| `schema_note` | no | Constraints the label relies on (e.g. "id is a primary key") |
| `source` | no | Where the pattern came from (no confidential data) |

```json
{"id": "alice-001", "left": "SELECT SUM(amount) AS revenue FROM payments WHERE state = 'settled'", "right": "SELECT SUM(amount) AS revenue FROM payments", "labels": ["D2"], "dialect": "postgres", "family": "dropped settlement filter"}
```

## Drift categories (label definitions)

| Label | Meaning |
| --- | --- |
| D1 | Revenue components differ: discounts, refunds, tax, shipping, net vs gross |
| D2 | Row filters differ (WHERE / HAVING / QUALIFY keep different rows) |
| D3 | Aggregation differs (SUM vs AVG, COUNT vs COUNT DISTINCT, ...) |
| D4 | Fan-out: a join repeats parent rows before aggregation |
| D5 | Grain: different GROUP BY keys or a source table at another grain |
| D6 | Time: different date field, interval or window |
| D7 | Null handling, currency or unit conversion differs |
| D8 | Differs from the certified dictionary definition (only for dictionary metrics) |

`make benchmark` validates every file, scores it with the same entry point as
the other splits and reports the result next to them.
