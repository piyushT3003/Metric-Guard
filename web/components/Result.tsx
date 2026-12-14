"use client"
import {useState} from "react"
import {detectorName,type Comparison,type Fix,type ImpactScore} from "../app/types"


/** 0-100 business impact with the measured gap in plain words. */
export function ImpactChip({impact,scale}:{impact?:ImpactScore;scale?:number}){
 if(!impact)return null
 const tone=impact.score>=50?"high":impact.score>=25?"medium":"good"
 const scaled=scale&&impact.percentage!=null?Math.abs(scale*impact.percentage/100):null
 return <div className={"impact "+tone}><div className="impactScore"><strong>{impact.score}</strong><small>/100</small></div><div><b>{impact.level} impact</b><p>{impact.summary}</p>{scaled!=null&&<p className="scaled">At your scale: about <b>{impact.kind==="money"?"$"+Math.round(scaled).toLocaleString("en"):Math.round(scaled).toLocaleString("en")}</b> {impact.kind==="money"?"misreported per period":impact.kind==="people"?"people counted differently":"difference"}.</p>}</div></div>
}

/** Engine-verified corrected SQL with a one-click copy. */
export function FixBlock({fix,title="Auto-fix: corrected SQL"}:{fix?:Fix|null;title?:string}){
 const [copied,setCopied]=useState(false)
 if(!fix)return null
 return <div className="fix"><div className="sectionHead"><h4>{title}{fix.verified&&<span className="badge good">verified by engine</span>}</h4><button onClick={()=>{navigator.clipboard?.writeText(fix.sql).then(()=>{setCopied(true);setTimeout(()=>setCopied(false),1600)}).catch(()=>{})}}>{copied?"Copied ✓":"Copy fixed SQL"}</button></div><pre>{fix.sql}</pre></div>
}

/** One plain-English sentence per finding. */
export function PlainList({pair,ai}:{pair:Comparison;ai?:Record<string,string>}){
 if(!pair.findings.length)return null
 return <ul className="plain">{pair.findings.map(f=><li key={f.id}><span className={"tag "+f.severity}>{detectorName(f.detector)}</span><span>{ai?.[f.id]||f.plain||f.reason}{ai?.[f.id]&&<small className="aiMark"> · AI</small>}</span></li>)}</ul>
}

export function Verdict({pair}:{pair:Comparison}){
 const same=pair.same??(!pair.findings.length&&pair.equivalent_signature)
 return <div className={"verdict "+(same?"good":"high")}><i aria-hidden="true">{same?"✓":"≠"}</i><div><strong>{same?"Same definition":"Different definitions"}</strong><p>{same?"Both queries calculate this KPI the same way, so dashboards built on them will agree.":`${pair.findings.length} difference${pair.findings.length===1?"":"s"} found. Dashboards using these two queries will show different numbers.`}</p></div></div>
}
