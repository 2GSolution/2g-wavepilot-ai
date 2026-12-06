const assert=require('node:assert/strict');
const fs=require('node:fs');
const {searchDocs}=require('../tools/doc-search.js');
const page=fs.readFileSync('site/getting-started.html','utf8');
const index=JSON.parse(page.match(/<script id="doc-search-index" type="application\/json">([\s\S]*?)<\/script>/)[1]);
assert.ok(index.length>80,'Index includes sections across all guides');
for(const query of ['Run a real workstation','installation','Raspberry Pi','Windows native installation','docker compose logs','first-run setup code','RTL_HOST','scheduled recording','OAuth','restore backup','how do I install on Raspberry Pi','تثبيت ويندوز']){
 const rows=searchDocs(index,query);
 assert.ok(rows.length,`No results for ${query}`);
 if(query==='Windows native installation')assert.ok(rows[0].url.includes('install-native.html#windows-native-installation'));
 if(query==='Raspberry Pi')assert.ok(rows.some(row=>row.url.startsWith('install-linux.html')));
}
assert.equal(searchDocs(index,'nothing-matches-this-unique-phrase').length,0);
assert.equal(searchDocs(index,'   ').length,0);
assert.ok(searchDocs(index,'RTL_HOST')[0].text.includes('RTL_HOST'),'Exact command identifiers rank before generic word matches');
for(const row of index){
 const [file,anchor]=row.url.split('#');
 const html=fs.readFileSync('site/'+file,'utf8');
 if(anchor)assert.ok(html.includes(`id="${anchor}"`),`Missing destination ${row.url}`);
}
assert.ok(page.indexOf('Installation — start here')<page.indexOf('Try the demo'));
for(const name of ['site.css','site.js','doc-search.js'])assert.ok(page.includes(name+'?v='),'Content fingerprint missing for '+name);
assert.ok(page.indexOf('id="search-results"')>page.indexOf('<main'),'Search results belong in main column');
console.log(`Documentation search: ${index.length} sections; device, command, legacy heading, empty and deep-link checks passed.`);
