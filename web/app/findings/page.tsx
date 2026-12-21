import {realworld} from "../data"
import {Count} from "../../components/UI"
import {detectorName,findingCode} from "../types"
import type {RealConflict} from "../types"

const short=(p:string)=>p.split("/").slice(-1)[0].replace(/\.sql$/,"")
const api=(p:string)=>p.includes("graphql")||p.includes("_gql")?"GraphQL":p.includes("rest")?"REST":""
function Card({e}:{e:RealConflict}){
 return <details className="finding"><summary><span className="fname">{e.metric}</span><span className="tags">{e.classification==="parallel_implementation"&&<span className="tag info">MG-P</span>}{e.findings.map(f=><span key={f.id} className={"tag "+f.severity} title={detectorName(f.detector)}>{findingCode(f.code||f.detector)} {detectorName(f.detector)}</span>)}</span><small>{e.pairs} pair{e.pairs===1?"":"s"}{e.parallel_pairs&&e.true_pairs?` (${e.true_pairs} true, ${e.parallel_pairs} parallel)`:""}</small></summary>
   {e.parallel_reason&&<p className="pnote"><b>MG-P:</b> {e.parallel_reason}. Counted apart from true conflicts.</p>}
   <ul className="plain">{e.findings.map(f=><li key={f.id}><span>{f.plain}</span></li>)}</ul>
   <div className="split"><div><h4><a href={e.left.url} target="_blank" rel="noreferrer">{short(e.left.path)} ↗</a> {api(e.left.path)&&<span className="pill">{api(e.left.path)}</span>}</h4><pre>{e.left.expression}</pre></div><div><h4><a href={e.right.url} target="_blank" rel="noreferrer">{short(e.right.path)} ↗</a> {api(e.right.path)&&<span className="pill">{api(e.right.path)}</span>}</h4><pre>{e.right.expression}</pre></div></div>
   {e.fix&&<><h4>Standardized SQL for the second model{e.fix.verified&&<span className="badge good">re-checked by engine</span>}</h4><pre>{e.fix.sql}</pre></>}
  </details>
}
export default function Page(){
 const d=realworld()
 return <><div className="kicker">REAL-WORLD PROOF</div><h1>Findings in public dbt projects</h1>
 <p>MetricGuard ran on {d.projects.length} popular open-source dbt projects, pinned to exact commits so anyone can reproduce it with <code>make realworld</code>. Below are real places where the same KPI name is calculated two different ways.</p>
 <div className="stats"><div><small>SQL files scanned</small><strong><Count value={d.totals.sql_files}/></strong></div><div><small>KPI definitions found</small><strong><Count value={d.totals.kpis}/></strong></div><div><small>KPIs with conflicting math</small><strong><Count value={d.totals.conflicting_kpis}/></strong></div><div><small>Parallel implementations (MG-P)</small><strong><Count value={d.totals.parallel_kpis}/></strong></div></div>
 <p className="hint"><b>How to read this:</b> {d.totals.flagged_kpis} KPI names have calculation-level differences (different money columns, filters or aggregates). {d.totals.parallel_kpis} of them only differ between sibling model variants, such as the GraphQL and REST folders or <code>*_shop_amount</code> columns, so they are listed as <b>parallel implementations</b>, not conflicts. The other {d.totals.conflicting_kpis} have at least one pair that is a true conflict ({d.totals.conflicting_pairs} pairs). Pairs that differ only by grouping level or null handling ({d.totals.grain_or_null_only_pairs}) are counted separately because roll-ups are usually intended. None of this is human-verified yet: see the labeling harness on the Benchmark page.</p>
 {d.projects.map(p=><section key={p.repo} className="card flat project"><div className="sectionHead"><h2><a href={`https://github.com/${p.repo}/tree/${p.sha}`} target="_blank" rel="noreferrer">{p.repo} ↗</a></h2><small>commit {p.sha.slice(0,7)}</small></div><p>{p.about}</p>
  <div className="counter"><span><b>{p.sql_files}</b> SQL files</span><span><b>{p.kpis}</b> KPI outputs</span><span><b className={p.conflicting_kpis?"high":"good"}>{p.conflicting_kpis}</b> conflicting KPIs</span><span><b>{p.parallel_kpis}</b> parallel implementations</span><span><b>{p.grain_or_null_only_pairs}</b> grain/null-only pairs</span></div>
  {p.flagged_kpis===0?<p className="clean">✓ No calculation conflicts. {p.grain_or_null_only_pairs?`${p.grain_or_null_only_pairs} pairs differ only by grouping level, which is the expected pattern for roll-up models.`:"Every KPI name has one consistent definition."}</p>:
  <>{(["true_conflict","parallel_implementation"] as const).map(kind=>{const list=p.examples.filter(e=>e.classification===kind);return list.length?<div key={kind}><h3 className="groupHead">{kind==="true_conflict"?`True conflicts (${list.length})`:`Parallel implementations, MG-P (${list.length})`}</h3><div className="findings">{list.map(e=><Card key={e.metric} e={e}/>)}</div></div>:null})}</>}
 </section>)}
 <div className="notice">These are definition differences, not bugs by themselves: a team may intend two versions. MetricGuard&apos;s job is to make every such difference visible and explained before it reaches a dashboard.</div>
 </>
}
