"use client"
import Link from "next/link"
import {usePathname} from "next/navigation"
import {useEffect,useState} from "react"
export function Nav(){
 const path=usePathname();const [ai,setAi]=useState(false)
 useEffect(()=>{fetch("/api/audit").then(r=>r.json()).then(s=>setAi(s.ai)).catch(()=>{})},[])
 return <header><Link href="/" className="brand"><i aria-hidden="true">≋</i> MetricGuard</Link><nav aria-label="Main">{[["/map","Drift Map"],["/audit","Audit"],["/dictionary","Dictionary"],["/benchmark","Benchmark"],["/method","Method"]].map(([url,name])=><Link aria-current={path.replace(/\/$/,"")===url?"page":undefined} key={url} href={url}>{name}</Link>)}</nav><span className="mode"><b/> {ai?"AI available":"Rule-based mode"}</span></header>
}
export function Empty(){return <div className="card"><h2>Run the benchmark</h2><code>make benchmark</code></div>}

