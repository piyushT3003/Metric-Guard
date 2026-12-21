"use client"
// The real MetricGuard Python engine, running in the browser on Pyodide.
// Every asset is self-hosted under /pyodide/ and /py/ (scripts/browser-engine.mjs),
// so the static site keeps working when the API is unavailable.
type Py={unpackArchive(b:Uint8Array,f:string):void;FS:{mkdirTree(p:string):void;writeFile(p:string,s:string):void};runPython(s:string):unknown;pyimport(m:string):{browser(s:string):string}}
let engine:Promise<Py>|null=null
async function load():Promise<Py>{
 const url="/pyodide/pyodide.mjs"
 const mod=await import(/* webpackIgnore: true */ url)
 const py:Py=await mod.loadPyodide({indexURL:"/pyodide/"})
 const [wheel,files]=await Promise.all([fetch("/py/sqlglot.whl").then(r=>{if(!r.ok)throw Error("Missing engine assets");return r.arrayBuffer()}),fetch("/py/engine.json").then(r=>r.json() as Promise<Record<string,string>>)])
 py.unpackArchive(new Uint8Array(wheel),"wheel")
 for(const [file,source] of Object.entries(files)){const full="/home/pyodide/engine/"+file;py.FS.mkdirTree(full.slice(0,full.lastIndexOf("/")));py.FS.writeFile(full,source)}
 py.runPython("import sys; sys.path.insert(0, '/home/pyodide/engine')")
 return py
}
export function browserEngine(){if(!engine)engine=load().catch(e=>{engine=null;throw e});return engine}
export async function runInBrowser(payload:unknown){
 const py=await browserEngine()
 const out=JSON.parse(py.pyimport("metricguard.service").browser(JSON.stringify(payload)))
 if(out.error)throw Error(out.error)
 return out
}
