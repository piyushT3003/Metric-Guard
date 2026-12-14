/** Shareable reports: the inputs travel in the URL hash, so the link works without any server storage. */
export type ReportInput={k:"compare";left:string;right:string;dialect:string}|{k:"audit";sql:string;dialect:string}

export function encodeReport(input:ReportInput){
 const bytes=new TextEncoder().encode(JSON.stringify(input))
 let bin="";bytes.forEach(b=>bin+=String.fromCharCode(b))
 return btoa(bin).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"")
}
export function decodeReport(hash:string):ReportInput|null{
 try{
  const raw=hash.replace(/^#?r=/,"").replace(/-/g,"+").replace(/_/g,"/")
  const bin=atob(raw),bytes=Uint8Array.from(bin,c=>c.charCodeAt(0))
  const data=JSON.parse(new TextDecoder().decode(bytes))
  if(data?.k==="compare"&&typeof data.left==="string"&&typeof data.right==="string")return data
  if(data?.k==="audit"&&typeof data.sql==="string")return data
 }catch{}
 return null
}
export const reportUrl=(input:ReportInput)=>location.origin+"/report/#r="+encodeReport(input)
