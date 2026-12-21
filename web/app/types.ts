export type Evidence={start:number;end:number;text:string}
export type Finding={id:string;code?:string;detector:string;severity:string;reason:string;plain?:string;left:Evidence;right:Evidence}
export type Impact={source:string;left:number|null;right:number|null;difference:number|null;percentage_difference:number|null}
export type ImpactScore={score:number;level:string;kind:"money"|"people"|"count";percentage:number|null;summary:string}
export type Proof={status:"verified"|"mismatch"|"not_comparable"|"not_run"|"error";datasets:number;seeds:number;reference_kind:string;fixed_matches?:number;original_mismatches?:number;reason?:string;counterexample?:{seed:number;orders:Record<string,number|null>[];fixed:unknown[][];reference:unknown[][]}|null;why_fix_needed?:{seed:number;orders:Record<string,number|null>[];original:unknown[][];reference:unknown[][]}|null}
export type Fix={sql:string;verified:boolean;proof?:Proof|null;badge?:string|null}
export type Comparison={metric:string;left_sql:string;right_sql:string;left_statement?:string;right_statement?:string;score:number;equivalent_signature:boolean;findings:Finding[];fix?:Fix|null;impact?:Impact|null;impact_score?:ImpactScore;certified_sql?:string|null;same?:boolean}
export type Group={metric:string;canonical_sql:string|null;comparisons:Comparison[]}
export type Demo=Comparison & {id:string;family:string;canonical_sql:string|null;impact:null|{source:string;left:number;right:number;difference:number;percentage_difference:number|null};reference_checks:Comparison[]}
export type Rates={precision:number|null;recall:number|null;f1:number|null;false_positive_rate:number|null}
export type Failure={id:string;family?:string|null;expected:string[];observed:string[]|boolean|null;left:string;right:string}
export type Split={pairs:number;equivalents:number;families:string[];description:string;MetricGuard:Rates;"Normalized text"?:Rates;LLM:(Rates&{answered:number;errors:number})|null;per_detector:Record<string,Rates>;attribution_accuracy:number|null;failures:Failure[];per_family:Record<string,{pairs:number;labels:string[];exact:number;binary_correct:number}>}
export type GuardSplit={cases:number;verdict_accuracy:number;metric_accuracy:number;block:Rates;by_verdict:Record<string,{expected:number;correct:number}>;failures:{id:string;question:string;sql:string;expected:string;observed:string;codes:string[]}[];repair:null|Record<string,number|string>}
export type LabelReport={pairs_available:number;sample_size:number;labeled:number;status:string;flag_precision?:number|null;flag_labeled?:number;true_conflict_precision?:number|null;true_conflict_labeled?:number;parallel_agreement?:number|null;parallel_labeled?:number}
export type Results={llm_status?:string;splits?:{unseen_families:Split;blind:Split|null;guard?:GuardSplit|null};realworld_labels?:LabelReport;pairs_tested:number;corpus_pairs:number;equivalents:number;attribution_accuracy:number;impact_mae:number;impact_cases:number;models:Record<string,Rates|null>;per_detector:Record<string,Rates>;map:Demo[];demos:Demo[];failures:{id:string;model:string;analysis:string;left:string;right:string}[]}
export type Definition={name:string;aliases:string[];owner:string;description:string;grain:string;expression:string;required_filters:string[];allowed_tables:string[];allowed_columns:string[];time_field:string;unit:string;status:"certified"|"draft"}
export type Dict={metrics:Definition[]}
export const pct=(n:number|null|undefined)=>n==null?"Unavailable":new Intl.NumberFormat("en",{style:"percent",maximumFractionDigits:1}).format(n)


export type AgentEvent=
 |{kind:"thinking"|"say";text:string}
 |{kind:"tool";id:string;name:string;input:Record<string,unknown>}
 |{kind:"result";id:string;name:string;output:Record<string,any>;error:boolean}
 |{kind:"approval";id:string;name:string;input:Record<string,unknown>;preview:{verified:boolean;target?:string;error?:string;changes?:{path:string;diff:string}[]}}
 |{kind:"done";reason:string}
export type AgentInfo={live:boolean;provider?:string|null;access_code_required:boolean;pull_requests:boolean;model:string}
export type RealConflict={metric:string;classification:"true_conflict"|"parallel_implementation";parallel_reason:string|null;pairs:number;true_pairs:number;parallel_pairs:number;score:number;left:{path:string;expression:string;url:string};right:{path:string;expression:string;url:string};findings:{id:string;code:string;detector:string;severity:string;reason:string;plain:string}[];fix:Fix|null}
export type HistoryEvent={commit:string;date:string;subject:string;metric:string;change:string;before:string|null;after:string|null;detectors:string[];codes:string[];clauses:{clause:string;before:string;after:string}[];plain:string;path:string;url:string}
export type RealProject={repo:string;sha:string;about:string;sql_files:number;kpis:number;kpi_names:number;flagged_kpis:number;conflicting_kpis:number;conflicting_pairs:number;parallel_kpis:number;parallel_pairs:number;grain_or_null_only_pairs:number;detectors:Record<string,number>;examples:RealConflict[];history:HistoryEvent[];history_files?:number}
export type RealWorld={projects:RealProject[];totals:{sql_files:number;kpis:number;flagged_kpis:number;conflicting_kpis:number;conflicting_pairs:number;parallel_kpis:number;parallel_pairs:number;grain_or_null_only_pairs:number}}
export type LineageNode={id:string;kind:"source"|"model"|"kpi"|"dashboard";label:string;path?:string;owner?:string;conflict?:boolean;definitions?:{model:string;expression:string}[]}
export type LineageData={project:string;lineage:{nodes:LineageNode[];edges:[string,string][]};scan:{sql_files:number;kpis:number;kpi_names:number;conflicts:{metric:string;left:{path:string;expression:string};right:{path:string;expression:string};findings:{detector:string;plain:string}[];fix:Fix|null}[]}}
const DETECTOR:Record<string,string>={D1:"Revenue components",D2:"Filters",D3:"Aggregation",D4:"Fan-out",D5:"Grain",D6:"Time",D7:"Units and nulls",D8:"Certified drift",P:"Parallel implementation"}
/** Stable finding code (MG-D1 ... MG-D8, MG-P) as used by the engine, CLI and docs/RULES.md. */
export const findingCode=(d:string)=>d.startsWith("MG-")?d:"MG-"+d
export const detectorName=(d:string)=>DETECTOR[d.replace(/^MG-/,"")]||d
