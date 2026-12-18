import {useState,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {Activity,LayoutDashboard,Radio,TableProperties,Route,History,FileChartColumn,Settings,Sun,Moon,ChevronRight,Monitor,PanelLeft,Play,Search,ArrowUpDown,X,Download,ArrowRight,CheckCircle2,TriangleAlert,Network,Globe,Square,Router,Server,Clock,SlidersHorizontal} from 'lucide-react'
import {services,all,initial,modes,download,type Run} from './data'
import {Metrics,Trend,Health} from './charts'
const pages=['Overview','Live diagnostics','Results','Network path','History','Reports']
const icons=[LayoutDashboard,Radio,TableProperties,Route,History,FileChartColumn]
const read=(key:string,defaultValue:any)=>{try{return JSON.parse(localStorage.getItem('np-'+key)??'null')??defaultValue}catch{return defaultValue}}
const save=(key:string,v:any)=>{try{localStorage.setItem('np-'+key,JSON.stringify(v))}catch{}}
function Logo({id}:{id:number}){
const icon=services[id][2]
return <svg width="20" height="20" viewBox="0 0 24 24" fill={id===6?'currentColor':'#'+icon.hex}><path d={icon.path}/></svg>}
function Badge({id}:{id:number}){
return services[id][4]?<span className="badge warn"><TriangleAlert/>Degraded</span>:<span className="badge good"><CheckCircle2/>Healthy</span>}
function App(){
const [page,setPage]=useState(0), [menu,toggleMenu]=useState(false)
const [light,setLight]=useState<boolean>(()=>read('light',false))
const [dense,setDense]=useState<boolean>(()=>read('dense',false))
const [modal,setModal]=useState(''), [id,pick]=useState(0)
const [filter,setFilter]=useState('All'),[query,setQuery]=useState(''),[sort,setSort]=useState(0)
const [mode,setMode]=useState(0),[target,setTarget]=useState(-1)
const [history,setHistory]=useState<Run[]>(()=>read('runs',[initial]))
const [view,setView]=useState<Run>(initial)
const [active,setActive]=useState<Run|null>(null)
const dialog=useRef<HTMLDialogElement>(null)
useEffect(()=>{save('light',light);save('dense',dense);save('runs',history)},[light,dense,history])
useEffect(()=>{if(modal) dialog.current?.showModal();else dialog.current?.close()},[modal])
function go(n:number){setPage(n);toggleMenu(false);setModal('');setQuery('');setSort(0);setFilter('All');if(n===2)setView(initial);window.scrollTo(0,0)}
function results(r:Run,f='All'){go(2);setFilter(f);setView(r)}
function finish(r:Run,stopped=false){
const done={...r,state:stopped?'Cancelled':'Complete'}
setActive(null);setHistory(h=>[done,...h].slice(0,30));results(done)}
useEffect(()=>{if(!active)return
const timer=setTimeout(()=>{
const next={...active,ids:[...active.ids,target<0?active.ids.length:target]}
if(next.ids.length===active.planned)finish(next);else setActive(next)
},[400,700,1100][mode])
return ()=>clearTimeout(timer)
},[active])
function start(){
if(active){go(1);return}
setActive({date:new Date().toLocaleString('en-GB'),mode:modes[mode],ids:[],planned:target<0?12:1,state:'Running'});go(1)}
const run=page===1&&active?active:page===2?view:initial
const visible=run.ids.filter(i=>{const s=services[i];return (filter==='All'||(s[4]?'Degraded':'Healthy')===filter)&&(s[0]+s[1]).toLowerCase().includes(query.toLowerCase())})
if(sort) visible.sort((i,j)=>{const col=[0,0,3,4,5][Math.abs(sort)];return Math.sign(sort)*(col===0?services[i][0].localeCompare(services[j][0]):Number(services[i][col])-Number(services[j][col]))})
const [name,host,,rtt,loss,ttfb]=services[id]
const showDetail=(n:number)=>{pick(n);setModal('Evidence')}
const theme=()=>setLight(!light)
return <div className={'shell '+(light?'light ':'')+(menu?'toggle ':'')+(dense?'dense':'')}>
{menu&&<button aria-label="Dismiss menu" className="shade" onClick={()=>toggleMenu(false)}/>}
<aside><div className="brand"><div><Activity size={25} strokeWidth={2.6}/></div>NetPulse</div>
<label>Workspace</label>
{pages.map((p,i)=>{const Icon=icons[i];return <button key={p} className={page===i?'selected':''} onClick={()=>go(i)}><Icon/>{p}{i===1&&active&&<i/>}</button>})}
<div className="bottom"><button onClick={()=>{setModal('Settings');toggleMenu(false)}}><Settings/>Settings</button>
<div className="station"><Monitor/><div><b>NOC-01</b><small>Windows · Sample</small></div></div></div></aside>
<main><header><button aria-label="Toggle navigation" onClick={()=>toggleMenu(!menu)}><PanelLeft/></button><span className="crumb">Workspace <ChevronRight/></span>{pages[page]}
<div className="grow"/><span className="demo">Sample data</span><button aria-label="Switch theme" onClick={theme}>{light?<Moon/>:<Sun/>}</button></header>
<article><div className="title"><div><h1>{page===0?'Network overview':pages[page]}</h1>
<p>{page===0?'Sample snapshot · '+initial.date+' IST':page===1?'Simulated checks only · No network traffic':page===2?view.mode+' · '+view.date+' · '+view.state:page===3?'Illustrative route · IPv4 · Documentation addresses':page===4?'Recent simulations saved on this device':'Download a local JSON report from a sample run'}</p></div>
{page===2?<button className="primary" onClick={()=>download(view)}><Download/>Export JSON</button>:page!==1&&<div className="runbar">{!active&&<select aria-label="Diagnostic mode" value={mode} onChange={e=>setMode(+e.target.value)}>{modes.map((m,i)=><option key={m} value={i}>{m}</option>)}</select>}<button className="primary" onClick={()=>active?go(1):setModal('Run diagnostics')}><Play fill="currentColor"/>{active?'View progress':'Run diagnostics'}</button></div>}</div>
{page===0&&<>
<div className="context"><span><Network/>Ethernet</span><span><Router/>192.168.1.1</span><span><Globe/>IPv4 + IPv6</span><span><Server/>DNS · Automatic</span><b><i/>Connected</b></div>
<Metrics/><div className="charts"><Trend/><Health filter={s=>results(initial,s)}/></div></>}
{page===1&&<section className="block"><h2>{active?'Checking sample services':'Configure a simulation'}</h2>
{active?<><p>{active.mode} · {active.ids.length} / {active.planned} services checked</p><progress value={active.ids.length} max={active.planned}/><button className="outline" onClick={()=>finish(active,true)}><Square/>Stop simulation</button></>:<><p>Choose a sample service or run the entire roster. Modes vary simulation speed only.</p><button className="primary" onClick={()=>setModal('Run diagnostics')}><Play/>Configure run</button></>}</section>}
{(page===0||page===2||page===1&&active)&&<section className="tableCard">
<div className="tableHead"><h2>Service status <small>{visible.length}</small></h2><div className="tools"><div className="input"><Search/><input placeholder="Search services" aria-label="Search services" value={query} onChange={e=>setQuery(e.target.value)}/></div>
<select value={filter} aria-label="Filter status" onChange={e=>setFilter(e.target.value)}>{['All','Healthy','Degraded','Failed','Inconclusive'].map(x=><option value={x} key={x}>{x==='All'?'All statuses':x}</option>)}</select></div></div>
<div className="scroll"><table><thead><tr>{['Service','Status','Latency','ICMP misses','TTFB',''].map((s,i)=><th key={i}>{i===1||i===5?s:<button onClick={()=>setSort(sort===(i||1)?-(i||1):(i||1))}>{s}<ArrowUpDown/></button>}</th>)}</tr></thead>
<tbody>{visible.map(i=>{const [n,h,,ms,l,t]=services[i];return <tr key={i} onClick={()=>showDetail(i)}><td><button className="service"><Logo id={i}/>{n}<small>{h}</small></button></td><td><Badge id={i}/></td><td>{ms} ms</td><td className={l?'loss':''}>{l.toFixed(1)}%</td><td>{t} ms</td><td><ChevronRight/></td></tr>})}</tbody></table></div>
{!visible.length&&<p className="empty">{page===1?'Waiting for first sample…':run.ids.length?'No matching services.':'No completed measurements.'}</p>}
</section>}
{page===3&&<section className="block"><div className="row between"><h2>Route to {name}</h2><select aria-label="Path service" value={id} onChange={e=>pick(+e.target.value)}>{services.map(([s],i)=><option key={s} value={i}>{s}</option>)}</select></div>
{['NOC-01','Local gateway','ISP edge','No response','Transit network',host].map((s,i)=><div className="hop" key={i}><b>{i+1}</b><div>{s}<small>{['192.168.1.10','192.168.1.1','192.0.2.4','Address unknown','198.51.100.18','203.0.113.'+(id+1)][i]}</small></div><span>{[0,1,4,'—',9,rtt][i]} {i===3?'':'ms'}</span></div>)}
<p>Hop 4 did not reply. Later hops responded, so this gap alone cannot identify a fault.</p><button className="outline" onClick={()=>showDetail(id)}>Inspect evidence <ArrowRight/></button></section>}
{page>3&&<section className="block"><h2>{page===4?'Run history':'Sample reports'}</h2>
{history.map((r,i)=><div className="record" key={i}><Clock/><div><b>{r.mode} · {r.state}</b><small>{r.date} · {r.ids.length}/{r.planned} services</small></div><div className="grow"/><button className="outline" onClick={()=>results(r)}>Open</button><button aria-label="Download JSON" onClick={()=>download(r)}><Download/></button></div>)}</section>}
<footer>NetPulse · Interactive prototype · All measurements are simulated</footer></article></main>
<dialog ref={dialog} onCancel={()=>setModal('')} onClick={e=>{if(e.target===dialog.current)setModal('')}}><div className="dialogBody"><div className="row between"><h2>{modal}</h2><button aria-label="Close" onClick={()=>setModal('')}><X/></button></div>
{modal==='Run diagnostics'?<><p>Replay simulated measurements. No external requests will be sent.</p><label>Mode</label><div className="segment">{modes.map((m,i)=><button key={m} className={mode===i?'chosen':''} onClick={()=>setMode(i)}>{m}</button>)}</div><label>Target</label><select value={target} onChange={e=>setTarget(+e.target.value)}><option value="-1">All 12 services</option>{services.map(([s],i)=><option key={s} value={i}>{s}</option>)}</select><p>DNS · ICMP · HTTPS · {['Fast','Normal','Slow'][mode]} replay</p><button className="primary" onClick={start}><Play/>Start simulation</button></>:modal==='Settings'?<><p>Workspace preferences for this device</p><button className="outline" onClick={theme}><Sun/>Use {light?'dark':'light'} theme</button><button className="outline" onClick={()=>setDense(!dense)}><SlidersHorizontal/>Use {dense?'standard':'compact'} spacing</button></>:<>
<div className="row detail"><Logo id={id}/><b>{name}</b><Badge id={id}/></div><p>{host} · Simulated evidence</p>
{[['Median latency',rtt+' ms'],['ICMP nonresponse',loss+'%'],['Time to first byte',ttfb+' ms'],['Main site','HTTPS 200']].map(([k,v])=><div key={k} className="fact"><span>{k}</span><b>{v}</b></div>)}
<h3>{loss?'Partial degradation':'Checks passed'}</h3><p>{id===0?'The homepage responded. Repeated requests to one sample delivery endpoint were slow. Playback was not measured.':loss?'Elevated latency and missed replies coincided with slower HTTPS responses. The cause remains uncertain.':'This sample shows successful requests and no missed ICMP replies. Other functions were not tested.'}</p>
{loss>0&&<p>Cause confidence · Low. Compare another address and a healthy reference before escalation.</p>}<button className="primary" onClick={()=>go(3)}><Route/>View network path</button></>}
</div></dialog></div>}
createRoot(document.getElementById('root')!).render(<App/>)


