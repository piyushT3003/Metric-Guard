import Link from "next/link"
import {results} from "./data"
import {pct} from "./types"
import {Empty} from "../components/UI"
import {Visual} from "../components/Visual"
export default function Home(){const r=results();const m=r?.models.MetricGuard;const drift=r?r.map.filter(d=>d.score>0).length:0
 return <>
 <section className="hero"><div className="heroCopy"><div className="kicker"><span className="pulse"/>SEMANTIC DRIFT AUDITOR</div><h1>Same metric.<br/><em>Different math.</em></h1><p>Find where dashboards disagree, trace the difference to SQL, and check each definition against your certified dictionary.</p><div className="actions"><Link className="primary" href="/audit/">Try the audit <span>↗</span></Link><Link className="button" href="/map/">Explore the Drift Map</Link></div>
  <div className="trust"><span>SQLGlot parsing</span><span>Certified dictionary</span><span>DuckDB impact</span></div></div>
 <div className="heroStage"><div className="signal"><div className="instrument"><span><b/> Definition trace</span><span>SQL / SEMANTICS</span></div><Visual/><div className="legend"><span>● Certified core</span><span>● Implementations</span></div></div>
  {r&&<><div className="float f1"><small>Drift F1</small><strong>{pct(m?.f1)}</strong><i className="spark"/></div><div className="float f2"><small>Drifting implementations</small><strong>{drift}<span>/{r.map.length}</span></strong></div></>}</div></section>
 <section><div className="sectionHead"><h2>Benchmark snapshot</h2><Link href="/benchmark/">Held-out results ↗</Link></div>{r?<div className="stats">{[["Pairs tested",r.pairs_tested],["Drift detection F1",pct(m?.f1)],["False positives on equivalents",pct(m?.false_positive_rate)]].map(([k,v])=><div key={k}><small>{k}</small><strong>{v}</strong></div>)}</div>:<Empty/>}</section>
 <section><h2>How it works</h2><div className="tiles">{[["01","Parse the SQL","Extract aggregates, filters, joins, and grain from each query."],["02","Compare definitions","Normalize equivalent rewrites and flag differences in calculation."],["03","Inspect the evidence","Read the SQL behind each finding and review the certified fix."]].map(([i,h,p])=><article className="card" key={h}><i className="glyph">{i}</i><h3>{h}</h3><p>{p}</p></article>)}</div></section></>}
