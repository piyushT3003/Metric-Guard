"use client"
import {useMemo,useState} from "react"
import type {LineageData,LineageNode} from "../app/types"

const COLS:[LineageNode["kind"],string][]=[["source","Source tables"],["model","dbt models"],["kpi","KPIs"],["dashboard","Dashboards"]]
const W=980,ROW=46,TOP=44,NODE_W=190

/** Source tables → models → KPIs → dashboards. Click any node to trace everything it touches. */
export function Lineage({data}:{data:LineageData}){
 const {nodes,edges}=data.lineage
 // Draw source→model, model→KPI and KPI→dashboard; model→dashboard edges only feed the side panel.
 const drawn=edges.filter(([a,b])=>!(a.startsWith("model:")&&b.startsWith("dashboard:")))
 const cols=COLS.map(([k])=>nodes.filter(n=>n.kind===k))
 const height=TOP+Math.max(...cols.map(c=>c.length))*ROW+10
 const pos=useMemo(()=>{const p:Record<string,{x:number;y:number}>={};cols.forEach((c,i)=>{const x=20+i*((W-NODE_W-40)/3),off=TOP+(height-TOP-c.length*ROW)/2;c.forEach((n,j)=>{p[n.id]={x,y:off+j*ROW}})});return p},[cols,height])
 const first=nodes.find(n=>n.kind==="kpi"&&n.conflict)?.id??nodes.find(n=>n.kind==="kpi")?.id??""
 const [sel,setSel]=useState(first)
 const lit=useMemo(()=>{
  // Everything downstream of the selection and everything upstream of it, followed transitively.
  const down=new Set([sel]),up=new Set([sel]);let grew=true
  while(grew){grew=false;for(const [a,b] of drawn){if(down.has(a)&&!down.has(b)){down.add(b);grew=true}if(up.has(b)&&!up.has(a)){up.add(a);grew=true}}}
  return new Set([...down,...up])
 },[sel,drawn])
 const node=nodes.find(n=>n.id===sel)
 const dashboardsOf=(model:string)=>edges.filter(([a,b])=>a==="model:"+model&&b.startsWith("dashboard:")).map(([,b])=>nodes.find(n=>n.id===b)?.label||b)
 return <div className="lineage">
  <div className="card graphCard lineageGraph"><div className="scroll"><svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label="KPI lineage graph">
   {COLS.map(([k,label],i)=><text key={k} x={20+i*((W-NODE_W-40)/3)} y={22} className="colHead">{label.toUpperCase()}</text>)}
   {drawn.map(([a,b])=>{const p=pos[a],q=pos[b];if(!p||!q)return null;const x1=p.x+NODE_W,y1=p.y+16,x2=q.x,y2=q.y+16,m=(x1+x2)/2,on=lit.has(a)&&lit.has(b)
    return <path key={a+b} d={`M${x1},${y1} C${m},${y1} ${m},${y2} ${x2},${y2}`} className={"edge"+(on?" on":"")+(on&&(nodes.find(n=>n.id===a)?.conflict||nodes.find(n=>n.id===b)?.conflict)?" bad":"")}/>})}
   {nodes.map(n=>{const p=pos[n.id];const on=lit.has(n.id);return <g key={n.id} transform={`translate(${p.x},${p.y})`} className={"lnode "+n.kind+(on?" on":"")+(n.id===sel?" sel":"")+(n.conflict?" bad":"")} onClick={()=>setSel(n.id)} role="button" tabIndex={0} aria-label={`${n.kind} ${n.label}`} onKeyDown={e=>{if(e.key==="Enter"||e.key===" ")setSel(n.id)}}>
    <rect width={NODE_W} height={32} rx={9}/><text x={12} y={20}>{n.label.length>24?n.label.slice(0,23)+"…":n.label}</text>{n.conflict&&<circle cx={NODE_W-14} cy={16} r={4.5}/>}</g>})}
  </svg></div><p className="legendRow"><span className="dotBad"/> KPI with conflicting definitions · click any box to trace it</p></div>
  <aside className="card inspector">{node&&<>
   <small>{node.kind.toUpperCase()}</small><h2>{node.label}</h2>
   {node.kind==="kpi"&&<>{node.conflict?<p className="high">Defined {new Set(node.definitions?.map(d=>d.expression.toLowerCase().split(" as ")[0])).size} different ways. Dashboards below may disagree.</p>:<p className="good">One consistent definition.</p>}
    <h4>Definitions and the dashboards they feed</h4><ul className="defs">{node.definitions?.map(d=><li key={d.model}><b>{d.model}</b><pre>{d.expression}</pre><small>{dashboardsOf(d.model).join(", ")||"No dashboard registered"}</small></li>)}</ul></>}
   {node.kind!=="kpi"&&<><h4>Connected</h4><ul className="defs">{nodes.filter(n=>n.id!==node.id&&lit.has(n.id)).map(n=><li key={n.id}><button className="linkish" onClick={()=>setSel(n.id)}>{n.kind}: {n.label}</button></li>)}</ul></>}
   {node.path&&<p><small>{node.path}</small></p>}
   {node.owner&&<p><small>Owner: {node.owner}</small></p>}
  </>}</aside>
 </div>
}
