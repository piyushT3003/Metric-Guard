# Changelog

All notable changes to MetricGuard. Scores are not repeated here: they live in
`bench/results/results.json` and are rendered into the README by
`scripts/readme_results.py`, so this file can never disagree with them.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-21

### Added
- **Stable finding codes** `MG-D1` to `MG-D8`, `MG-P` (parallel implementation) and
  `MG-G1` to `MG-G5` (guard), used by the engine, API (`code` field), CLI, web UI and
  docs. `docs/RULES.md` is generated from `metricguard/codes.py`.
- **Parallel-implementation classification** for real-world pairs in sibling model
  variants (GraphQL vs REST folders, same file name in sibling folders, `*_shop_amount`
  columns), counted apart from true conflicts everywhere the conflict count appears.
- **Unseen-families split**: transformation families and a SaaS billing schema that
  never appear in train/dev, frozen by checksum before the first scoring run.
- **Blind-set loader** (`bench/blind/`, documented JSONL schema and contributor guide).
  The benchmark reports "Blind set: not provided yet" until files exist.
- **Human-label harness** for real-world pairs: `bench/label_sample.py` writes a
  seeded 100-pair sheet without the engine's own label; `bench/realworld_labels.csv`
  feeds real-world precision computed from labeled rows only.
- **Fix proofs by execution** (`metricguard/proof.py`): original, fixed and reference
  SQL run on 10 seeded random DuckDB datasets with NULLs, duplicate rows, refunds,
  cancelled and test orders. The "Fix verified on N random datasets" badge (UI and
  CLI) appears only when every dataset matches; otherwise a 1-minimal counterexample
  is attached.
- **Text-to-SQL guard**: `Guard.validate_metric(sql, question)` returns allow / warn /
  block, the matched certified metric, coded findings and `to_llm_feedback()`;
  `llm_retry_loop` works with any callable model; `metricguard guard "<sql>"
  --question "..."`; API action `guard`; 30 frozen cases form a separate benchmark split.
- **Zero-backend mode**: `/audit` and `/compare` run the real Python engine on
  self-hosted Pyodide when the API is unavailable (Node check plus a Playwright test
  with every `/api` request aborted).
- **CI regression gate** (`scripts/gate.py`, thresholds in `bench/gate.json`).
- PyPI-ready packaging (`make package`, metadata, `py.typed`, `metricguard --version`),
  this changelog, generated README screenshots and demo GIF.

### Changed
- Reasons, signature diffs and history entries show plain SQL instead of SQLGlot's
  canonical form; the raw form is kept only under a `debug` field and no longer
  depends on the enum `repr` of the installed SQLGlot version.
- The history feed drops commits whose normalized SQL is unchanged and shows the
  clause that changed (often a join or filter around an unchanged expression).
- The benchmark page and README show every split side by side, including failures.
- `metricguard scan --fail-on-conflict` fails on true conflicts only, not on
  parallel implementations.
- The `bench` package is no longer installed with the wheel; `metricguard bench`
  runs from a source checkout.

### Fixed
- A stray "?" icon before "How to use" in the header.
- README screenshot placeholders replaced by real screenshots.

## [0.1.0] - 2026-12-14

First public version: SQLGlot audit engine, certified dictionary, synthetic benchmark,
real-world scan of public dbt projects, lineage, definition history, CLI and GitHub
Action, Next.js dashboard and the AI agent.
