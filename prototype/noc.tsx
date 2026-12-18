import {useState} from 'react'
import {Bell,Download,Plus,ArrowRight} from 'lucide-react'

type Site={trend:(number|null)[],host:string,active?:string,state:string,score:number|null,known:number,unknown:number,clean:number,median:number|null,incidents:number,last?:number}
type Investigation={title:string,confidence:string,owner:string,action:string,facts:string[]}
type Repeat={host:string,issue:string,count:number,last:number}
type Episode={investigation?:Investigation,host:string,start:number,end?:number,state:string,evidence?:string,issue:string,continued:boolean}
export type Fleet={recurring:Repeat[],score:number|null,open:number,generated:number,scored:number,sites:Site[],timeline:Episode[]}
const fmt=(score:number|null)=>score==null?'Learning':score+'%'
const date=(t:number)=>new Date(t).toLocaleString()

function Evidence({finding:f}:{finding:Investigation}){
 return <div className="investigation">
  <strong>{f.title}</strong><small>{f.confidence} confidence · Suggested contact · {f.owner}</small>
  <ul>{f.facts.map((fact,i)=><li key={i}>{fact}</li>)}</ul>
  <p><b>Next step</b> {f.action}</p>
 </div>
}

function Trace({values,peak}:{values:(number|null)[],peak:number}){
 const y=(v:number)=>31-28*v/peak
 const path=values.map((v,i)=>v==null?'':(values[i-1]==null?'M':'L')+(i*6+3)+' '+y(v)).join(' ')
 return <svg className="siteTrace" viewBox="0 0 180 36" role="img" aria-label="HTTPS response time over 30 minutes">
  <path d="M3 31H177 M3 17H177 M3 3H177" stroke="var(--border)" strokeDasharray="3 3"/>
  <path d={path} stroke="currentColor" strokeWidth="2" fill="none"/>
  {values.map((v,i)=>v==null?null:<circle key={i} cx={i*6+3} cy={y(v)} r="2" fill="currentColor"><title>{29-i} min ago · {v} ms</title></circle>)}
 </svg>
}
export function Operations({fleet:f,primary,selected,full,select,configure,notify,save,reportError,notifyError}:{
 fleet:Fleet,primary:string,selected:string,full:boolean,select:(host:string)=>void,
 configure:(action:string,value:string)=>Promise<void>,notify:boolean,save:()=>void,reportError:boolean,notifyError:boolean}){
 const peak=Math.max(0,...f.sites.flatMap(s=>s.trend.map(v=>v??0)))
 const [host,type]=useState('')
 const [message,error]=useState('')
 const [working,wait]=useState(false)
 async function change(action:string,value:string){
  error(''); wait(true)
  try{await configure(action,value);if(action==='add')type('')}
  catch(e){error(String(e))}
  finally{wait(false)}
 }
 return <div className="noc">
  <div className="nocHead">
   <div><small>24-HOUR HEALTH</small><strong>{fmt(f.score)}</strong><span>{f.scored} of {f.sites.length} sites scored</span></div>
   <div><small>ACTIVE ALERTS</small><strong>{f.open}</strong><span>{f.timeline.length} incidents in 24 h</span></div>
   <div><small>MONITORED SITES</small><strong>{f.sites.length}</strong><span>{f.sites.reduce((a,b)=>a+b.known,0)} known checks</span></div>
   <button className="outline" onClick={save}><Download/>Management report</button>
  </div>
  <div className="siteLegend"><span>Monitored site</span><span>Latest state</span><span>HTTPS · 30 min</span><span>24 h median</span><span>Health</span></div>
  <div className="nocSites">{f.sites.map(s=><div key={s.host} className={'nocSite '+(s.active?'problem':'')} data-current={full&&s.host===selected}>
    <button onClick={()=>select(s.host)}>
     <div><b>{s.host}</b><small>{s.clean}/{s.known} clean · {s.unknown} unknown</small></div>
     <strong>{s.state}</strong>
     <Trace values={s.trend} peak={peak||1}/>
     <span>{s.median==null?'—':s.median.toLocaleString()+' ms'}</span>
     <b>{fmt(s.score)}</b><ArrowRight size={15}/>
    </button>
    {full&&<div><small>{s.last?date(s.last):'Awaiting sample'}</small>{s.host!==primary?<button disabled={working} onClick={()=>change('remove',s.host)}>Remove</button>:<small>Primary</small>}</div>}
  </div>)}</div>
  <small className="traceKey">HTTPS · {peak?"Shared scale 0–"+peak+" ms":"Waiting for timed responses"} · Gaps indicate missing timings · Select a site for details</small>
  {!full&&f.timeline.filter(i=>i.state==='Open'&&i.investigation).slice(0,3).map(i=><section className="block" key={i.host}>
   <h2>{i.host} · {i.issue}</h2><Evidence finding={i.investigation!}/>
  </section>)}
  {full&&<>
   <form className="nocTools" onSubmit={e=>{e.preventDefault();change('add',host)}}>
    <input aria-label="Additional monitoring hostname" placeholder="Hostname to monitor" required value={host} onChange={e=>type(e.target.value)}/>
    <button className="outline" disabled={working}><Plus/>Pin site</button>
    <label><input type="checkbox" checked={notify} disabled={working} onChange={()=>change('notify',notify?'off':'on')}/> Windows notifications</label>
   </form>
   {message&&<p role="status">{message}</p>}
   {notifyError&&<p>Windows notification unavailable. Use the incident timeline below.</p>}
   {reportError&&<p>Automatic report update failed. Save a copy with Management report.</p>}
   <details><summary>How health is scored</summary>
    <p>Each site needs three known checks. The percentage counts HTTP 2xx or 3xx replies without detected anomalies. HTTP 4xx can mean restricted access or an unsupported HEAD request. Unknown results and gaps are excluded. The overall score averages eligible sites equally and describes sampled checks only.</p>
    <p>NetPulse updates data/NetPulse-management.html after each monitoring cycle. Export a copy to print or share. It includes site names.</p>
   </details>
   <section className="block">
    <h2><Bell size={17}/> Incident investigations · 24 hours</h2>
    <p>Findings reflect the checks at confirmation time. Open an incident to review the evidence and suggested next step.</p>
    {!f.timeline.length&&<p>No confirmed incidents in the measured period.</p>}
    {f.timeline.slice(0,30).map(i=><div key={i.host+i.start} className="nocIncident">
      <div><b>{i.issue}</b><small>{i.host} · {i.evidence||'Repeated readings'}</small></div>
      <div>{i.continued?'Already active at ':'Confirmed '}{date(i.start)}<small>{i.state}{i.end?' · '+date(i.end)+' · '+Math.round((i.end-i.start)/60000)+' min observed':''}</small></div>
      {i.investigation&&<details className="incidentEvidence" open={i.state==='Open'}>
       <summary>{i.investigation.title} · {i.investigation.confidence} confidence</summary>
       <Evidence finding={i.investigation}/>
      </details>}
    </div>)}
    {f.timeline.length>30&&<p>The report includes all {f.timeline.length} incidents.</p>}
   </section>
   <section className="block repeatedAlerts">
    <h2>Repeated alerts · 7 days</h2>
    {f.recurring.length===0?<p>No repeated confirmations recorded.</p>:<>
     {f.recurring.map(r=><div key={r.host+r.issue} className="nocIncident">
      <div><b>{r.issue}</b><small>{r.host}</small></div>
      <div>{r.count} confirmations<small>Latest · {date(r.last)}</small></div>
     </div>)}
     <p>Review the times with your IT team. A gap in monitoring can cause a continuing problem to be confirmed again.</p>
    </>}
   </section>
  </>}
 </div>
}
