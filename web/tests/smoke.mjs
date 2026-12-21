import {chromium} from "playwright"
import assert from "node:assert/strict"
const base=process.env.SMOKE_EXPORT ? "http://metricguard.test" : process.env.BASE_URL||"http://127.0.0.1:3000"
const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_PATH||undefined})
try{
 const page=await browser.newPage({reducedMotion:"reduce"});const errors=[]
 if(process.env.SMOKE_EXPORT)await (await import("./export-transport.mjs")).useExport(page)
 page.on("pageerror",e=>errors.push(e.message))
 page.on("console",m=>{if(m.type()==="error")errors.push(m.text())})
 for(const [path,heading] of [["/","Same metric."],["/map/","Drift Map"],["/audit/","Audit definitions"],["/agent/","Agent"],["/dictionary/","Metric dictionary"],["/benchmark/","Benchmark"],["/method/","How it works"],["/compare/","Compare two queries"],["/findings/","Findings in public dbt projects"],["/lineage/","Lineage graph"],["/history/","Definition history"]]){
  const res=await page.goto(base+path+"?view=2d");assert.equal(res.status(),200)
  await page.getByRole("heading",{name:new RegExp(heading),level:1}).waitFor()
  if(path==="/"){await page.getByRole("dialog",{name:"Welcome to MetricGuard"}).waitFor();await page.getByRole("button",{name:"Explore on my own"}).click();await page.getByRole("dialog").waitFor({state:"hidden"})
   await page.getByRole("button",{name:"How to use"}).click();await page.getByRole("dialog",{name:"Welcome to MetricGuard"}).waitFor();await page.keyboard.press("Escape");await page.getByRole("dialog").waitFor({state:"hidden"})}
  else assert.equal(await page.getByRole("dialog").count(),0,"guide should show only on the first visit")
  if(path==="/map/"){await page.getByRole("button",{name:"Show 2D list"}).click();await page.locator("button.row").first().click();await page.getByRole("heading",{name:"Certified SQL",exact:true}).waitFor()}
  if(path==="/audit/"){await page.getByRole("button",{name:"Run audit"}).click();await page.getByRole("heading",{name:"Audit findings"}).waitFor();assert.ok(await page.locator("mark").count())}
  if(path==="/agent/"){await page.getByRole("button",{name:"Play walkthrough"}).click();await page.getByRole("heading",{name:"Approval needed"}).waitFor();await page.getByRole("button",{name:"Approve"}).click();await page.getByRole("heading",{name:"Run complete"}).waitFor();assert.ok(await page.locator(".diff .add").count())}
  if(path==="/dictionary/"){await page.getByRole("button",{name:"Validate dictionary"}).click();await page.getByText(/passed schema/).waitFor()}
  if(path==="/compare/"){await page.getByRole("button",{name:"Compare definitions"}).click();await page.getByText("Different definitions").waitFor();await page.getByRole("button",{name:"Copy fixed SQL"}).waitFor();await page.getByText(/Fix verified on [0-9]+ random datasets/).first().waitFor();await page.getByText(/impact/).first().waitFor()
   await page.getByRole("button",{name:/Alerts, [1-9]/}).click();await page.getByRole("dialog",{name:"Alerts"}).getByText(/New conflict/).first().waitFor();await page.keyboard.press("Escape")
   await page.getByRole("button",{name:/Open report/}).click();await page.getByText("METRICGUARD AUDIT REPORT").waitFor();await page.getByText("Different definitions").waitFor()}
  if(path==="/findings/"){assert.ok(await page.locator("details.finding").count()>0)}
  if(path==="/lineage/"){await page.getByRole("button",{name:"kpi aov"}).click();await page.getByRole("heading",{name:"aov",level:2}).waitFor()}
  if(path==="/history/"){assert.ok(await page.locator(".history details").count()>0)}
  console.log("PASS",path)
 }
 assert.deepEqual(errors,[])
}finally{await browser.close()}


