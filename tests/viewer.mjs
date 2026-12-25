// Browser acceptance and performance gate. No packages, network services or model calls.
import {spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import fs from 'node:fs';import path from 'node:path';import http from 'node:http';
import {fileURLToPath,pathToFileURL} from 'node:url';
const root=path.resolve(fileURLToPath(new URL('../',import.meta.url)));
fs.mkdirSync(path.join(root,'cache'),{recursive:true});
const tmp=fs.mkdtempSync(path.join(root,'cache/chrome-test-'));
const B=JSON.parse(fs.readFileSync(path.join(root,'tests/uat-budgets.json'))),wait=ms=>new Promise(r=>setTimeout(r,ms));
const auditOnly=process.argv.includes('--audit-only');
const standaloneHash=()=>createHash('sha256').update(fs.readFileSync(path.join(root,'viewer/index.html'))).digest('hex');
const report={edition:'2026-11-15',standalone_sha256:standaloneHash(),passed:false,profiles:{},checks:[],errors:[]};
// UAT_PROFILES=desktop,phone runs only those viewports ('-' for none); UAT_REST=0 skips the journeys after them
// (reliability, coverage, telecom); UAT_REPORT moves the report. tests/uat-parallel.mjs uses these to run
// independent parts in separate Chrome processes. With none set, this is the full serial run.
const ONLY=process.env.UAT_PROFILES?.split(','),REST=process.env.UAT_REST!=='0',REPORT=process.env.UAT_REPORT||path.join(root,'output/uat.json');
const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://localhost'),f=path.resolve(root,'.'+decodeURIComponent(u.pathname));if(!f.startsWith(root+path.sep)||!fs.existsSync(f)||!fs.statSync(f).isFile()){res.writeHead(404);res.end();return}res.setHeader('Content-Type',({'.html':'text/html','.js':'text/javascript','.css':'text/css'})[path.extname(f)]||'application/octet-stream');fs.createReadStream(f).pipe(res)});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port+'/viewer/';
const chromium=process.env.CHROME_PATH||['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/chromium','/usr/bin/google-chrome'].find(fs.existsSync);
if(!chromium){server.close();throw Error('Chrome/Chromium required; set CHROME_PATH.')}
const proc=spawn(chromium,['--headless','--disable-gpu','--no-first-run','--disable-extensions','--disable-background-networking','--remote-debugging-port=0','--user-data-dir='+tmp,'about:blank'],{stdio:['ignore','ignore','pipe']});
let browserLog='',spawnError='';proc.stderr.on('data',b=>{browserLog=(browserLog+b).slice(-8192)});proc.on('error',e=>{spawnError=e.message});
let ws,profile='startup',active,cost,navStamp,external=0;
function assert(cond,msg){if(!cond)throw Error(profile+': '+msg);report.checks.push(profile+': '+msg)}
try{
 let port;for(let i=0;i<400&&!port;i++){if(spawnError||proc.exitCode!==null)throw Error('Chrome exited before its debugger was ready: '+spawnError+'; exit='+proc.exitCode+'; '+browserLog);try{port=Number(fs.readFileSync(path.join(tmp,'DevToolsActivePort'),'utf8').split('\n')[0])}catch{}await wait(60)}if(!port)throw Error('Chrome debugger was not ready within 24 seconds: '+browserLog);
 const tab=(await(await fetch('http://127.0.0.1:'+port+'/json/list')).json()).find(t=>t.type==='page');ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((ok,no)=>{const t=setTimeout(()=>no(Error('Chrome debugger connection timed out')),12000);ws.onopen=()=>{clearTimeout(t);ok()};ws.onerror=()=>{clearTimeout(t);no(Error('Chrome debugger connection failed'))}});
 let id=0;const pending=new Map();function c(method,params={}){return new Promise((ok,no)=>{const key=++id;const timer=setTimeout(()=>{pending.delete(key);no(Error(profile+': Chrome did not answer '+method+' within 30 seconds'))},30000);pending.set(key,[v=>{clearTimeout(timer);ok(v)},e=>{clearTimeout(timer);no(e)}]);ws.send(JSON.stringify({id:key,method,params}))})}
 ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const [ok,no]=pending.get(m.id);pending.delete(m.id);m.error?no(Error(m.error.message)):ok(m.result);return}
 if(m.method==='Runtime.exceptionThrown')report.errors.push(m.params.exceptionDetails.exception?.description||m.params.exceptionDetails.text);
 if(m.method==='Network.requestWillBeSent'&&/^https?:/.test(m.params.request.url)&&!m.params.request.url.startsWith(base.split('/viewer/')[0]+'/'))external++;
 };
 const ev=async expression=>{const r=await c('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||expression);return r.result.value};
 const until=async expr=>{for(let i=0;i<120;i++){if(await ev(expr))return;await wait(25)}throw Error(profile+': timed out '+expr)};
 const q=JSON.stringify,sel=s=>'document.querySelector('+q(s)+')';
 await c('Runtime.enable');await c('Network.enable');await c('Network.setCacheDisabled',{cacheDisabled:true});await c('Page.enable');
 const raf=()=>ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))');
 const shot=async name=>{if(!process.env.ATLAS_ALL_SCREENSHOTS&&!/^(home|botetourt|evidence|map-insets|telecom-|features-)/.test(name))return;await raf();const {data}=await c('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(root,'uat-screenshots',profile+'-'+name+'.png'),Buffer.from(data,'base64'))};
 async function navigate(url){await c('Page.navigate',{url});await until("document.readyState==='complete' && !!document.querySelector('.rowcard')");await raf()}
 async function startTask(name){navStamp=await ev('performance.timeOrigin');active=name;cost={actions:0,swipes:0,navigations:0}}
 async function finish(){if(await ev('performance.timeOrigin')!==navStamp)cost.navigations++;const b=B.journeys[active];for(const k in cost)assert(cost[k]<=b[k],active+' '+k+' '+cost[k]+' <= '+b[k]);report.profiles[profile].journeys[active]={...cost}}
 async function xy(s,top=false){const info=async()=>ev('(()=>{const x='+sel(s)+';if(!x)return null;const r=x.getBoundingClientRect();return [r.x+r.width/2,r.y+'+(top?'Math.min(9,r.height/2)':'r.height/2')+',innerHeight,r.width,r.height]})()');let a=await info();if(!a||!a[3]||!a[4])throw Error('Missing visible '+s);
 for(let i=0;i<20&&(a[1]<0||a[1]>=a[2]);i++){const step=Math.sign(a[1])*a[2]*.75;await ev('scrollBy(0,'+step+')');cost.swipes++;a=await info()}assert(a[1]>=0&&a[1]<a[2],s+' in viewport');return a}
 async function click(s){const [x,y]=await xy(s);assert(await ev('(()=>{const t=document.elementFromPoint('+x+','+y+');return '+sel(s)+'.contains(t)})()'),s+' unobscured');await c('Input.dispatchMouseEvent',{type:'mousePressed',x,y,button:'left',clickCount:1});await c('Input.dispatchMouseEvent',{type:'mouseReleased',x,y,button:'left',clickCount:1});cost.actions++}
 async function select(s,value){await xy(s);assert(await ev('Array.from('+sel(s)+'.options).some(o=>o.value==='+q(value)+')'),s+' offers '+value);await ev(sel(s)+'.value='+q(value)+';'+sel(s)+'.dispatchEvent(new Event("change",{bubbles:true}))');cost.actions+=2}
 async function type(s,value){await click(s);await c('Input.insertText',{text:value});cost.actions++}
 if(!auditOnly){
 for(const [name,width,height] of [['desktop',1320,900],['tablet',768,900],['phone',390,844],['small-phone',360,740]].filter(([n])=>!ONLY||ONLY.includes(n))){
 console.log('Browser profile: '+name);profile=name;const result=report.profiles[profile]={journeys:{}};await c('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<651});
 const start=performance.now();await navigate(base+'index.html');result.coldReadyMs=Math.round(performance.now()-start);
 const assets=await ev("performance.getEntriesByType('resource').map(x=>[x.name,x.decodedBodySize])");result.coldAssetBytes=assets.reduce((n,a)=>n+a[1],0)+await ev("performance.getEntriesByType('navigation')[0].decodedBodySize");
 const rowTotal=Object.values(await ev('H.totals')).reduce((n,v)=>n+v,0)+await ev('(window.TELECOM.provisions||[]).length+(window.TELECOM.instruments||[]).length+(window.TELECOM.events||[]).length'),scale=B.portableScale;const requirementTotal=await ev('window.ATLAS.rules.length+(window.TELECOM.provisions||[]).length');result.portableByteBudget=Math.min(scale.hardCapBytes,B.max.coldAssetBytes+Math.max(0,rowTotal-scale.baselineRows)*scale.bytesPerAdditionalRow+Math.max(0,requirementTotal-scale.baselineRequirements)*scale.bytesPerAdditionalRequirement);
 assert(result.coldReadyMs<=B.max.coldReadyMs&&result.coldAssetBytes<=result.portableByteBudget,'cold-load budgets');assert(!assets.some(([u])=>/\.(js|css)(?:$|[?])/.test(u)),'no separate script or stylesheet requests');
 assert(await ev("mapOnly===false && $('state').value==='' && $('map').querySelectorAll('path').length>=48&&$('overview').textContent.includes('across '+new Set(A.rules.filter(ok).map(r=>r.state)).size+' states')"),'All-state overview with categories');
 assert(await ev("norm('Elk Grove Village village','IL')===norm('Elk Grove Village','IL') && norm('Salt Lake City','UT')==='salt lake city' && norm('Elk Grove township','IL')!==norm('Elk Grove Village','IL')"),'map names preserve City and Village in real place names');await startTask('firstRule');await xy('.rowcard .strip',true);await finish();await shot('home');await click('.facets button');assert(await ev("visible.length>0 && visible.every(r=>r.category===facet)"),'topic chip filters the cards');await click('.facets button[aria-pressed=true]');

 await startTask('botetourtFinding');await select('#jur','51023');await xy('.rowcard h3',true);assert(await ev("document.querySelector('.rowcard h3').textContent.startsWith('Permitted use: data center') && document.querySelector('.rowcard .where').textContent==='Botetourt County, VA · Board of Supervisors' && document.querySelector('.rowcard .strip').textContent.split(' ').length<=24 && !document.querySelector('.rowcard details').open"),'Botetourt title, jurisdiction and office, and one sentence on a collapsed card');assert(await ev("[...document.querySelectorAll('.rowcard')].every(c=>c.querySelector('h3').textContent.length>8 && /^.+ · .{6,}$/.test(c.querySelector('.where').textContent) && c.querySelector('summary').textContent==='Details' && !c.querySelector('details').open && c.querySelector('h3').getBoundingClientRect().bottom<=c.querySelector('.where').getBoundingClientRect().top+2 && !/Decision:|Issued by|Standard set by|Adopted by|Acting body|Agency:|Review:|not reported|reviewed against|Evidence/.test([...c.querySelectorAll('.where,.strip,summary,dt')].map(e=>e.textContent).join(' ')))"),'every card shows title then jurisdiction and office without expanding, labelled Details, with no role labels');await finish();await shot('botetourt');
 await startTask('primarySource');await ev("window.sourceSeen='';document.querySelector('.cardhead a').addEventListener('click',e=>{window.sourceSeen=e.currentTarget.href;e.preventDefault()},{once:true})");await click('.cardhead a');assert(await ev("sourceSeen.startsWith('https://www.botetourtva.gov/')"),'direct official citation target');cost.navigations++;await finish();
 await startTask('evidence');await click('.rowcard summary');await xy('.rowcard blockquote',true);assert(await ev("document.querySelector('.rowcard details').open && [...document.querySelectorAll('.rowcard .recbody dt')].map(e=>e.textContent).join('|').startsWith('Source document|Where in the source|Quote|Source capture') && document.querySelector('.rowcard .recbody').textContent.includes('HTTP response') && !/Locator|Scope|Authority|Card sentence|SHA|Title and issuer/.test(document.querySelector('.recbody').textContent)"),'Details list the source, where in it, and the quote in plain words');await finish();await shot('evidence');
 await startTask('localPermitHistory');const timer=performance.now();await click('#context button');await until("!!document.querySelector('.history-card')");result.localHistoryMs=Math.round(performance.now()-timer);assert(result.localHistoryMs<=B.max.stateHistoryMs,'local history latency');await xy('.history-card h3',true);assert(await ev("visible.every(r=>r.locality==='Botetourt County') && visible.length>=2 && /2026/.test(document.querySelector('.history-card').textContent) && /^Botetourt County, VA · .{6,}$/.test(document.querySelector('.history-card .where').textContent) && document.querySelector('.history-card summary').textContent==='Details' && document.querySelector('.history-card h3').textContent===historyTitle(visible[0])"),'county permits in place with date and status');await finish();await shot('permits');
 await click('.history-card summary');await until("document.querySelector('.history-card .recbody')?.dataset.loaded==='yes'");await shot('permit-detail');await click('.history-card summary');
 await click('#filterButton');const yearValue=await ev("Array.from($('year').options).find(o=>o.value==='2026')?.value");await select('#year',yearValue);assert(await ev("visible.every(r=>(r.date||r.month||'').startsWith('2026'))"),'year filter respects date precision');await click('#filterButton');await select('#year','');
 await select('#jur','51107');await startTask('findCase');await type('#query','LEGI-2023-0048');await until("visible.some(r=>r.date==='2024-04-10')");await xy('.history-card h3',true);await finish();
 await click('#reset');await click('#showRecords');await click('#filterButton');assert(await ev("$('more').matches(':popover-open')"),'filters visible');await select('#pathway','permitted use');assert(await ev("!$('more').matches(':popover-open') && visible.every(r=>r.pathways.some(p=>p.path==='permitted use'))"),'filter applies and dismisses overlay');await click('#reset');await click('#filterButton');await select('#since','2026');assert(await ev("visible.length>0 && visible.every(r=>[r.adopted,r.effective].some(d=>(d||'')>='2026-01-01'))"),'since filter keeps only rules adopted or effective in or after the year');await click('#reset');assert(await ev("$('since').value===''"),'reset clears the since filter');
 await select('#state','VA');if(width<651){await startTask('mobileMapSelection');await click('#showMap');await shot('map');await ev("window.mapChose=false;document.querySelector('[data-id=\"51107\"]').addEventListener('click',()=>window.mapChose=true,{once:true})")}
 else await startTask('desktopHover');
 const point=await ev(`(()=>{const e=document.querySelector('[data-id="51107"]'),r=e.getBoundingClientRect();for(let y=r.top;y<r.bottom;y++)for(let x=r.left;x<r.right;x++)if(document.elementFromPoint(x,y)===e)return [x,y];return null})()`);assert(!!point,'Loudoun shape reachable');const [x,y]=point;await c('Input.dispatchMouseEvent',{type:'mouseMoved',x,y});await until("!$('tip').hidden && ['Ordinance rules','Active permits','Historical permits','Status not reported'].every(s=>$('tip').textContent.includes(s)) && $('tip').textContent.includes('Loudoun')");await shot('hover');
 if(width<651){await c('Input.dispatchMouseEvent',{type:'mousePressed',x,y,button:'left',clickCount:1});await c('Input.dispatchMouseEvent',{type:'mouseReleased',x,y,button:'left',clickCount:1});cost.actions++;assert(await ev("mapChose && !mapOnly && $('jur').value==='51107'"),'map to local records in one selection')}await finish();
 if(width>=651){await ev("document.querySelector('[data-id=\"51023\"]').focus()");await until("$('tip').textContent.includes('Botetourt')");await c('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter'});assert(await ev("$('jur').value==='51023'"),'keyboard map selection')}
 await click('#reset');await click('#historyLink');await until("!!document.querySelector('.history-card')");
 assert(await ev("$('overview').textContent.includes('across '+Object.keys(H.totals).length+' states') && document.querySelectorAll('.facets button').length>=2"),'history overview covers all participating states and shows topics');
 assert(await ev("(()=>{const bs=()=>[...document.querySelectorAll('.scopes button')],b=bs().find(x=>x.textContent.startsWith('Land use records')),n=+b.textContent.replace(/\\D/g,'');b.click();const ok=n>0&&+$('totals').textContent.replace(/\\D/g,'')===n&&location.hash.includes('scope=dc')&&!!document.querySelector('#list .tag');bs()[0].click();return ok&&!location.hash.includes('scope=')})()"),'history view splits land-use cases from other history records');
 for(const st of Object.keys(await ev('H.areas')).filter(x=>x!=='VA')){await startTask('switchStateHistory');await select('#state',st);await until("!!document.querySelector('.history-card') && visible.every(r=>r.state==="+q(st)+")");await xy('.history-card h3',true);await finish();await shot('permits-'+st)}
 const capturedStates=new Set();for(const [state,id,name,host] of JSON.parse(fs.readFileSync(path.join(root,'data/history/pipeline/uat_cases.json'),'utf8'))){
  await navigate(base+'index.html');await startTask(name);await click('#historyLink');await select('#state',state);await type('#query',id);await until("!!document.querySelector('.history-card') && visible.every(r=>r.record_no==="+q(id)+")");await xy('.history-card .history-date',true);
  assert(await ev("[...document.querySelectorAll('.history-card a')].some(a=>new URL(a.href).hostname==="+q(host)+")"),'specific '+state+' primary record link');await finish();if(!capturedStates.has(state)){await shot('case-'+state);capturedStates.add(state)}
 }
 await click('#showRecords');const t=performance.now();await type('#query','unlikely 🧭 <record>');await until("!!document.querySelector('.empty')");result.filterMs=Math.round(performance.now()-t);assert(result.filterMs<=B.max.filterMs,'search feedback budget');assert(await ev("document.documentElement.scrollWidth-innerWidth")<=B.max.overflowPixels,'no horizontal overflow');
 }
 if(REST){
 // The serial run reaches these journeys still in the small-phone viewport; a split run restores it.
 if(profile!=='small-phone'){profile='small-phone';report.profiles[profile]??={journeys:{}};cost={actions:0,swipes:0,navigations:0};await c('Emulation.setDeviceMetricsOverride',{width:360,height:740,deviceScaleFactor:1,mobile:true})}
 await navigate(base+'index.html#state=NV&view=permits&q=NVNV106360814');await until("visible.length===2 && !!document.querySelector('.case-timeline summary')");await click('.history-card summary');await click('.case-timeline summary');await until("document.querySelectorAll('.case-timeline[open] li').length===2");assert(await ev("document.querySelector('.case-timeline[open] ol').textContent.includes('Stay granted') && document.querySelector('.case-timeline[open] a').href.startsWith('https://')"),'one action opens stayed federal land case with both dated sources');
 await navigate(base+'index.html#view=permits&issuer=federal');await until("visible.length>0 && visible.every(r=>r.federal_issuer)");assert(await ev("!$('federalGuide').hidden && $('federalOnly').getAttribute('aria-pressed')==='true' && visible.some(r=>r.dataset.includes('Corps')) && !visible.some(r=>r.dataset==='State-issued water permits reported to EPA')"),'federal filter shows its issuers and excludes state-delegated records');
 await click('#federalInstruments');await until("visible.length>0 && visible.every(r=>r.permit_representative&&r.federal_issuer)");assert(await ev("countsFor('').permits===visible.length && document.querySelector('#mapkey').textContent.includes('Distinct permits')"),'all federal instruments reconcile in one action');
 await ev("selectMetric('historical')");await until("visible.length>0 && visible.every(r=>r.permit_bucket==='historical'&&r.permit_representative)");assert(await ev("Number(document.querySelector('[data-metric=historical] b').textContent.replaceAll(',',''))===visible.length"),'federal map reconciles to federal instruments');
 await click('#federalOnly');await until("!federalOnly && visible.some(r=>!r.federal_issuer)");assert(await ev("!location.hash.includes('issuer=federal')"),'one action restores all authorities');
 profile='reliability';cost={actions:0,swipes:0,navigations:0};await navigate(base+'index.html');const isolated=path.join(tmp,'standalone.html');fs.copyFileSync(path.join(root,'viewer/index.html'),isolated);
 await navigate(pathToFileURL(isolated).href+'#state=VA&id=51023&view=permits');await until("visible.length>=2&&visible.every(r=>r.locality==='Botetourt County')");await click('.history-card summary');await until("document.querySelector('.history-card .recbody')?.dataset.loaded==='yes'");assert(await ev("performance.getEntriesByType('resource').filter(r=>/\.(js|css)(?:$|[?])/.test(r.name)).length===0"),'Botetourt permits and details open with no neighboring files');
 await click('#filterButton');const reg=await ev("document.querySelector('#register option:nth-child(2)').value");await select('#register',reg);assert(await ev("visible.length>0 && visible.every(r=>r.dataset==="+q(reg)+")"),'source-register filter');
 await navigate(base+'index.html');await ev("$('historyLink').click();$('showRecords').click()");await raf();assert(await ev("mode==='rules' && !document.querySelector('.history-card')"),'late history response cannot replace ordinances');
 await navigate(pathToFileURL(path.join(root,'viewer/history.html')).href+'?area=Loudoun%20County');await until("!!document.querySelector('.history-card')");assert(await ev("location.protocol==='file:' && $('jur').value==='51107'"),'old history link and offline data');
 await click('#showRecords');await select('#jur','51023');await ev("window.csvText='';URL.createObjectURL=b=>{b.text().then(t=>window.csvText=t);return 'blob:test'};HTMLAnchorElement.prototype.click=()=>{}");await click('#export');await until("csvText.includes('va-botetourt-ram')");assert(!await ev("csvText.includes('va-lou-grade')"),'CSV honors filters');await click('#reset');await ev("$('national').click()");assert(await ev("new Set(visible.map(r=>r.state)).size===new Set(A.rules.filter(ok).map(r=>r.state)).size && visible.some(r=>r.state==='VA') && $('map').querySelectorAll('path').length>=48"),'national scope');
 await ev("choose('VA','');mobileMap(true)");for(const bucket of ['active','historical']){await ev("selectMetric("+q(bucket)+")");await until("visible.length>0 && visible.every(r=>r.permit_representative && r.permit_bucket==="+q(bucket)+")");assert(await ev("String(visible.length)===document.querySelector('[data-metric="+bucket+"] b').textContent.replaceAll(',','')"),bucket+' map matches distinct permit cards');assert(await ev("document.querySelectorAll('.mapnumber').length>0"),'permit numbers drawn on map')};await ev("setMode('rules')");
 await ev("choose('VA','51001')");assert(await ev("visible.length===0 && $('context').textContent.length>0"),'empty selection preserves search coverage');await ev("choose('VA','51107');$('stateRules').click()");assert(await ev("visible.some(r=>r.level==='state')"),'overlapping statewide context');await ev("let old=visible.length;$('held').click();window.gained=visible.length>old");assert(await ev('gained'),'unverified records opt-in');await ev("$('rulePages').lastElementChild.click()");assert(await ev('rulePage===1'),'pagination');

 // Identity: the four Fairfax fixtures, title and issuer without expanding, search by title and by issuer.
 await ev("choose('');setMode('rules')");
 assert(await ev("(()=>{const t=x=>card(A.rules.find(r=>r.id===x)).innerText.replace(/\\s+/g,' ');const a=t('va-fx-commercial-gfa'),b=t('va-fx-industrial-gfa'),n=t('va-fx-noise'),s=t('va-fx-setback');return a.startsWith('Special exception: data center building over 40,000 sq ft in C-3 or C-4SourceFairfax County, VA · Board of SupervisorsThe 40,000 sq ft limit applies to gross floor area per building.')&&b.includes('80,000 sq ft in I-2, I-3 or I-4')&&n.includes('Fairfax County, VA · Zoning Administrator or designee')&&n.includes('Nonresidential Use Permit')&&s.startsWith('Residential setbacks')&&!s.includes('permit:')})()"),'Fairfax cards name the approval, jurisdiction and deciding office');
 await ev("$('query').value='Zoning Administrator or designee';update()");assert(await ev("visible.length>=1 && visible.every(r=>r.id==='va-fx-noise')"),'rule search finds the card by its issuer');
 await ev("$('query').value='special exception data center building over 40,000';update()");assert(await ev("visible.some(r=>r.id==='va-fx-commercial-gfa')"),'rule search finds the card by its official title');
 await ev("$('query').value='';setMode('permits');choose('CA','');$('query').value='Silver Creek Backup Generating Facility';update()");await until("visible.length>0&&visible.every(r=>r.title.includes('Silver Creek'))");assert(await ev("document.querySelector('.history-card h3').textContent.includes('Silver Creek')"),'history search finds an official document title');
 await ev("$('query').value='California Energy Commission';update()");await until("visible.filter(r=>r.issuer==='California Energy Commission').length>=32");assert(await ev("visible.filter(r=>r.issuer==='California Energy Commission').length===32 && [...document.querySelectorAll('.history-card .where')].some(e=>/^.+, CA · California Energy Commission$/.test(e.textContent))"),'history search finds records by issuer and the card shows it after the jurisdiction');
 await ev("$('query').value='B2011476';update()");
 await ev("$('query').value='';choose('');setMode('rules')");
 // Map insets: every state and territory is drawn on the national map and behaves like any other state.
 await ev("choose('');setMode('rules');mobileMap(true)");
 for(const metricMode of ['rules','permits']){
  await ev(metricMode==='permits'?"setMode('permits');mobileMap(true)":"setMode('rules');mobileMap(true)");await raf();
  for(const code of ['AK','HI','PR','VI','GU','MP','AS']){
   const gid=await ev("G.state.find(f=>f[0]==="+q(code)+")[1]"),selector='#map [data-id="'+gid+'"]';
   assert(await ev("(()=>{const e=document.querySelector("+q(selector)+");if(!e)return false;const r=e.getBoundingClientRect(),m=document.getElementById('map').getBoundingClientRect();return r.width>=6&&r.height>=6&&r.left>=m.left-1&&r.right<=m.right+1&&r.top>=m.top-1&&r.bottom<=m.bottom+1&&e.getAttribute('role')==='button'&&e.getAttribute('aria-label').includes(sn.get("+q(code)+"))})()"),code+' inset is drawn inside the map and is a button ('+metricMode+')');
   const [x,y]=await xy(selector);await c('Input.dispatchMouseEvent',{type:'mouseMoved',x,y});
   await until("!$('tip').hidden && $('tip').textContent.includes(sn.get("+q(code)+"))");
   assert(await ev("$('tip').textContent.includes("+q(metricMode==='permits'?'Active permits':'Ordinance rules')+")"),code+' inset tooltip shows its counts ('+metricMode+')');
   assert(await ev("(()=>{const e=document.querySelector("+q(selector)+");return e.classList.contains('countbin'+(countsFor("+q(code)+")[mapMetric]?(countsFor("+q(code)+")[mapMetric]<10?1:countsFor("+q(code)+")[mapMetric]<100?2:3):0))})()"),code+' inset uses the same color scale');
   if(metricMode==='rules'){await ev(sel(selector)+".focus()");await c('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter'});assert(await ev("$('state').value==="+q(code)),code+' inset selects by keyboard');await ev("choose('');mobileMap(true)");await raf();
    const [x2,y2]=await xy(selector);await c('Input.dispatchMouseEvent',{type:'mousePressed',x:x2,y:y2,button:'left',clickCount:1});await c('Input.dispatchMouseEvent',{type:'mouseReleased',x:x2,y:y2,button:'left',clickCount:1});assert(await ev("$('state').value==="+q(code)),code+' inset selects by click');await ev("choose('');mobileMap(true)");await raf()}
  }
 }
 await shot('map-insets');assert(await ev("document.documentElement.scrollWidth<=innerWidth+1 && !document.querySelector('#outlying button')"),'no horizontal overflow with insets; old chips removed');
 await ev("choose('');setMode('rules')");
 for (const url of [base+'coverage.html',pathToFileURL(path.join(root,'viewer/coverage.html')).href]){
  await c('Page.navigate',{url});await until("document.readyState==='complete' && document.querySelector('#rows tr') && document.querySelector('#st')");
  assert(await ev("document.querySelectorAll('#rows tr').length===56"),'national directory covers states, DC and five inhabited territories');
  await ev("sel.value='GU';sel.onchange();q.value='Tamuning';search()");await until("root.textContent.includes('Tamuning')");
  assert(await ev("root.querySelector('a').href.startsWith('https://') && found.every(([s,r])=>s==='GU')"),'Guam search finds cited local geography');
  await ev("sel.value='Tribal governments';q.value='';search()");assert(await ev("found.length>500 && found.every(([s,r])=>r[1]==='Tribal government')"),'sovereign government roster separate from geographic areas');
  await ev("sel.value='US Minor Outlying Islands';q.value='';search()");
  assert(await ev("found.length===9 && new Set(found.map(([s,r])=>r[2])).size===9 && found.filter(([s,r])=>r[4].startsWith('https://www.fws.gov/locations/')).length===8 && found.filter(([s,r])=>r[4].startsWith('https://www.govinfo.gov/')).length===1"),'all nine outlying islands link to reviewed primary sources');
  assert(await ev("found.find(([s,r])=>r[2]==='UM-Johnston')[1][3].includes('Air Force') && found.find(([s,r])=>r[2]==='UM-Wake')[1][3].includes('2025') && found.every(([s,r])=>r[3].includes('Exhaustive research and independent review pending'))"),'outlying notes retain overlapping authority, edition and review limits');
 }
 // Separate technology, source dates, authority, CSV parity and printable maps.
 profile='telecom';
 for(const width of [1320,768,390,360]){
  await c('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:false});
  await navigate(base+'index.html#state=VA&view=telecom&q=949%3A61269');
  assert(await ev("mode==='telecom' && visible.some(r=>r.id==='va-vdot-98688') && !visible.some(r=>r.technology==='data_center')"),'dedicated telecom deep link '+width);
  assert(await ev("document.querySelector('.telecom-card').textContent.includes('ROW authority in the source') && document.querySelector('.telecom-card').textContent.includes('Authority basis') && document.querySelector('.telecom-card').textContent.includes('Agency completion date')"),'telecom authority and dates retain source roles '+width);
  assert(await ev("T.coverage_summary.virginia.numerator===10 && T.coverage_summary.virginia.denominator===323 && T.coverage_summary.virginia.percent===3.1 && $('coverageNote').textContent.includes('10/323') && $('coverageNote').textContent.includes('3/4 (75%)') && document.querySelector('.telecom-card').textContent.includes('Virginia Department of Transportation')"),'telecom scope and coverage '+width);assert(await ev("telecomRoadNote('51013').includes('maintains its own roads') && telecomRoadNote('51107').includes('inferred') && telecomRoadNote('5144984').includes('Leesburg') && telecomRoadNote('')===''"),'road maintenance note for a selected Virginia locality '+width);await ev("selectMap('VA','')");await until("mode==='telecom' && $('state').value==='VA'");assert(await ev("document.querySelectorAll('#map .road-locality_maintained').length>=38 && document.querySelectorAll('#map .road-county_maintained').length===2 && document.querySelectorAll('#map .review-verified').length>=1 && $('unknownCount').textContent.includes('Dashed outline')"),'Virginia telecom map outlines street-maintaining localities '+width);await ev("selectMap('','')");
  await ev("$('query').value='';$('telecomKind').value='instrument';update()");
  assert(await ev("visible.length===T.instruments.length && countsFor('VA').tc_instruments===visible.length"),'instrument map and cards reconcile '+width);
  await ev("choose('VA','51059')");
  assert(await ev("visible.length===6 && visible.filter(r=>r.instrument_type==='land_use_permit').length===4 && visible.some(r=>r.instrument_type==='easement_authorization')"),'Fairfax VDOT work and county easement stay distinct '+width);
  await ev("$('coverageDetails').open=true;$('geosearch').value='Fairfax';geoList()");
  assert(await ev("$('geolist').querySelector('button') && $('geolist').textContent.includes('instruments / applications') && $('countExplanation').textContent.includes('Applications and easement votes are not issued permits')"),'telecom directory uses its own counting units '+width);
  await ev("$('telecomKind').value='event';update()");
  assert(await ev("visible.length>0 && visible.every(r=>r.row_kind==='event') && $('geolist').querySelector('button')"),'telecom filtering works while directory remains open '+width);
  await ev("$('coverageDetails').open=false;$('telecomKind').value='instrument';update()");
  await ev("window.csvText='';URL.createObjectURL=b=>{b.text().then(t=>window.csvText=t);return 'blob:test'};HTMLAnchorElement.prototype.click=()=>{}");await click('#export');await until("csvText.includes('va-fairfax-newington-easement')");
  assert(await ev("csvText.includes('authority_geoid') && csvText.includes('source_sha256') && !csvText.includes('va-vdot-98688')"),'filtered telecom export preserves authority and source '+width);
  assert(await ev("document.documentElement.scrollWidth<=innerWidth+1 && getComputedStyle($('telecomFilters')).display!=='none'"),'telecom filter visible and no overflow '+width);
  if(width===1320||width===360)await shot('telecom-'+width);
  await ev("selectMetric('tc_events');choose('VA','51059');mobileMap(true)");
  assert(await ev("getComputedStyle($('printMap')).display!=='none'"),'print action is visible in map mode '+width);
  await c('Emulation.setEmulatedMedia',{media:'print'});
  assert(await ev("getComputedStyle(document.querySelector('aside')).display!=='none' && getComputedStyle(document.querySelector('.ledger')).display==='none' && $('maptitle').textContent.includes('Fairfax') && $('mapkey').textContent.includes('Dated actions')"),'print includes selected map and metric '+width);
  if(width===1320){const pdf=await c('Page.printToPDF',{landscape:true,printBackground:true,preferCSSPageSize:true});const b=Buffer.from(pdf.data,'base64');assert(b.subarray(0,4).toString()==='%PDF'&&b.length>5000,'map PDF generates');fs.writeFileSync(path.join(root,'output/map-sample.pdf'),b)}
  await c('Emulation.setEmulatedMedia',{media:''});
 }
 await navigate(base+'index.html#state=VA&view=telecom&telecom_scope=data_center_specific');
 assert(await ev("$('telecomScope').value==='data_center_specific' && visible.length>0 && visible.every(r=>r.scope_class==='data_center_specific' && r.publication_status!=='held') && location.hash.includes('telecom_scope=data_center_specific')"),'telecom category deep link applies on first load and excludes held proffers');
 await ev("location.hash='state=VA&view=telecom'");await until("$('telecomScope').value===''");
 assert(await ev("!location.hash.includes('telecom_scope') && new Set(visible.map(r=>r.scope_class)).size===2"),'removing telecom category from the URL restores all categories without a reload');
 await ev("location.hash='state=VA&view=telecom&telecom_scope=general'");await until("$('telecomScope').value==='general'");
 await ev("location.hash='state=VA&view=telecom&telecom_scope=invalid'");await until("$('telecomScope').value===''");
 assert(await ev("!location.hash.includes('telecom_scope') && visible.some(r=>r.scope_class==='data_center_specific')"),'invalid telecom category clears a previously active category');
 await ev("setMode('rules');scope='general';update();selectMetric('permits')");await until("mode==='permits' && visible.length>0");
 assert(await ev("scope==='' && !location.hash.includes('scope=') && visible.every(r=>r.permit_representative)"),'map metric switches clear scope between rules and history');
 await ev("scope='general';update();selectMetric('active')");
 assert(await ev("scope==='general'"),'history metric changes preserve scope within the same collection');
 await ev("scope='dc';selectMetric('rules')");
 assert(await ev("mode==='rules' && scope==='' && !location.hash.includes('scope=') && visible.some(r=>r.scope_class==='general')"),'switching from history metrics to rules clears the history workflow scope');
 await ev("setMode('permits');choose('VA')");await until("visible.some(r=>r.review_class===1) && visible.some(r=>r.review_class===0)");
 await ev("window.csvText='';URL.createObjectURL=b=>{b.text().then(t=>window.csvText=t);return 'blob:test'};HTMLAnchorElement.prototype.click=()=>{};$('export').click()");await until("csvText.length>0");
 const historyCsv=await ev('csvText'),historyRows=[];let csvRow=[],csvCell='',inQuotes=false;
 for(let i=0;i<historyCsv.length;i++){const ch=historyCsv[i];if(ch==='"'){if(inQuotes&&historyCsv[i+1]==='"'){csvCell+='"';i++}else inQuotes=!inQuotes}else if(ch===','&&!inQuotes){csvRow.push(csvCell);csvCell=''}else if((ch==='\r'||ch==='\n')&&!inQuotes){if(ch==='\r'&&historyCsv[i+1]==='\n')i++;csvRow.push(csvCell);historyRows.push(csvRow);csvRow=[];csvCell=''}else csvCell+=ch}
 if(csvCell||csvRow.length){csvRow.push(csvCell);historyRows.push(csvRow)}
 const classColumn=historyRows[0].indexOf('review_class'),exportedClasses=new Set(historyRows.slice(1).map(row=>row[classColumn]));
 assert(classColumn>=0 && historyRows.length-1===await ev('visible.length') && exportedClasses.size===2 && exportedClasses.has('land_use') && exportedClasses.has('other'),'filtered history CSV uses the same workflow labels as the bulk dataset');
 await ev("setMode('telecom')");
 await ev("$('telecomScope').value='';$('telecomKind').value='requirement';choose('');update()");
 assert(await ev("visible.length===532 && visible.every(r=>r.publication_status==='published') && !visible.some(r=>r.record_type==='rezoning_proffer'||r.document_status==='filed_proposal')"),'published telecom requirements exclude held proposals');
 await ev("choose('VA','51107')");
 assert(await ev("visible.length===7 && visible.every(r=>r.jurisdiction_type==='county' && r.applies_to.toLowerCase().includes('cable'))"),'Loudoun cable requirements retain county authority and limited provider class');
 await ev("choose('VA','5144984')");
 assert(await ev("visible.length===1 && visible[0].record_type==='charter' && $('coverageNote').textContent.includes('permit process remains blocked')"),'Leesburg charter power does not complete blocked permit-process review');
 await ev("$('telecomKind').value='event';choose('VA','51107')");
 assert(await ev("visible.some(r=>r.description && r.work_description && r.description!==r.work_description) && visible.every(r=>r.description===T.events.find(e=>e.id===r.id).description)"),'telecom events preserve actual step description separately from work description');
 await ev("$('telecomKind').value='instrument';choose('')");
 assert(await ev("(()=>{const n=T.instruments.length;T.locations.push({instrument_id:'va-vdot-98688',state:'VA',geoid:'51059',locality:'Fairfax County'});try{return telecomRows('instrument').length===n && telecomScope(telecomRows('instrument'),'VA','51059').some(r=>r.id==='va-vdot-98688') && telecomScope(telecomRows('instrument'),'VA','51107').some(r=>r.id==='va-vdot-98688')}finally{T.locations.pop()}})()"),'multi-locality instrument appears in each view and counts once nationally');
 await navigate(pathToFileURL(isolated).href+'#state=VA&view=telecom&q=949%3A61269');
 assert(await ev("visible.some(r=>r.id==='va-vdot-98688') && performance.getEntriesByType('resource').filter(r=>/\\.(js|css)$/.test(r.name)).length===0"),'isolated offline telecom fixture');
 await ev("$('reset').click()");assert(await ev("mode==='telecom' && mapMetric==='tc_rules' && $('telecomKind').value===''"),'reset preserves telecom collection and restores its metric');
 await c('Emulation.setDeviceMetricsOverride',{width:1320,height:900,deviceScaleFactor:1,mobile:false});
 await navigate(base+'index.html');
 assert(await ev("mode==='rules' && !visible.some(r=>r.technology==='fiber_telecom')"),'return to data-center collection preserves isolation');
 }
 }
 if(REST||auditOnly){
 profile='moratoria';
 for(const width of [1320,768,390,360]){
  await c('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<651});
  await c('Page.navigate',{url:base.replace('/viewer/','/_site/')+'moratoria.html'});
  await until("document.readyState==='complete' && !!document.querySelector('.moratorium-table')");
  assert(await ev("document.documentElement.scrollWidth")<=width+1,'moratoria stays within viewport '+width);
  assert(await ev("document.querySelector('.moratorium-table').getAttribute('aria-label')==='Moratorium timeline' && document.querySelector('.moratorium-table').tabIndex===0"),'timeline scroll region is named and focusable '+width);
  await ev("document.querySelector('.moratorium-table').focus()");
  if(await ev("document.querySelector('.moratorium-table').scrollWidth>document.querySelector('.moratorium-table').clientWidth")){
   await c('Input.dispatchKeyEvent',{type:'keyDown',key:'ArrowRight',code:'ArrowRight',windowsVirtualKeyCode:39});
   await c('Input.dispatchKeyEvent',{type:'keyUp',key:'ArrowRight',code:'ArrowRight',windowsVirtualKeyCode:39});
   await until("document.querySelector('.moratorium-table').scrollLeft>0");
   assert(true,'keyboard scroll reaches overflowing timeline columns '+width);
  }
  const rule=await ev("document.querySelector('a[href^=\"records.html#\"]').getAttribute('href').split('#')[1]");
  await ev("document.querySelector('a[href^=\"records.html#\"]').click()");
  await until("document.readyState==='complete' && location.pathname.endsWith('/records.html') && !!document.getElementById(location.hash.slice(1))");
  assert(await ev('location.hash')==='#'+rule,'recent adopted rule opens matching record '+width);
  await ev("document.querySelector('nav a[href=\"moratoria.html\"]').click()");
  await until("document.readyState==='complete' && !!document.querySelector('.moratorium-table')");
  assert(true,'moratoria navigation returns after opening adopted rule '+width);
 }
 profile='accuracy';
 for(const width of [1320,768,390,360]){
  await c('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<651});
  for(const prefix of [base,base.replace('/viewer/','/_site/')]){
   await c('Page.navigate',{url:prefix+'accuracy.html'});
   await until("document.readyState==='complete' && document.querySelector('h1')?.textContent==='Accuracy and independent review'");
   assert(await ev("document.body.textContent.includes('National accuracy and completeness are unknown') && document.body.textContent.includes('Independent review progress')"),'accuracy page states review progress and national limits '+width);
   assert(await ev("document.querySelectorAll('table').length===2 && document.querySelectorAll('table')[1].querySelectorAll('tbody tr').length===42"),'accuracy sample strata are visible '+width);
   assert(await ev("document.documentElement.scrollWidth<=innerWidth+1"),'accuracy page has no document overflow '+width);
  }
 }
 profile='explorer';
 for(const width of [1320,390,360]){
  await c('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<651});
  await c('Page.navigate',{url:base+'explorer.html#technology=data_center&state=VA'});
  await until("document.readyState==='complete' && document.querySelector('#count')?.textContent.includes('Virginia')");
  assert(await ev("document.querySelector('#state').options.length===57 && document.querySelectorAll('#areas button').length===56"),'feature explorer includes all 56 areas '+width);
  assert(await ev("filtered.length>0 && filtered.every(r=>r.state==='VA'&&r.technology==='data_center') && document.querySelector('#research').textContent.includes('Exhaustive review remains open')"),'feature explorer deep link and research status '+width);
  if(width===1320||width===360)await shot('features-'+width);
  await ev("document.querySelector('#feature').value=featureKey(filtered[0].feature);document.querySelector('#feature').dispatchEvent(new Event('input',{bubbles:true}))");
  assert(await ev("filtered.length>0 && filtered.every(r=>featureKey(r.feature)===document.querySelector('#feature').value)"),'feature filter groups vocabulary variants without dropping conditions '+width);
  await ev("document.querySelector('#feature').value='';document.querySelector('#feature').dispatchEvent(new Event('input',{bubbles:true}))");
  await ev("window.exportText='';URL.createObjectURL=b=>{b.text().then(t=>window.exportText=t);return 'blob:explorer-test'};HTMLAnchorElement.prototype.click=()=>{};document.querySelector('#export').click()");
  await until("exportText.includes('source_sha256')");
  assert(await ev("exportText.startsWith('\"technology\",\"state\"') && exportText.includes(filtered[0].rule_id) && !exportText.includes('\"fiber_telecom\"')"),'feature CSV preserves the selected collection and source identity '+width);
  await ev("document.querySelector('#state').value='MP';document.querySelector('#state').dispatchEvent(new Event('input',{bubbles:true}))");
  assert(await ev("document.querySelector('#research').textContent.includes('bounded discovery reviewed; no verified event series') && document.querySelector('#map').getAttribute('href').includes('state=MP')"),'territory gap and map handoff remain explicit '+width);
  await ev("document.querySelector('#search').value='<script>missing';document.querySelector('#search').dispatchEvent(new Event('input',{bubbles:true}))");
  assert(await ev("filtered.length===0 && document.querySelector('#rows').textContent.includes('not a no-rule finding')"),'feature search handles empty results safely '+width);
  assert(await ev("document.documentElement.scrollWidth<=innerWidth+1"),'feature explorer no document overflow '+width);
 }
 }
 assert(report.errors.length===0,'no uncaught browser errors');assert(external<=B.max.unexpectedExternalRequests,'no external startup dependencies');assert(standaloneHash()===report.standalone_sha256,'standalone bytes unchanged during browser validation');report.passed=true;console.log(auditOnly?'Audit and explorer checks passed: '+report.checks.length+' assertions.':'UAT passed: '+report.checks.length+' assertions across '+Object.keys(report.profiles).length+' viewports'+(REST?', HTTP and file://.':'.'));
}catch(e){report.errors.push(String(e));console.error(e);process.exitCode=1}
finally{fs.writeFileSync(auditOnly?path.join(root,'output/audit-browser.json'):REPORT,JSON.stringify(report,null,2)+'\n');ws?.close();proc.kill('SIGTERM');proc.stderr?.destroy();server.closeAllConnections();server.close();await wait(400);fs.rmSync(tmp,{recursive:true,force:true,maxRetries:5,retryDelay:150})}
