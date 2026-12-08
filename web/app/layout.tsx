import type {Metadata} from "next"
import {Nav} from "../components/UI"
import {Backdrop} from "../components/Visual"
import "./style.css"
import localFont from "next/font/local"
const inter=localFont({src:"./fonts/Inter.ttf",weight:"100 900",display:"swap"})
export const metadata:Metadata={icons:{icon:"/favicon.svg"},title:"MetricGuard · Semantic drift auditor",description:"Compare business metric definitions and trace differences to SQL evidence."}
export default function Layout({children}:{children:React.ReactNode}){return <html lang="en"><body className={inter.className}><Backdrop/><div className="aurora" aria-hidden="true"/><div className="spotlight" aria-hidden="true"/><div className="cursor" aria-hidden="true"/><div className="grain" aria-hidden="true"/><a className="skip" href="#main">Skip to content</a><Nav/><main id="main">{children}</main><footer><span className="brand">MetricGuard</span><span>Business KPI definition auditor</span></footer></body></html>}



