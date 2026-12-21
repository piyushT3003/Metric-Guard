"use client"
import {useEffect,useState} from "react"
import type {Dict,Group} from "../app/types"
import {download,request,saved} from "./Storage"
import {EvidenceView} from "./Evidence"
import {notifyNew} from "./Alerts"
import {reportUrl} from "./Share"
const examples:Record<string,string>={
 "Revenue components":'SELECT SUM(gross_amount) AS total_revenue FROM orders WHERE is_test = 0;\n\nSELECT SUM(gross_amount - discount_amount) AS total_revenue FROM orders WHERE is_test = 0;',
 "Customer count":'SELECT COUNT(DISTINCT customer_id) AS active_customers FROM orders WHERE is_test = 0;\n\nSELECT COUNT(customer_id) AS active_customers FROM orders WHERE is_test = 0;',
 "Order filters":'SELECT COUNT(DISTINCT order_id) AS orders FROM orders;\n\nSELECT COUNT(DISTINCT order_id) AS orders FROM orders WHERE is_test = 0;'
}
export function Audit({initial}:{initial:Dict}){
 const [sql,setSql]=useState(Object.values(examples)[0]),[dialect,setDialect]=useState("postgres"),[groups,setGroups]=useState<Group[]|null>(null)
 const [ai,setAi]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(""),[ex,setEx]=useState<{text:string;evidence_ids:string[]}[]>([]),[shared,setShared]=useState(false),[local,setLocal]=useState<""|"loading"|"done">("")
 useEffect(()=>{fetch("/api/audit").then(r=>r.json()).then(s=>setAi(Boolean(s.ai))).catch(()=>{})},[])
 function clear(){setGroups(null);setEx([]);setError("")}
 async function run(action:string){setBusy(true);setError("");try{
 const data=await request({action,queries:[sql],dialect,dictionary:saved(initial)},()=>setLocal("loading"))
 setLocal(data.engine==="browser"?"done":"")
 if(action==="audit"){setGroups(data.groups);setEx([])
  const found=(data.groups as Group[]).flatMap(g=>g.comparisons.flatMap(p=>p.findings.map(f=>({g:g.metric,f}))))
  if(found.length)notifyNew(found.map(x=>x.f.id),{title:`New conflict in “${found[0].g.replace(/_/g," ")}”`,body:found[0].f.plain||found[0].f.reason,href:"/audit/"})}
 else setEx(data.explanations)
 }catch(e){setError(String(e))}finally{setBusy(false)}}
 function exportReport(){const body=(groups||[]).map(g=>"# "+g.metric+"\n\n"+g.comparisons.map(p=>[p.left_sql,p.right_sql].map(s=>"```sql\n"+s+"\n```").join("\n")+"\n"+p.findings.map(f=>"- "+f.detector+" ["+f.id+"] "+f.reason+"\n  Evidence: "+f.right.text).join("\n")).join("\n\n")+"\n\nCertified SQL\n\n"+(g.canonical_sql||"No certified entry")).join("\n\n");download("metricguard-audit.md",body,"text/markdown")}
 return <><div className="card editor"><div className="sectionHead"><h2>SQL workspace</h2><label>Dialect <select disabled={busy} value={dialect} onChange={e=>{setDialect(e.target.value);clear()}}>{["postgres","bigquery","snowflake","duckdb","mysql"].map(d=><option key={d}>{d}</option>)}</select></label></div><div className="bar">{Object.keys(examples).map(name=><button disabled={busy} key={name} onClick={()=>{setSql(examples[name]);clear()}}>{name}</button>)}</div>
 <label htmlFor="sql">Queries</label><textarea id="sql" spellCheck={false} value={sql} disabled={busy} onChange={e=>{setSql(e.target.value);clear()}} rows={8}/><button className="primary" disabled={busy||!sql.trim()} onClick={()=>run("audit")}>{busy?(local==="loading"?"Loading in-browser engine…":"Analyzing…"):"Run audit"}</button></div>
 {error&&<p role="alert">{error}</p>}{groups!==null&&<section aria-live="polite"><div className="sectionHead"><h2>Audit findings</h2>{local==="done"&&<span className="badge" title="The API is unavailable, so the Python engine ran in your browser on Pyodide.">In-browser engine</span>}<div className="bar"><button onClick={()=>{navigator.clipboard?.writeText(reportUrl({k:"audit",sql,dialect})).then(()=>{setShared(true);setTimeout(()=>setShared(false),1800)}).catch(()=>{})}}>{shared?"Link copied ✓":"Copy share link"}</button><button onClick={()=>{location.href=reportUrl({k:"audit",sql,dialect})}}>Report / PDF</button><button onClick={exportReport}>Export Markdown</button>{ai&&<button disabled={busy} onClick={()=>run("explain")}>Explain with AI</button>}</div></div>
 {!groups.length&&<p>No aggregate outputs found.</p>}{groups.map(g=><article className="card flat" key={g.metric}><h3>{g.metric}</h3>{!g.comparisons.length&&<p>Supply another implementation or certify a matching dictionary entry.</p>}{g.comparisons.map((p,i)=><EvidenceView key={i} pair={p} full/>)}{g.canonical_sql&&<><h4>Suggested certified SQL</h4><pre>{g.canonical_sql}</pre></>}</article>)}{ex.map((e,i)=><p key={i}>{e.text} <small>{e.evidence_ids.join(", ")}</small></p>)}</section>}</>
}

