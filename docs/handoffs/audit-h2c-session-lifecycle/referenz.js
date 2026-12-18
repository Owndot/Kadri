// Unabhängige Sollfolge vor Produktaufruf. Aus Repo-Wurzel mit Node aufrufen.
'use strict';
const fs = require('node:fs'), vm = require('node:vm');
const assert = require('node:assert/strict');
const src = fs.readFileSync('src/127-player-mp4.js','utf8');
const a = src.indexOf('  function m4sameOrigin('), b = src.indexOf('  // hooks:',a);
assert(a>0 && b>a);
const W='https://seite.test', B='https://cdn.test';
const make = vm.runInNewContext(src.slice(a,b)+'\nm4session', {URL,location:{origin:W}});
const events = ['S','N','A','X','ok','cr','fr','er','lt'];
let words=0, errors=0, steps=0, requests=0;
// reiner Automat, kein Zugriff auf Ticket, Zähler oder Rückgaben des Prüflings
function plan(word) {
  let state='frei', pending=-1, closed=-1, faults=0;
  const result = word.map((e,i)=>{
    let dispatch=false, settle=-1, authenticated=false, follow=false;
    if (['S','N','X','A'].includes(e)) {
      dispatch=true;
      authenticated=state==='frei' && ['S','N'].includes(e);
      follow=authenticated && e==='S';
      if (follow) { pending=i; state='offen'; }
      if (!authenticated) state='anonym';
    } else if (e==='lt') {
      settle=closed;
    } else if (pending>=0) {
      settle=closed=pending;
      pending=-1;
      if (e!=='ok') { state='anonym'; faults++; }
      else if (state==='offen') state='frei';
    }
    return {e,dispatch,settle,follow,authenticated,locked:state==='anonym',count:Number(pending>=0)};
  });
  if (faults>1) errors++;
  return result;
}
function check(word) {
  const expected=plan(word), gate=make(), tickets=[];
  words++;
  for (const [i,x] of expected.entries()) {
    steps++;
    const e=x.e;
    if (x.dispatch) {
      requests++;
      const t=tickets[i]=gate.take(e==='X'?B:W, e!=='A',e!=='N');
      assert.equal(t.cred,x.authenticated?'same-origin':'omit');
      assert.equal(t.open,x.follow);
    } else if (x.settle>=0) {
      const t=tickets[x.settle];
      if(e==='er') gate.settle(t,'',null);
      else gate.settle(t,e==='fr'?B:W,{type:['cr','fr'].includes(e)?'cors':'basic',redirected:e!=='lt'});
      assert.equal(t.open,false);
    }
    assert.equal(gate.open,x.count);
    assert.equal(gate.cred,x.locked?'omit':'same-origin');
  }
}
function enumerate(word) {
  if(word.length) check(word);
  if(word.length<6) for(const e of events) enumerate(word.concat(e));
}
enumerate([]);
console.log('PASS', {words,steps,requests,wordsWithMultipleFailedOpenTickets:errors});
