"use client"
import {useEffect,useMemo,useState} from "react"
import {useReducedMotion} from "framer-motion"
import type {Demo} from "../app/types"
import {EvidenceView} from "./Evidence"
import {CoreVisual} from "./Visual"
import {DotBars} from "./UI"

const tone=(d:Demo)=>d.findings.some(f=>f.severity==="high")?"high":d.score?"medium":"good"
const hubs:[string,string,(d:Demo)=>boolean][]=[
 ["All","Implementations",()=>true],
 ["Drift","Drifting",d=>d.score>0],
 ["Consistent","Consistent",d=>d.score===0],
 ["High","High severity",d=>d.findings.some(f=>f.severity==="high")],
]
const W=1000,H=780,HUB_X=290,HUB_W=150

function Graph({rows,active,pick}:{rows:Demo[];active:Demo|null;pick:(d:Demo)=>void}){
 const [hub,setHub]=useState(0);const reduce=useReducedMotion(),[pulses,setPulses]=useState(false)
 useEffect(()=>setPulses(!reduce),[reduce])
 const hubY=(i:number)=>H/2+(i-(hubs.length-1)/2)*104
 const lit=new Set(rows.filter(hubs[hub][2]).map(r=>r.id))
 const nodes=useMemo(()=>rows.map((r,i)=>{const t=rows.length>1?i/(rows.length-1)*2-1:0
  return {r,t,x:560+150*(1-t*t),y:H/2+t*(H/2-30),depth:1-Math.abs(t)*.55}}),[rows])
 const hy=hubY(hub),hx=HUB_X+HUB_W
 return <div className="graphScroll"><div className="graph" style={{aspectRatio:`${W}/${H}`}}>
  <svg viewBox={`0 0 ${W} ${H}`} className="graphLines" aria-hidden="true">
   <defs><linearGradient id="beam" x1="0" x2="1"><stop offset="0" stopColor="#f3dfb2" stopOpacity=".95"/><stop offset=".5" stopColor="#e2c58c" stopOpacity=".55"/><stop offset="1" stopColor="#5fe0c1" stopOpacity=".55"/></linearGradient>
    <filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="2.4"/></filter></defs>
   {hubs.map((_,i)=><path key={i} d={`M 150 ${H/2} C 230 ${H/2} 220 ${hubY(i)} ${HUB_X} ${hubY(i)}`} className="hubLine"/>)}
   {nodes.map(({r,x,y,depth},i)=>{const on=lit.has(r.id),d=`M ${hx} ${hy} C ${hx+150} ${hy} ${x-170} ${y} ${x} ${y}`
    return <g key={r.id} opacity={on?depth:.08}>
     <path d={d} stroke="url(#beam)" strokeWidth="3" fill="none" filter="url(#soft)" opacity=".35"/>
     <path d={d} stroke="url(#beam)" strokeWidth={active?.id===r.id?1.8:1} fill="none" className="beam"/>
     {on&&pulses&&<circle r="2.4" fill="#fff5da"><animateMotion dur={`${(2.6+(i%5)*.35).toFixed(2)}s`} repeatCount="indefinite" path={d}/></circle>}
     <circle cx={x} cy={y} r="4.5" fill="#e2c58c"/></g>})}
  </svg>
  <div className="graphCore" style={{left:`${150/W*100}%`,top:"50%"}}><CoreVisual/><div className="coreLabel"><b>Certified dictionary</b><span>{new Set(rows.map(r=>r.metric)).size} metrics</span></div></div>
  {hubs.map(([key,label,test],i)=><button key={key} aria-pressed={hub===i} className={"hub"+(hub===i?" on":"")} style={{left:`${HUB_X/W*100}%`,top:`${hubY(i)/H*100}%`,width:`${HUB_W/W*100}%`}} onClick={()=>setHub(i)}><strong>{rows.filter(test).length}</strong><span>{label}</span></button>)}
  {nodes.map(({r,x,y,depth})=><button key={r.id} className={"chip"+(lit.has(r.id)?"":" dim")+(active?.id===r.id?" on":"")} style={{left:`${(x+12)/W*100}%`,top:`${y/H*100}%`,"--depth":depth} as React.CSSProperties} onClick={()=>pick(r)} title={r.id}>
   <span className="chipName">{r.metric}<small> · {r.family.replace(" dashboard","").replace(" implementation","")}</small></span>
   <span className="chipMeta"><em>{r.score.toFixed(2)}</em><i className={tone(r)}><b/><b/><b/></i></span></button>)}
 </div></div>
}

function Summary({rows}:{rows:Demo[]}){
 const drift=rows.filter(r=>r.score>0),avg=drift.length?drift.reduce((s,r)=>s+r.score,0)/drift.length:0
 const findings=rows.reduce((s,r)=>s+r.findings.length,0)
 return <><div className="inspectorTag"><span className="pulse"/>Portfolio overview</div><h2>Definition inspector</h2><p>Select an implementation to inspect its SQL, findings, and demo impact.</p>
  <div className="scoreCard"><div><small>Mean drift of drifting implementations</small><strong>{Math.round(avg*100)}<sup>%</sup></strong></div><DotBars values={rows.map(r=>r.score)}/></div>
  <div className="kpis">{[["Implementations",rows.length],["Drifting",drift.length],["Findings",findings],["Metrics",new Set(rows.map(r=>r.metric)).size]].map(([k,v])=><div key={k}><strong>{v}</strong><small>{k}</small></div>)}</div></>
}

export function DriftMap({rows}:{rows:Demo[]}){
 const [filter,setFilter]=useState("All"),[sort,setSort]=useState("Drift score"),[view,setView]=useState("Map"),[active,setActive]=useState<Demo|null>(null)
 const data=rows.filter(r=>filter==="All"||(filter==="Drift"?r.score>0:r.score===0)).sort((a,b)=>sort==="Metric"?a.metric.localeCompare(b.metric):b.score-a.score)
 return <><div className="bar toolbar"><label>Filter <select value={filter} onChange={e=>setFilter(e.target.value)}>{["All","Drift","Consistent"].map(x=><option key={x}>{x}</option>)}</select></label><label>Sort by <select value={sort} onChange={e=>setSort(e.target.value)}><option>Drift score</option><option>Metric</option></select></label><button onClick={()=>setView(view==="Map"?"List":"Map")}>{view==="Map"?"Show 2D list":"Show map"}</button></div>
 <div className="mapShell"><div className="mapMain">{view==="Map"&&<section className="card graphCard"><Graph rows={data} active={active} pick={setActive}/></section>}
  <section className="card"><h2>Implementations</h2>{data.map(d=><button className="row" key={d.id} onClick={()=>setActive(d)}><span>{d.metric}<small>{d.family}</small></span><span className={tone(d)}>{d.score.toFixed(2)}</span></button>)}</section></div>
 <aside className="card inspector" aria-live="polite">{active?<><div className="inspectorHead"><span className={"pill "+tone(active)}>{active.score?"Drift":"Consistent"}</span><button className="close" onClick={()=>setActive(null)}>Close</button></div><small>{active.family}</small><h2>{active.metric}</h2>
  <div className={"scoreCard "+tone(active)}><div><small>Drift score</small><strong>{Math.round(active.score*100)}<sup>%</sup></strong></div><DotBars values={active.findings.length?active.findings.map(f=>f.severity==="high"?.65:f.severity==="medium"?.35:.15):[0]}/></div>
  <div className="kpis">{[["Findings",active.findings.length],["High",active.findings.filter(f=>f.severity==="high").length],["Reference checks",active.reference_checks?.length??0],["Impact change",active.impact?.percentage_difference!=null?active.impact.percentage_difference.toFixed(1)+"%":"—"]].map(([k,v])=><div key={k}><strong>{v}</strong><small>{k}</small></div>)}</div>
  <EvidenceView pair={active}/>{active.impact&&<p>Seeded demo dataset · reference {active.impact.left} · implementation {active.impact.right} · change {active.impact.percentage_difference?.toFixed(2)??"undefined"}%</p>}<h3>Certified SQL</h3><pre>{active.canonical_sql}</pre></>:<Summary rows={data}/>}</aside></div></>
}
