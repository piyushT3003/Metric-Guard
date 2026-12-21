"use client"
import {useEffect,useState} from "react"
import type {Comparison} from "../app/types"
import {notifyNew} from "./Alerts"
import {FixBlock,ImpactChip,PlainList,Verdict} from "./Result"
import {reportUrl} from "./Share"
import {request} from "./Storage"

const examples:[string,string,string][]=[
 ["Revenue: discounts","SELECT SUM(gross_amount) AS revenue\nFROM orders\nWHERE is_test = 0","SELECT SUM(gross_amount - discount_amount) AS revenue\nFROM orders\nWHERE is_test = 0"],
 ["Customers: distinct","SELECT COUNT(DISTINCT customer_id) AS active_customers\nFROM orders\nWHERE is_test = 0","SELECT COUNT(customer_id) AS active_customers\nFROM orders"],
 ["Same math, rewritten","SELECT SUM(gross_amount) AS revenue FROM orders WHERE is_test = 0","select sum(o.gross_amount) as revenue\nfrom orders o\nwhere 0 = o.is_test"],
]

/** Paste two queries and see at once whether they define the KPI the same way. */
export function Compare(){
 const [left,setLeft]=useState(examples[0][1]),[right,setRight]=useState(examples[0][2]),[dialect,setDialect]=useState("postgres")
 const [warehouse,setWarehouse]=useState(""),[pair,setPair]=useState<Comparison|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState("")
 const [scale,setScale]=useState(""),[ai,setAi]=useState<Record<string,string>>({}),[aiBusy,setAiBusy]=useState(false),[shared,setShared]=useState(false)
 const [aiOn,setAiOn]=useState(false),[local,setLocal]=useState<""|"loading"|"done">("")
 useEffect(()=>{fetch("/api/audit").then(r=>r.json()).then(s=>setAiOn(Boolean(s.ai))).catch(()=>{})},[])
 const reset=()=>{setPair(null);setError("");setAi({})}
 async function run(){setBusy(true);setError("");setAi({});try{
  const data=await request({action:"compare",left,right,dialect,warehouse:warehouse.trim()||undefined},()=>setLocal("loading"))
  setLocal(data.engine==="browser"?"done":"")
  const c:Comparison=data.comparison;setPair(c)
  if(c.findings.length)notifyNew(c.findings.map(f=>f.id),{title:`New conflict in “${c.metric.replace(/_/g," ")}”`,body:c.findings[0].plain||c.findings[0].reason,href:"/compare/"})
 }catch(e){setError(String(e).replace(/^Error: /,""))}finally{setBusy(false)}}
 async function explain(){if(!pair)return;setAiBusy(true);try{
  const data=await request({action:"compare",left,right,dialect,explain:true})
  const out:Record<string,string>={};const ids=pair.findings.map(f=>f.id);(data.explanations as {text:string;evidence_ids:string[]}[]).forEach((x,i)=>{const id=x.evidence_ids.find(v=>ids.includes(v))||ids[i];if(id)out[id]=x.text});setAi(out)
 }catch(e){setError("AI explanation unavailable: "+String(e).replace(/^Error: /,""))}finally{setAiBusy(false)}}
 function share(){navigator.clipboard?.writeText(reportUrl({k:"compare",left,right,dialect})).then(()=>{setShared(true);setTimeout(()=>setShared(false),1800)}).catch(()=>{})}
 const n=Number(scale.replace(/[^\d.]/g,""))
 return <>
  <div className="card editor">
   <div className="sectionHead"><h2>Paste two queries</h2><label>Dialect <select disabled={busy} value={dialect} onChange={e=>{setDialect(e.target.value);reset()}}>{["postgres","bigquery","snowflake","duckdb","mysql"].map(d=><option key={d}>{d}</option>)}</select></label></div>
   <div className="bar">{examples.map(([name,a,b])=><button key={name} disabled={busy} onClick={()=>{setLeft(a);setRight(b);reset()}}>{name}</button>)}</div>
   <div className="split pair"><div><label htmlFor="left">Query A (for example, Finance)</label><textarea id="left" rows={7} spellCheck={false} value={left} disabled={busy} onChange={e=>{setLeft(e.target.value);reset()}}/></div>
    <div><label htmlFor="right">Query B (for example, Marketing)</label><textarea id="right" rows={7} spellCheck={false} value={right} disabled={busy} onChange={e=>{setRight(e.target.value);reset()}}/></div></div>
   <details className="warehouse"><summary>Measure on your own warehouse (optional, read-only)</summary><p>By default both queries run on a seeded 160-order demo dataset. To measure the real gap, paste a Postgres URL (free Neon or Supabase work). The session is read-only with an 8 second timeout and only one row is read. Nothing is stored. For DuckDB files or the free BigQuery sandbox use the CLI: <code>metricguard impact a.sql b.sql --warehouse duckdb:///shop.db</code>.</p><input aria-label="Postgres URL" placeholder="postgresql://readonly_user:password@host/db" value={warehouse} onChange={e=>{setWarehouse(e.target.value);reset()}} autoComplete="off" spellCheck={false}/></details>
   <button className="primary" disabled={busy||!left.trim()||!right.trim()} onClick={run}>{busy?(local==="loading"?"Loading in-browser engine…":"Comparing…"):"Compare definitions"}</button>
  </div>
  {error&&<p role="alert">{error}</p>}
  {pair&&<section aria-live="polite" className="result">
   {local==="done"&&<p className="localEngine"><span className="badge">In-browser engine</span> The API is unavailable, so the same Python engine ran in your browser on Pyodide. Findings and fixes are identical; measured gaps and fix execution need the server.</p>}
   <Verdict pair={pair}/>
   {pair.findings.length>0&&<div className="card flat"><div className="sectionHead"><h2>What differs, in plain English</h2>{aiOn&&<button disabled={aiBusy} onClick={explain}>{aiBusy?"Asking AI…":"Explain with AI"}</button>}</div><PlainList pair={pair} ai={ai}/>
    <div className="impactRow"><ImpactChip impact={pair.impact_score} scale={n||undefined}/><label className="scaleBox">Your real value of this KPI per month (optional)<input inputMode="decimal" placeholder="e.g. 2,500,000" value={scale} onChange={e=>setScale(e.target.value)}/></label></div>
    {pair.impact&&pair.impact.left!=null&&<p className="measured"><small>{pair.impact.source}: A = {pair.impact.left?.toLocaleString("en")} · B = {pair.impact.right?.toLocaleString("en")}</small></p>}
    <FixBlock fix={pair.fix} title="Auto-fix: Query B rewritten to match Query A"/>
    {pair.certified_sql&&<><h4>Company-certified definition</h4><pre>{pair.certified_sql}</pre></>}
   </div>}
   <div className="bar shareBar"><button onClick={share}>{shared?"Link copied ✓":"Copy share link"}</button><button onClick={()=>{location.href=reportUrl({k:"compare",left,right,dialect})}}>Open report / save as PDF</button></div>
  </section>}
 </>
}
