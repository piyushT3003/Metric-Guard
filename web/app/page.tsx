import Link from "next/link"
import {results} from "./data"
import {pct} from "./types"
import {Count,Empty} from "../components/UI"
import {GuideButton} from "../components/Welcome"
import {Visual} from "../components/Visual"
const detectors=[["D1","Revenue components","Discounts, refunds, tax, shipping"],["D2","Filters","Row-selection predicates"],["D3","Aggregation","Functions and distinct counts"],["D4","Fan-out","Parent rows repeated by joins"],["D5","Grain","Group keys and relations"],["D6","Time","Date fields and windows"],["D7","Units","Currency and null handling"],["D8","Conformance","Drift from certified SQL"]]
const ticker=["SUM(gross_amount)","COUNT(DISTINCT customer_id)","WHERE is_test = 0","SUM(gross_amount - discount_amount)","JOIN line_items USING (order_id)","DATE_TRUNC('month', created_at)","AVG(order_total)","SUM(refund_amount) / SUM(gross_amount)"]
const steps=[["/audit/","01","Audit two queries","30 sec","Open the audit","Pick an example and press Run audit. The finding highlights the exact SQL that differs and the certified fix."],["/map/","02","Explore the Drift Map","1 min","Open the Drift Map","See every dashboard's version of a KPI at once. Click one to learn why it drifts."],["/agent/","03","Watch the AI agent","1 min","Open the AI agent","The agent scans a whole dbt project, proves each conflict with sample rows and drafts a fix the engine re-checks."]]
const words=(text:string,start:number)=>text.split(" ").map((w,i,a)=><span key={i}><span className="word" style={{animationDelay:start+i*90+"ms"}}>{w}</span>{i<a.length-1?" ":""}</span>)
export default function Home(){const r=results();const m=r?.models.MetricGuard;const drift=r?r.map.filter(d=>d.score>0).length:0
 return <>
 <section className="hero"><div className="heroCopy"><div className="kicker"><span className="pulse"/>KPI DEFINITION AUDITOR</div><h1>{words("Same metric.",100)}<br/><em>{words("Different math.",320)}</em></h1><p className="rise" style={{animationDelay:"650ms"}}>Two dashboards both say “Revenue” but show different numbers. MetricGuard reads the SQL behind each one, shows exactly where the math differs, and an AI agent drafts a verified fix.</p><div className="actions rise" style={{animationDelay:"800ms"}}><Link className="primary" href="/audit/">Try it in 30 seconds <span>↗</span></Link><Link className="button" href="/agent/">Watch the AI agent</Link></div>
  <div className="trust rise" style={{animationDelay:"950ms"}}><span>Python + SQLGlot engine</span><span>Next.js + Three.js UI</span><span>Gemini-powered agent</span></div></div>
 <div className="heroStage"><div className="signal"><div className="instrument"><span><b/> Definition trace</span><span>SQL / SEMANTICS</span></div><Visual/><div className="legend"><span>● Certified core</span><span>● Implementations</span></div><i className="scan" aria-hidden="true"/></div>
  {r&&<><div className="float f1"><small>Drift F1</small><strong>{pct(m?.f1)}</strong><i className="spark"/></div><div className="float f2"><small>Drifting implementations</small><strong>{drift}<span>/{r.map.length}</span></strong></div></>}</div>
  <div className="scrollHint" aria-hidden="true"><i/></div></section>
 <div className="ticker" aria-hidden="true"><div className="tickerTrack">{[...ticker,...ticker].map((t,i)=><span key={i}>{t}</span>)}</div></div>
 <section><div className="sectionHead"><h2>Start here</h2><GuideButton/></div><div className="startSteps">{steps.map(([href,n,h,t,go,p])=><Link key={href} href={href}><article className="card"><i className="glyph">{n}</i><h3>{h}<small className="time">{t}</small></h3><p>{p}</p><span className="go">{go} →</span></article></Link>)}</div></section>
 <section><div className="sectionHead"><h2>Benchmark snapshot</h2><Link href="/benchmark/">Full results ↗</Link></div>{r?<div className="stats">{[["Pairs tested",r.pairs_tested],["Drift detection F1",pct(m?.f1)],["False positives on equivalents",pct(m?.false_positive_rate)]].map(([k,v])=><div key={k}><small>{k}</small><strong><Count value={v as string|number}/></strong></div>)}</div>:<Empty/>}</section>
 <section className="orbitSection"><div className="sectionHead"><h2>Eight detectors, one verdict</h2><Link href="/method/">How it works ↗</Link></div>
  <div className="carousel"><div className="ring">{detectors.map(([id,h,p],i)=><article key={id} className="face" style={{"--i":i} as React.CSSProperties}><small>{id}</small><h3>{h}</h3><p>{p}</p></article>)}</div><div className="carouselCore" aria-hidden="true"/></div></section>
</>}
