"use client"
import {useState} from "react"
import {detectorName,findingCode,type Comparison,type Fix,type ImpactScore,type Proof} from "../app/types"


/** 0-100 business impact with the measured gap in plain words. */
export function ImpactChip({impact,scale}:{impact?:ImpactScore;scale?:number}){
 if(!impact)return null
 const tone=impact.score>=50?"high":impact.score>=25?"medium":"good"
 const scaled=scale&&impact.percentage!=null?Math.abs(scale*impact.percentage/100):null
 return <div className={"impact "+tone}><div className="impactScore"><strong>{impact.score}</strong><small>/100</small></div><div><b>{impact.level} impact</b><p>{impact.summary}</p>{scaled!=null&&<p className="scaled">At your scale: about <b>{impact.kind==="money"?"$"+Math.round(scaled).toLocaleString("en"):Math.round(scaled).toLocaleString("en")}</b> {impact.kind==="money"?"misreported per period":impact.kind==="people"?"people counted differently":"difference"}.</p>}</div></div>
}

const cell=(v:unknown)=>v==null?"NULL":String(v)
function Rows({rows}:{rows:Record<string,number|null>[]}){
 if(!rows.length)return <p><small>No orders at all (empty tables).</small></p>
 const keys=Object.keys(rows[0])
 return <div className="scroll"><table className="mini"><thead><tr>{keys.map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i}>{keys.map(k=><td key={k}>{cell(r[k])}</td>)}</tr>)}</tbody></table></div>
}
/** What executing the fix proved. The "verified" badge appears only when every dataset matched. */
export function ProofNote({proof}:{proof?:Proof|null}){
 if(!proof)return null
 if(proof.status==="verified")return <div className="proof good"><p><span className="badge good">✓ Fix verified on {proof.datasets} random datasets</span> The fixed query returned exactly the same rows as {proof.reference_kind} on {proof.datasets} seeded datasets with NULLs, duplicate rows, refunds and cancelled orders.{proof.why_fix_needed?` The original query disagreed on ${proof.original_mismatches} of them.`:""}</p>
  {proof.why_fix_needed&&<details><summary>Smallest dataset where the original query is wrong ({proof.why_fix_needed.orders.length} order{proof.why_fix_needed.orders.length===1?"":"s"})</summary><Rows rows={proof.why_fix_needed.orders}/><p><small>original = {JSON.stringify(proof.why_fix_needed.original)} · {proof.reference_kind} = {JSON.stringify(proof.why_fix_needed.reference)}</small></p></details>}</div>
 if(proof.status==="mismatch"&&proof.counterexample)return <div className="proof high"><p><span className="badge high">Fix not verified</span> The fixed query differs from {proof.reference_kind} on {proof.datasets-(proof.fixed_matches||0)} of {proof.datasets} datasets. Minimal counterexample:</p><Rows rows={proof.counterexample.orders}/><p><small>fixed = {JSON.stringify(proof.counterexample.fixed)} · {proof.reference_kind} = {JSON.stringify(proof.counterexample.reference)}</small></p></div>
 return <p className="proof"><small>Fix not executed: {proof.reason||proof.status}.</small></p>
}

/** Corrected SQL with a one-click copy and its execution proof. */
export function FixBlock({fix,title="Auto-fix: corrected SQL"}:{fix?:Fix|null;title?:string}){
 const [copied,setCopied]=useState(false)
 if(!fix)return null
 return <div className="fix"><div className="sectionHead"><h4>{title}{fix.verified&&<span className="badge good">re-checked by engine</span>}</h4><button onClick={()=>{navigator.clipboard?.writeText(fix.sql).then(()=>{setCopied(true);setTimeout(()=>setCopied(false),1600)}).catch(()=>{})}}>{copied?"Copied ✓":"Copy fixed SQL"}</button></div><pre>{fix.sql}</pre><ProofNote proof={fix.proof}/></div>
}

/** One plain-English sentence per finding. */
export function PlainList({pair,ai}:{pair:Comparison;ai?:Record<string,string>}){
 if(!pair.findings.length)return null
 return <ul className="plain">{pair.findings.map(f=><li key={f.id}><span className={"tag "+f.severity} title={findingCode(f.code||f.detector)}>{findingCode(f.code||f.detector)} {detectorName(f.detector)}</span><span>{ai?.[f.id]||f.plain||f.reason}{ai?.[f.id]&&<small className="aiMark"> · AI</small>}</span></li>)}</ul>
}

export function Verdict({pair}:{pair:Comparison}){
 const same=pair.same??(!pair.findings.length&&pair.equivalent_signature)
 return <div className={"verdict "+(same?"good":"high")}><i aria-hidden="true">{same?"✓":"≠"}</i><div><strong>{same?"Same definition":"Different definitions"}</strong><p>{same?"Both queries calculate this KPI the same way, so dashboards built on them will agree.":`${pair.findings.length} difference${pair.findings.length===1?"":"s"} found. Dashboards using these two queries will show different numbers.`}</p></div></div>
}
