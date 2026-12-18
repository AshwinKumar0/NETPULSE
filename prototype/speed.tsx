import type {Report} from './live'

type Reading={mbps:number|null,completed:number,samples:number,loaded_ms:number|null,increase_ms:number|null,spread_ms:number|null}
export type SpeedData={idle_ms?:number|null,idle_samples?:number[],download?:Reading,upload?:Reading,rate_mbps?:number,
 trials?:{direction:string,seconds:number,bytes:number,status:number,complete:boolean}[]}
const ms=(n?:number|null)=>n==null?'—':n+' ms'

export function SpeedPanel({report}:{report:Report}){
 const row=report.observation.find(o=>o.method==='speed')
 if(!row){
  if(!report.context.speed_test)return null
  return <section className="block"><h2>Speed and stability</h2><p>{report.state==='running'?'Speed is sampled after the main checks.':'No speed sample was saved.'}</p></section>
 }
 const d=row.detail
 const readings=[d.download,d.upload]
 const peak=Math.max(1,d.idle_ms??0,...readings.map(r=>r?.loaded_ms??0))
 const complete=readings.some(r=>r?.completed)
 const higher=readings.some(r=>(r?.increase_ms??0)>0)
 const partial=readings.some(r=>r?.increase_ms==null)
 return <section className="block speedPanel">
  <h2>Speed and stability</h2>
  <p>Cloudflare · Separate from the website check · {((row.duration_us??0)/1e6).toFixed(1)} seconds</p>
  {d.reason&&<p>{d.reason==='insufficient_time'?'Skipped to finish Deep on time.':d.reason==='speed_budget_expired'?'The speed test reached its time limit.':"Some transfers could not finish. Check access to speed.cloudflare.com."} Only complete transfers count.</p>}
  {complete&&<>
  <div className="speedGrid">{readings.map((r,i)=>r&&<div className="speedCard" key={i}>
   <small>{i?'Upload':'Download'} · {r.completed}/2 transfers</small>
   <strong>{r.mbps==null?'Unavailable':r.mbps+' Mbps'}</strong>
   {([['Idle',d.idle_ms],['Busy',r.loaded_ms]] as const).map(([name,value])=>
    <div className="speedLine" key={name}><span>{name}</span><span><i style={{width:(value??0)/peak*100+'%'}}/></span><b>{ms(value)}</b></div>)}
   <p>{r.increase_ms==null?'Insufficient latency samples':(r.increase_ms>0?'+':'')+ms(r.increase_ms)+' under load'}</p>
   <small>{r.samples} timed replies during transfer · Spread {ms(r.spread_ms)}</small>
  </div>)}</div>
  <h3>Does traffic slow down other activities?</h3>
  <p>{higher?'Median delay rose during a transfer. If calls or games lag, repeat on a quiet connection. Repeated increases can indicate queueing (bufferbloat).':partial?'There are too few timed replies to assess both directions. Short transfers and blocked pings can cause gaps.':'Neither transfer increased median delay in this sample.'}</p>
  <p>This short test uses one connection at a time with a {d.rate_mbps} Mbps rate limit. Faster connections may have spare capacity. Low readings can also reflect the test server or route.</p>
  </>}
  <details><summary>How the measurements were taken</summary>
   <p>Idle and busy show median ping times to the same service. Each needs at least three timed replies. Spread is the longest minus shortest timed reply during transfer. Idle replies recorded · {d.idle_samples?.length??0}.</p>
   {d.trials?.map((t,i)=><p key={i}>{t.direction} · {t.bytes.toLocaleString()} bytes · {t.seconds.toFixed(3)} s after connection setup · HTTP {t.status||'unavailable'} · {t.complete?'included':'excluded'}</p>)}
  </details>
 </section>
}
