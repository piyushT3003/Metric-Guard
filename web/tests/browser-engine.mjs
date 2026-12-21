// Fast check (no browser): the bundled engine assets run the real Python engine on Pyodide.
import assert from "node:assert/strict"
import {readFileSync} from "node:fs"
import {fileURLToPath} from "node:url"
const pub=fileURLToPath(new URL("../public/",import.meta.url))
const {loadPyodide}=await import(new URL("../public/pyodide/pyodide.mjs",import.meta.url).href)
const py=await loadPyodide({indexURL:pub+"pyodide/"})
py.unpackArchive(new Uint8Array(readFileSync(pub+"py/sqlglot.whl")),"wheel")
for(const [file,src] of Object.entries(JSON.parse(readFileSync(pub+"py/engine.json","utf8")))){const full="/home/pyodide/engine/"+file;py.FS.mkdirTree(full.slice(0,full.lastIndexOf("/")));py.FS.writeFile(full,src)}
py.runPython("import sys; sys.path.insert(0,'/home/pyodide/engine')")
const run=p=>JSON.parse(py.pyimport("metricguard.service").browser(JSON.stringify(p)))
const c=run({action:"compare",left:"SELECT SUM(gross_amount) AS revenue FROM orders WHERE is_test = 0",right:"SELECT SUM(gross_amount - discount_amount) AS revenue FROM orders"})
assert.equal(c.engine,"browser");assert.deepEqual(c.comparison.findings.map(f=>f.code),["MG-D1","MG-D2"])
assert.equal(c.comparison.fix.proof.status,"not_run");assert.equal(c.comparison.fix.badge,null)
const a=run({action:"audit",queries:["SELECT COUNT(DISTINCT customer_id) AS active_customers FROM orders WHERE is_test = 0;\nSELECT COUNT(customer_id) AS active_customers FROM orders WHERE is_test = 0;"]})
assert.ok(a.groups[0].comparisons.some(p=>p.findings.some(f=>f.code==="MG-D3")))
const g=run({action:"guard",sql:"SELECT SUM(gross_amount) AS gross_revenue FROM orders",question:"gross revenue"})
assert.equal(g.guard.verdict,"block")
assert.deepEqual(run({action:"explain",queries:["SELECT SUM(x) AS n FROM t"]}),{error:"AI is unavailable"})
console.log("PASS browser engine on Pyodide",py.version)
