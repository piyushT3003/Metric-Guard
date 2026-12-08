"use client"
import dynamic from "next/dynamic"
import {Component,useEffect,useState} from "react"
import {useReducedMotion} from "framer-motion"
const Scene=dynamic(()=>import("./Scene"),{ssr:false})
const BackdropScene=dynamic(()=>import("./BackdropScene"),{ssr:false})
class Boundary extends Component<{children:React.ReactNode},{failed:boolean}>{
 state={failed:false};static getDerivedStateFromError(){return {failed:true}}
 render(){return this.state.failed?null:this.props.children}
}
/** CSS orb shown before WebGL loads, and kept when WebGL is unavailable or motion is reduced. */
export function Orb(){return <div className="orb" aria-hidden="true"><i className="orbHalo"/><i className="orbCore"/></div>}
function Fan(){const n=15;return <svg className="ribbon" viewBox="0 0 600 340" aria-hidden="true"><defs><linearGradient id="fanStroke" x1="0" x2="1"><stop offset="0" stopColor="#5fe0c1" stopOpacity=".1"/><stop offset=".55" stopColor="#e2c58c" stopOpacity=".7"/><stop offset="1" stopColor="#f3dfb2" stopOpacity=".9"/></linearGradient></defs>
 {Array.from({length:n},(_,i)=>{const t=i/(n-1)*2-1,x=410+90*(1-t*t),y=170+t*150,o=1-Math.abs(t)*.6
  return <g key={i} opacity={o}><path className="fanPath" style={{animationDelay:i*60+"ms"}} d={`M 150 170 C 260 170 ${x-120} ${y} ${x} ${y}`} fill="none" stroke="url(#fanStroke)" strokeWidth="1.1"/><circle cx={x} cy={y} r="4" fill="#e2c58c"/><circle cx={x} cy={y} r="9" fill="#e2c58c" opacity=".18"/></g>})}</svg>}
export function useWebGL(){
 const [ready,setReady]=useState(false);const reduce=useReducedMotion()
 useEffect(()=>{if(reduce||location.search.includes("view=2d"))return
  // Start WebGL on the first interaction, or once the page has been idle a while, so the 3D scene never delays first paint or input.
  const events=["pointermove","pointerdown","touchstart","wheel","scroll","keydown"]
  const start=()=>{stop();try{
   const c=document.createElement("canvas");const gl=c.getContext("webgl2",{failIfMajorPerformanceCaveat:true});if(gl){gl.getExtension("WEBGL_lose_context")?.loseContext();setReady(true)}
  }catch{}}
  const id=setTimeout(start,6000)
  function stop(){clearTimeout(id);events.forEach(e=>removeEventListener(e,start))}
  events.forEach(e=>addEventListener(e,start,{once:true,passive:true}))
  return stop},[reduce])
 return ready
}
/** Hero visual: core orb fanning out to metric implementations. */
export function Visual(){
 const ready=useWebGL()
 return <div className={"visual"+(ready?" live":"")}>
  <div className="visualFallback"><div className="heroOrb"><Orb/></div><Fan/></div>
  {ready&&<div className="scene"><Boundary><Scene variant="hero"/></Boundary></div>}
 </div>
}
/** Small 3D core used by the Drift Map. */
export function CoreVisual(){
 const ready=useWebGL()
 return <div className={"coreVisual"+(ready?" live":"")}><Orb/>{ready&&<div className="scene"><Boundary><Scene variant="core"/></Boundary></div>}</div>
}
/** Full-page fixed WebGL backdrop: particle tunnel, wave "data sea" and floating crystals, flown through on scroll. */
export function Backdrop(){
 const ready=useWebGL()
 return <div className="backdrop" aria-hidden="true">{ready&&<Boundary><BackdropScene/></Boundary>}</div>
}
