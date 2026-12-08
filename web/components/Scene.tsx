"use client"
import {Canvas,useFrame} from "@react-three/fiber"
import {OrbitControls,Line} from "@react-three/drei"
import {useMemo,useRef} from "react"
import * as THREE from "three"
import type {Demo} from "../app/types"
type Vec=[number,number,number]
function Ribbon(){
 const obj=useRef<THREE.Group>(null)
 const clouds=useMemo(()=>Array.from({length:3},(_,branch)=>{
   const points=[];for(let x=0;x<112;x++)for(let j=0;j<15;j++){
    const t=x/111;const spread=Math.max(0,t-.32)*3.6
    points.push((t-.5)*9,Math.sin(t*6+j*.13)*.38+(branch-1)*spread+.35*Math.cos(t*3),
      Math.cos(j*.24+t*5)*.6+(branch-1)*spread*.3)
   }return new Float32Array(points)
 }),[])
 useFrame(({clock})=>{if(obj.current)obj.current.rotation.x=Math.sin(clock.elapsedTime*.21)*.16})
 return <group ref={obj} rotation={[0,0,.14]}>{clouds.map((p,i)=><points key={i}><bufferGeometry><bufferAttribute attach="attributes-position" count={p.length/3} array={p} itemSize={3}/></bufferGeometry><pointsMaterial color={["#de9aff","#9281ff","#63e7ed"][i]} size={.033} transparent opacity={.88} depthWrite={false}/></points>)}</group>
}
function Network({rows,pick,hover}:{rows:Demo[];pick:(r:Demo)=>void;hover:(s:string)=>void}){
 const names=Array.from(new Set(rows.map(d=>d.metric)))
 return <>{names.map((name,i)=>{
  const t=i*2*Math.PI/names.length;const p:Vec=[3.3*Math.cos(t),2*Math.sin(t),Math.sin(t*2)*.5]
  return <group key={name}><mesh position={p} onPointerOver={()=>hover(name)}><icosahedronGeometry args={[.14,1]}/><meshBasicMaterial color="#bcafff"/></mesh>
  {rows.filter(r=>r.metric===name).map((r,k)=>{const angle=t+k*1.7,dist=.42+r.score;const v:Vec=[p[0]+Math.cos(angle)*dist,p[1]+Math.sin(angle)*dist,p[2]+.25]
  return <group key={r.id}><Line points={[p,v]} color="#485065" lineWidth={1}/><mesh position={v} onClick={()=>pick(r)} onPointerOver={()=>hover(r.id)} onPointerOut={()=>hover("")}><sphereGeometry args={[.1,12,8]}/><meshBasicMaterial color={r.findings.some(f=>f.severity==="high")?"#ff7b8c":r.score?"#f6bd75":"#6dddb1"}/></mesh></group>})}</group>})}<OrbitControls enablePan={false} minDistance={4} maxDistance={16}/></>
}
export default function Scene({rows,pick=()=>{},hover=()=>{}}:{rows?:Demo[];pick?:(r:Demo)=>void;hover?:(s:string)=>void}){
 return <Canvas camera={{position:[0,0,7.5],fov:40}} dpr={[1,1.5]} frameloop={rows?"demand":"always"} gl={{alpha:true,antialias:true}}>{rows?<Network rows={rows} pick={pick} hover={hover}/>:<Ribbon/>}</Canvas>
}

