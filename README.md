# MetricGuard

[![CI](https://github.com/piyushT3003/Metric-Guard/actions/workflows/ci.yml/badge.svg)](https://github.com/piyushT3003/Metric-Guard/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/badges/tests.json)](engine/tests)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/badges/coverage.json)](scripts/badges.py)
[![Live site](https://img.shields.io/website?url=https%3A%2F%2Fmetric-guard-red.vercel.app&label=live%20site&up_message=up&down_message=down)](https://metric-guard-red.vercel.app)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)

![MetricGuard compare flow: two revenue queries, the verdict, plain-English findings and a fix verified on random datasets](https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/img/demo.gif)

**Live demo: https://metric-guard-red.vercel.app**

MetricGuard finds where the same business KPI is calculated differently in SQL and dbt projects, explains each difference in one sentence, writes the corrected SQL and **proves the fix by running it** on randomized data. It also guards SQL written by LLMs: give it a question and a query, and it answers allow, warn or block against your certified metric dictionary. The engine is deterministic (SQLGlot plus DuckDB); language models are optional and never decide a verdict.

## Results at a glance

Every number below is generated from [`bench/results/results.json`](bench/results/results.json) by [`scripts/readme_results.py`](scripts/readme_results.py); CI fails if the README drifts from the results files.

<!-- results:start -->

**In-family held-out split** (78 of 390 synthetic pairs; same template families and schema as train/dev):

| Method | Precision | Recall | F1 | Equivalent FP rate |
| --- | ---: | ---: | ---: | ---: |
| MetricGuard | 1.000 | 1.000 | 1.000 | 0.000 |
| Normalized text | 0.667 | 1.000 | 0.800 | 0.800 |
| LLM | 1.000 | 1.000 | 1.000 | 0.000 |

**Unseen-families split** (108 pairs, 18 transformation families and a schema that never appear in train/dev; labels frozen before the first run):

| Method | Precision | Recall | F1 | Equivalent FP rate |
| --- | ---: | ---: | ---: | ---: |
| MetricGuard | 0.571 | 0.800 | 0.667 | 0.750 |
| Normalized text | 0.556 | 1.000 | 0.714 | 1.000 |
| LLM | 0.892 | 1.000 | 0.943 | 0.159 |

Unseen-families exact type attribution: 0.700; 54 of 108 pairs misclassified ([per-family table](https://metric-guard-red.vercel.app/benchmark/)).

**Blind set:** not provided yet ([how to contribute](bench/blind/README.md)).

**Real-world precision:** not labeled yet (100 of 163 real pairs are sampled for labeling in [bench/realworld_label_sample.csv](bench/realworld_label_sample.csv)).

**Text-to-SQL guard split** (30 hand-written cases): verdict accuracy 0.967, matched-metric accuracy 0.967, block precision 1.000 and recall 1.000.

LLM baseline: Run on 2026-12-21 with gemini:gemini-3.8-flash, gemini:gemini-flash-lite-latest, gemini:gemini-flash-latest; one run, see bench/results/llm_baseline.json. It answered 73 of 78 held-out pairs and 102 of 108 unseen pairs; failed calls (5 and 6) are left out of its rates. Guard repair loop: 12 of 30 questions reached ALLOW within 3 attempts.

<!-- results:end -->

The in-family score is high because those pairs reuse template families seen in training; read the unseen-families row as the more honest estimate, and see the [failure gallery](https://metric-guard-red.vercel.app/benchmark/) and [all misclassifications](bench/failures.md).

## What it does

| Feature | Where |
| --- | --- |
| **Compare two queries**: paste the SQL behind two dashboards, get a same/different verdict | [/compare](https://metric-guard-red.vercel.app/compare/) |
| **Plain-English explanations** with stable codes (`MG-D1`..`MG-D8`, see [RULES.md](docs/RULES.md)), optionally reworded by Gemini (free tier) | Compare, Audit, Findings |
| **Auto-fix, proven**: corrected SQL that keeps your grouping columns, executed with the original and the reference on 10 seeded random datasets (NULLs, duplicate rows, refunds, cancelled orders); the badge appears only when every dataset matches, otherwise you get a minimal counterexample | Compare, Audit, CLI |
| **Guard for LLM-written SQL**: `Guard.validate_metric(sql, question)` and `metricguard guard` return allow / warn / block with repair feedback for the model | Python, CLI, API |
| <!-- realworld:start -->**Real-world findings**: 305 SQL files from 3 public dbt projects; 5 KPIs with a true conflict and 8 parallel implementations (GraphQL vs REST variants, counted apart). Not yet human-verified<!-- realworld:end --> | [/findings](https://metric-guard-red.vercel.app/findings/), `make realworld` |
| **Lineage graph**: source table → dbt model → KPI → dashboard (dbt exposures) | [/lineage](https://metric-guard-red.vercel.app/lineage/), `metricguard lineage` |
| **Definition history (git for KPIs)**: commits that changed how a KPI is calculated, with the clause that changed; reformat-only commits are dropped | [/history](https://metric-guard-red.vercel.app/history/), `metricguard history` |
| **Works without a backend**: `/audit` and `/compare` run the same Python engine in your browser (self-hosted Pyodide) when the API is unavailable | Compare, Audit |
| **Impact score**: 0 to 100 from severity and the measured gap on demo data or your read-only Postgres | Compare, Audit |
| **CLI and GitHub Action**: flags KPI drift on pull requests with annotations and a job summary | Below |
| **AI agent**: scans a dbt project, proves conflicts with counterexamples, opens a fix PR after approval | [/agent](https://metric-guard-red.vercel.app/agent/) |

## Guard LLM-written analytics SQL

```python
from metricguard.guard import Guard, llm_retry_loop

guard = Guard()                       # bundled dictionary, or Guard(Catalog.read(your_yaml))
result = guard.validate_metric(
    "SELECT SUM(gross_amount) AS gross_revenue FROM orders WHERE order_date >= '2024-01-01'",
    question="Gross revenue this year",
)
result.verdict          # "block"
result.metric           # "Gross Revenue"
result.codes            # ["MG-G4"]  (required filter is_test = 0 is missing)
print(result.to_llm_feedback())       # text a model can use to repair its query

# Any callable from prompt to reply works as the model; the guard decides every verdict.
run = llm_retry_loop(my_model, "What is net revenue?", guard, max_attempts=3)
```

```sh
metricguard guard "SELECT COUNT(order_id) AS orders FROM orders WHERE is_test = 0" --question "How many orders?"
# Verdict: BLOCK (Orders)
#   MG-D3 [block] One version counts unique values while the other counts every row, ...
metricguard guard @query.sql --format json      # or --format feedback; exit 1 on block (--strict: also on warn)
```

The guard checks the output alias and the question against certified metrics, then the base table (`MG-G3`), required filters (`MG-G4`), extra filters (`MG-G5`, date ranges on the certified time field are fine), and the calculation with the same detectors as every other check. Its 30 hand-written cases are scored as a separate benchmark split (above).

## CLI

```sh
pip install "git+https://github.com/piyushT3003/Metric-Guard"        # add [postgres] or [bigquery] for warehouses
metricguard compare a.sql b.sql                      # findings, fixed SQL and "Fix verified on N random datasets"
metricguard guard "<sql>" --question "<question>"    # allow / warn / block
metricguard scan path/to/dbt_project                 # KPI conflicts across files; MG-P marks parallel implementations
metricguard drift path/to/dbt_project --base origin/main   # what this branch changed, for PR checks
metricguard lineage path/to/dbt_project              # source -> model -> KPI -> dashboard
metricguard history models/orders.sql                # how each KPI in a file changed in git
metricguard impact a.sql b.sql --warehouse duckdb:///shop.db   # or postgresql://..., bigquery://project
```

Project commands take `--format text|json|markdown|github`. `scan --fail-on-conflict` fails on true conflicts only, not on parallel implementations.

## GitHub Action

```yaml
# .github/workflows/metric-drift.yml in your dbt repository
on: pull_request
jobs:
  metricguard:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: {fetch-depth: 0}
      - uses: piyushT3003/Metric-Guard@main
        with:
          path: .                  # folder of the dbt project
          fail-on-conflict: false  # true blocks the PR when a KPI is defined two ways
```

Changed KPI definitions show as notices on the pull request's files, conflicts as warnings, and the job summary lists both in plain English. This repository runs the action on its own sample project ([workflow](.github/workflows/metric-drift.yml)).

## Quickstart

Install Python 3.11+, Node.js and npm. From the repository root run:

```sh
make setup        # virtualenv + editable install + web dependencies
make lint         # ruff, mypy, eslint, tsc
make test         # pytest with coverage gate
make benchmark    # all splits, README numbers, RULES.md, regression gate
make web-build    # static export, including the in-browser engine assets
make dev          # API on :8000 and site on :3000
make package      # sdist and wheel in dist/ (not published)
```

On Windows use `.\make.cmd` in place of `make`. `make realworld` re-scans the pinned public dbt projects (needs network).

Set `GEMINI_API_KEY` or `ANTHROPIC_API_KEY` in the server environment to enable live agent runs and AI wording; the LLM baseline and the guard's repair loop run separately (`make llm-baseline` with `GEMINI_API_KEY` set, or the manual **LLM baseline** GitHub workflow, which reads the `GEMINI_API_KEY` repository secret), because model answers change between runs and CI checks that `make benchmark` is reproducible. Auditing, proofs, the guard and benchmarking work without credentials.

## Agent

The [Agent page](web/app/agent/page.tsx) runs an autonomous audit on a dbt or SQL project. It scans every KPI, proves each conflict with a counterexample from a seeded DuckDB sandbox, drafts fixes that the engine re-checks, and opens a pull request only after a person approves it. The engine decides every verdict; the model (`claude-opus-5-5` on the Anthropic API, or `gemini-3.8-flash` on the Gemini API) chooses tools, explains results and drafts SQL. Without an API key the page plays a walkthrough built from real engine output on the bundled sample project. See [Agent design and configuration](docs/AGENT.md).

## Architecture

```mermaid
flowchart TD
  CLI[CLI and Guard API] --> Engine[SQLGlot audit engine]
  Web[Next.js UI] --> API[Python audit API]
  Web -. API unavailable .-> Pyodide[Same engine on Pyodide in the browser]
  API --> Service[metricguard.service]
  Pyodide --> Service
  Service --> Engine
  Dict[Certified dictionary] --> Engine
  Engine --> Proof[Fix proofs on seeded DuckDB data]
  Engine --> Evidence[Coded findings and readable diffs]
  Bench[Frozen splits: in-family, unseen, guard, blind] --> Engine
  Bench --> Results[results.json] --> Web
  Results --> Gate[CI regression gate]
  Web --> AgentAPI[Agent API]
  AgentAPI --> Model[LLM tool loop]
  AgentAPI --> Engine
  AgentAPI -->|after approval| PR[GitHub pull request]
```

## Benchmark and how to help

* **Splits**: the in-family held-out split and the unseen-families split are frozen by checksum ([methodology](docs/METHODOLOGY.md)); the unseen split's labels were committed before its first run.
* **Blind set**: submit labeled query pairs without seeing the rules ([guide](bench/blind/README.md)). The page and README say "not provided yet" until someone does.
* **Real-world labels**: `python -m bench.label_sample` writes a 100-pair sheet ([bench/realworld_label_sample.csv](bench/realworld_label_sample.csv)) without the engine's label; add rows to [bench/realworld_labels.csv](bench/realworld_labels.csv) and `make benchmark` reports precision from labeled rows only.
* **Regression gate**: [`scripts/gate.py`](scripts/gate.py) fails CI if held-out F1, the false-positive rate on equivalent pairs or the guard's accuracy regresses beyond the tolerance in [`bench/gate.json`](bench/gate.json).

## Screenshots

| | |
| --- | --- |
| ![Landing page](https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/img/home.png) | ![Compare with a verified fix](https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/img/compare.png) |
| ![Benchmark with every split](https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/img/benchmark.png) | ![Real-world findings, true conflicts and parallel implementations](https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/img/findings.png) |

Generated by [`web/tests/screenshots.mjs`](web/tests/screenshots.mjs) (Playwright) from the production build.

## Deployment

Import the repository root into Vercel with the Other framework preset. Keep the checked-in build settings. The frontend exports to `web/out` (the prebuild step copies the Pyodide runtime, the checksum-verified SQLGlot wheel and the engine sources into it), and `api/audit.py` handles same-origin audit requests. Set provider credentials in the project environment only when using AI.

## Limitations

<!-- limits:start -->

* On the unseen-families split, equivalent rewrites are still flagged as drift in these families: `between`, `bool_negation`, `commuted_comparison`, `in_or`, `not_negation`, `pk_distinct` (equivalent false-positive rate 0.750).
* Planted drift is missed in: `fx_conversion`, `left_join_count_fanout`.
* Drift is found but mislabeled in: `pre_aggregated_source`.
* On the unseen-families split the recorded LLM baseline scores higher (F1 0.943, equivalent FP rate 0.159, on the 102 pairs it answered) than the engine (F1 0.667). The engine stays deterministic and explains and proves each finding, but on unfamiliar rewrites a model judge is currently more accurate.
* The guard gets 1 of 30 cases wrong: guard-29 (expected allow, got warn).

<!-- limits:end -->

* The training and in-family corpora are synthetic e-commerce SQL; production accuracy is unmeasured until the blind set and real-world labels exist.
* The guard's 30 cases were written by the same author as the guard (labels frozen first), so they are a specification check, not an independent evaluation.
* Fix proofs only run on the sandbox schema (`orders`, `line_items`, `customers`, `sessions`, `campaigns`); fixes for other tables are marked "not executed". A proof shows agreement on the sampled datasets, not equivalence on every database.
* Fan-out detection knows two parent-child relations; date fields are recognized by name; unit and null handling are heuristic. General SQL equivalence is out of scope.
* The in-browser engine does not run SQL, so it shows findings and fixes without measured gaps or proofs.
* No license file is included yet, so reuse terms are undefined until the author adds one.

## Related work

* **dbt Semantic Layer / MetricFlow** and **Cube** are semantic layers: you define metrics once and they generate the SQL, so queries that go through them stay consistent. MetricGuard does not replace them and generates no queries, caches nothing and offers no access control or BI integrations. It audits SQL that exists outside such a layer (legacy models, custom BI SQL, LLM-written queries), compares it with a certified definition, and can help a team find what to migrate into one.
* **SQL linters** such as SQLFluff check style and syntax; MetricGuard compares the meaning of two KPI definitions.
* MetricGuard's own baselines (normalized text diff and an optional LLM judge) are reported next to it on every split.
