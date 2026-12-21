// The static export works with no API at all: /compare and /audit fall back to
// the in-browser Python engine. Every /api/* request is aborted.
import {chromium} from "playwright"
import assert from "node:assert/strict"
import {readFile} from "node:fs/promises"
import path from "node:path"
import {fileURLToPath} from "node:url"
const out=fileURLToPath(new URL("../out/",import.meta.url))
const types={".html":"text/html; charset=utf-8",".js":"application/javascript",".mjs":"application/javascript",".css":"text/css",".svg":"image/svg+xml",".ttf":"font/ttf",".woff2":"font/woff2",".txt":"text/plain",".json":"application/json",".wasm":"application/wasm",".zip":"application/zip",".whl":"application/zip"}
const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_PATH||undefined})
try{
 const page=await browser.newPage({reducedMotion:"reduce"});const errors=[];const api=[]
 await page.addInitScript(()=>localStorage.setItem("metricguard.welcome.v1","1"))
 await page.route("http://offline.test/**",async route=>{
  const url=new URL(route.request().url())
  if(url.pathname.startsWith("/api/")){api.push(url.pathname);return route.abort("connectionrefused")}
  let file=path.resolve(out,"."+decodeURIComponent(url.pathname))
  if(!file.startsWith(out))return route.abort()
  if(url.pathname.endsWith("/"))file=path.join(file,"index.html")
  try{return await route.fulfill({contentType:types[path.extname(file)]||"application/octet-stream",body:await readFile(file)})}
  catch{return route.fulfill({status:404,body:"missing"})}
 })
 page.on("pageerror",e=>errors.push(e.message))
 await page.goto("http://offline.test/compare/?view=2d")
 await page.getByRole("button",{name:"Compare definitions"}).click()
 await page.getByText("Different definitions").waitFor({timeout:180000})
 await page.getByText("In-browser engine").first().waitFor()
 assert.ok(await page.getByText(/MG-D1/).count(),"stable finding codes shown")
 await page.getByText(/Fix not executed/).first().waitFor()
 assert.equal(await page.getByText(/Fix verified on/).count(),0,"no proof badge without execution")
 console.log("PASS /compare/ offline")
 await page.goto("http://offline.test/audit/?view=2d")
 await page.getByRole("button",{name:"Run audit"}).click()
 await page.getByRole("heading",{name:"Audit findings"}).waitFor({timeout:180000})
 assert.ok(await page.locator("mark").count())
 await page.getByText("In-browser engine").first().waitFor()
 console.log("PASS /audit/ offline")
 assert.ok(api.length>0,"the API was really unreachable");assert.deepEqual(errors,[])
}finally{await browser.close()}
