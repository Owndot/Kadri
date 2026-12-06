'use strict';
// S4b-4: Medien-Epoche je Videoelement (src/060 dashEpochNote/dashEpochOf, chrome/page.js „kadri-ls“) mit den echten Quelltexten.
//  - selbst gesehenes loadstart: Beginn = GENAU loadstart (P0-B B3: keine 500-ms-Rückdatierung mehr); gilt vor einer
//    Meldung von page.js
//  - nicht gesehen: Beobachtungsbeginn; kein Seitenstart-Rückgriff. page.js-Meldung „kadri-ls“ ist nur Diagnose (P0-B NO-GO B3)
//  - Quellwechsel ohne gesehenes loadstart (auch '' → Quelle): neuer Beginn, neue Generation; synthetische Ereignisse unsicher
//   node tests/dash_epoch_check.js [ROOT]
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert/strict');
const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
let passed = 0;
function check(name, value, info) { assert.ok(value, name + (info === undefined ? '' : ' – ' + JSON.stringify(info))); passed++; console.log('PASS ' + name); }

function doc() {
  const ls = {};
  return { ls, addEventListener: (t, f) => { (ls[t] = ls[t] || []).push(f); }, dispatchEvent: (e) => { (ls[e.type] || []).forEach((f) => f(e)); return true; },
    fire: (type, target, extra) => (ls[type] || []).forEach((f) => f(Object.assign({ type, target }, extra || {}))) };
}
// ---------- src/060 (mit dem Zeitvertrag aus src/038: dashNow auf der Dokumentachse) ----------
// P0-B NO-GO B3: Uhr ist performance.timeOrigin + performance.now(); kadri-ls ist nur Diagnose (keine Übernahme mehr);
// jede Quelländerung (auch '' → Quelle) beginnt eine neue Epoche.
const src = fs.readFileSync(path.join(root, 'src/060-quellen-zuordnung.js'), 'utf8');
const a = src.indexOf('  // ---------- S4b-4: Medien-Epoche'), b = src.indexOf('\n', src.indexOf('const dashFromOf = (v) =>'));
assert.ok(a > 0 && b > a, 'Abschnitt Medien-Epoche in src/060');
const s038 = fs.readFileSync(path.join(root, 'src/038-dash-manifest.js'), 'utf8');
const ca = s038.indexOf('  const DASH_RUN = 3'), cb = s038.indexOf('  // =====', ca);
assert.ok(ca > 0 && cb > ca, 'Vertragsabschnitt in src/038');
const ORIGIN = 1.7e12;
function world(navAt) {
  const d = doc(), clock = { p: 1000 };
  Object.defineProperty(clock, 't', { get: () => ORIGIN + clock.p, set: (x) => { clock.p = x - ORIGIN; } });
  const ctx = { document: d, performance: { timeOrigin: ORIGIN, now: () => clock.p }, navAt: navAt || 0, WeakMap, WeakSet, Map, Set,
    Event: function (t) { this.type = t; }, isFinite, Math, Number, String, Array, Object };
  vm.createContext(ctx);
  vm.runInContext(s038.slice(ca, cb) + '\n' + src.slice(a, b) + '\nglobalThis.E = { dashEpochNote, dashEpochOf, dashFromOf, dashNavMark };', ctx);
  const fire = (type, target, extra) => d.fire(type, target, Object.assign({ isTrusted: true }, extra || {}));
  return { E: ctx.E, d, clock, fire };
}
const video = (src) => ({ tagName: 'VIDEO', currentSrc: src || '', addEventListener() {} });
{
  const w = world(0), v = video('blob:a');
  w.fire('loadstart', v);
  const t0 = w.clock.t;
  w.clock.t += 5000;
  const e = w.E.dashEpochOf(v);
  check('loadstart selbst gesehen: Epoche „loadstart“, Beginn = loadstart (ohne Rückdatierung), sicher', e.by === 'loadstart' && e.from === t0 && e.safe === true, e);
  w.fire('kadri-ls', v, { detail: t0 - 60000 });
  check('… eine (frühere) Meldung von page.js ändert nichts daran', w.E.dashEpochOf(v).from === t0 && w.E.dashEpochOf(v).gen === e.gen);
  w.clock.t += 1000; w.fire('loadstart', v);
  const e3 = w.E.dashEpochOf(v);
  check('neues loadstart (neue MediaSource im selben Element): neuer Beginn, neue Generation', e3.from === w.clock.t && e3.gen > e.gen, e3);
}
{
  const w = world(0), v = video('blob:b');
  w.E.dashEpochNote(v);
  const t0 = w.clock.t;
  w.clock.t += 2000;
  w.fire('kadri-ls', v, { detail: w.clock.t - 1500 });
  const e = w.E.dashEpochOf(v);
  check('loadstart verpasst, page.js meldet es: KEINE Übernahme (nur Diagnose) – Beginn bleibt der Beobachtungsbeginn', e.by === 'beobachtet' && e.from === t0, e);
  w.fire('kadri-ls', v, { detail: w.clock.t + 60000 });
  w.fire('kadri-ls', v, { detail: 'x' });
  check('… auch zukünftige oder unlesbare Meldungen ändern nichts', w.E.dashEpochOf(v).from === t0 && w.E.dashEpochOf(v).gen === e.gen);
}
{
  const w = world(0), v = video('blob:c');
  w.fire('loadstart', v, { isTrusted: false });
  const e = w.E.dashEpochOf(v);
  check('synthetisches loadstart der Seite (isTrusted false): neue Generation, aber unsicher – nichts zählt', e.by === 'seite-loadstart' && e.safe === false && e.from === Infinity, e);
}
{
  const w = world(0), v = video('blob:d');
  const t0 = w.clock.t;
  w.E.dashEpochNote(v);
  w.clock.t += 7000;
  const e = w.E.dashEpochOf(v);
  check('nichts gemeldet (Shadow-DOM o. ä.): Beginn = Beobachtungsbeginn, ohne Toleranz, kein Rückgriff auf den Seitenstart', e.by === 'beobachtet' && e.from === t0, e);
  v.currentSrc = 'blob:e';
  w.E.dashEpochNote(v);
  const e2 = w.E.dashEpochOf(v);
  check('Quellwechsel ohne gesehenes loadstart: neuer Beginn „quellwechsel“, neue Generation', e2.by === 'quellwechsel' && e2.from === w.clock.t && e2.gen > e.gen, e2);
  w.E.dashNavMark(); w.clock.t += 10;
  const e3 = w.E.dashEpochOf(v);
  check('Seitenwechsel (dashNavMark): neue Generation „navigation“', e3.by === 'navigation' && e3.gen > e2.gen && e3.from === w.clock.t, e3);
}
{
  const w = world(0), v = video('');
  w.fire('loadstart', v);
  const e1 = w.E.dashEpochOf(v);
  w.clock.t += 5;
  v.currentSrc = 'blob:f'; w.E.dashEpochNote(v);
  const e2 = w.E.dashEpochOf(v);
  check('Quelle erst nach loadstart gesetzt: neue Epoche „quellwechsel“ (restriktiv: spätere Grenze, nie frühere)', e2.by === 'quellwechsel' && e2.gen > e1.gen && e2.from > e1.from, e2);
}
// ---------- chrome/page.js ----------
{
  const d = doc(), sent = [];
  const ctx = { document: d, window: {}, location: { hostname: 'x.example', href: 'https://x.example/' }, Object, JSON, Date, URL,
    CustomEvent: function (t, o) { this.type = t; this.detail = o && o.detail; }, Event: function (t) { this.type = t; },
    fetch: () => Promise.resolve(), XMLHttpRequest: function () {}, Function, console };
  ctx.XMLHttpRequest.prototype = { open() {}, send() {}, addEventListener() {} };
  ctx.window = ctx;
  vm.createContext(ctx);
  try { vm.runInContext(fs.readFileSync(path.join(root, 'chrome/page.js'), 'utf8'), ctx); } catch (e) { /* (Teile außerhalb der Medien-Epoche brauchen eine echte Seite) */ }
  const v = { tagName: 'VIDEO', dispatchEvent: (e) => { sent.push([e.type, e.detail]); return true; } };
  d.fire('loadstart', v, { isTrusted: false });
  check('page.js: unechtes loadstart (isTrusted false) wird nicht gemeldet', sent.length === 0, sent);
  d.fire('loadstart', v, { isTrusted: true });
  check('page.js: echtes loadstart → „kadri-ls“ am Element mit Zeitstempel', sent.length === 1 && sent[0][0] === 'kadri-ls' && typeof sent[0][1] === 'number', sent);
  d.fire('kadri-ls-hello', null);
  check('page.js: auf „kadri-ls-hello“ (Kadri startet später) noch einmal gemeldet', sent.length === 2 && sent[1][1] === sent[0][1], sent);
}
console.log('RESULT dash-epoch PASS ' + passed + '/' + passed);
