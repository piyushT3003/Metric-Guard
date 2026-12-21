# Methodology

## Comparison

Parse each aggregate SELECT in the selected dialect. SQLGlot merges eligible derived tables and CTEs. The signature records aggregate functions and distinctness, canonical expression, columns, source relations, join conditions, row filters, grouping, date fields and windows. Normalize qualified aliases, commutative operand order, eligible conditional aggregates and inner-join ordering. Output aliases identify implementations and remain outside the semantic signature.

Pair implementations by dictionary name or alias after normalizing punctuation and case. A conservative similarity threshold and runner-up margin allow unambiguous fuzzy dictionary matches. Compare every matched implementation with the certified SQL. A signature difference outside classified rules is shown separately.

The score is one minus the product of one minus each finding weight. High weighs 0.65, medium 0.35, low 0.15. These constants are policy choices in compare.py. A score is a ranking heuristic. Evidence offsets are half-open Unicode character positions within the supplied SQL, including preceding statements. Findings highlight a source clause or projection. When a missing clause has no source characters, the evidence covers the statement.

## Evaluation

The generator seeds a shuffle within each transformation family and assigns train, development, and test partitions before evaluation. The evaluator verifies the checked-in corpus hash. No training or model fitting is required. No held-out labels are used in predictions. The benchmark uses the same audit entry point as the API. Multi-label predictions are the union of pair and reference findings. The normalized-text baseline folds whitespace and case. The optional API judge records its own prediction when enabled.

Binary precision, recall and F1 count any detected drift. Equivalent false-positive rate divides flagged equivalent pairs by all equivalent pairs. Detector metrics repeat these calculations independently for each label. Type attribution requires an exact label-set match on planted-drift pairs. Each model's errors appear in the failure gallery. Gold source spans are supplied for inspection; localization accuracy is unscored.

DuckDB executes both scalar implementations on deterministic demo records. Impact is the difference in outputs and its percentage of the absolute reference value. A zero reference yields undefined percentage. Missing or grouped outputs are excluded from scalar impact estimates. For supported transformation families a separate Python calculation over the source rows supplies the impact oracle. Report mean absolute error only over those cases. Currency values are in demo units.

## Additional splits

**Unseen families** (`bench/corpus/unseen.jsonl`, generator `bench/unseen.py`): transformation families and a schema that never appear in train/dev/test, frozen by checksum before the first run. Scored with the same audit entry point, binary rates, per-detector rates, exact attribution and per-family counts.

**Blind set** (`bench/blind/*.jsonl`): external pairs labeled from the taxonomy without reading the rules. Validated and scored automatically when present; reported as not provided otherwise.

**Text-to-SQL guard** (`bench/corpus/guard.jsonl`): 30 questions with SQL and an expected allow / warn / block verdict, metric and codes. Reported as verdict accuracy, matched-metric accuracy, block precision and recall, and a confusion table. With an LLM key, `llm_retry_loop` is also run on every question and the share that reaches ALLOW within three attempts is reported.

**Real-world labels** (`bench/realworld_labels.csv`): human labels `true_conflict`, `parallel_implementation` or `false_alarm` for sampled real pairs. Flag precision counts true conflicts and parallel implementations as real differences; true-conflict precision counts only true conflicts among pairs the engine called true conflicts. Unlabeled rows are never counted.

## Fix proofs

A suggested fix is executed with the original query and the reference (query A, or the certified SQL) on ten seeded random datasets in DuckDB. The fix is "verified" only if it returns exactly the reference's rows on every dataset. Otherwise the first disagreeing dataset is shrunk to a 1-minimal set of orders. Proofs need the sandbox schema; other tables are reported as not executed.

## Boundaries

The split shares templates and schema across partitions. Synthetic scores do not establish performance on unseen transformations, business domains, real warehouses or dbt projects. Multiple variations may coincide in numeric value on the demo records. The date-field heuristic uses names. Fan-out warnings use known parent-child keys. Null and unit handling is heuristic. Complex nested aggregation, self-joins, outer joins, schema-qualified identifiers and calendar semantics need additional validation. General SQL equivalence is outside scope. The optional judge sees SQL pairs and category names, so dictionary-dependent labels are a limitation of this baseline.

