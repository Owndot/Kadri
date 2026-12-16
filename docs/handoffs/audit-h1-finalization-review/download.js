// Offline-Beobachtung. Keine Netz-API im Modell, kein Schreiben in Produktdateien.
'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const { pslBase } = require(process.cwd() + '/vendor/psl.js');
function section(file, from, to) {
  const s = fs.readFileSync('src/' + file + '.js', 'utf8');
  const i = s.indexOf(from), j = s.indexOf(to, i + 1);
  assert(i >= 0 && j > i);
  return s.slice(i, j);
}
const source = [
  section('070-extern-ytdlnis', 'const SHARED_SUFFIX', 'function needsResolve'),
  section('080-helper-app', 'function sessionRefusalText', 'function hdlDiagGetList'),
  section('090-oeffnen-download', 'let dlBusy', 'let lastIntent'),
  section('210-player-untertitel', 'function gmText', 'const SUB_EXT')
].join('\n');
function model(host) {
  const calls = [], page = [], notes = [];
  const ctx = { location: { hostname: host }, hostOf: u => new URL(u).hostname,
    gmXhr: () => o => calls.push(o), fileNameFor: () => 'test.mp4', toast: x => notes.push(x),
    mediaReferrer: () => '', fetch: (_, opt) => { page.push(opt.credentials); return Promise.resolve({ ok: false }); } };
  vm.runInNewContext(source, ctx);
  return { calls, page, notes, ctx };
}
const doc = 'a.eu.org', dest = 'b.eu.org';
const m = model(doc);
m.ctx.gmText('https://' + dest + '/t.vtt');
m.ctx.directDownload('https://' + dest + '/t.mp4', null, () => true);
assert.equal(m.calls.length, 2);
console.log('Same site (content / PSL)', m.ctx.baseDomain(doc) === m.ctx.baseDomain(dest), pslBase(doc) === pslBase(dest));
for (const o of m.calls) console.log(o.kadriPurpose, 'anonymous', o.anonymous);
const cases = [
  'nicht erlaubt: Sitzungsgrenze nicht darstellbar',
  'nicht erlaubt: Ziel außerhalb der Sitzungsgrenze',
  'nicht erlaubt: keine Sitzung in diesem Kontext',
  'nicht erlaubt: Schutzregeln fehlen',
  'Schutzregeln nicht bestätigt',
  'Schutzregeln konnten nicht zurückgesetzt werden',
  'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt'
];
let violations = 0;
for (const error of cases) {
  const { ctx, calls, page, notes } = model('a.test');
  ctx.directDownload('https://a.test/file.mp4', null, () => true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].anonymous, false);
  calls[0].onerror({ status: 0, error });
  if (page.length) violations++;
  console.log(error, 'page', page.length, page[0] || '-', 'notice', notes.length > 1);
}
console.log('Unexpected page retries', violations);
process.exitCode = violations ? 1 : 0;
