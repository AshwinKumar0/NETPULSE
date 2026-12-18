import type {NetworkData,PathInfo} from './geography'

export type Ping = {replies:number,missed:number,excluded:number,median_us?:number,variation_us?:number,nonresponse_pct?:number,pairs:number}
export type Health = {adapter_estimated?:boolean,ping?:Ping,assessment?:{title:string,action:string,confidence:string},trend?:string,previous_time?:number,pairing?:string}
const ms=(v?:number)=>v==null?'—':(v/1000).toLocaleString()+' ms'
const rows:[string,(p:Ping)=>string][]=[
 ['Ping replies',p=>p.replies+' / '+(p.replies+p.missed)+' · '+p.excluded+' excluded'],
 ['Unanswered pings',p=>p.nonresponse_pct==null?'—':p.nonresponse_pct+'%'],
 ['Typical delay',p=>ms(p.median_us)],
 ['Jitter',p=>ms(p.variation_us)+(p.pairs?' · '+p.pairs+' pairs':'')]
]

export function PathHealth({data,path,inspect}:{data:NetworkData,path:PathInfo,inspect:(p:PathInfo,i:number)=>void}){
 const advice=path.assessment
 if(!advice)return null
 const paths=data.paths.filter(p=>p.family===path.family && p.ping)
 const steps=[...new Set(paths.flatMap(p=>p.hops.map(h=>h.hop)))].sort((a,b)=>a-b)
 const peak=Math.max(1,...paths.flatMap(p=>p.hops.map(h=>h.median??0)))
 return <div className="pathHealth">
  <div className="pathAdvice"><small>{path.side} · IPv{path.family} · {advice.confidence} confidence</small>
   {path.adapter_estimated&&<p>Adapter estimated from the Windows route before and after the check.</p>}
   <h3>{advice.title}</h3><p>{advice.action}</p>
   <p><b>Route history</b> {path.previous_time?new Date(path.previous_time).toLocaleString()+' · ':''}{path.trend}</p>
  </div>
  <h3>Destination checks · IPv{path.family}</h3>
  <div className="scroll"><table><thead><tr><th>Measurement</th>{paths.map(p=><th key={p.ip+p.side}>{p.side} · {p.host}</th>)}</tr></thead>
  <tbody>{rows.map(([name,read])=><tr key={name}><td>{name}</td>{paths.map(p=><td key={p.ip+p.side}>{read(p.ping!)}</td>)}</tr>)}</tbody></table></div>
  <p>Typical delay is the median round trip. Jitter averages changes between consecutive timed replies. A missed ping can mean filtering or packet loss. A dash means insufficient data.</p>
  {!!steps.length&&<>
   <h3>Where do the routes differ?</h3>
   <p>{path.pairing||'Route comparison requires two stable paths in the same IP family.'} Select a reply to inspect its address and estimated location below.</p>
   <div className="routeChart" style={{gridTemplateColumns:'32px repeat('+paths.length+', minmax(0,1fr))'}}>
    <small>Hop</small>{paths.map(p=><strong key={p.side}>{p.side} · {p.host}</strong>)}
    {steps.map(i=><div className="hopLine" key={i}>
     <span>{i}</span>
     {paths.map(p=>{
       const h=p.hops.find(h=>h.hop===i)
       const place=h?.ip?data.locations[h.ip]:undefined
       return <button key={p.side} disabled={!h?.ip} onClick={()=>inspect(p,i)} data-side={p.side}>
        <b>{h?.median!=null?h.median+' ms':h?.samples.includes('<1')?'<1 ms sample':h?'No timed reply':'—'}</b>
        <span>{place?.asn?'AS'+place.asn+' · ':''}{place?.owner||h?.ip||''} {place?.country}</span>
        <i style={{width:100*(h?.median??0)/peak+'%'}}/>
        <small>{h?.note||'No sample'}{h?.missed?' · '+h.missed+' missed':''}</small>
       </button>
     })}
    </div>)}
   </div>
   <p>Bars use the same scale up to {peak} ms. Each measures the round trip from this PC. A slow or silent router alone does not locate a fault.</p>
  </>}
 </div>
}
