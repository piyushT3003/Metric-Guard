"use client"
import Link from "next/link"
import {useEffect,useState} from "react"
import type {Comparison,Group} from "../app/types"
import {EvidenceView} from "./Evidence"
import {FixBlock,ImpactChip,PlainList,Verdict} from "./Result"
import {decodeReport,type ReportInput} from "./Share"
import {request} from "./Storage"

/** Printable, shareable audit report rebuilt from the link: no account, no server storage. */
export function Report(){
 const [input,setInput]=useState<ReportInput|null>(null),[pairs,setPairs]=useState<Comparison[]|null>(null),[error,setError]=useState(""),[copied,setCopied]=useState(false),[at,setAt]=useState("")
 useEffect(()=>{
  const load=()=>{const r=decodeReport(location.hash);setInput(r);setPairs(null);setError("");setAt(new Date().toLocaleString("en",{dateStyle:"medium",timeStyle:"short"}))
   if(!r)return
   const body=r.k==="compare"?{action:"compare",left:r.left,right:r.right,dialect:r.dialect}:{action:"audit",queries:[r.sql],dialect:r.dialect}
   request(body).then(d=>setPairs(r.k==="compare"?[d.comparison]:(d.groups as Group[]).flatMap(g=>g.comparisons))).catch(e=>setError(String(e).replace(/^Error: /,"")))}
  load();addEventListener("hashchange",load);return()=>removeEventListener("hashchange",load)
 },[])
 if(!input)return <div className="card"><h2>No report in this link</h2><p>Reports are created from the <Link href="/compare/">Compare</Link> or <Link href="/audit/">Audit</Link> pages with <b>Copy share link</b>. The queries travel inside the link itself, so nothing is stored on a server.</p></div>
 const conflicts=pairs?.filter(p=>p.findings.length).length??0
 return <div className="report">
  <div className="bar noPrint"><button className="primary" onClick={()=>print()}>Download PDF</button><button onClick={()=>navigator.clipboard?.writeText(location.href).then(()=>{setCopied(true);setTimeout(()=>setCopied(false),1600)}).catch(()=>{})}>{copied?"Link copied ✓":"Copy link"}</button></div>
  <div className="card flat reportHead"><div><small>METRICGUARD AUDIT REPORT</small><h2>{input.k==="compare"?"Two KPI definitions compared":"KPI definitions audited"}</h2><p>Generated {at} · dialect {input.dialect} · deterministic SQLGlot engine</p></div>{pairs&&<div className="reportStat"><strong>{conflicts}</strong><small>conflict{conflicts===1?"":"s"}</small></div>}</div>
  {error&&<p role="alert">{error}</p>}
  {!pairs&&!error&&<p>Re-running the audit…</p>}
  {pairs?.map((p,i)=><section key={i} className="card flat reportItem"><h3>{p.metric.replace(/_/g," ")}</h3><Verdict pair={p}/><PlainList pair={p}/><ImpactChip impact={p.impact_score}/><EvidenceView pair={p}/><FixBlock fix={p.fix}/></section>)}
  <p className="printOnly"><small>Re-run this report: {typeof location!=="undefined"?location.href:""}</small></p>
 </div>
}
