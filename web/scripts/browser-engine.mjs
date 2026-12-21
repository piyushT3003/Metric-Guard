// Copy the self-hosted Pyodide runtime, the pinned SQLGlot wheel and the
// MetricGuard engine sources into public/, so /audit and /compare can run the
// real Python engine in the browser when the API is unavailable.
// Runs before `npm run build` (prebuild) and `make dev`. Output is gitignored.
import {createHash} from "node:crypto"
import {copyFileSync,mkdirSync,readdirSync,readFileSync,writeFileSync,statSync} from "node:fs"
import path from "node:path"
import {fileURLToPath} from "node:url"

const web=fileURLToPath(new URL("..",import.meta.url))
const engine=path.resolve(web,"..","engine","metricguard")
const WHEEL="sqlglot-27.29.0-py3-none-any.whl"
const WHEEL_SHA256="9a5ea8ac61826a7763de10cad45a35f0aa9bfcf7b96ee74afb2314de9089e1cb"
const RUNTIME=["pyodide.mjs","pyodide.asm.mjs","pyodide.asm.wasm","python_stdlib.zip","pyodide-lock.json"]
// Engine modules the browser needs; agent, warehouse and LLM code stay server-side.
const SKIP=new Set(["agent","__pycache__"])

const pyodideOut=path.join(web,"public","pyodide"),pyOut=path.join(web,"public","py")
mkdirSync(pyodideOut,{recursive:true});mkdirSync(pyOut,{recursive:true})
const pkg=path.join(web,"node_modules","pyodide")
for(const f of RUNTIME)copyFileSync(path.join(pkg,f),path.join(pyodideOut,f))

const wheel=readFileSync(path.join(web,"vendor",WHEEL))
const digest=createHash("sha256").update(wheel).digest("hex")
if(digest!==WHEEL_SHA256)throw new Error(`Unexpected ${WHEEL} checksum ${digest}`)
writeFileSync(path.join(pyOut,"sqlglot.whl"),wheel)

const files={}
function walk(dir,prefix){
 for(const name of readdirSync(dir).sort()){
  const full=path.join(dir,name),rel=prefix+name
  if(statSync(full).isDirectory()){if(!SKIP.has(name))walk(full,rel+"/");continue}
  if(name.endsWith(".py")||name==="metrics.yaml")files["metricguard/"+rel]=readFileSync(full,"utf8")
 }
}
walk(engine,"")
const body=JSON.stringify(files)
writeFileSync(path.join(pyOut,"engine.json"),body)
const version=JSON.parse(readFileSync(path.join(pkg,"package.json"),"utf8")).version
writeFileSync(path.join(pyOut,"manifest.json"),JSON.stringify({pyodide:version,sqlglot:"27.29.0",engine_sha256:createHash("sha256").update(body).digest("hex").slice(0,16),files:Object.keys(files).length}))
console.log(`browser engine: pyodide ${version}, ${Object.keys(files).length} engine files, sqlglot wheel verified`)
