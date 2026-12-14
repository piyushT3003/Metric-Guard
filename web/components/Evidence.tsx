import type {Comparison,Evidence} from "../app/types"
import {FixBlock,ImpactChip,PlainList} from "./Result"
function Sql({sql,span}:{sql:string;span?:Evidence}){const chars=Array.from(sql);return <pre><code>{span?<>{chars.slice(0,span.start).join("")}<mark>{chars.slice(span.start,span.end).join("")}</mark>{chars.slice(span.end).join("")}</>:sql}</code></pre>}
export function EvidenceView({pair,full=false}:{pair:Comparison;full?:boolean}){
  return <div className="evidence">{full&&<><PlainList pair={pair}/>{pair.findings.length>0&&<ImpactChip impact={pair.impact_score}/>}</>}<div className="split"><div><h4>Reference SQL</h4><Sql sql={pair.left_sql} span={pair.findings[0]?.left}/></div><div><h4>Compared SQL</h4><Sql sql={pair.right_sql} span={pair.findings[0]?.right}/></div></div>
  {pair.findings.map(f=><details key={f.id}><summary><span className={f.severity}>{f.detector} · {f.severity}</span> {f.reason}</summary><small>{f.id}</small><div className="split"><Sql sql={pair.left_sql} span={f.left}/><Sql sql={pair.right_sql} span={f.right}/></div></details>)}
  {!pair.findings.length&&<p>{pair.equivalent_signature?"Consistent signatures":"Signature difference outside the classified rules"}</p>}{full&&<FixBlock fix={pair.fix}/>}</div>
}

