'use strict';
// Runs actual background source against a deterministic DNR/fetch model.
// This tests lifecycle isolation, not Chrome's implementation of DNR.
async function runHeaderTests(source, runtime) {
  const { URL, AbortController, setTimeout, clearTimeout } = runtime;
  const encode64 = (s) => { const abc='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'; let out=''; for(let i=0;i<s.length;i+=3){const a=s.charCodeAt(i),b=s.charCodeAt(i+1),c=s.charCodeAt(i+2);out+=abc[a>>2]+abc[((a&3)<<4)|(isNaN(b)?0:b>>4)]+(isNaN(b)?'=':abc[((b&15)<<2)|(isNaN(c)?0:c>>6)])+(isNaN(c)?'=':abc[c&63]);} return out; };
  const assert = (v, m) => { if (!v) throw new Error(m); };
  const tick = async () => { for (let i=0;i<60;i++) await Promise.resolve(); };
  const deferred = () => { let resolve; const promise = new Promise(r=>{resolve=r;}); return {promise,resolve}; };
  const output=[];
  function setup(initial=[], failing=false, code=source) {
    const rules=new Map(initial.map(r=>[r.id,r])), calls=[];
    let connect, hold=null, body=null, failCleanup=false, stalled=null, binary=0, corrupt=false;
    const event=()=>({addListener(){}});
    const chrome={runtime:{id:'test',onConnect:{addListener(f){connect=f;}},onMessage:event()},
      action:{onClicked:event()},declarativeNetRequest:{
        async getSessionRules(){return [...rules.values()].map(r=>corrupt && r.id===80?{...r,priority:1}:r);},
        async updateSessionRules(o){
          if(failing || (failCleanup && (o.removeRuleIds||[]).some(id=>id>=1000) && !(o.addRules||[]).length)) throw new Error('DNR failure');
          for(const id of o.removeRuleIds||[]) rules.delete(id);
          for(const r of o.addRules||[]) rules.set(r.id,r);
        }
      }};
    const fetch=async(u,o)=>{
      const call={u,o,headers:null}; calls.push(call);
      if(hold && u.includes('/hold')) {
        const h=hold; stalled=h;
        let cancel;
        try { await Promise.race([h.promise, new Promise((_,reject)=>{
          cancel=()=>reject(new Error('abort'));
          if(o.signal.aborted) cancel(); else o.signal.addEventListener('abort',cancel,{once:true});
        })]); } finally { if(cancel)o.signal.removeEventListener('abort',cancel); }
      }
      if(o.signal.aborted) throw new Error('abort');
      const target=u.includes('/redirect-lan')?'http://127.0.0.1:8790/hold':u.includes('/redirect-b')?'https://b.test/check':u;
      const matches=[...rules.values()].filter(r=>r.condition.regexFilter && new RegExp(r.condition.regexFilter).test(target));
      matches.sort((a,b)=>b.priority-a.priority);
      if(matches[0]?.action.type==='block') throw new Error('blocked');
      const strip=rules.get(80), domain=new URL(target).hostname;
      const exempt=strip?.condition.excludedRequestDomains?.some(d=>domain===d || domain.endsWith('.'+d));
      call.headers={cookie:o.credentials==='include' && exempt?'cookie':'',auth:exempt?(o.headers.Authorization||''):''};
      if(target.includes('127.0.0.1') && target!==u) call.localReached=true;
      let remaining=binary;
      const stream=binary?{getReader(){return {async read(){
        if(body)await body.promise;
        if(o.signal.aborted)throw new Error('abort');
        if(!remaining)return {done:true};
        const value=new Uint8Array(Math.min(262144,remaining)); remaining-=value.length;
        return {done:false,value};
      }};}}:null;
      return {status:200,statusText:'OK',url:target,headers:new Map(),body:stream,text:()=>body?body.promise:Promise.resolve('ok')};
    };
    const pslBase=h=>h;
    new Function('chrome','fetch','URL','AbortController','setTimeout','clearTimeout','importScripts','pslBase','globalThis','btoa',code)
      (chrome,fetch,URL,AbortController,setTimeout,clearTimeout,()=>{},pslBase,{chrome},encode64);
    function req(from,url,extra={}) {
      const end=deferred(),messages=[];let listener,disconnect;
      connect({name:'kadri-xhr',sender:{url:from},onMessage:{addListener(f){listener=f;}},onDisconnect:{addListener(f){disconnect=f;}},
        postMessage(m){messages.push(m.t==='chunk'?{t:m.t,bytes:m.b.length*3/4-(m.b.endsWith('==')?2:m.b.endsWith('=')?1:0)}:m);if(m.t==='done'||m.t==='error')end.resolve(m);}});
      // H1-Vertragsabschluss: prelude.js sendet anonymous immer als Boolean; hier (ohne Sitzungskontext) ausdrücklich anonym
      const settled=listener({t:'req',url,headers:{Authorization:'test-auth'},anonymous:true,...extra});
      return {done:end.promise,settled,messages,abort(){listener({t:'abort'});},disconnect(){disconnect();}};
    }
    return {rules,calls,req,setHold(d){hold=d;},setBody(d){body=d;},setBinary(n){binary=n;},corruptBaseline(v){corrupt=v;},failCleanup(){failCleanup=true;},setFailure(v){failing=v;},restoreCleanup(){failCleanup=false;}};
  }
  {
    const h=setup(),d=deferred();h.setHold(d);await tick();
    const a=h.req('http://127.0.0.1:8790/page','http://127.0.0.1:8790/hold');await tick();
    const b=h.req('https://a.test/page','https://a.test/redirect-lan');await tick();
    assert(h.calls.length===1,'same URL: foreign fetch entered active grant');
    d.resolve();await a.done;await b.done;
    assert(!h.calls.some(c=>c.localReached),'same URL redirect reached local server');
    output.push('same URL parallel redirect isolated');
  }
  {
    const h=setup(),d=deferred();h.setHold(d);await tick();
    const b=h.req('https://b.test/page','https://b.test/hold');await tick();
    const a=h.req('https://a.test/page','https://a.test/redirect-b');await tick();
    assert(h.calls.length===1,'credential contexts overlapped');
    d.resolve();await b.done;await a.done;
    assert(h.calls[1].headers.cookie===''&&h.calls[1].headers.auth==='','foreign credentials retained');
    output.push('parallel B credentials do not authorize A redirect');
  }
  {
    const h=setup(),d=deferred();h.setBody(d);await tick();
    const a=h.req('https://a.test/page','https://a.test/large');await tick();
    const b=h.req('https://b.test/page','https://b.test/large');await tick();
    assert(h.calls.length===2,'body consumption blocks next request');
    assert(!(h.rules.get(80).condition.excludedRequestDomains||[]).length,'body retains grants');
    d.resolve('large body stand-in');await a.done;await b.done;
    output.push('bodies run concurrently after grants removed');
  }
  {
    const h=setup(),d=deferred();h.setHold(d);await tick();
    const a=h.req('https://a.test/page','https://a.test/hold');await tick();
    const b=h.req('https://b.test/page','https://b.test/check');b.abort();await tick();
    assert((await b.done).t==='error','queued abort missing');
    d.resolve();await a.done;
    assert(!h.calls.some(c=>c.u==='https://b.test/check'),'aborted queue fetched');
    output.push('queued abort removed');
  }
  {
    const h=setup([{id:1007,priority:20,action:{type:'allow'},condition:{regexFilter:'.*'}}]);await tick();
    assert(!h.rules.has(1007),'restart retains orphan grant');
    const a=h.req('https://a.test/page','https://a.test/check');await a.done;
    output.push('worker startup purges orphaned session grant');
  }
  {
    const h=setup(),d=deferred();h.setHold(d);await tick();
    const a=h.req('http://127.0.0.1:8790/page','http://127.0.0.1:8790/hold');await tick();
    const b=h.req('https://b.test/page','https://b.test/check');h.failCleanup();h.setFailure(true);d.resolve();
    await a.done;await b.done;await tick();
    assert(h.calls.length===1,'cleanup failure allowed queued fetch');
    output.push('cleanup failure closes queue');
  }
  {
    const h=setup([],true);await tick();
    const a=h.req('https://a.test/page','https://a.test/check');await a.done;
    assert(h.calls.length===0,'initialization failure fetched');
    output.push('initialization failure is closed');
  }
  {
    const h=setup(),d=deferred();h.setHold(d);await tick();
    const a=h.req('https://a.test/page','https://a.test/hold');await tick();
    const b=h.req('https://b.test/page','https://b.test/check',{timeout:1});
    const r=await b.done; assert(r.t==='error' && r.timeout,'queued deadline not enforced');
    const c=h.req('https://c.test/page','https://c.test/check');c.disconnect();await tick();
    d.resolve();await a.done;await tick();
    assert(!h.calls.some(x=>/b.test|c.test/.test(x.u)),'cancelled queue reached network');
    output.push('queue timeout and disconnect do not reach network');
  }
  {
    const h=setup([],true); await tick();
    const failed=h.req('https://a.test/page','https://a.test/check');
    await failed.settled; // includes finally/resetHeaders, not merely the first error message
    h.setFailure(false);
    const r=await h.req('https://a.test/page','https://a.test/check').done;
    assert(r.t==='done' && h.calls.length===1,'setup failure never recovered');
    output.push('setup failure recovers only after verified baseline');
  }
  {
    const h=setup(), d=deferred(); h.setHold(d); await tick();
    const a=h.req('http://127.0.0.1:8790/page','http://127.0.0.1:8790/hold');
    await tick(); h.failCleanup(); d.resolve(); await a.settled; // await the listener including failed cleanup/finally
    h.restoreCleanup();
    const r=await h.req('https://a.test/page','https://a.test/check').done;
    assert(r.t==='done','cleanup recovery failed');
    assert(![...h.rules.keys()].some(id=>id>=1000),'recovery retained temporary grant');
    assert(!(h.rules.get(80).condition.excludedRequestDomains||[]).length,'recovery retained credentials');
    output.push('cleanup failure recovers with orphan grants removed');
  }
  {
    const h=setup(), d=deferred(); h.setHold(d); await tick();
    const a=h.req('https://a.test/page','https://a.test/hold'); await tick();
    const b=h.req('https://b.test/page','https://b.test/check');
    // (ausdrücklich anonym: ohne booleschen anonymous-Wert lehnt Kadri einen Zweck mit Sitzungsvertrag seit H1-Abschluss ab)
    const c=h.req('https://c.test/page','https://c.test/check',{purpose:'player-resolve',anonymous:true});
    d.resolve(); await Promise.all([a.done,b.done,c.done]);
    assert(h.calls[1].u.includes('c.test'),'player resolution did not get queue priority');
    output.push('player resolution precedes queued background work');
  }
  {
    const h=setup(), d=deferred(); h.setHold(d); await tick();
    const a=h.req('https://a.test/page','https://a.test/hold'); await tick();
    a.abort(); await a.done;
    const b=await h.req('https://b.test/page','https://b.test/check').done;
    assert(b.t==='done','active abort retained gate');
    output.push('active network abort releases gate after cleanup');
  }
  {
    const code=source.replace('HEADER_TIMEOUT_MS = 15000','HEADER_TIMEOUT_MS = 5');
    const h=setup([],false,code), d=deferred(); h.setHold(d); await tick();
    const a=h.req('https://a.test/page','https://a.test/hold',{timeout:0});
    assert((await a.done).timeout,'header deadline missing for unlimited body download');
    const b=await h.req('https://b.test/page','https://b.test/check').done;
    assert(b.t==='done','header timeout retained gate');
    output.push('delayed headers time out without a body deadline');
  }
  {
    const h=setup(),d=deferred(); h.setBinary(8*1024*1024);h.setBody(d);await tick();
    const a=h.req('https://a.test/page','https://a.test/file',{responseType:'blob'});
    const b=h.req('https://b.test/page','https://b.test/file',{responseType:'arraybuffer'});
    await tick();assert(h.calls.length===2,'binary streams not parallel');
    d.resolve();await Promise.all([a.done,b.done]);
    for(const r of [a,b])assert(r.messages.filter(m=>m.t==='chunk').reduce((n,m)=>n+m.bytes,0)===8*1024*1024,'binary bytes lost');
    output.push('two 8 MiB binary downloads stream concurrently');
  }
  {
    const h=setup([],true); await tick(); h.setFailure(false); h.corruptBaseline(true);
    await h.req('https://a.test/page','https://a.test/check').done;
    assert(h.calls.length===0,'rule ID presence accepted a corrupted baseline');
    h.corruptBaseline(false);
    assert((await h.req('https://a.test/page','https://a.test/check').done).t==='done','verified retry failed');
    output.push('baseline verification checks rule contents and retries');
  }
  // Last, so that the predecessor proofs above still fail at their own assertion: the old helper port has no exception.
  {
    const h=setup();await tick();
    const legacy=await h.req('https://a.test/page','http://127.0.0.1:47811/ping').done;
    assert(legacy.t==='error'&&/eigenen Netz/.test(legacy.msg)&&!h.calls.some(c=>/47811/.test(c.u)),'legacy helper port reached');
    output.push('legacy helper port refused without a fetch');
  }
  return output;
}
if (typeof module !== 'undefined') {
  module.exports=runHeaderTests;
  if(require.main===module) {
    const fs=require('fs'),path=require('path');
    runHeaderTests(fs.readFileSync(path.join(__dirname,'../chrome/background.js'),'utf8'),
      {URL,AbortController,setTimeout,clearTimeout}).then(xs=>xs.forEach(x=>console.log('OK   '+x)),
      e=>{console.error(e);process.exitCode=1;});
  }
}
