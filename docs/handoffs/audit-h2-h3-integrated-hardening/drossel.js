// Gleicher Speicher über getrennte Worker-Kontexte, synthetische Uhr.
'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const raw = fs.readFileSync('chrome/background.js', 'utf8');
const src = raw.slice(raw.indexOf('const TYPE_PROBE_TTL_MS'), raw.indexOf('const typeProbeRequest'));
const store = {}, session = {
  async get() { return structuredClone(store); },
  async set(diff) { Object.assign(store, structuredClone(diff)); }
};
let now = 1800000000000;
function worker() {
  return vm.runInNewContext(src + '\n;({reserve:typeProbeReserve, note:typeProbeNote})',
    {api:{storage:{session}}, Date:{now:()=>now}, crypto, TextEncoder, URL});
}
const reserve = (w, i) => w.reserve('https://a.example.test/' + i, 'example.test');
(async () => {
  let w = worker();
  const first = await Promise.all(Array.from({length:24}, () => reserve(w,0)));
  assert.equal(first.filter(r=>r.ok).length, 1);
  await w.note(first.find(r=>r.ok).key,'file');
  w = worker();
  now += 29999;
  assert.equal((await reserve(w,0)).ok, false);
  now++;
  const retry = await Promise.all(Array.from({length:12}, () => reserve(w,0)));
  assert.equal(retry.filter(r=>r.ok).length, 1);
  assert(retry.every(r => r.type !== 'file'));
  console.log('Parallel 1/24, Neustart, 29999 ms gesperrt, 30000 ms 1/12 ohne Dateibeleg');
  for (let i=1;i<32;i++) assert((await reserve(w,i)).ok);
  assert(!(await reserve(w,32)).ok);
  const row = Object.values(store.kadriTypeProbeThrottle)[0];
  row.s = '';
  console.log('Leeres Site-Kürzel in 1/32, weiterer Versuch zugelassen:',(await reserve(worker(),32)).ok);
  row.s = null;
  console.log('Fehlender Stringtyp, weiterer Versuch zugelassen:',(await reserve(worker(),33)).ok);
})().catch(e=>{console.error(e.name);process.exitCode=1;});
