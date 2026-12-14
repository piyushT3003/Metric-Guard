import fs from "node:fs"
import path from "node:path"
import type {Dict,LineageData,RealWorld,Results} from "./types"
const read=(file:string)=>JSON.parse(fs.readFileSync(path.resolve(process.cwd(),"..",file),"utf8"))
export function results():Results|null{
  try{return read("bench/results/results.json")}catch(e){if((e as NodeJS.ErrnoException).code==="ENOENT")return null;throw e}
}
export function dictionary():Dict{return read("engine/metricguard/metrics.yaml")}

export function realworld():RealWorld{return read("bench/results/realworld.json")}
export function lineage():LineageData{return read("bench/results/lineage.json")}
