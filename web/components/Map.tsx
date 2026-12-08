"use client"
import {useState} from "react"
import type {Demo} from "../app/types"
import {EvidenceView} from "./Evidence"
import {Visual} from "./Visual"
export function DriftMap({rows}:{rows:Demo[]}){
 const [filter,setFilter]=useState("All"),[sort,setSort]=useState("Drift score"),[view,setView]=useState("Map"),[active,setActive]=useState<Demo|null>(null)
 const data=rows.filter(r=>filter==="All"||(filter==="Drift"?r.score>0:r.score===0)).sort((a,b)=>sort==="Metric"?a.metric.localeCompare(b.metric):b.score-a.score)
 return <><div className="bar"><label>Filter <select value={filter} onChange={e=>setFilter(e.target.value)}>{["All","Drift","Consistent"].map(x=><option key={x}>{x}</option>)}</select></label><label>Sort by <select value={sort} onChange={e=>setSort(e.target.value)}><option>Drift score</option><option>Metric</option></select></label><button onClick={()=>setView(view==="Map"?"List":"Map")}>{view==="Map"?"Show 2D list":"Show map"}</button></div>
 {view==="Map"&&<Visual rows={data} pick={setActive}/>}<div className="mapLayout"><section className="card"><h2>Implementations</h2>{data.map(d=><button className="row" key={d.id} onClick={()=>setActive(d)}><span>{d.metric}<small>{d.family}</small></span><span className={d.score?"medium":"good"}>{d.score.toFixed(2)}</span></button>)}</section>
 <aside className="card" aria-live="polite">{active?<><button className="close" onClick={()=>setActive(null)}>Close</button><h2>{active.metric}</h2><p>{active.family}</p><EvidenceView pair={active}/>{active.impact&&<p>Seeded demo dataset · reference {active.impact.left} · implementation {active.impact.right} · change {active.impact.percentage_difference?.toFixed(2)??"undefined"}%</p>}<h3>Certified SQL</h3><pre>{active.canonical_sql}</pre></>:<><h2>Definition inspector</h2><p>Select an implementation to inspect its SQL, findings, and demo impact.</p></>}</aside></div></>
}

