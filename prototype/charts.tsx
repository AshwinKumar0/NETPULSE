import {services} from './data'
import {useState} from 'react'
import {Activity,Globe2,Timer,RadioTower} from 'lucide-react'
const labels=['1h','6h','24h']
function series(seed:number,count:number){
return Array.from({length:count},(_,i)=>{
 const r=Math.sin(i*319.11+seed*0.32)*10000
 return Math.round(19+seed%5+3*Math.sin(i/4+seed)+7*(r-Math.floor(r))+
  (i%29===20?19:0)+(i%57===11?10:0)+(i>52&&i<61?9:0))
})
}
function line(y:number[],w:number,h:number,max:number){
return y.map((v,i)=>(i?'L':'M')+(i*w/(y.length-1)).toFixed(2)+','+(h-v*h/max).toFixed(2)).join(' ')
}
function median(col:3|5){
 const values=services.map(s=>s[col]).sort((a,b)=>a-b)
 return String((values[Math.floor((values.length-1)/2)]+values[Math.floor(values.length/2)])/2)
}
export function Metrics(){
return <div className="metrics">{[
 ['Median latency',median(3),'ms',Activity,'cyan'],
 ['ICMP nonresponse',(services.reduce((n,s)=>n+s[4],0)/services.length).toFixed(1),'%',RadioTower,'amber'],
 ['DNS lookup','12','ms',Globe2,'purple'],
 ['Median TTFB',median(5),'ms',Timer,'green']
].map(([name,val,unit,Icon,color],idx)=>{
const path=line(series(idx+1,31).map(x=>idx===1?Math.max(3,x-22):x-10),112,42,38)
return <section key={idx} className={'metric '+color}>
<div className="metricLabel"><Icon size={16}/>{String(name)}</div>
<div className="row between"><strong>{String(val)} <small>{String(unit)}</small></strong>
<svg className="spark" viewBox="0 0 112 44" aria-hidden><defs><linearGradient id={'spark'+idx} x2="0" y2="1"><stop stopColor="currentColor" stopOpacity=".38"/><stop offset="1" stopColor="currentColor" stopOpacity="0"/></linearGradient></defs>
<path d={path+'L112 44H0Z'} fill={'url(#spark'+idx+')'}/><path d={path} stroke="currentColor" strokeWidth="2" fill="none" strokeLinejoin="round"/></svg></div>
</section>
})}</div>}
export function Trend(){
const [range,setRange]=useState(0), [at,setAt]=useState<number|null>(null)
const [v4,v6]=[series(range+2,85),series(range+9,85).map((v,i)=>v+6+(i===57?22:0))]
const time=(i:number)=>{const m=(14*60+32+1440-Math.round([60,360,1440][range]*(84-i)/84))%1440;return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')}
return <section className="trend">
<div className="row between"><h2>Latency trend</h2><div className="segment">{labels.map((s,i)=><button key={s} className={range===i?'chosen':''} onClick={()=>setRange(i)}>{s}</button>)}</div></div>
<div className="legend"><span><i/>IPv4</span><span className="purple"><i/>IPv6</span><small>Reference probe · ms</small></div>
<div className="plot" onPointerMove={e=>{const b=e.currentTarget.getBoundingClientRect();setAt(Math.max(0,Math.min(84,Math.round((e.clientX-b.left)/b.width*84))))}} onPointerLeave={()=>setAt(null)}>
{[0,20,40,60,80].map(x=><div className="gridline" key={x} style={{bottom:x*1.25+'%'}}><label>{x}</label></div>)}
<svg viewBox="0 0 672 160" preserveAspectRatio="none" role="img" aria-label="Sample IPv4 and IPv6 latency over time">
{[v6,v4].map((s,i)=><g key={i} style={{color:i?'var(--cyan)':'var(--purple)'}}><defs><linearGradient id={'grad'+i} x2="0" y2="1"><stop stopColor="currentColor" stopOpacity=".4"/><stop offset="1" stopColor="currentColor" stopOpacity=".015"/></linearGradient></defs>
<path d={line(s,672,160,80)+'L672 160H0Z'} fill={'url(#grad'+i+')'}/><path d={line(s,672,160,80)} stroke="currentColor" strokeWidth="2" fill="none" vectorEffect="non-scaling-stroke" strokeLinejoin="round"/></g>)}
</svg>
{[0,14,28,42,56,70,84].map(i=><small className="tick" key={i} style={{left:i/84*100+'%'}}>{time(i)}</small>)}
{at!==null&&<div className="cursor" style={{left:at/84*100+'%'}}><div style={at>50?{right:6}:{left:6}}>{time(at)}<br/>IPv4 · {v4[at]} ms<br/>IPv6 · {v6[at]} ms</div></div>}
</div></section>}
export function Health({filter}:{filter:(s:string)=>void}){
return <section className="health"><h2>Service health</h2>
<div className="healthBody"><button className="ring" onClick={()=>filter('All')} aria-label="View all services"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="52" fill="none" pathLength="120" stroke="var(--green)" strokeWidth="10" strokeDasharray="98 22" transform="rotate(-89 60 60)"/><circle cx="60" cy="60" r="52" fill="none" pathLength="120" stroke="var(--amber)" strokeWidth="10" strokeDasharray="18 102" transform="rotate(211 60 60)"/></svg><b>12</b><small>Services</small></button>
<div className="counts">{['Healthy','Degraded','Failed','Inconclusive'].map((s,i)=><button key={s} onClick={()=>filter(s)}><i style={{background:'var(--'+['green','amber','red','muted'][i]+')'}}/>{s}<b>{[10,2,0,0][i]}</b></button>)}</div></div>
<button className="notice" onClick={()=>filter('Degraded')}>2 services degraded <span>View results →</span></button></section>}


