"use client"
import Link from "next/link"
import {usePathname} from "next/navigation"
import {useEffect,useState} from "react"

const TILT="main .card:not(.graphCard):not(.inspector):not(.editor), main .stats>div, .heroStage"
/** Pointer-driven 3D tilt and light sheen for cards, plus scroll reveal. One listener for the whole page. */
function useDepthEffects(path:string){
 useEffect(()=>{
  const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches,fine=matchMedia("(pointer: fine)").matches
  const root=document.documentElement
  let frame=0
  const move=(e:PointerEvent)=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(()=>{
   root.style.setProperty("--mx",e.clientX+"px");root.style.setProperty("--my",e.clientY+"px")
   if(reduce||!fine)return
   const el=(e.target as Element|null)?.closest<HTMLElement>(TILT);document.querySelectorAll<HTMLElement>(".tilting").forEach(t=>{if(t!==el){t.classList.remove("tilting");t.style.removeProperty("--rx");t.style.removeProperty("--ry")}})
   if(!el)return;const b=el.getBoundingClientRect(),x=(e.clientX-b.left)/b.width,y=(e.clientY-b.top)/b.height
   el.classList.add("tilting");el.style.setProperty("--rx",((.5-y)*7).toFixed(2)+"deg");el.style.setProperty("--ry",((x-.5)*9).toFixed(2)+"deg")
   el.style.setProperty("--gx",(x*100).toFixed(1)+"%");el.style.setProperty("--gy",(y*100).toFixed(1)+"%")
  })}
  addEventListener("pointermove",move,{passive:true})
  let io:IntersectionObserver|undefined
  if(!reduce&&"IntersectionObserver" in window){
   root.classList.add("reveal-ready")
   io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){e.target.classList.add("in");io?.unobserve(e.target)}}),{rootMargin:"0px 0px -6% 0px"})
   document.querySelectorAll("main section, main .card").forEach(el=>{el.classList.add("reveal");io!.observe(el)})
  }
  return()=>{removeEventListener("pointermove",move);io?.disconnect();cancelAnimationFrame(frame)}
 },[path])
}

export function Nav(){
 const path=usePathname();const [ai,setAi]=useState(false)
 useDepthEffects(path)
 useEffect(()=>{fetch("/api/audit").then(r=>r.json()).then(s=>setAi(s.ai)).catch(()=>{})},[])
 return <header>
  <Link href="/" className="brand"><span className="mark" aria-hidden="true"><svg viewBox="0 0 32 32"><defs><linearGradient id="mg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#f6e3b6"/><stop offset="1" stopColor="#b88a4a"/></linearGradient></defs><path d="M16 3 27 9.5v13L16 29 5 22.5v-13z" fill="none" stroke="url(#mg)" strokeWidth="1.6"/><path d="M9 18.5c2.4-4.6 4.4-4.6 7-1s4.6 3.6 7-1" fill="none" stroke="url(#mg)" strokeWidth="1.8" strokeLinecap="round"/><circle cx="16" cy="11" r="1.6" fill="#f6e3b6"/></svg></span><span>MetricGuard<small>Semantic drift auditor</small></span></Link>
  <nav aria-label="Main">{[["/map","Drift Map"],["/audit","Audit"],["/dictionary","Dictionary"],["/benchmark","Benchmark"],["/method","Method"]].map(([url,name])=><Link aria-current={path.replace(/\/$/,"")===url?"page":undefined} key={url} href={url}>{name}</Link>)}</nav>
  <span className="mode"><b/> {ai?"AI available":"Rule-based mode"}</span><Link className="cta" href="/audit/"><span aria-hidden="true">＋</span> New audit</Link></header>
}

/** Column of dots per value, like the reference's sentiment histogram. */
export function DotBars({values}:{values:number[]}){
 const cols=values.length<24?[...values,...Array.from({length:24-values.length},(_,i)=>values[i%values.length]*(.35+((i*7)%5)/10))]:values
 const peak=Math.max(...cols,.001)
 return <div className="dots" aria-hidden="true">{cols.map((v,i)=>{const n=Math.max(1,Math.round(v/peak*7));return <span key={i} style={{animationDelay:i*25+"ms"}}>{Array.from({length:n},(_,k)=><i key={k} className={k===n-1&&v===peak?"top":""}/>)}</span>})}</div>
}

export function Empty(){return <div className="card"><h2>Run the benchmark</h2><code>make benchmark</code></div>}
