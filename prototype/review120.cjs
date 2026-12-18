const {chromium}=require('playwright-core')
;(async()=>{
const b=await chromium.launch({channel:'chrome'})
try{
const p=await b.newPage({colorScheme:'dark'})
const now=Date.now(),sites=['example.com','example.org'].map((host,i)=>({host,state:i?'Slow HTTPS':'Responding',active:i?'Slow HTTPS':null,clean:i?25:30,known:30,unknown:0,median:i?165:87,score:i?83.3:100,trend:Array.from({length:30},(_,j)=>j===12?null:Math.round(80+Math.sin(j*2)*24+i*(30+(j>22?240:0))))}))
await p.route('http://localhost/**',route=>{
const url=route.request().url()
if(url==='http://localhost/')return route.fulfill({path:'../netpulse/ui.html',contentType:'text/html'})
return route.fulfill({json:url.includes('monitor')?{host:'example.com',primary:'example.com',last:{ts:now},events:[],points:[],fleet:{sites,open:1,score:91.7,scored:2,timeline:[],recurring:[]}}:url.includes('capabilities')?{adapters:[],icmp:true,https:true}:{items:[]}})
})
await p.goto('http://localhost/')
await p.evaluate(()=>window.netPulseStart('demo'))
await p.waitForSelector('.siteTrace')
for(const w of [1440,720]){
await p.setViewportSize({width:w,height:960})
for(const theme of ['dark','light']){
if(w===720)await p.evaluate(()=>document.querySelector('.nocSite b').textContent='very-long-hostname-for-review.example.org')
await p.waitForTimeout(250)
console.log(w,theme,await p.evaluate(()=>document.body.scrollWidth))
await p.screenshot({path:'../design/'+theme+w+'.png'})
await p.click('[aria-label="Switch theme"]')
}}
}finally{await b.close()}
})()
