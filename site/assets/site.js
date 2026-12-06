 'use strict';
const localPreview=document.getElementById('local-preview');
if(localPreview&&['localhost','127.0.0.1','::1'].includes(location.hostname))localPreview.hidden=false;
const search=document.getElementById('doc-search');
if(search){
 const index=JSON.parse(document.getElementById('doc-search-index').textContent),results=document.getElementById('search-results'),matches=document.getElementById('search-matches'),status=document.getElementById('search-status'),content=document.getElementById('doc-content'),clear=document.getElementById('search-clear');
 const highlight=(node,text,query)=>{
  const terms=[...new Set(query.trim().split(/\s+/).filter(Boolean))].sort((a,b)=>b.length-a.length);
  const lower=text.toLowerCase();let at=0;
  while(at<text.length){let pos=-1,term='';for(const word of terms){const next=lower.indexOf(word.toLowerCase(),at);if(next>=0&&(pos<0||next<pos)){pos=next;term=word;}}
   if(pos<0){node.append(document.createTextNode(text.slice(at)));break;}
   node.append(document.createTextNode(text.slice(at,pos)));const mark=document.createElement('mark');mark.textContent=text.slice(pos,pos+term.length);node.append(mark);at=pos+term.length;
  }
 };
 function render(){
  const query=search.value.trim(),wasHidden=results.hidden;results.hidden=!query;content.hidden=!!query;matches.replaceChildren();
  if(!query)return;
  const rows=WavePilotDocSearch.searchDocs(index,query),guides=new Set(rows.map(row=>row.title)).size;
  status.textContent=rows.length?`${rows.length} matching sections in ${guides} guides for “${query}”. Searching all ${new Set(index.map(row=>row.title)).size} guides.`:`No matches for “${query}”. Try fewer words or a topic such as installation, USB, recording or OAuth.`;
  for(const row of rows){
   const item=document.createElement('article');item.className='search-result';
   const title=document.createElement('h2'),link=document.createElement('a');link.href=row.url;highlight(link,row.heading,query);title.append(link);
   const guide=document.createElement('small');guide.textContent=row.title;
   const excerpt=document.createElement('p');highlight(excerpt,row.excerpt,query);
   const action=document.createElement('a');action.className='search-open';action.href=row.url;action.textContent='Open this section →';
   item.append(guide,title,excerpt,action);matches.append(item);
  }
  if(wasHidden)results.scrollIntoView({block:'start'});
 }
 function reset(){search.value='';render();search.focus();}
 search.addEventListener('input',render);clear.addEventListener('click',reset);
 search.addEventListener('keydown',event=>{if(event.key==='Escape')reset();if(event.key==='Enter'){const first=matches.querySelector('h2 a');if(first){event.preventDefault();first.click();}}});
}

const supportCopy=document.getElementById('support-copy');
if(supportCopy){
 supportCopy.addEventListener('click',async()=>{
  const address=document.getElementById('support-address'),status=document.getElementById('support-copy-status');
  try{await navigator.clipboard.writeText(address.value);status.textContent='Address copied — use USDT on TRON (TRC20).';supportCopy.textContent='Copied ✓';}
  catch{address.focus();address.select();status.textContent='Copy unavailable. The address is selected; copy it manually.';}
 });
}
