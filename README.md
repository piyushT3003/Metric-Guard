# MetricGuard

MetricGuard audits conflicting business KPI definitions in SQL. It matches labels, normalizes common rewrites, compares calculations and certified definitions, and returns findings with source offsets. A local DuckDB dataset supplies reproducible impact examples.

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

Set optional provider variables from `.env.example` in the server environment. Both model name and key enable AI requests. Auditing and benchmarking work without credentials. Dictionary edits stay in the browser. AI-generated drafts require explicit approval.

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
  Bench --> Results[Measured results]
  Results --> Web
```

## Benchmark

<!-- results:start -->

Held-out synthetic pairs: 78 of 390.

| Method | Precision | Recall | F1 | Equivalent FP rate |
| --- | ---: | ---: | ---: | ---: |
| MetricGuard | 1.000 | 1.000 | 1.000 | 0.000 |
| Normalized text | 0.667 | 1.000 | 0.800 | 0.800 |
| LLM | Not run | Not run | Not run | Not run |

<!-- results:end -->

The main corpus is synthetic. The split holds out parameterized query pairs within shared template families. See [methodology](docs/METHODOLOGY.md), [results](bench/results/results.json) and [all misclassifications](bench/failures.md).

## Screenshots

Landing screenshot slot · Drift Map screenshot slot · Audit evidence screenshot slot.

## Deployment

Import the repository root into Vercel with the Other framework preset. Keep the checked-in build settings. The frontend exports to `web/out`, and `api/audit.py` handles same-origin audit requests. The function ships SQLGlot plus engine sources. Set provider credentials in the project environment only when using AI. Run the page smoke suite against a preview URL before promoting it.

## Limitations and related work

dbt Semantic Layer, MetricFlow and Cube offer centrally managed metric definitions. MetricGuard focuses on benchmarking discrepancies in SQL implementations. The rule set and schema-aware fan-out checks have bounded coverage. The demo impact measures synthetic transactions. See [verification status](docs/PROGRESS.md) for tested environments and release gaps.

