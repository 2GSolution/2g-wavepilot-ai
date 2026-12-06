'use strict';
const ScoutResults={
 category(p){if(/METEOR|NOAA|METOP|FENGYUN|FY-\d|GOES|JPSS|SUOMI|ELEKTRO|HIMAWARI|INSAT/i.test(p.name||''))return 'weather';if(p.mode==='CW')return 'beacon';return ['NFM','WFM','AM','USB','LSB','DSB'].includes(p.mode)?'voice':'data';},
 page(rows,filters={},now=Date.now()){
  const query=(filters.query||'').trim().toLowerCase(),seen=new Set();
  const items=rows.map((record,index)=>({record,index})).filter(({record:p})=>{
   const key=[p.norad||p.name,p.starts_at,p.frequency,p.mode].join('|');if(seen.has(key))return false;seen.add(key);
   if(Date.parse(p.ends_at)<=now||Date.parse(p.starts_at)>now+Number(filters.hours||24)*3600000)return false;
   if(filters.category&&filters.category!=='all'&&this.category(p)!==filters.category)return false;
   if(filters.antenna&&filters.antenna!=='all'&&(p.antenna_match||'unknown')!==filters.antenna)return false;
   if(Number(p.max_elevation)<Number(filters.elevation||0))return false;
   return !query||[p.name,p.norad,p.frequency,(p.frequency/1e6).toFixed(6),p.mode,p.transmitter_mode,p.description].join(' ').toLowerCase().includes(query);
  }).sort((a,b)=>Date.parse(a.record.starts_at)-Date.parse(b.record.starts_at)||b.record.max_elevation-a.record.max_elevation);
  const size=[12,24,48].includes(Number(filters.size))?Number(filters.size):12,total=items.length,pages=Math.max(1,Math.ceil(total/size)),page=Math.max(1,Math.min(pages,Number(filters.page)||1));
  return {items:items.slice((page-1)*size,page*size),total,pages,page,size};
 },
 antenna(p){const mhz=Number(p.frequency)/1e6;return {mhz,legCm:7494.8/mhz,weather:mhz>=136&&mhz<=139,satellite:p.kind==='satellite'||!!p.starts_at,highBand:mhz>=1000,shortwave:mhz<30};}
};
