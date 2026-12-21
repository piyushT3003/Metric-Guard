import type {Dict} from "../app/types"
export const storageKey="metricguard.dictionary"
export function saved(initial:Dict):Dict{
  try{const raw=localStorage.getItem(storageKey);if(raw){const d=JSON.parse(raw);if(Array.isArray(d.metrics))return d}}catch{}
  return initial
}
/** POST to the audit API; when the API is unreachable, run the same Python
 * engine in the browser (Pyodide). `onFallback` lets the page say so while it loads. */
export async function request(payload:unknown,onFallback?:()=>void){
  let response:Response|null=null
  try{response=await fetch("/api/audit",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)})}catch{response=null}
  const json=response&&(response.headers.get("content-type")||"").includes("application/json")
  if(response&&json&&response.status<500){
    const data=await response.json()
    if(!response.ok)throw Error(data.error||"Request failed")
    return data
  }
  onFallback?.()
  const {runInBrowser}=await import("./Engine")
  return runInBrowser(payload)
}
export function download(name:string,body:string,type:string){
  const url=URL.createObjectURL(new Blob([body],{type}));const a=document.createElement("a")
  a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}

