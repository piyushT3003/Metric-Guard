"use client"
import Link from "next/link"
import {useEffect,useRef,useState} from "react"

/** In-app alerts only: kept in this browser, never sent by email or chat. */
export type Alert={id:string;at:number;title:string;body:string;href:string;read:boolean}
const KEY="metricguard.alerts.v1",SEEN="metricguard.seen.v1",EVENT="metricguard:alerts"
function load<T>(key:string,fallback:T):T{try{const raw=localStorage.getItem(key);return raw?JSON.parse(raw):fallback}catch{return fallback}}
function save(key:string,value:unknown){try{localStorage.setItem(key,JSON.stringify(value))}catch{}}

/** Raise an alert for each finding id this browser has not seen before. Returns how many were new. */
export function notifyNew(ids:string[],alert:Omit<Alert,"id"|"at"|"read">){
 const seen=new Set(load<string[]>(SEEN,[])),fresh=ids.filter(i=>!seen.has(i))
 if(!fresh.length)return 0
 fresh.forEach(i=>seen.add(i));save(SEEN,[...seen].slice(-2000))
 const list=load<Alert[]>(KEY,[])
 list.unshift({...alert,id:fresh[0]+":"+Date.now(),at:Date.now(),read:false})
 save(KEY,list.slice(0,30));dispatchEvent(new Event(EVENT))
 return fresh.length
}

const ago=(t:number)=>{const s=(Date.now()-t)/1000;return s<60?"just now":s<3600?Math.round(s/60)+" min ago":s<86400?Math.round(s/3600)+" h ago":Math.round(s/86400)+" d ago"}

/** Header bell. Seeds one alert per real-world scan the first time it is seen. */
export function Bell({scan}:{scan:{ids:string[];title:string;body:string}}){
 const [list,setList]=useState<Alert[]>([]),[open,setOpen]=useState(false),box=useRef<HTMLDivElement>(null)
 useEffect(()=>{
  const sync=()=>setList(load<Alert[]>(KEY,[]))
  notifyNew(scan.ids,{title:scan.title,body:scan.body,href:"/findings/"})
  sync();addEventListener(EVENT,sync);addEventListener("storage",sync)
  const away=(e:MouseEvent)=>{if(box.current&&!box.current.contains(e.target as Node))setOpen(false)}
  addEventListener("pointerdown",away)
  return()=>{removeEventListener(EVENT,sync);removeEventListener("storage",sync);removeEventListener("pointerdown",away)}
 },[scan])
 const unread=list.filter(a=>!a.read).length
 function markAll(){const next=list.map(a=>({...a,read:true}));save(KEY,next);setList(next)}
 return <div className="bell" ref={box}><button aria-label={`Alerts, ${unread} unread`} aria-expanded={open} onClick={()=>setOpen(!open)}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15zM10 20a2 2 0 0 0 4 0" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round"/></svg>{unread>0&&<b>{unread}</b>}</button>
  {open&&<div className="bellMenu" role="dialog" aria-label="Alerts"><div className="sectionHead"><h3>Alerts</h3>{unread>0&&<button className="linkish" onClick={markAll}>Mark all read</button>}</div>
   {!list.length?<p>No alerts yet. When an audit or comparison finds a conflict you have not seen before, it shows up here.</p>:<ul>{list.map(a=><li key={a.id} className={a.read?"":"unread"}><Link href={a.href} onClick={()=>{const next=list.map(x=>x.id===a.id?{...x,read:true}:x);save(KEY,next);setList(next);setOpen(false)}}><b>{a.title}</b><span>{a.body}</span><small>{ago(a.at)}</small></Link></li>)}</ul>}
   <small className="bellNote">Alerts stay in this browser. Nothing is emailed.</small></div>}
 </div>
}
