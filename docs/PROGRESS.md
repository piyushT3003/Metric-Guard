# Progress and verification

Last updated with v0.2.0 (December 2026). The status block below is rewritten by
`scripts/readme_results.py` from the results and badge files on every
`make benchmark`, so it cannot go stale silently; CI diff-checks it.

<!-- status:start -->

| Check | Latest |
| --- | --- |
| Tests (last `make test`) | 210 passed, coverage 90% |
| In-family held-out F1 / equivalent FP rate | 1.000 / 0.000 |
| Unseen-families F1 / equivalent FP rate | 0.667 / 0.750 |
| Guard verdict accuracy | 0.967 on 30 cases |
| Blind set | not provided yet |
| Real-world human labels | 0 of 100 sampled pairs |
| LLM baseline | Run on 2026-12-21 with gemini:gemini-3.8-flash, gemini:gemini-flash-lite-latest, gemini:gemini-flash-latest; one run, see bench/results/llm_baseline.json |
| Real-world scan | 5 KPIs with true conflicts, 8 parallel implementations |

<!-- status:end -->

## What works

| Area | State | Checked by |
| --- | --- | --- |
| SQL engine: signatures, detectors MG-D1..D8, readable findings, `debug` raw form | Done | `engine/tests/test_semantics.py`, `test_credibility.py` |
| Stable codes and `docs/RULES.md` (generated) | Done | `test_engineering.py`, CI diff check |
| Real-world scan, true conflicts vs parallel implementations (MG-P) | Done, re-run with `make realworld` | `test_credibility.py` |
| History feed: normalized-SQL filter, clause-level before/after | Done | `test_credibility.py` |
| Fix proofs on seeded random DuckDB data, minimal counterexamples, badge in UI and CLI | Done | `test_proof.py`, smoke test |
| Text-to-SQL guard: Python API, CLI, API action, retry loop | Done | `test_guard.py`, guard benchmark split |
| Unseen-families split, blind-set loader, human-label harness | Done (blind set and labels are empty) | `test_splits.py` |
| In-browser engine on self-hosted Pyodide for `/audit` and `/compare` | Done | `npm run engine-check`, `npm run offline` (Playwright, API aborted) |
| CI regression gate | Done | `scripts/gate.py`, `test_engineering.py` |
| Packaging: `python -m build`, `twine check`, version 0.2.0, CHANGELOG | Done, not published or tagged | `make package`, `test_engineering.py` |
| README numbers, limitations, screenshots and demo GIF | Generated | `scripts/readme_results.py`, `web/tests/screenshots.mjs` |

## Not provided yet

* **Blind set**: no external pairs in `bench/blind/`. See its README to contribute.
* **Human labels**: `bench/realworld_labels.csv` has no labeled rows, so real-world precision is unmeasured. The 100-pair sheet is `bench/realworld_label_sample.csv`.
* **LLM baseline and guard repair loop**: not run in CI or in the checked-in results because no model key is configured there. Both run automatically when a key exists.

## Known issues

* Unseen-family weaknesses are listed, generated from results, in the README's Limitations section; the engine was intentionally not tuned to that split.
* The guard misses metrics named only by paraphrase (for example "units did we sell" for Units Sold).
* Fix proofs only cover the sandbox schema; real-world fixes (Shopify tables) are marked not executed.
* The in-browser engine downloads the Pyodide runtime (several megabytes) on first use and cannot measure gaps or run proofs.
* `python -m build` prints a setuptools notice that `metricguard.agent.sample_dbt` data folders look like packages; the files are included as package data and the wheel installs and runs.
* No license file yet.

## How to verify locally

```sh
make setup && make lint && make test && make benchmark && make web-build
npm --prefix web run engine-check                 # engine on Pyodide in Node
make dev & npm --prefix web run smoke             # every page, zero console errors
npm --prefix web run offline                      # static export with every /api request aborted
make package                                      # sdist + wheel in dist/
```
