"use client"
import {BarChart,Bar,XAxis,YAxis,CartesianGrid,Tooltip,Legend,ResponsiveContainer} from "recharts"
import {pct,type Results} from "../app/types"
export function Benchmark({r}:{r:Results}){
 const data=Object.entries(r.per_detector).map(([name,v])=>({name,...v}))
 return <><div className="notice">Synthetic e-commerce corpus. Held-out pairs reuse transformation families. Production accuracy remains unmeasured.</div>
 <div className="stats"><div><small>Held-out pairs / corpus</small><strong>{r.pairs_tested} / {r.corpus_pairs}</strong></div><div><small>Exact type attribution</small><strong>{pct(r.attribution_accuracy)}</strong></div><div><small>Demo impact MAE</small><strong>{r.impact_mae}</strong></div></div>
 <section className="card"><h2>Model comparison</h2><div className="scroll"><table><thead><tr>{["Method","Precision","Recall","F1","Equivalent FP rate"].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{Object.entries(r.models).map(([name,v])=><tr key={name}><th>{name}</th>{v?[v.precision,v.recall,v.f1,v.false_positive_rate].map((x,i)=><td key={i}>{pct(x)}</td>):<td colSpan={4}>Not run</td>}</tr>)}</tbody></table></div></section>
 <section className="card">
  <h2>F1 and equivalent false positives</h2>
  <div style={{height:240}}>
   <ResponsiveContainer>
    <BarChart data={Object.entries(r.models).flatMap(([name,metrics])=>metrics?[{name,f1:metrics.f1,fpr:metrics.false_positive_rate}]:[])}>
     <CartesianGrid stroke="rgba(170,230,215,.1)"/><XAxis dataKey="name" stroke="#9fb3ae"/><YAxis domain={[0,1]} stroke="#9fb3ae"/>
     <Tooltip contentStyle={{background:"rgba(10,22,22,.95)",border:"1px solid rgba(226,197,140,.3)",borderRadius:12}} cursor={{fill:"rgba(95,224,193,.05)"}}/><Legend/>
     <Bar dataKey="f1" name="F1" fill="#e2c58c" radius={[6,6,0,0]} isAnimationActive={false}/>
     <Bar dataKey="fpr" name="Equivalent FP rate" fill="#5fe0c1" radius={[6,6,0,0]} isAnimationActive={false}/>
    </BarChart>
   </ResponsiveContainer>
  </div>
 </section>
 <section className="card"><h2>Detector performance</h2><div style={{height:280}}><ResponsiveContainer><BarChart data={data}><CartesianGrid stroke="rgba(170,230,215,.1)"/><XAxis dataKey="name" stroke="#9fb3ae"/><YAxis domain={[0,1]} stroke="#9fb3ae"/><Tooltip contentStyle={{background:"rgba(10,22,22,.95)",border:"1px solid rgba(226,197,140,.3)",borderRadius:12}} cursor={{fill:"rgba(95,224,193,.05)"}}/><Legend/>{["precision","recall","f1"].map((k,i)=><Bar key={k} dataKey={k} fill={["#e2c58c","#5fe0c1","#a58bff"][i]} radius={[5,5,0,0]} isAnimationActive={false}/>)}</BarChart></ResponsiveContainer></div><details><summary>Detector data table</summary><table><thead><tr><th>Detector</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead><tbody>{data.map(d=><tr key={d.name}><th>{d.name}</th><td>{pct(d.precision)}</td><td>{pct(d.recall)}</td><td>{pct(d.f1)}</td></tr>)}</tbody></table></details></section>
 <section><h2>Failure gallery</h2>{r.failures.length===0?<p>No misclassifications on this split.</p>:r.failures.map(f=><details key={f.model+f.id}><summary>{f.model} · {f.id}</summary><p>{f.analysis}</p><pre>{f.left}</pre><pre>{f.right}</pre></details>)}</section></>
}

