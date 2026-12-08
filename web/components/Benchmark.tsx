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
     <CartesianGrid stroke="#252a3a"/><XAxis dataKey="name" stroke="#bdc2d4"/><YAxis domain={[0,1]} stroke="#bdc2d4"/>
     <Tooltip contentStyle={{background:"#191e2b"}}/><Legend/>
     <Bar dataKey="f1" name="F1" fill="#a99afe" isAnimationActive={false}/>
     <Bar dataKey="fpr" name="Equivalent FP rate" fill="#efbb78" isAnimationActive={false}/>
    </BarChart>
   </ResponsiveContainer>
  </div>
 </section>
 <section className="card"><h2>Detector performance</h2><div style={{height:280}}><ResponsiveContainer><BarChart data={data}><CartesianGrid stroke="#252a3a"/><XAxis dataKey="name" stroke="#bdc2d4"/><YAxis domain={[0,1]} stroke="#bdc2d4"/><Tooltip contentStyle={{background:"#191e2b"}}/><Legend/>{["precision","recall","f1"].map((k,i)=><Bar key={k} dataKey={k} fill={["#a99afe","#65d5e3","#efbb78"][i]} isAnimationActive={false}/>)}</BarChart></ResponsiveContainer></div><details><summary>Detector data table</summary><table><thead><tr><th>Detector</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead><tbody>{data.map(d=><tr key={d.name}><th>{d.name}</th><td>{pct(d.precision)}</td><td>{pct(d.recall)}</td><td>{pct(d.f1)}</td></tr>)}</tbody></table></details></section>
 <section><h2>Failure gallery</h2>{r.failures.length===0?<p>No misclassifications on this split.</p>:r.failures.map(f=><details key={f.model+f.id}><summary>{f.model} · {f.id}</summary><p>{f.analysis}</p><pre>{f.left}</pre><pre>{f.right}</pre></details>)}</section></>
}

