// Run the browser UAT as independent Chrome processes, one per viewport plus one for the journeys after them
// (reliability, coverage, telecom), and merge their reports into output/uat.json in serial order.
// Same assertions and budgets as `node tests/viewer.mjs`, which stays the serial reference (`make uat-serial`).
// UAT_JOBS caps how many run at once (default: five, fewer on small machines, since every part asserts latency
// budgets and contended CPUs would fail them without a real regression). `make uat-serial` is the reference run.
import {spawn} from 'node:child_process';import os from 'node:os';
import fs from 'node:fs';import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.resolve(fileURLToPath(new URL('../',import.meta.url)));
const VIEWPORTS=['desktop','tablet','phone','small-phone'];
const parts=[...VIEWPORTS.map(v=>({name:v,env:{UAT_PROFILES:v,UAT_REST:'0'}})),{name:'rest',env:{UAT_PROFILES:'-',UAT_REST:'1'}}];
fs.mkdirSync(path.join(root,'cache'),{recursive:true});
const dir=fs.mkdtempSync(path.join(root,'cache/uat-parts-'));
const jobs=Math.max(1,Number(process.env.UAT_JOBS)||Math.min(parts.length,Math.floor(os.availableParallelism()/2)));
const started=Date.now();
function run(part){
 const report=path.join(dir,part.name+'.json');
 return new Promise(done=>{
  const child=spawn(process.execPath,[path.join(root,'tests/viewer.mjs')],{cwd:root,env:{...process.env,...part.env,UAT_REPORT:report},stdio:['ignore','pipe','pipe']});
  const relay=(stream,out)=>{let buf='';stream.on('data',b=>{buf+=b;const lines=buf.split('\n');buf=lines.pop();for(const l of lines)out.write('['+part.name+'] '+l+'\n')});stream.on('end',()=>{if(buf)out.write('['+part.name+'] '+buf+'\n')})};
  relay(child.stdout,process.stdout);relay(child.stderr,process.stderr);
  child.on('close',code=>{
   let r=null;try{r=JSON.parse(fs.readFileSync(report,'utf8'))}catch{}
   console.log('['+part.name+'] finished in '+Math.round((Date.now()-started)/1000)+'s, exit '+code);
   done({part,code,report:r});
  });
 });
}
const results=new Array(parts.length);let next=0;
await Promise.all(Array.from({length:Math.min(jobs,parts.length)},async()=>{while(next<parts.length){const i=next++;results[i]=await run(parts[i])}}));
const merged={edition:null,standalone_sha256:null,passed:true,profiles:{},checks:[],errors:[]};
for(const {part,code,report} of results){
 if(!report){merged.passed=false;merged.errors.push(part.name+': no report (exit '+code+')');continue}
 merged.edition??=report.edition;
 merged.standalone_sha256??=report.standalone_sha256;
 if(!report.standalone_sha256||report.standalone_sha256!==merged.standalone_sha256){merged.passed=false;merged.errors.push(part.name+': standalone HTML hash differs across browser parts')}
 if(code!==0||!report.passed)merged.passed=false;
 for(const [k,v] of Object.entries(report.profiles)){
  const into=merged.profiles[k]??={journeys:{}};
  Object.assign(into,{...v,journeys:{...into.journeys,...v.journeys}});
 }
 merged.checks.push(...report.checks);merged.errors.push(...report.errors);
}
const missing=VIEWPORTS.filter(v=>!merged.profiles[v]);
if(missing.length){merged.passed=false;merged.errors.push('viewports missing from reports: '+missing.join(', '))}
fs.writeFileSync(path.join(root,'output/uat.json'),JSON.stringify(merged,null,2)+'\n');
fs.rmSync(dir,{recursive:true,force:true});
const secs=Math.round((Date.now()-started)/1000);
if(merged.passed)console.log('UAT passed: '+merged.checks.length+' assertions across four viewports, HTTP and file:// ('+parts.length+' parallel parts, '+secs+'s).');
else{console.error('UAT failed ('+secs+'s):\n'+merged.errors.join('\n'));process.exitCode=1}
