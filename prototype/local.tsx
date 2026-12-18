import {ArrowRight, Monitor, Router, Globe2, Info} from 'lucide-react'
import type {Report} from './live'

type Traffic={in_mbps:number,out_mbps:number,errors:number,drops:number}
type Device={name:string,ips:string[],speed_mbps:number,mtu:number,kind?:string,dns?:string[],active:boolean,load?:Traffic}
type Route={adapter?:string,source?:string,gateway?:string,metric?:number,family:number}
type Sample={outcome:string,below?:number,us?:number,reason?:string}
type Gateway={ip:string,family:number,adapter:string,replies:number,missed:number,excluded:number,median_us?:number,samples:Sample[],planned:number}
export type LocalData={title:string,notes:string[],devices:Device[],changed:boolean,gateways:Gateway[],defaults?:Route[],proxy?:boolean,
 paths:{side:string,ip:string,before?:Route,after?:Route,actual?:string}[],cpu?:number,memory?:number,elapsed?:number}

const percent=(n?:number)=>n==null?'—':n+'%'
const duration=(n?:number)=>n==null?'—':(n/1000).toLocaleString()+' ms'
const link=(d:Device)=>d.speed_mbps>0?d.speed_mbps.toLocaleString()+' Mbps':'Speed unknown'
function gatewayResult(g:Gateway){
 const total=g.replies+g.missed
 return total?g.replies+' of '+total+' replies':'No usable sample'
}
function reading(s:Sample){
 if(s.outcome==='observed')return s.below!=null?'<'+s.below+' ms':duration(s.us)
 return s.reason==='no_reply'?'No reply':s.reason?.replaceAll('_',' ')||s.outcome
}
function route(r?:Route){
 return r?[r.adapter||'Unknown adapter',r.source,r.gateway?'via '+r.gateway:'on-link'].filter(Boolean).join(' · '):'Unavailable'
}
function DeviceDetails({device:d}:{device:Device}){
 return <div className="lanDevice">
   <b>{d.name}</b> <small>{d.kind!==d.name?d.kind:''}{d.active?' · Selected route':''}</small>
   <dl>
    <dt>Local addresses</dt><dd>{d.ips.join(' · ')}</dd>
    <dt>DNS servers</dt><dd>{d.dns?.join(' · ')||'None recorded'}</dd>
    <dt>Link speed / MTU</dt><dd>{link(d)} · {d.mtu>0?d.mtu+' bytes':'Unknown'}</dd>
    <dt>Average traffic</dt><dd>{d.load?d.load.in_mbps+' Mbps down · '+d.load.out_mbps+' Mbps up':'Unavailable'}</dd>
    <dt>Adapter counters</dt><dd>{d.load?d.load.errors+' errors · '+d.load.drops+' drops':'Unavailable'}</dd>
   </dl>
 </div>
}

export function LocalPanel({data:d,report}:{data:LocalData,report:Report}){
 const active=d.devices.filter(a=>a.active)
 const web=report.observation.filter(o=>o.method==='https').map(o=>report.observation.find(r=>r.method==='https_retry'&&r.remote_ip===o.remote_ip)||o)
 const got=web.some(o=>o.detail.status)
 const caution=d.changed||d.gateways.some(g=>g.replies<g.planned)||!d.gateways.length
 return <section className="lanPanel">
   <div className="row between"><h2>Local connection</h2><small>{d.elapsed!=null?'Sample · '+d.elapsed+' s':'Partial sample'}</small></div>
   <div className="lanFlow">
     <div><span><Monitor/>This PC</span>
        <strong>{active.map(a=>a.name).join(' · ')||'Adapter unknown'}</strong>
        <small>CPU {percent(d.cpu)} · Memory {percent(d.memory)}</small>
     </div>
     <ArrowRight/>
     <div><span><Router/>Router gateway</span>
       {d.gateways.length?d.gateways.map(g=><div key={g.ip}>
         <strong className={g.replies<g.planned?'lanWarn':'lanOk'}>{gatewayResult(g)}</strong>
         <small>IPv{g.family} · {g.median_us!=null?'Median '+duration(g.median_us):g.replies?'See individual samples':'No exact timing'}{g.excluded?' · '+g.excluded+' excluded':''}</small>
       </div>):<><strong>Not measured</strong><small>No usable next hop</small></>}
     </div>
     <ArrowRight/>
     <div><span><Globe2/>Target website</span>
        <strong className={got?'lanOk':'lanWarn'}>{got?'HTTP reply received':'No HTTP reply recorded'}</strong>
        <small>{web.length?web.map(o=>(o.family?'IPv'+o.family+' · ':'')+(o.detail.status?'HTTP '+o.detail.status:'No status')).join(' / '):report.hostname}</small>
     </div>
   </div>
   <div className={'lanAdvice '+(caution?'lanWarn':'lanOk')}><Info/><div><b>{d.title}</b>{d.notes.map(note=><p key={note}>{note}</p>)}</div></div>
   <details><summary>Adapters, gateway samples and DNS</summary>
    {d.gateways.map(g=><div className="lanLine" key={g.ip}>
      <b>{g.adapter} · IPv{g.family} gateway</b> {g.ip}
      <div className="lanSamples">{g.samples.map((s,i)=><span key={i}>{i+1} · {reading(s)}</span>)}</div>
      <small>{g.replies} replies · {g.missed} missed · {g.excluded} excluded · {g.planned-g.samples.length} unrecorded</small>
    </div>)}
    <div className="lanDevices">{d.devices.map(a=><DeviceDetails key={a.name} device={a}/>)}</div>
    <p>Link speed describes the adapter. Average traffic includes all apps and the check itself. CPU is averaged over this sample. Memory is measured at the end.</p>
    <div className="lanLine"><b>Windows routes at the start</b>
      {d.defaults?.length?d.defaults.map((r,i)=><p key={i}>Default IPv{r.family} · {route(r)} · Metric {r.metric}</p>):<p>{d.defaults?'No default routes recorded':'Route table unavailable'}</p>}
      {d.paths.map(p=><div key={p.side+p.ip}>
        <p>{p.side} {p.ip} · {route(p.before)}</p>
        <p>HTTPS used {p.actual||'an unidentified adapter'}{d.changed?' · Route at the end · '+route(p.after):''}</p>
      </div>)}
      <p>Proxy setting · {d.proxy==null?'Unavailable':d.proxy?'Detected':'None detected'}</p>
    </div>
   </details>
 </section>
}
