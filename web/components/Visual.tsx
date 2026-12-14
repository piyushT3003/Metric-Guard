"use client"
import dynamic from "next/dynamic"
import {Component,useEffect,useRef,useState} from "react"
const Scene=dynamic(()=>import("./Scene"),{ssr:false})
const BackdropScene=dynamic(()=>import("./BackdropScene"),{ssr:false})
class Boundary extends Component<{children:React.ReactNode},{failed:boolean}>{
 state={failed:false};static getDerivedStateFromError(){return {failed:true}}
 render(){return this.state.failed?null:this.props.children}
}
/** Follows the "reduce motion" OS setting without pulling an animation library into every page. */
export function useReducedMotion(){
 const [reduce,setReduce]=useState<boolean|null>(null)
 useEffect(()=>{const q=matchMedia("(prefers-reduced-motion: reduce)");const set=()=>setReduce(q.matches);set();q.addEventListener("change",set);return()=>q.removeEventListener("change",set)},[])
 return reduce
}
/** CSS orb shown before WebGL loads, and kept when WebGL is unavailable or motion is reduced. */
export function Orb(){return <div className="orb" aria-hidden="true"><i className="orbHalo"/><i className="orbCore"/></div>}
function Fan(){const n=15;return <svg className="ribbon" viewBox="0 0 600 340" aria-hidden="true"><defs><linearGradient id="fanStroke" x1="0" x2="1"><stop offset="0" stopColor="#5fe0c1" stopOpacity=".1"/><stop offset=".55" stopColor="#e2c58c" stopOpacity=".7"/><stop offset="1" stopColor="#f3dfb2" stopOpacity=".9"/></linearGradient></defs>
 {Array.from({length:n},(_,i)=>{const t=i/(n-1)*2-1,x=410+90*(1-t*t),y=170+t*150,o=1-Math.abs(t)*.6
  return <g key={i} opacity={o}><path className="fanPath" style={{animationDelay:i*60+"ms"}} d={`M 150 170 C 260 170 ${x-120} ${y} ${x} ${y}`} fill="none" stroke="url(#fanStroke)" strokeWidth="1.1"/><circle cx={x} cy={y} r="4" fill="#e2c58c"/><circle cx={x} cy={y} r="9" fill="#e2c58c" opacity=".18"/></g>})}</svg>}
/** True once the 3D scene may start. WebGL loads while the browser is idle a few seconds after the page has loaded,
 * never on the first scroll or pointer move, so it cannot stall first paint or the first interaction.
 * `after` staggers several scenes so their shaders do not compile in the same frame. */
let warm=false
export function useWebGL(after=0){
 const [ready,setReady]=useState(false);const reduce=useReducedMotion()
 useEffect(()=>{if(reduce!==false||location.search.includes("view=2d"))return
  let timer=0,idle=0
  const start=()=>{try{
   const c=document.createElement("canvas");const gl=c.getContext("webgl2",{failIfMajorPerformanceCaveat:true});if(gl){gl.getExtension("WEBGL_lose_context")?.loseContext();warm=true;setReady(true)}
  }catch{}}
  const schedule=()=>{timer=window.setTimeout(()=>{idle=typeof requestIdleCallback==="function"?requestIdleCallback(start,{timeout:1500}):setTimeout(start) as unknown as number},(warm?300:4500)+after)}
  if(document.readyState==="complete")schedule();else addEventListener("load",schedule,{once:true})
  return()=>{removeEventListener("load",schedule);clearTimeout(timer);if(idle&&typeof cancelIdleCallback==="function")cancelIdleCallback(idle)}},[reduce,after])
 return ready
}
/** True while the element is on screen, so an off-screen 3D scene stops rendering frames. */
function useOnScreen(ref:React.RefObject<HTMLElement>){
 const [on,setOn]=useState(true)
 useEffect(()=>{const el=ref.current;if(!el||!("IntersectionObserver" in window))return
  const io=new IntersectionObserver(([e])=>setOn(e.isIntersecting));io.observe(el);return()=>io.disconnect()},[ref])
 return on
}
/** Hero visual: core orb fanning out to metric implementations. */
export function Visual(){
 const ready=useWebGL(),box=useRef<HTMLDivElement>(null),on=useOnScreen(box)
 return <div ref={box} className={"visual"+(ready?" live":"")}>
  <div className="visualFallback"><div className="heroOrb"><Orb/></div><Fan/></div>
  {ready&&<div className="scene"><Boundary><Scene variant="hero" active={on}/></Boundary></div>}
 </div>
}
/** Small 3D core used by the Drift Map. */
export function CoreVisual(){
 const ready=useWebGL(),box=useRef<HTMLDivElement>(null),on=useOnScreen(box)
 return <div ref={box} className={"coreVisual"+(ready?" live":"")}><Orb/>{ready&&<div className="scene"><Boundary><Scene variant="core" active={on}/></Boundary></div>}</div>
}
/** Full-page fixed WebGL backdrop: particle tunnel, wave "data sea" and floating crystals, flown through on scroll. */
export function Backdrop(){
 const ready=useWebGL(1200)
 return <div className="backdrop" aria-hidden="true">{ready&&<Boundary><BackdropScene/></Boundary>}</div>
}
