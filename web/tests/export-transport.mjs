import {readFile} from "node:fs/promises"
import path from "node:path"
import {execFileSync} from "node:child_process"
import {fileURLToPath} from "node:url"
const root=fileURLToPath(new URL("../../",import.meta.url))
const out=path.join(root,"web","out")
const types={".html":"text/html; charset=utf-8",".js":"application/javascript",".css":"text/css",".svg":"image/svg+xml",".ttf":"font/ttf",".woff2":"font/woff2",".txt":"text/plain"}
export async function useExport(page){
 await page.route("http://metricguard.test/**",async route=>{
  const req=route.request(),url=new URL(req.url())
  if(url.pathname==="/api/agent"){
   const script="import json; from api.agent import info; print(json.dumps(info()))"
   if(req.method()!=="GET")return route.fulfill({status:403,contentType:"application/json",body:JSON.stringify({error:"Live agent runs are not enabled"})})
   return route.fulfill({contentType:"application/json",body:execFileSync(process.env.PYTHON||"python",["-c",script],{cwd:root,encoding:"utf8"})})
  }
  if(url.pathname==="/api/audit"){
   const script="import json,sys; from api.audit import process,enabled; print(json.dumps(process(json.load(sys.stdin)) if sys.argv[1]=='POST' else {'ai':enabled()}))"
   const data=execFileSync(process.env.PYTHON||"python",["-c",script,req.method()],{cwd:root,input:req.postData()||"",encoding:"utf8"})
   return route.fulfill({contentType:"application/json",body:data})
  }
  let file=path.resolve(out,"."+decodeURIComponent(url.pathname))
  if(!file.startsWith(out+path.sep)&&file!==out)return route.abort()
  if(url.pathname.endsWith("/"))file=path.join(file,"index.html")
  try{return await route.fulfill({contentType:types[path.extname(file)]||"application/octet-stream",body:await readFile(file)})}
  catch{return route.fulfill({status:404,body:"Missing export asset"})}
 })
}

