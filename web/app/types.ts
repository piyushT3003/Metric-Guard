export type Evidence={start:number;end:number;text:string}
export type Finding={id:string;detector:string;severity:string;reason:string;left:Evidence;right:Evidence}
export type Comparison={metric:string;left_sql:string;right_sql:string;score:number;equivalent_signature:boolean;findings:Finding[]}
export type Group={metric:string;canonical_sql:string|null;comparisons:Comparison[]}
export type Demo=Comparison & {id:string;family:string;canonical_sql:string|null;impact:null|{source:string;left:number;right:number;difference:number;percentage_difference:number|null};reference_checks:Comparison[]}
export type Rates={precision:number|null;recall:number|null;f1:number|null;false_positive_rate:number|null}
export type Results={pairs_tested:number;corpus_pairs:number;equivalents:number;attribution_accuracy:number;impact_mae:number;impact_cases:number;models:Record<string,Rates|null>;per_detector:Record<string,Rates>;map:Demo[];demos:Demo[];failures:{id:string;model:string;analysis:string;left:string;right:string}[]}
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
