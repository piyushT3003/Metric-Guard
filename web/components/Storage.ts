import type {Dict} from "../app/types"
export const storageKey="metricguard.dictionary"
export function saved(initial:Dict):Dict{
  try{const raw=localStorage.getItem(storageKey);if(raw){const d=JSON.parse(raw);if(Array.isArray(d.metrics))return d}}catch{}
  return initial
}
export async function request(payload:unknown){
  const response=await fetch("/api/audit",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)})
  const data=await response.json()
  if(!response.ok)throw Error(data.error||"Request failed")
  return data
}
export function download(name:string,body:string,type:string){
  const url=URL.createObjectURL(new Blob([body],{type}));const a=document.createElement("a")
  a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}

