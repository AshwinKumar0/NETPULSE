import {siYoutube,siNetflix,siCloudflare,siGoogle,siWhatsapp,siZoom,siGithub,siSpotify,siDiscord,siTelegram,siInstagram,siFacebook} from 'simple-icons'
export const services=[
 ['YouTube','youtube.com',siYoutube,86,2.4,412],
 ['Google','google.com',siGoogle,14,0,104],
 ['Cloudflare','cloudflare.com',siCloudflare,12,0,88],
 ['Netflix','netflix.com',siNetflix,24,0,132],
 ['WhatsApp','whatsapp.com',siWhatsapp,32,0,159],
 ['Zoom','zoom.us',siZoom,72,1.2,360],
 ['GitHub','github.com',siGithub,37,0,183],
 ['Spotify','spotify.com',siSpotify,26,0,174],
 ['Discord','discord.com',siDiscord,31,0,186],
 ['Telegram','telegram.org',siTelegram,28,0,121],
 ['Instagram','instagram.com',siInstagram,21,0,122],
 ['Facebook','facebook.com',siFacebook,19,0,110]
] as const
export const modes=['Quick','Standard','Deep']
export type Run={date:string,mode:string,ids:number[],state:string,planned:number}
export const all=services.map((_,i)=>i)
export const initial:Run={date:'16 Dec 2026, 14:32',mode:'Standard',ids:all,state:'Complete',planned:12}
export function report(run:Run){
return {simulation:true,probe:'NOC-01',...run,results:run.ids.map(i=>{
 const [service,host,,rtt,loss,ttfb]=services[i]
 return {service,host,rtt_ms:rtt,icmp_nonresponse_percent:loss,ttfb_ms:ttfb,status:loss?'Degraded':'Healthy'}
})}}
export function download(run:Run){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(report(run),null,2)],{type:'application/json'}))
 a.download='NetPulse-sample-'+run.date.replace(/[^0-9a-z]+/gi,'-')+'.json';a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
