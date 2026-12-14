"use client"
import Link from "next/link"
import {usePathname} from "next/navigation"
import {useEffect,useRef} from "react"
import {Bell} from "./Alerts"
import {openGuide} from "./Welcome"

const TILT="main .card:not(.flat):not(.graphCard):not(.inspector):not(.editor):not(.ev), main .stats>div, .heroStage"
/** Pointer-driven 3D tilt and light sheen for cards, plus scroll reveal. One listener for the whole page. */
function useDepthEffects(path:string){
 useEffect(()=>{
  const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches,fine=matchMedia("(pointer: fine)").matches
  const root=document.documentElement
  let frame=0
  const ring=document.querySelector<HTMLElement>(".cursor");let cx=innerWidth/2,cy=innerHeight/2,tx=cx,ty=cy,loop=0
  // The ring eases toward the pointer and the loop sleeps once it arrives, so an idle page runs no frames.
  const follow=()=>{cx+=(tx-cx)*.18;cy+=(ty-cy)*.18;if(ring)ring.style.transform=`translate3d(${cx}px,${cy}px,0)`
   loop=Math.abs(tx-cx)+Math.abs(ty-cy)>.5?requestAnimationFrame(follow):0}
  const wake=()=>{if(!loop&&ring&&fine&&!reduce)loop=requestAnimationFrame(follow)}
  if(ring&&fine&&!reduce)ring.classList.add("on")
  // Custom properties are set on the few elements that read them, not on :root, so a scroll or pointer move restyles only those.
  const hero=document.querySelector<HTMLElement>(".hero"),spot=document.querySelector<HTMLElement>(".spotlight")
  let sp=-1,sf=0
  const onScroll=()=>{if(!hero||sf)return;sf=requestAnimationFrame(()=>{sf=0;const v=Math.min(1,scrollY/innerHeight);if(v===sp&&v>=1)return;sp=v;hero.style.setProperty("--sp",v.toFixed(3))})}
  onScroll();addEventListener("scroll",onScroll,{passive:true})
  const move=(e:PointerEvent)=>{tx=e.clientX;ty=e.clientY;wake();cancelAnimationFrame(frame);frame=requestAnimationFrame(()=>{
   spot?.style.setProperty("--mx",e.clientX+"px");spot?.style.setProperty("--my",e.clientY+"px")
   if(reduce||!fine)return
   const target=e.target as Element|null
   ring?.classList.toggle("hot",!!target?.closest("a,button,select,input,textarea,label"))
   const mag=target?.closest<HTMLElement>(".primary,.cta,.button,.hub,nav a");document.querySelectorAll<HTMLElement>(".magnet").forEach(m=>{if(m!==mag){m.classList.remove("magnet");m.style.removeProperty("translate")}})
   if(mag){const b=mag.getBoundingClientRect();mag.classList.add("magnet");mag.style.translate=`${((e.clientX-b.left)/b.width-.5)*10}px ${((e.clientY-b.top)/b.height-.5)*8}px`}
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
  document.querySelectorAll<HTMLElement>("[data-count]").forEach(el=>{
   const target=Number(el.dataset.count),suffix=el.dataset.suffix||"";if(reduce||!isFinite(target))return
   const ob=new IntersectionObserver(([en])=>{if(!en.isIntersecting)return;ob.disconnect();const t0=performance.now()
    const tick=(now:number)=>{const k=Math.min(1,(now-t0)/1400),v=target*(1-Math.pow(1-k,4));el.textContent=(Number.isInteger(target)?Math.round(v):v.toFixed(1))+suffix;if(k<1)requestAnimationFrame(tick)}
    requestAnimationFrame(tick)});ob.observe(el)})
  return()=>{removeEventListener("pointermove",move);removeEventListener("scroll",onScroll);io?.disconnect();cancelAnimationFrame(frame);cancelAnimationFrame(sf);cancelAnimationFrame(loop)}
 },[path])
}

const LINKS=[["/compare","Compare"],["/audit","Audit"],["/findings","Real findings"],["/lineage","Lineage"],["/history","History"],["/agent","AI Agent"]]
const MORE=[["/map","Drift Map"],["/dictionary","Dictionary"],["/benchmark","Benchmark results"],["/method","How it works"]]
export function Nav({scan}:{scan:{ids:string[];title:string;body:string}}){
 const path=usePathname()
 const here=(url:string)=>path.replace(/\/$/,"")===url?"page":undefined
 const more=useRef<HTMLDetailsElement>(null)
 useEffect(()=>{if(more.current)more.current.open=false},[path])
 useDepthEffects(path)
 return <header>
  <Link href="/" className="brand"><span className="mark" aria-hidden="true"><svg viewBox="0 0 32 32"><defs><linearGradient id="mg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#f6e3b6"/><stop offset="1" stopColor="#b88a4a"/></linearGradient></defs><path d="M16 3 27 9.5v13L16 29 5 22.5v-13z" fill="none" stroke="url(#mg)" strokeWidth="1.6"/><path d="M9 18.5c2.4-4.6 4.4-4.6 7-1s4.6 3.6 7-1" fill="none" stroke="url(#mg)" strokeWidth="1.8" strokeLinecap="round"/><circle cx="16" cy="11" r="1.6" fill="#f6e3b6"/></svg></span><span>MetricGuard<small>KPI definition auditor</small></span></Link>
  <nav aria-label="Main">{LINKS.map(([url,name])=><Link aria-current={here(url)} key={url} href={url+"/"}>{name}</Link>)}
   <details className="more" ref={more}><summary aria-current={MORE.some(([u])=>here(u))?"page":undefined}>More</summary><div>{MORE.map(([url,name])=><Link aria-current={here(url)} key={url} href={url+"/"}>{name}</Link>)}</div></details></nav>
  <div className="headTools"><Bell scan={scan}/><button className="help" onClick={openGuide}><span aria-hidden="true">?</span><b>How to use</b></button></div></header>
}

/** Column of dots per value, like the reference's sentiment histogram. */
export function DotBars({values}:{values:number[]}){
 const cols=values.length<24?[...values,...Array.from({length:24-values.length},(_,i)=>values[i%values.length]*(.35+((i*7)%5)/10))]:values
 const peak=Math.max(...cols,.001)
 return <div className="dots" aria-hidden="true">{cols.map((v,i)=>{const n=Math.max(1,Math.round(v/peak*7));return <span key={i} style={{animationDelay:i*25+"ms"}}>{Array.from({length:n},(_,k)=><i key={k} className={k===n-1&&v===peak?"top":""}/>)}</span>})}</div>
}

/** Number that counts up when scrolled into view. Renders the final value on the server. */
export function Count({value}:{value:string|number}){
 const m=String(value).match(/^(-?[\d.]+)(.*)$/)
 return m?<span data-count={m[1]} data-suffix={m[2]}>{value}</span>:<>{value}</>
}

export function Empty(){return <div className="card"><h2>Run the benchmark</h2><code>make benchmark</code></div>}
