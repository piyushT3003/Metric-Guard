import {realworld} from "../data"
import type {HistoryEvent} from "../types"
const file=(p:string)=>p.split("/").slice(-1)[0]
export default function Page(){
 const p=realworld().projects.find(x=>x.history.length)
 const byCommit=new Map<string,HistoryEvent[]>()
 p?.history.forEach(e=>{const k=e.commit;byCommit.set(k,[...(byCommit.get(k)||[]),e])})
 return <><div className="kicker">GIT FOR KPIS</div><h1>Definition history</h1>
 <p>Code changes are reviewed line by line, but a KPI can quietly change meaning in a one-word edit. MetricGuard walks a project&apos;s git history and records every commit where a KPI&apos;s calculation changed, with the before and after.</p>
 <p className="hint"><b>How to use:</b> each entry is a real commit{p?<> in <a href={`https://github.com/${p.repo}`} target="_blank" rel="noreferrer">{p.repo}</a> ({p.history_files} model files, full history)</>:null}. Open one to see the old and new definition. Run it on your own repository with <code>metricguard history models/orders.sql</code>.</p>
 {p&&<div className="stats"><div><small>Commits that changed a KPI</small><strong>{byCommit.size}</strong></div><div><small>KPI definition changes</small><strong>{p.history.length}</strong></div><div><small>KPIs affected</small><strong>{new Set(p.history.map(e=>e.metric)).size}</strong></div></div>}
 <ol className="timeline history">{[...byCommit.entries()].map(([sha,events])=><li key={sha} className="ev card flat"><div className="sectionHead"><h3><a href={events[0].url} target="_blank" rel="noreferrer">{events[0].subject} ↗</a></h3><small>{events[0].date} · {sha.slice(0,7)}</small></div>
  <p>{events.length} KPI definition{events.length===1?"":"s"} changed: {[...new Set(events.map(e=>e.metric))].slice(0,6).join(", ")}{events.length>6?"…":""}</p>
  {events.slice(0,4).map(e=><details key={e.path+e.metric}><summary><b>{e.metric}</b> <small>in {file(e.path)}</small> · {e.plain}</summary><div className="diff"><div className="del">− {e.before}</div><div className="add">+ {e.after}</div></div></details>)}
  {events.length>4&&<p><small>and {events.length-4} more in this commit</small></p>}</li>)}</ol>
 </>}
