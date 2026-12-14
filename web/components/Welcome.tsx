"use client"
import Link from "next/link"
import {useEffect,useRef} from "react"

const KEY="metricguard.welcome.v1"
/** Event the header's help button sends to reopen the guide. */
export const OPEN_GUIDE="metricguard:guide"
export const openGuide=()=>dispatchEvent(new Event(OPEN_GUIDE))
/** Text button that reopens the guide, for server-rendered pages. */
export function GuideButton(){return <button className="linkish" onClick={openGuide}>What is MetricGuard? ↗</button>}

const steps:[string,string,string,string][]=[
 ["/audit/","Audit two queries","Pick an example and press Run audit. The finding highlights the exact SQL that differs.","30 sec"],
 ["/map/","Explore the Drift Map","Every dot is one dashboard's version of a KPI. Click one to see why it drifts.","1 min"],
 ["/agent/","Watch the AI agent","Press Play walkthrough. The agent scans a dbt project, proves each conflict and drafts a verified fix.","1 min"],
]

/** First-visit guide: what MetricGuard is for and how to try it. Remembered per browser, reopened from the header. */
export function Welcome(){
 const dialog=useRef<HTMLDialogElement>(null)
 useEffect(()=>{
  const d=dialog.current;if(!d)return
  // Focus the dialog itself so it opens at the top, without a focus ring on the first step.
  const open=()=>{if(!d.open){d.showModal();d.focus();d.scrollTop=0}}
  let seen=true;try{seen=localStorage.getItem(KEY)==="1"}catch{}
  if(!seen)open()
  addEventListener(OPEN_GUIDE,open)
  return()=>removeEventListener(OPEN_GUIDE,open)
 },[])
 function close(){try{localStorage.setItem(KEY,"1")}catch{}dialog.current?.close()}
 return <dialog ref={dialog} tabIndex={-1} className="guide" aria-labelledby="guide-title" onClose={close} onClick={e=>{if(e.target===e.currentTarget)close()}}>
  <div className="guideBody">
   <div className="kicker"><span className="pulse"/>QUICK GUIDE</div>
   <h2 id="guide-title">Welcome to MetricGuard</h2>
   <p className="guideLead">Two dashboards both say <b>“Revenue”</b> but show different numbers. Usually the SQL behind them calculates it differently: one subtracts discounts, another forgets to drop test orders. <b>MetricGuard finds those differences automatically</b>, shows the exact line that causes them and suggests the certified fix.</p>
   <h3>Try it in three steps</h3>
   <ol className="guideSteps">{steps.map(([href,title,text,time],i)=><li key={href}><Link href={href} onClick={close}><i className="glyph">{String(i+1).padStart(2,"0")}</i><span><b>{title}</b><small>{time}</small><p>{text}</p></span></Link></li>)}</ol>
   <div className="bar guideActions"><Link className="primary" href="/audit/" onClick={close}>Start with the audit <span>↗</span></Link><button onClick={close}>Explore on my own</button></div>
   <p className="guideNote"><small>Reopen this guide any time with <b>How to use</b> at the top of the page.</small></p>
  </div>
 </dialog>
}
