// Modell der echten Menü- und Controllerfunktionen, ohne DOM oder Netz.
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const read = n => fs.readFileSync('src/' + fs.readdirSync('src').find(f => f.startsWith(n + '-')), 'utf8');
function block(s, a, b) {
  const start = s.indexOf(a), end = s.indexOf(b, start);
  assert(start >= 0 && end > start);
  return s.slice(start, end);
}
const code = [
  read('127'),
  block(read('170'), 'function ctlStop()', "vid.addEventListener('loadedmetadata'"),
  block(read('190'), 'function qualityItems()', 'function refreshQual()'),
  block(read('190'), 'function switchSource(u)', 'on(bQual,'),
].join('\n');
const exercise = new Function('assert', 'st', 'location', 'fin', code + `
  const spin={classList:{add(){}}}, vp = st, NATIVE_NET_START = false, PLAYLIST_RE = /m3u8/;
  const vid = {currentTime:5,duration:80,removeAttribute(){}, play:()=>Promise.resolve()};
  const kadriShield=()=>{}, playbackAllowed=()=>true, mp4cSupportedLocal=()=>true;
  const mediaProbeNoRange=()=>false, mediaTypeFor=()=> 'file';
  const clearTimeout=()=>{}, setTimeout=()=>1;
  // Simulierte Umgebung und vorhandener Dateibeleg. Konstruktor, onMode und anonOnly sind original.
  mp4cSupported=mp4cSupportedLocal;
  Mp4Ctl.prototype.open=function(){};
  Mp4Ctl.prototype.close=function(){};
  tryNext();
  const c = st.ctl;
  if (!fin) return c.cred;
  assert.equal(c.cred, 'omit');
  c.h.onMode(fin, m4credAfter(c.cred, fin, {type:'cors',redirected:true}));
  const items=qualityItems();
  assert.equal(items.length,2);
  items.find(x => !x.cur).fn();
  assert.equal(st.cur,fin);
  assert.notEqual(st.ctl,c);
  return st.ctl.cred;
`);
const location={origin:'http://www.kadri-a.test'};
const b='http://www.kadri-b.test/film.mp4', w=location.origin+'/end.mp4';
const make=sources=>({idx:0,cleanup:[],sources,srcRes:{[b]:720,[w]:360}});
assert.equal(exercise(assert,make([b,w]),location,w),'omit');
assert.equal(exercise(assert,make([w,b]),location,null),'same-origin');
console.log('PASS Modell: Qualitätswahl im Vorgang omit, neue direkte Wahl same-origin');

// R-M6 vergleicht die tatsächlich berechneten Modi, ohne einen Browserabruf zu behaupten.
const modes = new Function('location', read('127') + '\nreturn {Mp4Ctl,m4credFor,m4credAfter};')(location);
let count=0;
const origins=[w, b, 'http://www.kadri-a.test:8792/film.mp4'];
for (const url of origins) for (const anonOnly of [true,false]) {
  const initial=new modes.Mp4Ctl({},url,{anonOnly}).cred;
  assert.equal(modes.m4credFor(initial,url),initial);
  for (const fin of origins) for (const type of ['basic','cors',undefined]) {
    for (const redirected of [false,true]) {
      const after=modes.m4credAfter(initial,fin,{type,redirected});
      assert.equal(modes.m4credFor(after,fin),after);
      count++;
    }
  }
}
// Gegenkontrolle außerhalb der Invariante, falls beide vorgelagerten Bindungen ausfallen.
assert.equal(modes.m4credFor('same-origin',b),'omit');
console.log('PASS R-M6',count,'Kombinationen, Fremdziel mit inkonsistentem Modus unterscheidbar');
