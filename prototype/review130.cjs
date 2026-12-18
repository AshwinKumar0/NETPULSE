const {chromium}=require('playwright-core')
;(async()=>{
const b=await chromium.launch({channel:'chrome'})
try{
const p=await b.newPage({colorScheme:'dark'})
const now=Date.now(),sites=['api.example.com','portal.example.com','mail.example.com','dns.example.com','very-long-hostname-for-review.example.org'].map((host,i)=>({host,last:now,status:200,reading:{adapter:'Ethernet',gateway:'192.168.1.1',source:'10.10.5.23',ip:'192.0.2.'+(i+1),asn:i<2?64512:64513,web:i===1?2400:78+i*17,loss:0,baseline:400,tcp:28,dns:12,tls:86,issue:i===1?'Slow HTTPS':undefined,first:i===1?2400:78+i*17},state:i===1?'Slow HTTPS':'Responding',active:i===1?'Slow HTTPS':null,clean:i?25:30,known:30,unknown:0,median:i?165:87,score:i?83.3:100,trend:Array.from({length:30},(_,j)=>j===29&&i===1?2400:j===12?null:Math.round(80+Math.sin(j*2)*24+i*(30+(j>22?240:0))))}))
await p.route('http://localhost/**',route=>{
const url=route.request().url()
if(url==='http://localhost/')return route.fulfill({path:'../netpulse/ui.html',contentType:'text/html'})
return route.fulfill({json:url.includes('monitor')?{host:'example.com',primary:'example.com',last:{ts:now},events:[],points:[],fleet:{generated:now,events:sites.map((s,i)=>({host:s.host,time:now-i*60000,warning:i===1,message:i===1?'Slow HTTPS':'HTTP 200'})),sites,open:1,score:91.7,scored:2,timeline:[],recurring:[]}}:url.includes('capabilities')?{adapters:[],icmp:true,https:true}:{items:[]}})
})
await p.goto('http://localhost/')
await p.evaluate(()=>window.netPulseStart('demo'))
await p.waitForSelector('.ccService')
await p.locator('button.ccEvent').nth(2).click()
require('assert').equal(await p.locator('.inspector h2').innerText(),'mail.example.com')
await p.locator('.endpoint').nth(1).click()
await p.locator('.ccGrip.x').first().press('ArrowLeft')
await p.locator('.ccGrip.x').first().press('ArrowRight')
await p.locator('.ccPlot svg').press('ArrowLeft')
await p.locator('.ccPlot svg').blur()
for(const w of [1672,1100,720]){
await p.setViewportSize({width:w,height:941});await p.mouse.move(0,0)
for(const theme of ['dark','light']){
if(w===720)await p.evaluate(()=>document.querySelector('.ccService b').click())
await p.evaluate(()=>window.scrollTo(0,0));await p.waitForTimeout(250)
if(w===1672)require('assert').deepStrictEqual(await p.locator('.ccPane').evaluateAll(es=>es.map(e=>[e.offsetLeft,e.offsetTop,e.offsetWidth,e.offsetHeight])),[[16,120,920,436],[952,120,704,436],[16,572,920,320],[952,572,704,320]])
console.log(w,theme,await p.evaluate(()=>document.body.scrollWidth))
await p.screenshot({path:'../design/ColorReview/live-'+theme+w+'.png'})
await p.click('[aria-label="Switch theme"]')
}}
}finally{await b.close()}
})()
