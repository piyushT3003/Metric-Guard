// Regenerate README screenshots and the demo GIF from the running site.
//   make web-build && python -m scripts.serve_export &   (serves http://127.0.0.1:4173)
//   BASE_URL=http://127.0.0.1:4173 npm --prefix web run screenshots
// Needs ffmpeg on PATH for the GIF. Output: docs/img/*.png and docs/img/demo.gif.
import {chromium} from "playwright"
import {execFileSync} from "node:child_process"
import {mkdirSync,rmSync} from "node:fs"
import {fileURLToPath} from "node:url"
const base=process.env.BASE_URL||"http://127.0.0.1:4173"
const img=fileURLToPath(new URL("../../docs/img/",import.meta.url))
const frames=fileURLToPath(new URL("../../docs/img/.frames/",import.meta.url))
mkdirSync(img,{recursive:true});rmSync(frames,{recursive:true,force:true});mkdirSync(frames,{recursive:true})
const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_PATH||undefined})
try{
 const page=await browser.newPage({viewport:{width:1440,height:900},deviceScaleFactor:1,reducedMotion:"reduce"})
 await page.addInitScript(()=>localStorage.setItem("metricguard.welcome.v1","1"))
 const shot=async(path,name,ready)=>{await page.goto(base+path+"?view=2d");await ready();await page.waitForTimeout(400);await page.screenshot({path:img+name})}
 await shot("/","home.png",()=>page.getByRole("heading",{level:1}).waitFor())
 await shot("/findings/","findings.png",async()=>{await page.locator("details.finding").first().locator("summary").click()})
 await shot("/history/","history.png",async()=>{await page.locator(".history details").first().locator("summary").click()})
 await shot("/benchmark/","benchmark.png",()=>page.getByRole("heading",{name:/Unseen-families split/}).first().waitFor())
 await shot("/compare/","compare.png",async()=>{await page.getByRole("button",{name:"Compare definitions"}).click();await page.getByText("Different definitions").waitFor();await page.locator(".result").scrollIntoViewIfNeeded()})
 // demo GIF: the compare flow, a few held frames per state
 let n=0;const frame=async(hold=3)=>{for(let i=0;i<hold;i++)await page.screenshot({path:`${frames}f${String(n++).padStart(3,"0")}.png`})}
 await page.goto(base+"/compare/?view=2d");await page.getByRole("heading",{level:1}).waitFor();await frame(4)
 await page.getByRole("button",{name:"Customers: distinct"}).click();await frame(4)
 await page.getByRole("button",{name:"Compare definitions"}).click();await page.getByText("Different definitions").waitFor()
 for(const y of [300,520,740,960]){await page.mouse.wheel(0,220);await page.waitForTimeout(150);await frame(y===960?8:3)}
 const fix=page.getByText(/Fix verified on/).first();if(await fix.count()){await fix.scrollIntoViewIfNeeded();await frame(8)}
}finally{await browser.close()}
execFileSync("ffmpeg",["-y","-loglevel","error","-framerate","4","-i",frames+"f%03d.png","-vf","scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4","-loop","0",img+"demo.gif"])
rmSync(frames,{recursive:true,force:true})
console.log("Wrote docs/img/{home,findings,history,benchmark,compare}.png and demo.gif")
