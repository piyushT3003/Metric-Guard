import Link from "next/link"
import {results} from "./data"
import {pct} from "./types"
import {Count,Empty} from "../components/UI"
import {Visual} from "../components/Visual"
const detectors=[["D1","Revenue components","Discounts, refunds, tax, shipping"],["D2","Filters","Row-selection predicates"],["D3","Aggregation","Functions and distinct counts"],["D4","Fan-out","Parent rows repeated by joins"],["D5","Grain","Group keys and relations"],["D6","Time","Date fields and windows"],["D7","Units","Currency and null handling"],["D8","Conformance","Drift from certified SQL"]]
const ticker=["SUM(gross_amount)","COUNT(DISTINCT customer_id)","WHERE is_test = 0","SUM(gross_amount - discount_amount)","JOIN line_items USING (order_id)","DATE_TRUNC('month', created_at)","AVG(order_total)","SUM(refund_amount) / SUM(gross_amount)"]
const words=(text:string,start:number)=>text.split(" ").map((w,i,a)=><span key={i}><span className="word" style={{animationDelay:start+i*90+"ms"}}>{w}</span>{i<a.length-1?" ":""}</span>)
export default function Home(){const r=results();const m=r?.models.MetricGuard;const drift=r?r.map.filter(d=>d.score>0).length:0
 return <>
 <section className="hero"><div className="heroCopy"><div className="kicker"><span className="pulse"/>SEMANTIC DRIFT AUDITOR</div><h1>{words("Same metric.",100)}<br/><em>{words("Different math.",320)}</em></h1><p className="rise" style={{animationDelay:"650ms"}}>Find where dashboards disagree, trace the difference to SQL, and check each definition against your certified dictionary.</p><div className="actions rise" style={{animationDelay:"800ms"}}><Link className="primary" href="/audit/">Try the audit <span>↗</span></Link><Link className="button" href="/map/">Explore the Drift Map</Link></div>
  <div className="trust rise" style={{animationDelay:"950ms"}}><span>SQLGlot parsing</span><span>Certified dictionary</span><span>DuckDB impact</span></div></div>
 <div className="heroStage"><div className="signal"><div className="instrument"><span><b/> Definition trace</span><span>SQL / SEMANTICS</span></div><Visual/><div className="legend"><span>● Certified core</span><span>● Implementations</span></div><i className="scan" aria-hidden="true"/></div>
  {r&&<><div className="float f1"><small>Drift F1</small><strong>{pct(m?.f1)}</strong><i className="spark"/></div><div className="float f2"><small>Drifting implementations</small><strong>{drift}<span>/{r.map.length}</span></strong></div></>}</div>
  <div className="scrollHint" aria-hidden="true"><i/></div></section>
 <div className="ticker" aria-hidden="true"><div className="tickerTrack">{[...ticker,...ticker].map((t,i)=><span key={i}>{t}</span>)}</div></div>
 <section><div className="sectionHead"><h2>Benchmark snapshot</h2><Link href="/benchmark/">Held-out results ↗</Link></div>{r?<div className="stats">{[["Pairs tested",r.pairs_tested],["Drift detection F1",pct(m?.f1)],["False positives on equivalents",pct(m?.false_positive_rate)]].map(([k,v])=><div key={k}><small>{k}</small><strong><Count value={v as string|number}/></strong></div>)}</div>:<Empty/>}</section>
 <section className="orbitSection"><div className="sectionHead"><h2>Eight detectors, one verdict</h2><Link href="/method/">Detector reference ↗</Link></div>
  <div className="carousel"><div className="ring">{detectors.map(([id,h,p],i)=><article key={id} className="face" style={{"--i":i} as React.CSSProperties}><small>{id}</small><h3>{h}</h3><p>{p}</p></article>)}</div><div className="carouselCore" aria-hidden="true"/></div></section>
 <section><h2>How it works</h2><div className="tiles">{[["01","Parse the SQL","Extract aggregates, filters, joins, and grain from each query."],["02","Compare definitions","Normalize equivalent rewrites and flag differences in calculation."],["03","Inspect the evidence","Read the SQL behind each finding and review the certified fix."]].map(([i,h,p])=><article className="card" key={h}><i className="glyph">{i}</i><h3>{h}</h3><p>{p}</p></article>)}</div></section></>}
