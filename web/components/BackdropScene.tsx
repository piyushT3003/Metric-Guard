"use client"
import {Canvas,useFrame,useThree} from "@react-three/fiber"
import {useEffect,useMemo,useRef} from "react"
import * as THREE from "three"

/** GPU-animated "data sea": a wide grid of points whose height is a travelling wave, computed in the vertex shader. */
function DataSea(){
 const mat=useRef<THREE.ShaderMaterial>(null)
 const geo=useMemo(()=>{const cols=140,rows=70,pos=new Float32Array(cols*rows*3);let k=0
  for(let i=0;i<cols;i++)for(let j=0;j<rows;j++){pos[k++]=(i/(cols-1)-.5)*90;pos[k++]=0;pos[k++]=-j*1.15}
  const g=new THREE.BufferGeometry();g.setAttribute("position",new THREE.BufferAttribute(pos,3));return g},[])
 const uniforms=useMemo(()=>({uTime:{value:0}}),[])
 useFrame(({clock})=>{if(mat.current)mat.current.uniforms.uTime.value=clock.elapsedTime})
 return <points geometry={geo} position={[0,-6,8]}><shaderMaterial ref={mat} uniforms={uniforms} transparent depthWrite={false} blending={THREE.AdditiveBlending}
  vertexShader={`uniform float uTime;varying float vH;varying float vD;
   void main(){vec3 p=position;float w=sin(p.x*.18+uTime*.7)*.9+cos(p.z*.22+uTime*.5)*.8+sin((p.x+p.z)*.08+uTime*.3)*1.2;
    p.y+=w;vH=w;vec4 mv=modelViewMatrix*vec4(p,1.);vD=-mv.z;gl_PointSize=clamp(46./-mv.z,1.,4.);gl_Position=projectionMatrix*mv;}`}
  fragmentShader={`varying float vH;varying float vD;
   void main(){vec2 c=gl_PointCoord-.5;float a=smoothstep(.5,.0,length(c));
    vec3 teal=vec3(.37,.88,.76),gold=vec3(.89,.77,.55);vec3 col=mix(teal,gold,smoothstep(.6,2.2,vH));
    float fog=smoothstep(80.,10.,vD);gl_FragColor=vec4(col,a*fog*.55);}`}/></points>
}

/** Deep particle tunnel the camera flies through as the page scrolls. */
function Tunnel(){
 const ref=useRef<THREE.Points>(null)
 const geo=useMemo(()=>{const n=2200,pos=new Float32Array(n*3),col=new Float32Array(n*3)
  const palette=[new THREE.Color("#5fe0c1"),new THREE.Color("#e2c58c"),new THREE.Color("#a58bff"),new THREE.Color("#ffffff")]
  for(let i=0;i<n;i++){const z=-Math.random()*90,a=Math.random()*Math.PI*2+z*.08,r=6+Math.random()*16
   pos[i*3]=Math.cos(a)*r;pos[i*3+1]=Math.sin(a)*r*.6;pos[i*3+2]=z
   const c=palette[i%7===0?3:i%3];col[i*3]=c.r;col[i*3+1]=c.g;col[i*3+2]=c.b}
  const g=new THREE.BufferGeometry();g.setAttribute("position",new THREE.BufferAttribute(pos,3));g.setAttribute("color",new THREE.BufferAttribute(col,3));return g},[])
 useFrame(({clock})=>{if(ref.current)ref.current.rotation.z=clock.elapsedTime*.015})
 return <points ref={ref} geometry={geo}><pointsMaterial vertexColors size={.07} sizeAttenuation transparent opacity={.75} depthWrite={false} blending={THREE.AdditiveBlending}/></points>
}

/** Slowly tumbling wireframe crystals floating in depth. */
function Shards(){
 const g=useRef<THREE.Group>(null)
 const items=useMemo(()=>Array.from({length:14},(_,i)=>({p:[(Math.random()-.5)*26,(Math.random()-.5)*14,-4-i*5.5] as [number,number,number],s:.4+Math.random()*.9,r:Math.random()*6})),[])
 useFrame(({clock})=>{g.current?.children.forEach((c,i)=>{c.rotation.x=clock.elapsedTime*.2+items[i].r;c.rotation.y=clock.elapsedTime*.13+i;c.position.y=items[i].p[1]+Math.sin(clock.elapsedTime*.4+i)*.6})})
 return <group ref={g}>{items.map((it,i)=><mesh key={i} position={it.p} scale={it.s}><octahedronGeometry args={[1,0]}/><meshBasicMaterial color={i%3?"#e2c58c":"#5fe0c1"} wireframe transparent opacity={.22}/></mesh>)}</group>
}

function Rig(){
 const {camera}=useThree()
 // Scroll progress is read in a passive listener, not every frame, so the render loop never forces a layout.
 const progress=useRef(0)
 useEffect(()=>{const read=()=>{progress.current=scrollY/Math.max(1,document.documentElement.scrollHeight-innerHeight)}
  read();addEventListener("scroll",read,{passive:true});addEventListener("resize",read);return()=>{removeEventListener("scroll",read);removeEventListener("resize",read)}},[])
 useFrame(({pointer})=>{
  const s=progress.current
  camera.position.z+=((10-s*60)-camera.position.z)*.06
  camera.position.x+=(pointer.x*1.6-camera.position.x)*.04
  camera.position.y+=(pointer.y*1-camera.position.y+.5)*.04
  camera.rotation.z+=(s*.5-camera.rotation.z)*.05
 })
 return null
}

export default function BackdropScene(){
 return <Canvas camera={{position:[0,.5,10],fov:60,near:.1,far:120}} dpr={[1,1.25]} gl={{alpha:true,antialias:false,powerPreference:"high-performance"}}>
  <fog attach="fog" args={["#050b0b",20,85]}/><Rig/><Tunnel/><DataSea/><Shards/>
 </Canvas>
}
