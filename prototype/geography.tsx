import {PathHealth,type Health} from './pathHealth'
import {useState} from 'react'
import {geoEquirectangular,geoPath,geoGraticule10} from 'd3-geo'
import {feature} from 'topojson-client'
import type {Topology,GeometryCollection} from 'topojson-specification'
import world from 'world-atlas/countries-110m.json'
import timeZone from 'tz-lookup'
import {Download, MapPinned, Minus, Plus, RotateCcw, Globe2, ChevronRight, Info} from 'lucide-react'

type Place={ip:string,public:boolean,asn?:number,owner?:string,country?:string,country_name?:string,city?:string,region?:string,lat?:number,lon?:number,radius?:number,confidence?:string,kind?:string,edge?:boolean,source?:string}
type Hop={note?:string,delta?:number,spread?:number,ip?:string,hop:number,median?:number,samples:string[],missed:number}
type Group={asn:number,owner:string,first:number,last:number,median?:number}
export type PathInfo=Health&{side:string,family:number,ip:string,host:string,final_ip?:string,source?:string,next_asn?:number,hops:Hop[],groups:Group[],distance?:number,scope:string,countries:string[],rise?:string,reached?:boolean,trace_error?:string,
 history?:{time:number,notes:string[],previous_ip:string},prior_route?:{time:number,sequence:number[]},changes?:number,comparisons?:number}
type Online={prefix?:string,origins?:number[],country?:string,city?:string,geo_time?:string,rpki?:string,visibility?:string,neighbours?:number,adjacent?:number[],registry?:string,abuse?:string[],announcements?:number,withdrawals?:number,start?:string,end?:string}
export type NetworkData={locations:Record<string,Place>,paths:PathInfo[],city_date?:string,asn_date?:string,notes:string[],reconstructed?:boolean,verification?:{checked:string,results:Record<string,Online>}}

const projection=geoEquirectangular().scale(900/(2*Math.PI)).translate([450,225])
const drawing=geoPath(projection)
const geometry=world as unknown as Topology<{countries:GeometryCollection}>
const land=drawing(feature(geometry,geometry.objects.countries))||''
const grid=drawing(geoGraticule10())||''
const title=(p?:Place)=>p?.country?[p.city,p.region===p.city?null:p.region,p.country_name||p.country].filter(Boolean).join(', '):p?.public?'Location unknown':p?'Local / reserved':'No reply'
const network=(p?:Place)=>p?.asn?'AS'+p.asn+' · '+p.owner:p?.public?'ASN unavailable':''
function Flag({p}:{p?:Place}){
 return p?.country?<span aria-label={p.country_name} role="img" className={'geoFlag flag-'+p.country.toLowerCase()}/>:null
}
const hasPoint=(p?:Place):p is Place & {lat:number,lon:number}=>p?.lat!=null&&p.lon!=null
function Position({place:p}:{place:Place}){
 return <>
  <strong><Flag p={p}/>{title(p)}</strong>
  <div className="placeAddr">{p.ip}</div>
  <p>{network(p)}</p>
  {p.public&&<dl>
   <dt>Likely type</dt><dd>{p.kind}</dd>
   <dt>Location quality</dt><dd>{p.confidence}</dd>
   {hasPoint(p)&&<><dt>Coordinates</dt><dd>{p.lat.toFixed(2)}°, {p.lon.toFixed(2)}°</dd>
   <dt>Time zone</dt><dd>{timeZone(p.lat,p.lon)}</dd>
   <dt>Accuracy radius</dt><dd>{p.radius!=null?p.radius+' km':'Not published'}</dd></>}
  </dl>}
 </>
}

export function RouteMap({data,path,chosen,select,worldView=false}:{worldView?:boolean,data:NetworkData,path:PathInfo,chosen:string,select:(ip:string)=>void}){
 const [view,move]=useState(()=>{
   const group=[...path.hops.map(h=>h.ip),...data.paths.filter(p=>p.family===path.family).map(p=>p.ip)]
     .flatMap(ip=>{const p=ip?data.locations[ip]:undefined;return hasPoint(p)?[projection([p.lon,p.lat])!]:[]})
   if(worldView||group.length<2)return {x:0,y:0,k:1}
   const xs=group.map(a=>a[0]),ys=group.map(a=>a[1])
   const k=Math.max(1,Math.min(5,710/(Math.max(...xs)-Math.min(...xs)),320/(Math.max(...ys)-Math.min(...ys))))
   return k===1?{x:0,y:0,k:1}:{x:450-(Math.max(...xs)+Math.min(...xs))*k/2,y:225-(Math.max(...ys)+Math.min(...ys))*k/2,k}
 })
 const [drag,setDrag]=useState<{x:number,y:number}|null>(null)
 const loc=data.locations
 const pins=[...new Set([...path.hops.map(h=>h.ip),path.ip,...data.paths.filter(p=>p.family===path.family).map(p=>p.ip),chosen])]
 .flatMap(ip=>{
   if(!ip)return []
   const p=loc[ip]
   if(!hasPoint(p))return []
   const [x,y]=projection([p.lon,p.lat])!
   return [{ip,x,y,p}]
 })
 const current=loc[chosen]||loc[path.ip]
 const zoom=(k:number)=>{
    if(k<=1){move({x:0,y:0,k:1});return}
    const pin=pins.find(p=>p.ip===chosen)
    const x=pin?.x??450,y=pin?.y??225
    move({x:450-x*k,y:225-y*k,k})
 }
 const segments=path.hops.flatMap((hop,i)=>{
   const prev=path.hops[i-1]
   if(!prev?.ip||!hop.ip||hop.hop!==prev.hop+1)return []
   const a=loc[prev.ip], b=loc[hop.ip]
   return hasPoint(a)&&hasPoint(b)?[drawing({type:'LineString',coordinates:[[a.lon,a.lat],[b.lon,b.lat]]})||'']:[]
 })
 return <div className="mapLayout">
  <div className="mapCanvas">
   <svg viewBox="0 0 900 450" aria-label="Estimated IP locations. Select a pin or a hop to inspect it."
    onPointerDown={e=>{if(view.k>1&&e.target===e.currentTarget){e.currentTarget.setPointerCapture(e.pointerId);setDrag({x:e.clientX,y:e.clientY})}}}
    onPointerMove={e=>{if(!drag)return;const f=900/e.currentTarget.getBoundingClientRect().width
      move({...view,x:view.x+(e.clientX-drag.x)*f,y:view.y+(e.clientY-drag.y)*f});setDrag({x:e.clientX,y:e.clientY})}}
    onPointerUp={()=>setDrag(null)} onPointerCancel={()=>setDrag(null)}>
    <g transform={'translate('+view.x+' '+view.y+') scale('+view.k+')'}>
     <path d={grid} className="oceanGrid"/><path d={land} className="land"/>
     {segments.map((d,i)=><path key={i} d={d} className="routeSegment"/>)}
     {pins.sort((a,b)=>Number(a.ip===chosen)-Number(b.ip===chosen)).map(pin=>{
       const endpoint=data.paths.find(p=>p.ip===pin.ip&&p.family===path.family)
       const colour=endpoint?.side==='Reference'?'var(--purple)':endpoint?'var(--cyan)':'var(--amber)'
       return <g key={pin.ip} role="button" aria-label={title(pin.p)+' '+pin.ip} tabIndex={0}
        transform={'translate('+pin.x+' '+pin.y+') scale('+1/view.k+')'} style={{cursor:'pointer',color:colour}}
        onClick={()=>select(pin.ip)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' ')select(pin.ip)}}>
        <title>{title(pin.p)+' · '+pin.ip}</title>
        <circle r={chosen===pin.ip?18:11} fill="currentColor" opacity=".24"/>
        <circle r={chosen===pin.ip?7:5} fill="currentColor" stroke="var(--side)" strokeWidth={2}/>
        {chosen===pin.ip&&<circle r={12} fill="none" stroke="currentColor" strokeWidth={1.6}/>}
       </g>
     })}
    </g>
   </svg>
   <div className="mapControls"><button aria-label="Zoom in" disabled={view.k>=16} onClick={()=>zoom(Math.min(16,view.k*2))}><Plus/></button>
   <button aria-label="Zoom out" disabled={view.k<=1} onClick={()=>zoom(view.k/2)}><Minus/></button>
   <button aria-label="Reset map" onClick={()=>zoom(1)}><RotateCcw/></button></div>
   <div className="mapKey"><span><i/>Target</span>{data.paths.some(p=>p.side==='Reference')&&<span><i/>Reference</span>}<span><i/>Hop</span></div>
   {!pins.length&&<div className="mapEmpty">No public coordinates available</div>}
  </div>
  <div className="mapDetail">
   <small>{chosen===path.ip?path.side+' destination':path.hops.some(h=>h.ip===chosen)?'Hop '+path.hops.find(h=>h.ip===chosen)?.hop:'Selected address'}</small>
   <Position place={current}/>
   {current.edge&&<small>Possible Anycast · multiple locations may share this IP.</small>}
  </div>
 </div>
}

export function Verification({data,path}:{data:NetworkData,path:PathInfo}){
 const v=data.verification
 if(!v)return null
 const r=v.results[path.ip]
 const local=data.locations[path.ip]
 return <div className="routeCheck">
  <b>Online verification · RIPEstat</b> <small>{new Date(v.checked).toLocaleString()}</small>
  {!r?<p>Only public destination addresses are checked.</p>:<>
  <div className="routeFacts">
   <div><small>Origin network</small><b>{r.origins?.map(n=>'AS'+n).join(', ')||'Unknown'}</b>{r.prefix}</div>
   <div><small>Route authorization (RPKI)</small><b>{r.rpki||'Unavailable'}</b>{r.rpki==='valid'?'Origin authorized':r.rpki?.startsWith('invalid')?'Ask your ISP to check the origin':'No valid result confirmed'}</div>
   <div><small>Visible to RIPE monitors</small><b>{r.visibility||'Unavailable'}</b>Full routing table peers</div>
   <div><small>BGP updates</small><b>{r.announcements==null?'Unavailable':r.announcements+' announcements'}</b>{r.withdrawals!=null&&r.withdrawals+' withdrawals'}</div>
  </div>
  {r.start&&r.end&&<p>Routing activity window · {r.start.replace('T',' ')} to {r.end.replace('T',' ')} UTC</p>}
  <p>{r.country?'GeoLite estimate · '+[r.city,r.country].filter(Boolean).join(', ')+(local.country?(local.country===r.country?' · Country matches':' · Country differs'):''):'Second location unavailable'}{r.neighbours!=null?' · '+r.neighbours+' observed ASN neighbours':''}</p>
  {r.adjacent?.length?<p>Sample adjacent networks · {r.adjacent.map(a=>'AS'+a).join(', ')}. A neighbour may be a peer or transit network.</p>:null}
  {r.registry&&<p>Registry · {r.registry}{r.abuse?.length?' · Abuse reports only · '+r.abuse.join(', '):''}</p>}
  <small>Updates are observations from BGP monitors. A withdrawal alone does not prove an outage. Missing values mean the service returned no usable data.</small>
  </>}
 </div>
}

function RouteView({path,data,deep,chosen,select}:{chosen:string,select:(ip:string)=>void,path:PathInfo,data:NetworkData,deep:boolean}){

 const loc=data.locations
 const first=path.source?loc[path.source]:undefined
 return <>
 <RouteMap path={path} data={data} chosen={chosen} select={select}/>
 <p className="mapCaption">Estimated locations only. Dashed lines join consecutive mapped replies and do not show physical cables. Select a pin or hop to inspect it.</p>
 {path.hops.length?<><div className="routeFacts">
  <div><small>First public network · possible ISP</small><b>{first?.owner||'Unknown'}</b>{first?.asn?'AS'+first.asn:''}</div>
  <div><small>Next visible network</small><b>{path.next_asn?'AS'+path.next_asn:'Unknown'}</b>{path.next_asn?path.groups[1]?.owner+' · possible peer or upstream':'No adjacent ASN confirmed'}</div>
  <div><small>Estimated route scope</small><b>{path.scope}</b>{path.countries.join(' · ')}</div>
  <div><small>Estimated direct distance</small><b>{path.distance!=null?path.distance.toLocaleString()+' km':'Unknown'}</b>First public hop to destination</div>
 </div>
 <div className="routeFlow">{path.groups.map((g,i)=><div key={i}>
   {i>0&&<ChevronRight/>}<button onClick={()=>select(path.hops.find(h=>h.hop===g.first)!.ip!)}><b>AS{g.asn}</b><small>{g.first===g.last?'Hop '+g.first:'Hops '+g.first+'–'+g.last} · {g.median!=null?g.median+' ms':'No timing'}</small></button>
 </div>)}</div>
 <p>Each network shows the median of its visible hop round trips. These times overlap. The first visible network might be a VPN or transit provider.</p>
 {path.rise&&<p className="rise">{path.rise}</p>}
 {!path.reached&&<p>The trace did not confirm the destination. Some routers skip traceroute replies.</p>}
 <details className="routeDisclosure" open><summary>Hop details · {path.hops.length}</summary>
 <div className="scroll"><table><thead><tr>{['Hop','IP address','Network','Estimated location','Replies (ms)','Median','Change from prior hop','Range (max − min)'].map(s=><th key={s}>{s}</th>)}</tr></thead>
 <tbody>{path.hops.map(h=>{
    const p=h.ip?loc[h.ip]:undefined
    return <tr key={h.hop} className={h.ip===chosen?'pinActive':''} onClick={()=>h.ip&&select(h.ip)}>
     <td>{h.hop}</td><td>{h.ip?<button onClick={()=>select(h.ip!)}>{h.ip}</button>:'No reply'}</td>
     <td>{p?.asn?'AS'+p.asn:'—'}<small>{p?.owner}</small></td>
     <td><Flag p={p}/>{title(p)}</td><td>{h.samples.join(' / ')}</td><td>{h.median!=null?h.median+' ms':'—'}</td><td>{h.delta!=null?(h.delta>0?'+':'')+h.delta+' ms':'—'}</td><td>{h.spread!=null?h.spread+' ms':'—'}</td>
    </tr>
 })}</tbody></table></div>
 <p>* means no reply was recorded for that sample. Readings below 1 ms are excluded from exact medians.</p></details>
 </>:<p className="routeHint">{deep?'No hop measurements were saved for this address.':'Run Deep to see the network path, hop times and estimated distance.'}</p>}
 {path.final_ip&&path.final_ip!==path.ip&&<p>Last follow-up address · <button onClick={()=>select(path.final_ip!)}>{path.final_ip}</button> {network(loc[path.final_ip])}. The trace covers the original destination.</p>}
 <div className="previous"><b>Changes since the last check</b>
 {path.history?<><p>{new Date(path.history.time).toLocaleString()} · {path.history.previous_ip}</p>
 <p>{path.history.notes.join('. ')||'No change detected in comparable destination details.'}</p>
 {path.prior_route?<p>Previous visible route · {path.prior_route.sequence.map(n=>'AS'+n).join(' → ')} · {path.changes} changes across {path.comparisons} comparisons</p>:deep&&<p>No earlier complete trace to this same IP is available for comparison.</p>}
 </>:<p>No earlier saved network summary for this site, mode and IP version.</p>}</div>
 <Verification data={data} path={path}/>
 </>
}

export function Geography({data,deep,support,busy}:{data:NetworkData,deep:boolean,support:()=>void,busy:boolean}){
 const [chosen,select]=useState('')
 const [index,change]=useState(0)
 const path=data.paths[index]||data.paths[0]
 if(!path)return null
 return <section className="geoPanel">
  <div className="geoHeading"><h2><MapPinned/> Network path &amp; location</h2><button disabled={busy} className="outline" onClick={support}><Download/>ISP report</button></div>
  <p>Choose a destination to inspect its network and estimated location. An ASN identifies the network that announces an IP address.</p>
  <div className="destinationGrid">{data.paths.map((p,i)=>{
    const loc=data.locations[p.ip]
    return <button key={i} className={p.side==='Reference'?'refDest':''} aria-pressed={i===index} onClick={()=>{select('');change(i)}}>
      <small><i/>{p.side} · IPv{p.family}</small><b>{p.host}</b>
      <span>{network(loc)||p.ip}</span><span><Flag p={loc}/>{title(loc)}</span>
    </button>
  })}</div>
  {data.notes.length>0&&<div className="mapAdvice"><Info/><div>{data.notes.map(n=><p key={n}>{n}</p>)}</div></div>}
  <PathHealth path={path} data={data} inspect={(p,i)=>{
    const address=p.hops.find(h=>h.hop===i)?.ip
    if(address){change(data.paths.indexOf(p));select(address);requestAnimationFrame(()=>document.querySelector('.pathMapStart')?.scrollIntoView({block:'start'}))}
  }}/>
  <div className="pathMapStart"/>
  <RouteView chosen={chosen||path.ip} select={select} path={path} data={data} key={index} deep={deep}/>
  <details className="routeDisclosure"><summary><Globe2/> All recorded addresses · {Object.keys(data.locations).length}</summary>
    {Object.values(data.locations).map(p=><p key={p.ip}>{p.ip} · <Flag p={p}/>{title(p)} {network(p)}</p>)}
  </details>
  <p className="mapCaption">IP geolocation by DB-IP.com · City {data.city_date||'unavailable'} · ASN {data.asn_date||'unavailable'} · Natural Earth map{data.reconstructed?' · Older report mapped with the current local database':''}{data.verification?' · RIPEstat / MaxMind GeoLite':''}</p>
 </section>
}
