"use client"
import {useEffect,useRef,useState} from "react"
import type {AgentEvent,AgentInfo,Comparison} from "../app/types"
import {EvidenceView} from "./Evidence"

type Walkthrough={goal:string;events:AgentEvent[];after_approve:AgentEvent[];after_decline:AgentEvent[]}
type Run={state:unknown;sig:string}
const GOALS=[
 "Audit every KPI in this project, prove each conflict with a counterexample, fix what drifts from the certified dictionary and open one pull request.",
 "Find every revenue definition and explain how they differ, with counterexamples. Do not change anything.",
 "Check whether Active Customers is defined consistently and draft a verified fix if it is not."
]
const LABELS:Record<string,string>={scan_project:"Scan project",read_file:"Read file",audit_metric:"Audit metric",counterexample:"Find counterexample",verify_fix:"Verify fix",open_pull_request:"Open pull request"}
const short=(ref:unknown)=>String(ref??"").replace(/^models\//,"").replace(/::.*$/,"")
const COLS=["order_id","customer_id","gross_amount","discount_amount","refund_amount","is_test"]
const num=(v:unknown)=>v==null?"NULL":typeof v==="number"?new Intl.NumberFormat("en").format(v):String(v)

async function post(body:{action:string;[key:string]:unknown},attempt=0):Promise<Run&{events:AgentEvent[];state:{done:boolean;pending:unknown}}>{
 const res=await fetch("/api/agent",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})
 const data=await res.json().catch(()=>({error:"The agent service returned an invalid response"}))
 // A step carries its whole signed state, so a step that failed upstream can be sent again as is.
 // Free model tiers often answer 429 or 503 for a few seconds, so back off and try again.
 if(res.status>=500&&body.action==="step"&&attempt<3){await new Promise(r=>setTimeout(r,[4000,10000,20000][attempt]));return post(body,attempt+1)}
 if(!res.ok)throw Error(data.error||"Request failed")
 return data as Run&{events:AgentEvent[];state:{done:boolean;pending:unknown}}
}

function inline(text:string){return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/).map((part,i)=>part.startsWith("**")&&part.endsWith("**")&&part.length>4?<b key={i}>{/^`[^`]+`$/.test(part.slice(2,-2))?<code>{part.slice(3,-3)}</code>:part.slice(2,-2)}</b>:part.startsWith("`")&&part.endsWith("`")&&part.length>2?<code key={i}>{part.slice(1,-1)}</code>:part)}
function Prose({text}:{text:string}){
 const blocks:JSX.Element[]=[];let items:string[]=[]
 const flush=()=>{if(items.length){blocks.push(<ul key={blocks.length}>{items.map((t,i)=><li key={i}>{inline(t)}</li>)}</ul>);items=[]}}
 for(const raw of text.split("\n")){const line=raw.trim()
  if(/^[-*] /.test(line)){items.push(line.slice(2));continue}
  flush();if(!line)continue
  const h=/^#{1,6} (.*)/.exec(line)
  blocks.push(h?<h4 key={blocks.length}>{inline(h[1])}</h4>:<p key={blocks.length}>{inline(line)}</p>)}
 flush();return <>{blocks}</>
}
function Diff({text}:{text:string}){return <pre className="diff"><code>{text.split("\n").map((line,i)=><span key={i} className={line.startsWith("+")&&!line.startsWith("+++")?"add":line.startsWith("-")&&!line.startsWith("---")?"del":undefined}>{line+"\n"}</span>)}</code></pre>}

function ToolInput({name,input}:{name:string;input:Record<string,unknown>}){
 if(name==="audit_metric")return <span>{String(input.metric)}</span>
 if(name==="counterexample")return <span>{short(input.left_ref)} vs {short(input.right_ref)}</span>
 if(name==="verify_fix")return <span>{String(input.metric)}</span>
 if(name==="read_file")return <span>{String(input.path)}</span>
 if(name==="open_pull_request")return <span>{String(input.title)}</span>
 return null
}

function Result({e}:{e:Extract<AgentEvent,{kind:"result"}>}){
 const o=e.output
 if(e.error)return <p role="alert">{String(o.error)}</p>
 if(e.name==="scan_project")return <div className="scroll"><table><thead><tr><th>Metric</th><th>Implementations</th><th>Drifting</th></tr></thead><tbody>{(o.metrics as {metric:string;implementations:unknown[];drifting_refs:string[]}[]).map(m=><tr key={m.metric}><td>{m.metric}</td><td>{m.implementations.length}</td><td className={m.drifting_refs.length?"high":"good"}>{m.drifting_refs.length?m.drifting_refs.map(short).join(", "):"None"}</td></tr>)}</tbody></table><small>{o.kpi_outputs} KPI outputs in {o.sql_files} SQL files{o.skipped_count?` · ${o.skipped_count} files skipped`:""}</small></div>
 if(e.name==="audit_metric")return <>{(o.comparisons as (Comparison&{left_ref:string;right_ref:string})[]).map((c,i)=><details key={i}><summary>{c.left_ref==="certified"?"Certified definition":short(c.left_ref)} vs {short(c.right_ref)} · {c.findings.map(f=>f.detector).join(", ")||"unclassified"}</summary><EvidenceView pair={c}/></details>)}<small>{o.consistent_pairs} consistent {o.consistent_pairs===1?"pair":"pairs"}</small></>
 if(e.name==="counterexample"){
  if(!o.available)return <p>{String(o.reason)}</p>
  const rows=o.rows as Record<string,number>[],cols=rows.length?[...COLS.filter(c=>c in rows[0]),...Object.keys(rows[0]).filter(c=>!COLS.includes(c))]:[]
  return <div className="counter"><p><b>{rows.length} {rows.length===1?"order":"orders"}</b> {rows.length===1?"is":"are"} enough: {short(o.left_ref)==="certified"?"certified definition":short(o.left_ref)} returns <b className="good">{num(o.left_value)}</b>, {short(o.right_ref)} returns <b className="high">{num(o.right_value)}</b>.</p>
  {rows.length>0&&<div className="scroll"><table><thead><tr>{cols.map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i}>{cols.map(k=><td key={k}>{num(r[k])}</td>)}</tr>)}</tbody></table></div>}
  <small>On all {o.full_sandbox.orders} seeded orders: {num(o.full_sandbox.left_value)} vs {num(o.full_sandbox.right_value)}</small></div>
 }
 if(e.name==="verify_fix")return <p><span className={o.passed?"badge good":"badge high"}>{o.passed?"Passed":"Failed"}</span> {o.passed?`Matches certified ${o.metric}.`:String(o.reason||o.comparison?.findings?.[0]?.reason||"Still drifts")}</p>
 if(e.name==="open_pull_request"){
  if(o.declined)return <p>Declined. Nothing was written.</p>
  return <>{o.opened?<p><a className="button" href={String(o.url)} target="_blank" rel="noreferrer">Pull request #{o.number} on {o.repo} ↗</a></p>:<p>{String(o.reason)}</p>}{(o.changes as {path:string;diff:string}[]).map(c=><Diff key={c.path} text={c.diff}/>)}</>
 }
 if(e.name==="read_file")return <pre><code>{String(o.compiled)}</code></pre>
 return null
}

export function Agent(){
 const [info,setInfo]=useState<AgentInfo|null>(null)
 const [source,setSource]=useState("sample"),[repo,setRepo]=useState(""),[goal,setGoal]=useState(GOALS[0]),[code,setCode]=useState("")
 const [events,setEvents]=useState<AgentEvent[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState(""),[mode,setMode]=useState<"live"|"walkthrough"|null>(null)
 const [awaiting,setAwaiting]=useState(false)
 const script=useRef<Walkthrough|null>(null),run=useRef<Run|null>(null),stop=useRef(false),end=useRef<HTMLLIElement>(null)
 useEffect(()=>{fetch("/api/agent").then(r=>r.json()).then(setInfo).catch(()=>setInfo({live:false,access_code_required:false,pull_requests:false,model:""}))},[])
 useEffect(()=>{if(events.length>1)end.current?.scrollIntoView({block:"nearest",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"})},[events.length])
 const results=new Map(events.flatMap(e=>e.kind==="result"?[[e.id,e] as const]:[]))
 const done=events.some(e=>e.kind==="done")

 function reset(next:"live"|"walkthrough"){stop.current=false;run.current=null;setEvents([]);setError("");setAwaiting(false);setMode(next)}
 async function drive(first:Promise<Awaited<ReturnType<typeof post>>>){
  setBusy(true);setError("");try{let res=await first
   for(;;){setEvents(es=>[...es,...res.events]);run.current={state:res.state,sig:res.sig}
    if(res.state.pending){setAwaiting(true);break}
    if(res.state.done||stop.current)break
    res=await post({action:"step",state:res.state,sig:res.sig,code})}
  }catch(e){setError(String(e instanceof Error?e.message:e))}finally{setBusy(false)}
 }
 function start(){reset("live");drive(post({action:"start",source:source==="sample"?"sample":repo.trim(),goal,code}))}
 async function play(events:AgentEvent[]){
  setBusy(true);const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches
  for(const e of events){if(stop.current)break;if(!reduce)await new Promise(r=>setTimeout(r,e.kind==="result"?650:400));setEvents(es=>[...es,e]);if(e.kind==="approval"){setAwaiting(true);break}}
  setBusy(false)
 }
 async function startWalkthrough(){reset("walkthrough");setBusy(true)
  try{script.current=(await import("../app/agent-walkthrough.json")).default as unknown as Walkthrough}catch{setBusy(false);setError("Could not load the walkthrough");return}
  setGoal(script.current.goal);setSource("sample");play(script.current.events)}
 function decide(decision:"approve"|"decline"){
  setAwaiting(false)
  if(mode==="walkthrough"&&script.current)play(decision==="approve"?script.current.after_approve:script.current.after_decline)
  else if(run.current)drive(post({action:"step",...run.current,decision,code}))
 }
 const live=Boolean(info?.live)
 return <>
  <div className="card editor agentForm">
   <div className="sectionHead"><h2>Run setup</h2><span className="mode"><b/> {info==null?"Checking…":live?`Live · ${info.model}`:"Walkthrough mode"}</span></div>
   <fieldset disabled={busy}><legend>Project</legend><label><input type="radio" name="source" checked={source==="sample"} onChange={()=>setSource("sample")}/> Bundled sample dbt project</label><label><input type="radio" name="source" checked={source==="github"} onChange={()=>setSource("github")}/> Public GitHub repository</label>
   {source==="github"&&<input aria-label="GitHub repository URL" placeholder="https://github.com/owner/repo" value={repo} onChange={e=>setRepo(e.target.value)}/>}</fieldset>
   <label htmlFor="goal">Goal</label><div className="bar">{GOALS.map((g,i)=><button key={i} disabled={busy} onClick={()=>setGoal(g)} aria-pressed={goal===g}>{["Audit and fix","Explain revenue","Check customers"][i]}</button>)}</div>
   <textarea id="goal" rows={3} value={goal} disabled={busy} onChange={e=>setGoal(e.target.value)}/>
   {info?.access_code_required&&<><label htmlFor="code">Access code</label><input id="code" type="password" value={code} onChange={e=>setCode(e.target.value)}/></>}
   <div className="bar"><button className="primary" disabled={!live||busy||!goal.trim()||(source==="github"&&!repo.trim())} onClick={start}>{busy&&mode==="live"?"Agent running…":"Run agent"}</button><button disabled={busy} onClick={startWalkthrough}>Play walkthrough</button>{busy&&<button onClick={()=>{stop.current=true}}>Stop</button>}</div>
   {!live&&info!=null&&<p><small>Live runs are off on this deployment. The walkthrough replays a run on the bundled sample project. Its narration is scripted, and every tool result in it is real output from the engine.</small></p>}
  </div>
  {error&&<p role="alert">{error}</p>}
  {events.length>0&&<section aria-live="polite"><div className="sectionHead"><h2>Timeline</h2>{mode==="walkthrough"&&<small>Scripted walkthrough · real engine output</small>}</div>
   <ol className="timeline">{events.map((e,i)=>{
    if(e.kind==="thinking")return <li key={i} className="ev think"><small>Reasoning</small><p>{e.text}</p></li>
    if(e.kind==="say")return <li key={i} className="ev say"><Prose text={e.text}/></li>
    if(e.kind==="tool"){const r=results.get(e.id);return <li key={i} className={"ev tool card"+(r?.error?" failed":"")}><div className="sectionHead"><h3>{LABELS[e.name]||e.name}</h3><small><ToolInput name={e.name} input={e.input}/></small>{!r&&e.name!=="open_pull_request"&&<span className="pulse"/>}</div>{r&&<Result e={r}/>}</li>}
    if(e.kind==="approval")return <li key={i} className="ev approval card"><h3>Approval needed</h3><p>The agent wants to {e.preview.target&&e.preview.target.includes("/")?`open a pull request on ${e.preview.target}`:"publish these changes as a patch"}. {e.preview.verified?"The engine re-checked every change and found no drift.":`The engine rejected it: ${e.preview.error}`}</p>{e.preview.changes?.map(c=><Diff key={c.path} text={c.diff}/>)}{awaiting&&i===events.length-1&&<div className="bar"><button className="primary" onClick={()=>decide("approve")} disabled={!e.preview.verified}>Approve</button><button onClick={()=>decide("decline")}>Decline</button></div>}</li>
    if(e.kind==="done")return <li key={i} className="ev"><h2>Run complete</h2>{e.reason!=="complete"&&<p>The run stopped early ({e.reason.replace("_"," ")}).</p>}</li>
    return null
   })}<li ref={end} aria-hidden="true"/></ol>
   {!done&&!busy&&!awaiting&&mode==="live"&&run.current&&<button onClick={()=>drive(post({action:"step",...run.current!,code}))}>Continue</button>}
  </section>}
 </>
}
