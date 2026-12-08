import {execFileSync} from "node:child_process";
const url=process.env.BASE_URL||"http://127.0.0.1:4173";
const report=execFileSync(process.execPath,["node_modules/lighthouse/cli/index.js",url,"--preset=desktop","--only-categories=performance","--output=json","--output-path=stdout","--quiet","--chrome-flags=--headless --no-sandbox"],{encoding:"utf8",maxBuffer:16*1024*1024});
const data=JSON.parse(report);
if(data.runtimeError)throw Error(data.runtimeError.message);
const score=Math.round(data.categories.performance.score*100);
console.log("Lighthouse desktop performance:",score);
if(score<85)process.exitCode=1;
