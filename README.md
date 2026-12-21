# MetricGuard

[![CI](https://github.com/piyushT3003/Metric-Guard/actions/workflows/ci.yml/badge.svg)](https://github.com/piyushT3003/Metric-Guard/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/badges/tests.json)](engine/tests)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/piyushT3003/Metric-Guard/main/docs/badges/coverage.json)](scripts/badges.py)
[![Live site](https://img.shields.io/website?url=https%3A%2F%2Fmetric-guard-red.vercel.app&label=live%20site&up_message=up&down_message=down)](https://metric-guard-red.vercel.app)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)

**Live demo: https://metric-guard-red.vercel.app**

MetricGuard audits conflicting business KPI definitions in SQL. It matches labels, normalizes common rewrites, compares calculations and certified definitions, and returns findings with source offsets. A local DuckDB dataset supplies reproducible impact examples.

## What it does

| Feature | Where |
| --- | --- |
| **Compare two queries**: paste the SQL behind two dashboards, get a same/different verdict | [/compare](https://metric-guard-red.vercel.app/compare/) |
| **Plain-English explanations**: one sentence per conflict, optionally rewritten by Gemini (free tier) | Compare, Audit, Findings |
| **Auto-fix**: corrected SQL that keeps your grouping columns, re-checked by the engine | Compare, Audit, Findings |
| **Impact score**: 0 to 100 from severity and the measured gap in dollars or customers, scaled to your own KPI value | Compare, Audit |
| <!-- realworld:start -->**Real-world findings**: 305 SQL files from 3 public dbt projects; 5 KPIs with a true conflict and 8 parallel implementations (GraphQL vs REST variants, counted apart). Not yet human-verified<!-- realworld:end --> | [/findings](https://metric-guard-red.vercel.app/findings/), `make realworld` |
| **Lineage graph**: source table → dbt model → KPI → dashboard (dbt exposures) | [/lineage](https://metric-guard-red.vercel.app/lineage/), `metricguard lineage` |
| **Definition history (git for KPIs)**: every commit that changed how a KPI is calculated | [/history](https://metric-guard-red.vercel.app/history/), `metricguard history` |
| **In-app alerts**: a bell in the header lists new conflicts; stays in the browser, no email | Header |
| **Shareable report**: the link carries the queries, so it reopens anywhere; save as PDF | Compare and Audit, “Copy share link” |
| **Read-only warehouse**: measure the real gap on Postgres (site and CLI), DuckDB or the BigQuery sandbox (CLI) | Compare, `metricguard impact` |
| **CLI and GitHub Action**: flags KPI drift on pull requests with annotations and a job summary | Below |
| **AI agent**: scans a dbt project, proves conflicts with counterexamples, opens a fix PR after approval | [/agent](https://metric-guard-red.vercel.app/agent/) |

## CLI

```sh
pip install "git+https://github.com/piyushT3003/Metric-Guard"        # add [postgres] or [bigquery] for warehouses
metricguard scan path/to/dbt_project                 # KPI conflicts across files (KPIs inside CTEs too)
metricguard drift path/to/dbt_project --base origin/main   # what this branch changed, for PR checks
metricguard lineage path/to/dbt_project              # source -> model -> KPI -> dashboard
metricguard history models/orders.sql                # how each KPI in a file changed in git
metricguard impact a.sql b.sql --warehouse duckdb:///shop.db   # or postgresql://..., bigquery://project
```

Every command takes `--format text|json|markdown|github`.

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

Install Python 3.11, Node.js and npm. From the repository root run:

```sh
make setup
make test
make benchmark
make web-build
make dev
```

Open http://localhost:3000. On Windows use `.\make.cmd` in place of `make`. Activate the created virtual environment for the CLI.

```sh
metricguard dict validate
metricguard audit dashboard.sql --format markdown
metricguard compare reference.sql dashboard.sql --demo-impact --format json
metricguard bench
```

Set `GEMINI_API_KEY` or `ANTHROPIC_API_KEY` in the server environment to enable live agent runs. Set optional provider variables from `.env.example` in the server environment. Both model name and key enable AI requests. Auditing and benchmarking work without credentials. Dictionary edits stay in the browser. AI-generated drafts require explicit approval.

## Agent

The [Agent page](web/app/agent/page.tsx) runs an autonomous audit on a dbt or SQL project. It scans every KPI, proves each conflict with a counterexample from a seeded DuckDB sandbox, drafts fixes that the engine re-checks, and opens a pull request only after a person approves it. The engine decides every verdict; the model (`claude-opus-5-5` on the Anthropic API, or `gemini-3.8-flash` on the Gemini API) chooses tools, explains results and drafts SQL. Without an API key the page plays a walkthrough built from real engine output on the bundled sample project. See [Agent design and configuration](docs/AGENT.md).

## Architecture

```mermaid
flowchart TD
  CLI[CLI] --> Engine[SQLGlot audit engine]
  Web[Next.js UI] --> API[Python audit API]
  API --> Engine
  Dict[Certified dictionary] --> Engine
  Engine --> Evidence[Evidence and signature diffs]
  Bench[Frozen benchmark] --> Engine
  Bench --> Demo[DuckDB demo impact]
  Web --> AgentAPI[Agent API]
  AgentAPI --> Model[LLM tool loop]
  AgentAPI --> Engine
  AgentAPI --> Demo
  AgentAPI -->|after approval| PR[GitHub pull request]
  Bench --> Results[Measured results]
  Results --> Web
```

## Benchmark

<!-- results:start -->

**In-family held-out split** (78 of 390 synthetic pairs; same template families and schema as train/dev):

| Method | Precision | Recall | F1 | Equivalent FP rate |
| --- | ---: | ---: | ---: | ---: |
| MetricGuard | 1.000 | 1.000 | 1.000 | 0.000 |
| Normalized text | 0.667 | 1.000 | 0.800 | 0.800 |
| LLM | Not run | Not run | Not run | Not run |

**Unseen-families split** (108 pairs, 18 transformation families and a schema that never appear in train/dev; labels frozen before the first run):

| Method | Precision | Recall | F1 | Equivalent FP rate |
| --- | ---: | ---: | ---: | ---: |
| MetricGuard | 0.571 | 0.800 | 0.667 | 0.750 |
| Normalized text | 0.556 | 1.000 | 0.714 | 1.000 |
| LLM | Not run | Not run | Not run | Not run |

Unseen-families exact type attribution: 0.700; 54 of 108 pairs misclassified ([per-family table](https://metric-guard-red.vercel.app/benchmark/)).

**Blind set:** not provided yet ([how to contribute](bench/blind/README.md)).

**Real-world precision:** not labeled yet (100 of 163 real pairs are sampled for labeling in [bench/realworld_label_sample.csv](bench/realworld_label_sample.csv)).

**Text-to-SQL guard split** (30 hand-written cases): verdict accuracy 0.967, matched-metric accuracy 0.967, block precision 1.000 and recall 1.000.

LLM baseline: Not run: no LLM key configured.

<!-- results:end -->

The main corpus is synthetic. The split holds out parameterized query pairs within shared template families. See [methodology](docs/METHODOLOGY.md), [results](bench/results/results.json) and [all misclassifications](bench/failures.md).

## Screenshots

Landing screenshot slot · Drift Map screenshot slot · Audit evidence screenshot slot.

## Deployment

Import the repository root into Vercel with the Other framework preset. Keep the checked-in build settings. The frontend exports to `web/out`, and `api/audit.py` handles same-origin audit requests. The function ships SQLGlot plus engine sources. Set provider credentials in the project environment only when using AI. Run the page smoke suite against a preview URL before promoting it.

## Limitations and related work

dbt Semantic Layer, MetricFlow and Cube offer centrally managed metric definitions. MetricGuard focuses on benchmarking discrepancies in SQL implementations. The rule set and schema-aware fan-out checks have bounded coverage. The demo impact measures synthetic transactions. See [verification status](docs/PROGRESS.md) for tested environments and release gaps.

