import type {Metadata} from "next"
import {Nav} from "../components/UI"
import {Backdrop} from "../components/Visual"
import {Welcome} from "../components/Welcome"
import "./style.css"
import localFont from "next/font/local"
const inter=localFont({src:"./fonts/Inter.ttf",weight:"100 900",display:"swap"})
export const metadata:Metadata={icons:{icon:"/favicon.svg"},title:"MetricGuard · Find why your dashboards disagree",description:"MetricGuard reads the SQL behind each KPI, shows exactly where two definitions differ, and drafts a verified fix with an AI agent."}
export default function Layout({children}:{children:React.ReactNode}){return <html lang="en"><body className={inter.className}><Backdrop/><div className="aurora" aria-hidden="true"/><div className="spotlight" aria-hidden="true"/><div className="cursor" aria-hidden="true"/><div className="grain" aria-hidden="true"/><a className="skip" href="#main">Skip to content</a><Nav/><main id="main">{children}</main><Welcome/><footer><span className="brand">MetricGuard</span><span>Finds where the same KPI is calculated differently, and why.</span><a href="https://github.com/piyushT3003/Metric-Guard" target="_blank" rel="noreferrer">Source on GitHub ↗</a></footer></body></html>}



