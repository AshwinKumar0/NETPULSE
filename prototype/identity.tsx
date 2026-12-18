import {Globe2,ShieldCheck,Info} from 'lucide-react'
import type {Report,Observation} from './live'

export type Certificate={subject:string,issuer:string,start:string,end:string,state:string,days:number,chain_count:number,sha256:string,threshold:number}
export type TLSData={certificate?:Certificate|null,tls_verified?:boolean|null,reason?:string,hostname?:string,tls_us?:number}
export type RecordData={aliases?:string[],values?:string[],authenticated?:boolean,authoritative?:boolean,signed?:boolean,zone?:string,primary?:string,negative_ttl?:number,transport?:string,version_name?:string,cipher?:string,sha256?:string,alpn?:string,verify_message?:string}
const kind:Record<string,string>={A:'IPv4 addresses',AAAA:'IPv6 addresses',SOA:'Zone information',NS:'Name servers',CAA:'Certificate policy',HTTPS:'Service options'}
const ms=(us?:number|null)=>us==null?'—':(us/1000).toFixed(2)+' ms'
const day=(s:string)=>s.slice(0,10)
function dnsMessage(row:Observation){
 const d=row.detail
 if(!d.rcode)return d.reason==='dns_timeout'?'Timed out':d.reason?.replaceAll('_',' ')||'Unavailable'
 if(d.rcode==='NODATA')return 'No '+d.record_type+' records'
 return ({NXDOMAIN:'Name does not exist',SERVFAIL:'Resolver failed',REFUSED:'Query refused',NOERROR:'Answered'} as Record<string,string>)[d.rcode]||d.rcode
}

function DNS({report}:{report:Report}){
 const rows=report.observation.filter(o=>o.method==='dns_record')
 const direct=rows.filter(o=>['A','AAAA'].includes(o.detail.record_type||'')&&!['DoT','DoH'].includes(o.detail.transport||''))
 const system=report.observation.find(o=>o.method==='dns_retry')||report.observation.find(o=>o.method==='dns')
 const ips=system?.detail.answers||[]
 const replies=direct.filter(o=>o.detail.answers?.length)
 const names=new Set(direct.map(o=>o.detail.resolver))
 const missing=direct.some(o=>!['NOERROR','NODATA'].includes(o.detail.rcode||''))
 const differs=replies.some(o=>o.detail.answers!.some(ip=>!ips.includes(ip)))
 const protectedRows=rows.filter(o=>o.detail.transport==='DoT'||o.detail.transport==='DoH')
 const ad=direct.filter(o=>o.detail.authenticated)
 const head=ips.length?'Windows found the site address':'Windows did not return an address'
 const guidance=!rows.length?'Standard and Deep compare Windows with your configured DNS servers.':
 !ips.length?(replies.length?'A configured resolver found addresses. Check Windows DNS settings, VPN policy and cache.':'Check the spelling and connection, then repeat the lookup.'):
 !direct.length?'Direct resolver checks were unavailable.':missing?'Some direct queries failed. Windows still returned addresses. Check the resolver details below.':
 !replies.length?'The configured resolvers returned no usable addresses. Windows may be using cached answers.':
 differs?'Address lists differ. CDNs and caches can return different working addresses. Compare HTTPS results before changing DNS.':
 'Windows and the configured resolvers returned compatible addresses.'
 return <section className="identityPanel">
  <h2><Globe2/>DNS comparison</h2>
  <div className="identityLead"><b>{head}</b><p>{guidance}</p></div>
  <div className="identityFacts">{['A','AAAA'].map(t=>{
   const list=ips.filter(a=>a.includes(':')===(t==='AAAA'))
   return <div key={t}><small>{kind[t]}</small><b>{list.length||'None returned'}</b><small>{list[0]||'No address to test'}</small></div>
  })}<div><small>Windows lookup</small><b>{ms(system?.duration_us)}</b><small>{direct.length?names.size+' direct resolver'+(names.size===1?'':'s'):'System only'}</small></div>
  <div><small>DNSSEC · resolver report</small><b>{direct.length?ad.length?ad.length+' of '+direct.length+' confirmed':'Not confirmed':'Not checked'}</b><small>Address queries only</small></div></div>
  {!!rows.length&&<details><summary>DNS records and resolver timings · {rows.length}</summary>
    <p>TTL is the remaining cache time in seconds. An absent record type can be normal. DNSSEC reflects the resolver’s AD flag. An unset flag alone does not mean validation failed.</p>
    {report.mode==='deep'&&<p>{protectedRows.length?'Encrypted lookups · '+protectedRows.filter(o=>o.detail.rcode).length+' of '+protectedRows.length+' replied over HTTPS or TLS.':'No supported encrypted resolver was detected in the configured list.'}</p>}
    <div className="scroll"><table><thead><tr>{['Resolver','Record','Result','Time','TTL','Evidence'].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>
    {rows.slice().sort((a,b)=>((a.detail.resolver||'')+(a.detail.transport||'')).localeCompare((b.detail.resolver||'')+(b.detail.transport||''))).map(o=>{
      const d=o.detail
      return <tr key={o.id}><td>{d.resolver||'—'}<small>{d.transport}</small></td><td>{d.record_type}<small>{kind[d.record_type||'']}</small></td>
      <td>{dnsMessage(o)}<small>{d.rcode} {d.authenticated?'· AD':''} {d.signed?'· RRSIG':''} {d.authoritative?'· AA':''}</small></td>
      <td>{ms(o.duration_us)}</td><td>{d.ttl??(d.negative_ttl!=null?d.negative_ttl+' (negative)':'—')}</td>
      <td>{d.aliases?.map((n,i)=><small key={i}>Alias → {n}</small>)}{(d.values||d.answers)?.map((v,i)=><div key={i}>{v}</div>)}{d.primary&&<small>Zone {d.zone} · Primary {d.primary}</small>}</td></tr>
    })}</tbody></table></div>
  </details>}
 </section>
}

function CertRow({d,label,ip,extra}:{d:TLSData,label:string,ip?:string|null,extra?:Observation}){
 const c=d.certificate
 const verified=d.tls_verified===true
 const failed=d.tls_verified===false||d.reason==='certificate_validation'
 const headline=failed?'Certificate rejected':verified?'Certificate accepted':d.reason==='tls_negotiation'?'TLS negotiation failed':'Trust not confirmed'
 const alert=failed||c&&c.state!=='In date'||extra?.detail.verify_message
 const secondary=extra?.detail
 return <div className="certRow">
   <div><small>{label} · {ip||'No address'}</small><b>{d.hostname}</b></div>
   <div><small>Windows HTTPS check</small><b className={failed?'idWarn':verified?'idGood':''}>{headline}</b><small>Handshake · {ms(d.tls_us)}</small></div>
   <div><small>Valid until · UTC</small><b className={c&&c.state!=='In date'?'idWarn':''}>{c?day(c.end):'Unavailable'}</b><small>{c?['Expired','Not yet valid'].includes(c.state)?c.state:c.days+' full days left at check time':'No dates recorded'}</small></div>
   <details><summary>Issuer and certificate details</summary>
    <dl><dt>Issuer</dt><dd>{c?.issuer||'Unavailable'}</dd><dt>Subject</dt><dd>{c?.subject||'Unavailable'}</dd>
    <dt>Hostname and trust</dt><dd>{verified?'Accepted for '+d.hostname:failed?'Validation failed':'Unconfirmed'}</dd>
    {c&&<><dt>Validity · UTC</dt><dd>{c.start} to {c.end}</dd><dt>Certificates reported</dt><dd>{c.chain_count}</dd><dt>SHA-256 fingerprint</dt><dd>{c.sha256}</dd></>}
    {extra&&<><dt>Separate TLS check</dt><dd>{secondary?.version_name||secondary?.verify_message||secondary?.reason||'Unavailable'} · {secondary?.cipher||'Cipher unavailable'} {secondary?.alpn}</dd>
    {secondary?.sha256&&c&&<><dt>Certificate comparison</dt><dd>{secondary.sha256===c.sha256?'Same certificate':'Different certificates observed. Sites can rotate certificates between connections.'}</dd></>}</>}
    </dl></details>
   {alert&&<p className="idWarn"><Info/> {failed?'Check the PC clock and hostname. Ask the site owner to verify the certificate chain.':c?.state==='Expires soon'?'Renewal due within '+c.threshold+' days. Confirm renewal with the site owner.':secondary?.verify_message||'Check the PC clock and validity dates.'}</p>}
 </div>
}

export function Identity({report,certificatesOnly}:{report:Report,certificatesOnly?:boolean}){
 const web=report.observation.filter(o=>['https','https_retry','reference_https'].includes(o.method)&&o.remote_ip)
 return <>{!certificatesOnly&&<DNS report={report}/>}
 <section className="identityPanel"><h2><ShieldCheck/>TLS certificates</h2>
 <p>Windows verifies the site name and trust chain during HTTPS. Renewal warnings start 30 days before expiry. Deep also checks the protocol and cipher on a separate connection.</p>
 {!web.length&&<p>No HTTPS endpoint was available for certificate checks.</p>}
 {web.map(o=>{
    const ref=o.method==='reference_https'
    const extra=report.observation.find(t=>t.method===(ref?'reference_tls':'tls')&&t.remote_ip===o.remote_ip)
    return <div key={o.id}><CertRow d={o.detail} label={(ref?'Reference':o.method==='https_retry'?'Target retry':'Target')+' · IPv'+o.family} ip={o.remote_ip} extra={extra}/>
    {o.detail.follow_up?.steps.map((s,i)=><CertRow key={i} d={s} label={(ref?'Reference':'Target')+' follow-up '+(i+1)} ip={s.ip}/>)}</div>
 })}
 </section></>
}
