"use client"
import dynamic from "next/dynamic"
import {Component,useEffect,useState} from "react"
import {motion,useReducedMotion} from "framer-motion"
import type {Demo} from "../app/types"
const Scene=dynamic(()=>import("./Scene"),{ssr:false})
class Boundary extends Component<{children:React.ReactNode},{failed:boolean}>{
 state={failed:false};static getDerivedStateFromError(){return {failed:true}}
 render(){return this.state.failed?null:this.props.children}
}
function Plot(){return <svg className="ribbon" viewBox="0 0 600 320" aria-hidden="true">{Array.from({length:42},(_,i)=>{
 const branch=i%3,offset=Math.floor(i/3)*2.9;const y=75+branch*72+offset
 return <path key={i} d={`M -10 ${155+offset} C 95 ${88+offset} 163 ${225+offset} 263 ${155+offset} S 432 ${y-65} 620 ${y}`} fill="none" stroke={["#a892ff","#65daed","#e7aaee"][branch]} opacity=".74" strokeWidth="1.6" strokeDasharray="1 4"/>})}</svg>}
export function Visual({rows,pick}:{rows?:Demo[];pick?:(r:Demo)=>void}){
 const [ready,setReady]=useState(false),[hover,setHover]=useState("");const reduce=useReducedMotion()
 useEffect(()=>{if(reduce||location.search.includes("view=2d"))return;const id=setTimeout(()=>{try{
 const c=document.createElement("canvas");const gl=c.getContext("webgl2",{failIfMajorPerformanceCaveat:true});if(gl){gl.getExtension("WEBGL_lose_context")?.loseContext();setReady(true)}
 }catch{}},650);return()=>clearTimeout(id)},[reduce])
 return <motion.div className={"visual "+(rows?"network":"")} initial={false} animate={{opacity:1}}>
 {!rows&&<Plot/>}{rows&&!ready&&<p className="fallback">Explore the same implementations in the list below.</p>}
 {ready&&<div className="scene"><Boundary><Scene rows={rows} pick={pick} hover={setHover}/></Boundary></div>}
 {hover&&<span className="tooltip">{hover}</span>}</motion.div>
}

