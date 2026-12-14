"use client"
import {Canvas,useFrame} from "@react-three/fiber"
import {useMemo,useRef} from "react"
import * as THREE from "three"

const GOLD="#e2c58c",TEAL="#5fe0c1",VIOLET="#a58bff"

function glowTexture(inner:string,outer:string){
 const c=document.createElement("canvas");c.width=c.height=128;const g=c.getContext("2d")!
 const r=g.createRadialGradient(64,64,0,64,64,64);r.addColorStop(0,inner);r.addColorStop(.35,outer);r.addColorStop(1,"rgba(0,0,0,0)")
 g.fillStyle=r;g.fillRect(0,0,128,128);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t
}

/** Iridescent core with a spiky, flat halo of particles, after the "core orb" in the reference design. */
function Core({scale=1}:{scale?:number}){
 const halo=useRef<THREE.Group>(null),orb=useRef<THREE.Mesh>(null),gyro=useRef<THREE.Group>(null)
 const spikes=useMemo(()=>{
  const pos:number[]=[],col:number[]=[];const a=new THREE.Color(TEAL),b=new THREE.Color(VIOLET),c=new THREE.Color()
  for(let i=0;i<720;i++){
   const t=Math.random()*Math.PI*2,r0=1.22+Math.random()*.05,len=.08+Math.pow(Math.random(),2.4)*.55,z=(Math.random()-.5)*.12
   pos.push(Math.cos(t)*r0,Math.sin(t)*r0,z,Math.cos(t)*(r0+len),Math.sin(t)*(r0+len),z)
   c.copy(a).lerp(b,(Math.sin(t*3)+1)/2);col.push(c.r,c.g,c.b,c.r*.2,c.g*.2,c.b*.2)
  }
  const g=new THREE.BufferGeometry();g.setAttribute("position",new THREE.Float32BufferAttribute(pos,3));g.setAttribute("color",new THREE.Float32BufferAttribute(col,3));return g
 },[])
 const dust=useMemo(()=>{
  const pos:number[]=[];for(let i=0;i<900;i++){const t=Math.random()*Math.PI*2,r=1.5+Math.random()*1.4;pos.push(Math.cos(t)*r,Math.sin(t)*r,(Math.random()-.5)*.6)}
  const g=new THREE.BufferGeometry();g.setAttribute("position",new THREE.Float32BufferAttribute(pos,3));return g
 },[])
 const glow=useMemo(()=>glowTexture("rgba(170,140,255,.9)","rgba(60,200,180,.18)"),[])
 useFrame(({clock})=>{const t=clock.elapsedTime
  if(halo.current){halo.current.rotation.z=t*.06;halo.current.scale.setScalar(1+Math.sin(t*1.3)*.015)}
  if(orb.current){orb.current.rotation.y=t*.25;orb.current.rotation.x=Math.sin(t*.4)*.2}
  if(gyro.current){const [a,b,c]=gyro.current.children;a.rotation.set(t*.5,t*.2,0);b.rotation.set(Math.PI/2.6,t*.35,t*.15);c.rotation.set(-t*.25,Math.PI/3,t*.4)}
 })
 return <group scale={scale}>
  <sprite scale={[4.6,4.6,1]}><spriteMaterial map={glow} transparent opacity={.55} depthWrite={false} blending={THREE.AdditiveBlending}/></sprite>
  <mesh ref={orb}><sphereGeometry args={[.78,64,64]}/><meshPhysicalMaterial color="#9d86ff" emissive="#2d1a6e" emissiveIntensity={.55} roughness={.12} metalness={.25} clearcoat={1} clearcoatRoughness={.08} iridescence={1} iridescenceIOR={1.6} iridescenceThicknessRange={[180,620]} sheen={1} sheenColor={new THREE.Color(TEAL)}/></mesh>
  <group ref={gyro}>{[1.02,1.12,1.2].map((r,i)=><mesh key={i}><torusGeometry args={[r,.006+i*.002,8,160]}/><meshStandardMaterial color={i===1?TEAL:GOLD} emissive={i===1?TEAL:GOLD} emissiveIntensity={.9} metalness={1} roughness={.2} transparent opacity={.85}/></mesh>)}</group>
  {[0,1,2,3].map(i=><Satellite key={i} i={i}/>)}
  <group ref={halo}><lineSegments geometry={spikes}><lineBasicMaterial vertexColors transparent opacity={.85} blending={THREE.AdditiveBlending} depthWrite={false}/></lineSegments>
   <points geometry={dust}><pointsMaterial color={TEAL} size={.012} transparent opacity={.45} depthWrite={false}/></points></group>
 </group>
}

function Satellite({i}:{i:number}){
 const m=useRef<THREE.Mesh>(null)
 useFrame(({clock})=>{if(!m.current)return;const t=clock.elapsedTime*(.5+i*.12)+i*1.7,r=1.45+i*.12
  m.current.position.set(Math.cos(t)*r,Math.sin(t*1.3)*.5*Math.sin(i+1),Math.sin(t)*r)})
 return <mesh ref={m}><sphereGeometry args={[.045,16,16]}/><meshBasicMaterial color={i%2?TEAL:"#fff1cf"}/></mesh>
}

/** Gold nodes on an arc, joined to the core by glowing curves with light pulses travelling along them. */
function Fan(){
 const n=15
 const curves=useMemo(()=>Array.from({length:n},(_,i)=>{const t=i/(n-1)*2-1;const end=new THREE.Vector3(2.2+1.3*(1-t*t),t*2.6,-Math.abs(t)*1.2)
  return new THREE.CubicBezierCurve3(new THREE.Vector3(-1.9,0,0),new THREE.Vector3(-.4,0,.2),new THREE.Vector3(end.x-1.4,end.y,end.z),end)}),[])
 const lines=useMemo(()=>curves.map((c,i)=>new THREE.Line(new THREE.BufferGeometry().setFromPoints(c.getPoints(60)),new THREE.LineBasicMaterial({color:i%4===0?TEAL:GOLD,transparent:true,opacity:.32*(1-Math.abs(i/(n-1)*2-1)*.6),blending:THREE.AdditiveBlending,depthWrite:false}))),[curves])
 const pulses=useRef<(THREE.Mesh|null)[]>([])
 const halo=useMemo(()=>glowTexture("rgba(255,230,180,1)","rgba(226,197,140,.25)"),[])
 useFrame(({clock})=>{curves.forEach((c,i)=>{const m=pulses.current[i];if(m)m.position.copy(c.getPoint((clock.elapsedTime*.22+i*.137)%1))})})
 return <group>{curves.map((c,i)=>{const end=c.v3,fade=1-Math.abs(i/(n-1)*2-1)*.6
  return <group key={i}>
   <primitive object={lines[i]}/>
   <mesh position={end}><sphereGeometry args={[.06,16,16]}/><meshStandardMaterial color={GOLD} metalness={.9} roughness={.25} emissive="#5a4422" emissiveIntensity={.6}/></mesh>
   <sprite position={end} scale={[.42,.42,1]}><spriteMaterial map={halo} transparent opacity={.5*fade} depthWrite={false} blending={THREE.AdditiveBlending}/></sprite>
   <mesh ref={el=>{pulses.current[i]=el}}><sphereGeometry args={[.025,8,8]}/><meshBasicMaterial color="#fff6dd" transparent opacity={.9*fade}/></mesh>
  </group>})}</group>
}

function Rig({children,hero}:{children:React.ReactNode;hero:boolean}){
 const g=useRef<THREE.Group>(null)
 useFrame(({pointer,clock})=>{if(!g.current)return
  g.current.rotation.y+=((hero?pointer.x*.35-.18:pointer.x*.25)-g.current.rotation.y)*.05
  g.current.rotation.x+=(-pointer.y*.2-g.current.rotation.x)*.05
  g.current.position.y=Math.sin(clock.elapsedTime*.6)*.06})
 return <group ref={g}>{children}</group>
}

export default function Scene({variant="hero",active=true}:{variant?:"hero"|"core";active?:boolean}){
 const hero=variant==="hero"
 return <Canvas frameloop={active?"always":"never"} camera={{position:[0,0,hero?7.2:4.4],fov:40}} dpr={[1,1.5]} gl={{alpha:true,antialias:true,powerPreference:"high-performance"}}>
  <ambientLight intensity={.35}/><pointLight position={[3,3,4]} intensity={40} color={TEAL}/><pointLight position={[-4,-2,3]} intensity={30} color={GOLD}/><pointLight position={[0,4,-3]} intensity={25} color={VIOLET}/>
  <Rig hero={hero}>{hero?<><group position={[-1.9,0,0]}><Core scale={.95}/></group><Fan/></>:<Core/>}</Rig>
 </Canvas>
}
