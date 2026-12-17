// Offline-Komponenten. Reale Abschnitte, simulierte Ports, Zeit und Medienzustände.
'use strict';
const vm = require('node:vm'), fs = require('node:fs'), assert = require('node:assert/strict');
const read = f => fs.readFileSync(f,'utf8');
function part(file,start,end) {
  const s=read(file), a=s.indexOf(start), b=s.indexOf(end,a+1);
  assert(a>=0 && b>a);
  return s.slice(a,b);
}
const bg = part('tests/h2_scope_bg_check.js','const file =','(async () =>');
const { makeDnr,makeBg,ofTab,U }=vm.runInNewContext(bg+'\n;({makeDnr,makeBg,ofTab,U})',
  {require,fs,vm,process:{argv:['','','chrome/background.js']},setTimeout,clearTimeout,structuredClone,URL});
const scope=part('src/170-player-laden.js','const nativeHls =','// ----- Laden: Quellen');
const receipt=part('src/040-quellen-netzwerk.js','function mediaTypeFor','function admitMediaIdentity');
function model(hls) {
  const events=[], names=new Set([U(1),U(2)]), st={cleanup:[],mode:'own',sourceRevision:1,cur:U(3),authFile:{key:U(3),used:false}};
  let confirm=true;
  const ctx={st, vp:st, IS_KADRI:true,URL,location:{href:U(1)}, navigator:{},
    vid:{canPlayType:()=>hls,play:async()=>{events.push('play')},load(){},removeAttribute(){}},
    mediaEvidenceKey:u=>u,mediaTypeOf:u=>names.has(u)?'file':'claimed-file',mediaProbeFinal:()=>null,
    KADRI_HOOKS:{mediaScope:()=>({onLost(){},close(){events.push('close')},set:async urls=>{events.push(urls.length);return confirm}})},
    playbackAllowed:()=>true,tryNext:()=>events.push('next'),commitOwnLoad:()=>events.push('commit')};
  const api=vm.runInNewContext(receipt+scope+'\n;({scopeSet,scopeRelease,mediaTypeFor,authFileTake})',ctx);
  return {st,api,ctx,events,refuse(){confirm=false}};
}
(async()=>{
  const d=makeDnr(), w=makeBg(d), a=w.connect(7), b=w.connect(7);
  for (const [port,i] of [[a,1],[b,2]]) assert.equal((await port.send({t:'set',q:1,urls:[U(i)]})).t,'ok');
  const permits=(tab,url)=>ofTab(d,tab).some(r=>r.action.type==='allow' && r.priority>2 && new RegExp(r.condition.regexFilter).test(url));
  assert(permits(7,U(1)) && permits(7,U(2)) && !permits(7,U(3)));
  await b.drop();
  assert(permits(7,U(1)) && !permits(7,U(2)));
  console.log('Zwei Ports, Tab 7: beide Adressen zugelassen, nach Trennung nur erste');
  const m=model('maybe');
  assert(await m.api.scopeSet([U(1)]));
  assert(await m.st.nativeScopeAdd(U(2)));
  assert(m.st.nativeScopeHas(U(1)) && m.st.nativeScopeHas(U(2)));
  let resets=0;
  m.st.prevScopeLost=()=>resets++;
  m.api.scopeRelease();
  assert(!m.st.nativeScopeHas(U(2)));
  console.log('Vorschau: bestätigte Menge wächst von 1 auf 2, beim Wechsel lokal geleert, Aufrufe prevScopeLost:',resets);
  for (const hls of ['maybe','']) {
    const {ctx,st,api,refuse,events}=model(hls);
    refuse();
    const code=part('src/170-player-laden.js','const viaSession = authFileTake','\n    }\n');
    const execute=vm.runInContext('((u)=>{'+code+'})',ctx);
    assert.equal(api.mediaTypeFor(st,st.cur),'file');
    execute(st.cur);
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(api.mediaTypeFor(st,st.cur),'claimed-file');
    assert(!api.authFileTake(st,st.cur));
    assert.deepEqual(events,hls?[1,'close','next']:['commit','play']);
    console.log('HLS',!!hls,'Beleg verbraucht, Ablauf',events.join(','));
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
