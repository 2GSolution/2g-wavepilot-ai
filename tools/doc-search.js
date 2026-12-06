/* Full-text section search, shared by the documentation UI and checks. */
(function(root){
'use strict';
const aliases={تثبيت:'install',تنصيب:'install',اعداد:'setup',إعداد:'setup',ويندوز:'windows',ماك:'macos',لينكس:'linux',تسجيل:'record',صوت:'audio',هوائي:'antenna',اقمار:'satellite',أقمار:'satellite',بحث:'search'};
const normalize=value=>String(value).normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const canonical=value=>normalize(value).split(/\s+/).map(t=>aliases[t]||t).join(' ').replace(/\b(?:installing|installed|installation|installations)\b/g,'install').replace(/\b(?:recording|recordings|recorded)\b/g,'record').replace(/\b(?:settings|configure|configuration|configuring)\b/g,'setup').replace(/\b(?:reboot|reboots|restarting)\b/g,'restart').replace(/\bset up\b/g,'setup');
const stops=new Set(['how','do','i','to','the','a','an','on','with','my','for','and','of','in','is']);
function searchDocs(index,query){
 const phrase=canonical(query),terms=[...new Set(phrase.split(/\s+/).filter(Boolean))].filter(t=>!stops.has(t));
 if(!terms.length)return [];
 return index.map(row=>{
  const title=canonical(row.title),heading=canonical(row.heading),body=canonical(row.text),extra=canonical(row.keywords||'');
  const all=title+' '+heading+' '+body+' '+extra;
  if(!terms.every(term=>all.includes(term)))return null;
  let score=terms.reduce((n,t)=>n+(heading.includes(t)?12:0)+(title.includes(t)?7:0)+(body.includes(t)?2:0),0);
  if(heading.includes(phrase))score+=30;if(title.includes(phrase))score+=15;if(body.includes(phrase))score+=20;
  if(/[_=]/.test(query)&&row.text.toLowerCase().includes(query.toLowerCase().trim()))score+=100;
  const raw=row.text,lower=raw.toLowerCase();let at=lower.indexOf(query.toLowerCase().trim());
  if(at<0){const positions=terms.map(t=>lower.indexOf(t)).filter(n=>n>=0);at=positions.length?Math.min(...positions):0;}
  const start=Math.max(0,at-65),excerpt=(start?'…':'')+raw.slice(start,start+330)+(raw.length>start+330?'…':'');
  return {...row,score,excerpt};
 }).filter(Boolean).sort((a,b)=>b.score-a.score||a.title.localeCompare(b.title));
}
root.WavePilotDocSearch={searchDocs};
if(typeof module!=='undefined')module.exports={searchDocs};
})(typeof window==='undefined'?globalThis:window);
