import {Operations,type Fleet} from './noc'
import {useEffect,useState} from 'react'
import {Activity, Bell, Pause, Play} from 'lucide-react'

type Metric='web'|'dns'|'ping'|'loss'
type Point=Partial<Record<Metric,number>>&{ts:number,issue?:string,event?:string,evidence?:string,unknown?:boolean,learned?:number,ip?:string,adapter?:string,status?:number}
export type Watch={fleet:Fleet,primary:string,notifications:boolean,report_error:boolean,notify_error:boolean,now:number,host:string,paused:boolean,error:boolean,busy:boolean,active?:string,action?:string,count:number,last:Point,points:Point[],events:Point[],width:number}
const labels={web:'HTTPS response',dns:'DNS lookup',ping:'Ping delay',loss:'Unanswered pings'}
const time=(t:number)=>new Date(t).toLocaleString()
const short=(t:number,h:number)=>new Date(t).toLocaleString(undefined,h===168?{month:'short',day:'numeric'}:{hour:'2-digit',minute:'2-digit'})
const fmt=(v:number|undefined,k:Metric)=>v==null?'—':v+(k==='loss'?'%':' ms')

export function Graph({data:d,hours,k}:{data:Watch,hours:number,k:Metric}){
 const start=d.now-hours*3600000
 const top=k==='loss'?100:Math.max(1,...d.points.map(p=>p[k]??0))
 const x=(t:number)=>6+388*(t-start)/(d.now-start)
 const y=(v:number)=>103-94*v/top
 const [selected,choose]=useState<number>()
 const marked=selected==null?undefined:d.points.find(p=>p.ts===selected)
 const samples=d.points.filter(p=>p[k]!=null)
 const line=samples.map((p,i)=>(i&&p.ts-samples[i-1].ts<=d.width*1.65?'L':'M')+x(p.ts)+' '+y(p[k]!)).join(' ')
 return <section className={'watchGraph '+k}>
  <div><span>{labels[k]}</span><strong>{fmt(d.last[k],k)}</strong></div>
  <svg viewBox="0 0 400 114" role="img" aria-label={labels[k]+' history'} onPointerLeave={()=>choose(undefined)}
    onPointerMove={e=>{
     const box=e.currentTarget.getBoundingClientRect()
     const offset=(e.clientX-box.left)/box.width*400
     const point=samples.reduce<Point|undefined>((a,b)=>!a||Math.abs(x(b.ts)-offset)<Math.abs(x(a.ts)-offset)?b:a,undefined)
     choose(point?.ts)
    }}>
   {[9,56,103].map(v=><path key={v} d={'M6 '+v+' H394'} stroke="var(--border)" strokeDasharray="4 4"/>)}
   <path d={line} fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinejoin="round"/>
   {samples.map(p=><circle key={p.ts} cx={x(p.ts)} cy={y(p[k]!)} r={p===marked?5:2.6} fill="currentColor"/>)}
   {!samples.length&&<text x="200" y="62" textAnchor="middle" fill="var(--muted)" fontSize="13">Waiting for a timed sample</text>}
  </svg>
  <div><small>{short(start,hours)}</small><small>{marked?time(marked.ts)+' · '+fmt(marked[k],k):samples.length?'Peak '+fmt(Math.max(...samples.map(p=>p[k]!)),k):'No data'}</small><small>Now</small></div>
 </section>
}

export function Monitoring({page,open,api,saveReport}:{saveReport:()=>void,page:number,open:()=>void,api:(path:string,body?:object)=>Promise<any>}){
 const [selected,select]=useState('')
 const [hours,range]=useState(1)
 const [data,show]=useState<Watch>()
 const [offline,fail]=useState(false)
 const [saving,save]=useState(false)
 const [revision,refresh]=useState(0)
 useEffect(()=>{
  let closed=false,timer=0
  async function poll(){
   try{
    const next=await api('monitor?hours='+(page===3?hours:1)+'&target='+encodeURIComponent(page===3?selected:''))
    if(!closed){show(next);fail(false)}
   }catch{if(!closed)fail(true)}
   if(!closed)timer=window.setTimeout(poll,8000)
  }
  poll()
  return ()=>{closed=true;window.clearTimeout(timer)}
 },[hours,page,revision,selected])
 async function toggle(){
  save(true)
  try{await api('monitor?paused='+!data?.paused,{});refresh(n=>n+1)}catch{fail(true)}
  finally{save(false)}
 }
 if(offline||data?.error)return <p role="status">Monitoring unavailable. Check local storage and reopen NetPulse if this continues.</p>
 if(!data)return null
 const d=data, last=d.last
 const stale=last.ts&&d.now-last.ts>180000
 const title=d.paused?'Paused':d.busy?'Waiting for manual check':!last.ts||stale?'Collecting':last.unknown?'Incomplete reading':d.active?'Alert':last.issue?'Confirming':'Monitoring'
 const recent=d.events[0]
 const recovered=!d.active&&recent?.event?.startsWith('Recovered')&&d.now-recent.ts<120000
 return <div className="watchPanel">
  <div className="watchBar">
   <button onClick={open}><Activity/>{title} · {d.host}</button>
   <span>{last.ts?'Last sample '+time(last.ts):'Every minute while open'}</span>
   {page!==3&&<button onClick={open}>View trends</button>}
   <button disabled={saving} onClick={toggle}>{d.paused?<Play/>:<Pause/>}{d.paused?'Resume':'Pause'}</button>
  </div>
  {d.active&&<div className="watchAlert" role="status"><Bell/><div><b>{d.active} · {d.host}</b><p>{last.evidence} {d.action}</p></div></div>}
  {recovered&&<p role="status">{recent.event} · {time(recent.ts)}</p>}
  {(page===0||page===3||page===2)&&<Operations fleet={d.fleet} primary={d.primary} selected={d.host} full={page===3} select={host=>{select(host);open()}} configure={async(action,value)=>{
   await api('targets?action='+action+'&value='+encodeURIComponent(value),{})
   if(action==='remove'&&selected===value)select('')
   refresh(n=>n+1)
  }} notify={d.notifications} save={saveReport} reportError={d.report_error} notifyError={d.notify_error}/>}
  {page===3&&<>
   <div className="watchBar"><h2>Performance history · {d.host}</h2>
    {([1,24,168]).map(h=><button key={h} aria-pressed={h===hours} onClick={()=>{range(h)}}>{h===1?'1 hour':h===24?'24 hours':'7 days'}</button>)}
   </div>
   <p>{d.count} samples · {hours===1?'Individual readings':'Peak per '+d.width/60000+' minutes'} · Hover to inspect. Gaps mean no reading.</p>
   <div className="watchGrid">{(Object.keys(labels) as Metric[]).map(k=><Graph key={k} data={d} hours={hours} k={k}/>)}</div>
   <p>{last.ip||'Waiting for an address'} · {last.adapter||'Adapter unknown'} · {last.status?'HTTP '+last.status:'No HTTP response recorded'} · {Math.min(8,last.learned??0)} of 8 comparable samples for timing alerts</p>
   <section className="block"><h2>Alert history</h2>
    <p>Two consecutive readings confirm a problem or recovery. A failed check for this site alone cannot establish an Internet outage.</p>
    {!d.events.length&&<p>No confirmed alerts or recoveries in this period.</p>}
    {d.events.map(e=><div className="watchBar" key={e.ts}><b>{e.event}</b><span>{e.evidence}</span><small>{time(e.ts)}</small></div>)}
   </section>
   <p>NetPulse checks monitored sites two at a time while open. Set the site limit in Targets. An empty list stays idle. A manual run takes priority. Each sample uses Windows DNS, three pings and a direct HTTPS HEAD request to one address. No speed tests run in the background. Monitoring history stays on this device for seven days.</p>
  </>}
 </div>
}
