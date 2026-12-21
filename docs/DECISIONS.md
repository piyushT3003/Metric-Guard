# Engineering decisions

Use character offsets with half-open intervals against the original query string for evidence. Keep SQL execution out of the audit path. Use the certified dictionary as a reference even when only one implementation is supplied. Use JSON-compatible YAML for the bundled dictionary so the web client can consume the same file. Treat fan-out as a schema-backed risk, not a measured cardinality.


## December 2026: credibility and evaluation pass (v0.2.0)

**Parallel implementations are not conflicts.** Real-world pairs whose files are sibling variants of one model (same path once `graphql`, `gql`, `rest`, `api`, `legacy`, `v1`..`v3` tokens are removed; the same file name in sibling folders; or the same expression once `*_shop_amount`, `amount_shop` and `_presentment_amount` suffixes are removed and at least one such suffix was present) are classified `parallel_implementation` (MG-P). The rule looks at paths and names only, never at the findings, so it cannot be tuned to make a score look better. A KPI counts as conflicting when at least one of its pairs is a true conflict. Dbt layer prefixes (`int_`, `stg_`) are deliberately not stripped: an intermediate model and a mart are different layers, not sibling variants, so those pairs stay true conflicts until a person labels them.

**Pair keys.** Two KPIs with the same name can appear in several CTE scopes of one file, so real-world pair ids hash the expressions as well as the paths. A pair is "calculation-level" when one of its own findings is MG-D1..D4 (not when another pair with the same paths is).

**Readable output, raw form under `debug`.** Signatures keep canonical keys for equality, plus a display map (excluded from equality) to the SQL the user wrote. Scalar AST arguments are rendered without Python reprs (`Type.DATE` becomes `date`), so canonical keys no longer depend on the installed SQLGlot's enum repr.

**History.** A commit counts as a KPI change only when the KPI's whole SELECT scope differs after SQLGlot normalization and case folding. On the pinned Shopify history this drops no events: every recorded event has a real change, but most of them change a join, filter or source around an unchanged expression, so the feed now shows the clause that changed instead of two identical expressions.

**Unseen-families split.** 18 families (8 equivalent rewrites, 10 drifts) on a SaaS billing schema; none of the families or tables appear in train/dev/test. Labels follow the taxonomy by construction, including one schema-dependent case (`COUNT(DISTINCT pk)` equals `COUNT(pk)`), recorded in `schema_note`. The file was committed with its checksum before the first scoring run. The engine was not changed in response to its failures, so the reported score is a first-run score; any future engine change must report the new score even if it drops, and the split should then be considered partly seen.

**Blind set and human labels.** Nothing is generated for either. The labeling sheet lists every calculation-level pair plus a seeded random fill of grain/null-only pairs, and leaves out the engine's own label so labelers are not anchored by it. Precision is computed from labeled rows only, and the page says "not labeled yet" while there are none.

**LLM baseline.** It runs whenever `metricguard.llm.available()` is true (an `LLM_API_KEY` plus `MODEL_NAME`, or a free Gemini/Groq key) and is otherwise reported as "Not run". A failed model call is recorded, never scored as a guess.

**Fix proofs.** Ten seeds, 6 to 28 orders each, with NULL amounts and keys, duplicated order rows, refunds, cancelled and test orders, orders without line items and with several. Rows are compared as sorted multisets with floats rounded to 6 places. The badge text is produced in one place (`proof.badge`) and only for `verified`. Counterexamples are 1-minimal by greedy deletion over order ids, using views over a `keep` table so each trial is one DELETE. Proofs are cached per input. A grouped fix against a scalar reference is reported as a mismatch (it really returns different rows), not hidden.

**Guard.** Required filters must be present; extra filters are allowed on the metric's certified time field (date ranges) and warned otherwise; the question's metric wins over the alias when they disagree, because the question is the user's intent. MG-D7 blocks for unit and currency changes and warns for null handling. The 30 cases were written and committed before the guard code, but by the same author, so the split is described as a specification check.

**In-browser engine.** Pyodide 314.0.8 from npm and the SQLGlot 27.29.0 wheel (vendored, checksum-verified in the prebuild script) are served from the site itself. Request handling moved to `metricguard.service` so the API and the browser run identical code; DuckDB, warehouses and AI are injected by the API only.

**Gate.** Baselines are the scores of the commit that introduced the gate, with a 0.02 tolerance. Raising a baseline after a real improvement is fine; lowering one to pass is not.

**Packaging.** The `bench` package is no longer installed with the wheel (it would claim a generic top-level name on PyPI); `metricguard bench` explains that it runs from a source checkout. Version 0.2.0 is tag-ready but not tagged or published. No license was added: choosing one is the author's decision.

**Attribution.** Commits are made under the repository's author identity with no AI co-author trailers or tool attribution, as the project owner asked.

## 2026-12-21: LLM baseline runs apart from the benchmark

The Gemini key lives in Vercel's production environment for the agent; neither CI nor the dev container has it, so the baseline showed "Not run". Model answers differ between runs, while CI requires `make benchmark` to reproduce the committed results byte for byte. So `make benchmark` no longer calls a model: `bench/llm_baseline.py` (`make llm-baseline`, or the manual "LLM baseline" workflow that reads the `GEMINI_API_KEY` Actions secret) records one run in `bench/results/llm_baseline.json`, and `make benchmark` copies those numbers into results.json. Failed calls are counted as errors and left out of the rates (the old in-family loop counted them as "no drift"). Calls are spaced (`LLM_BASELINE_DELAY`, default 4 s) to stay inside free-tier limits. The LLM never decides a MetricGuard verdict.

Free tier only (owner's rule): the baseline calls one Gemini Flash model through `GEMINI_API_KEY`, ignores `LLM_API_KEY`/`MODEL_NAME` and Groq, refuses non-Flash model names, and stops on the first quota error with nothing written, instead of falling back to another model. A Gemini key can still bill if its Google Cloud project has billing turned on, so the key should come from a project without billing.
