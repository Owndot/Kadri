// H1 A2-1: Sitzungsgrenze (DNR, Domain-Suffix) gegen die Site-Definition (PSL, pslBase) – über die GESAMTE gebündelte Liste.
//   node tests/h1p_psl_boundary_check.js [chrome/background.js]
// Lädt den echten Hintergrundcode (vm, nachgebaute Browser-Schnittstelle) und die gebündelte vendor/psl.js. Für jeden
// Prüfhost h (aus jeder PSL-Regel abgeleitet: die Regel selbst, 1–2 Ebenen darunter, alle Vorfahren; dazu Täuschungsformen)
// und jede Site S, unter der h im Sinne von DNR liegt (h = S oder h endet auf ".S"), werden die Sperrregeln, die
// background.js für eine Sitzung von S setzt (boundRules), mit der Suffix-Semantik von declarativeNetRequest ausgewertet:
//   Dichtheit       erlaubt(S, h) ⇒ pslBase(h) = S                       (kein Schritt erreicht eine andere Site)
//   Gleichlauf      erlaubt(S, h) ⇔ inSessionBoundary(S, h)              (JS-Prädikat = Browserregeln)
//   Vollständigkeit pslBase(h) = S ∧ ¬erlaubt ⇒ h ist Namensknoten Q einer Regel *.Q (bewusste Übersperrung)
//   Ausdrückbarkeit pslBoundary(S) = null ⇔ S ist öffentliche Endung oder *.S existiert; dort keine Sitzung (sessionAllowed)
// Gegenprobe: Dieselbe Auswertung ohne Regel 85 muss Undichtheiten finden (sonst prüft der Prüfer nichts).
// Ausgabe: nur Zählwerte und höchstens 5 Beispiele je Verstoß. Exitcode 0 nur ohne FAIL, 1 bei FAIL, 3 unvollständig.
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
process.exitCode = 3;
const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'background.js');
const ROOT = path.join(path.dirname(file), '..');
const PSLFILE = fs.existsSync(path.join(path.dirname(file), 'psl.js')) ? path.join(path.dirname(file), 'psl.js') : path.join(ROOT, 'vendor', 'psl.js');
const out = [];
const ok = (name, cond, info) => { out.push(!!cond); console.log((cond ? 'OK   ' : 'FAIL ') + name + (info !== undefined ? '  – ' + JSON.stringify(info) : '')); };

// ---------- echter Hintergrund in einer nachgebauten Umgebung ----------
const ev = () => ({ addListener() {} });
const rules = new Map();
const chrome = { runtime: { id: 'x', getURL: (p) => 'chrome-extension://x/' + p, onConnect: ev(), onMessage: ev(), onInstalled: ev(), onStartup: ev() },
  action: { onClicked: ev() }, tabs: { onRemoved: ev(), sendMessage() {} },
  storage: { local: { get: async () => ({}), set: async () => {}, remove: async () => {} }, session: { get: async () => ({}), set: async () => {} } },
  declarativeNetRequest: {
    updateSessionRules: async (o) => { (o.removeRuleIds || []).forEach((id) => rules.delete(id)); (o.addRules || []).forEach((r) => rules.set(r.id, JSON.parse(JSON.stringify(r)))); },
    getSessionRules: async () => Array.from(rules.values()).map((r) => JSON.parse(JSON.stringify(r))) }, scripting: {} };
const ctx = { chrome, console, URL, AbortController, setTimeout, clearTimeout, btoa, atob, TextEncoder, TextDecoder, crypto: globalThis.crypto, fetch: async () => { throw new Error('kein Netz'); } };
ctx.globalThis = ctx;
vm.createContext(ctx);
ctx.importScripts = (...fl) => fl.forEach((f) => { if (!/^channel\//.test(f)) vm.runInContext(fs.readFileSync(f === 'psl.js' ? PSLFILE : f, 'utf8'), ctx); });
vm.runInContext(fs.readFileSync(file, 'utf8'), ctx);
const G = (expr) => vm.runInContext(expr, ctx);
const pslBase = G('pslBase'), pslBoundary = G('pslBoundary'), inSessionBoundary = G('inSessionBoundary');
const boundFor = (site, scheme = 'https:') => { G('credSites').clear(); G('credSites').set(site, scheme); try { return G('boundRules()'); } finally { G('credSites').clear(); } };

// ---------- DNR-Auswertung (Teilmenge wie tests/h1n_bridge_boundary_check.js: Domain-Suffix, Priorität, block) ----------
const dom = (h, d) => h === d || h.endsWith('.' + d);
function blockedBy(rs, h) {
  // nur Kadris eigene Anfrage (tabId -1, Initiator x), https-Ziel, GET; in rs stehen ausschließlich Sperrregeln 82–85
  for (const r of rs) {
    const c = r.condition;
    if (r.action.type !== 'block') continue;
    if (!c.tabIds || !c.tabIds.includes(-1) || !c.initiatorDomains || !c.initiatorDomains.includes('x')) continue;
    if (c.requestDomains && !c.requestDomains.some((d) => dom(h, d))) continue;
    if (c.excludedRequestDomains && c.excludedRequestDomains.some((d) => dom(h, d))) continue;
    if (c.regexFilter && !new RegExp(c.regexFilter, 'i').test('https://' + h + '/')) continue;
    return r.id;
  }
  return 0;
}

// ---------- Prüfhosts ----------
const src = fs.readFileSync(PSLFILE, 'utf8');
// H1-Mandantengrenzen: Kadris ausdrückliche Hosting-Endungen gehören zur selben Regelmenge (normale Regeln)
const LIST = JSON.parse(/const PSL_LIST = (".*?");/.exec(src)[1]).split(',')
  .concat(JSON.parse(/const KADRI_TENANT_SUFFIXES = (".*?");/.exec(src)[1]).split(','));
const Wc = new Set(LIST.filter((r) => r.startsWith('*.')).map((r) => r.slice(2)));
const hosts = new Set();
const anc = (h) => { const p = h.split('.'), o = []; for (let i = 1; i < p.length; i++) o.push(p.slice(i).join('.')); return o; };
for (const r of LIST) {
  const x = r.replace(/^!/, '').replace(/^\*\./, '');
  [x, 'a.' + x, 'b.a.' + x, 'www.' + x, 'cdn.www.' + x].concat(anc(x)).forEach((h) => hosts.add(h));
}
['www.kadri-a.test', 'cdn.kadri-a.test', 'kadri-a.test.kadri-b.test', 'evilkadri-a.test', 'xn--bcher-kva.kadri-a.test', 'x.github.io', 'github.io',
  'evil.s3.amazonaws.com', 'a.b.compute.amazonaws.com', 'compute.amazonaws.com', 'x.www.ck', 'a.foo.ck', 'a.x.kawasaki.jp', 'www.city.kawasaki.jp'].forEach((h) => hosts.add(h));

// ---------- Auswertung ----------
const cache = new Map();
const rulesOf = (S) => { if (!cache.has(S)) cache.set(S, boundFor(S).filter((r) => r.id === 82 || r.id === 85)); return cache.get(S); };
const stats = { hosts: hosts.size, pairs: 0, sites: new Set(), nullSites: new Set(), over: 0 };
const bad = { leak: [], sync: [], over: [], leakNo85: 0, nullwrong: [] };
for (const h of hosts) {
  for (const S of [h].concat(anc(h))) {
    if (pslBase(S) !== S) continue;            // S ist keine Site
    const b = pslBoundary(S);
    if (!b) { stats.nullSites.add(S); continue; }
    stats.sites.add(S); stats.pairs++;
    const rs = rulesOf(S);
    const allowed = !blockedBy(rs, h), same = pslBase(h) === S;
    if (allowed && !same && bad.leak.length < 5) bad.leak.push({ S, h, base: pslBase(h) });
    if (allowed && !same) bad.leak.n = (bad.leak.n || 0) + 1;
    if (allowed !== inSessionBoundary(S, h)) { bad.sync.n = (bad.sync.n || 0) + 1; if (bad.sync.length < 5) bad.sync.push({ S, h, allowed }); }
    if (same && !allowed) {
      stats.over++;
      if (!Wc.has(h)) { bad.over.n = (bad.over.n || 0) + 1; if (bad.over.length < 5) bad.over.push({ S, h }); }
    }
    if (!blockedBy(rs.filter((r) => r.id !== 85), h) && !same) bad.leakNo85++;
  }
}
// Ausdrückbarkeit: null genau für öffentliche Endungen und Sites mit *.S
for (const S of stats.nullSites) {
  const p = S.split('.');
  const suffixHost = p.length === 1 || LIST.includes(S) || Wc.has(p.slice(1).join('.'));   // (einteilig: Standardregel „*“)
  if (!(suffixHost || Wc.has(S)) && bad.nullwrong.length < 5) bad.nullwrong.push(S);
}
console.log('Prüfhosts ' + stats.hosts + ', Paare (Site, Host) ' + stats.pairs + ', Sites mit Grenze ' + stats.sites.size + ', Sites ohne ausdrückbare Grenze ' + stats.nullSites.size + ', bewusste Übersperrungen ' + stats.over);
ok('Dichtheit: kein erlaubter Schritt erreicht eine andere PSL-Site', !bad.leak.n, bad.leak.n ? { n: bad.leak.n, beispiele: bad.leak } : undefined);
ok('Gleichlauf: inSessionBoundary entspricht genau den gesetzten Sperrregeln', !bad.sync.n, bad.sync.n ? { n: bad.sync.n, beispiele: bad.sync } : undefined);
ok('Vollständigkeit: gesperrt trotz gleicher Site nur für Namensknoten von *.Q-Regeln', !bad.over.n, bad.over.n ? { n: bad.over.n, beispiele: bad.over } : undefined);
ok('Ausdrückbarkeit: pslBoundary null nur für öffentliche Endungen und Sites mit *.S', !bad.nullwrong.length, bad.nullwrong.length ? bad.nullwrong : undefined);
ok('Gegenprobe: ohne Regel 85 findet dieselbe Auswertung Undichtheiten (' + bad.leakNo85 + ')', bad.leakNo85 > 1000);

// ---------- Sitzungsentscheidung am echten sessionAllowed ----------
const sender = (url) => ({ id: 'x', frameId: 0, tab: { id: 7, url }, url, origin: new URL(url).origin, documentLifecycle: 'active', documentId: 'D0' });
// H1-Vertragsabschluss: wie am Port – erst guard (setzt m.site), dann sessionAllowed mit dem unveränderten Wunsch false
const sa = (doc, target) => { const m = { url: target, method: 'GET', anonymous: false, purpose: 'subtitle' }; return !G('guard')(m, doc) && G('sessionAllowed')(m, false, sender(doc)); };
for (const [doc, target, want] of [
  ['https://www.amazonaws.com/s', 'https://cdn.amazonaws.com/x', true],
  ['https://www.amazonaws.com/s', 'https://evil.s3.amazonaws.com/x', false],
  ['https://www.amazonaws.com/s', 'https://compute.amazonaws.com/x', false],
  ['https://github.io/s', 'https://github.io/x', false],
  ['https://s3.amazonaws.com/b/s', 'https://s3.amazonaws.com/b/x', false],
  ['https://sch.uk/s', 'https://sch.uk/x', false],
  ['https://x.github.io/s', 'https://x.github.io/x', true],
  ['https://www.kadri-a.test/s', 'https://cdn.kadri-a.test/x', true],
  ['https://www.ck/s', 'https://x.www.ck/x', true],
  ['https://evil.s3.amazonaws.com/s', 'https://evil.s3.amazonaws.com/x', true]]) {
  ok('sessionAllowed ' + new URL(doc).hostname + ' → ' + new URL(target).hostname + ' = ' + want, sa(doc, target) === want);
}
// Regel 85 je Site minimal (kein Eintrag unter einem anderen) und nur bei eingebetteten Endungen
{
  const r = boundFor('amazonaws.com').find((x) => x.id === 85);
  const d = r ? r.condition.requestDomains : [];
  ok('Regel 85 für amazonaws.com: minimal, sortiert, enthält s3/compute/us-east-1-Teilbäume', d.length > 100 && d.every((x) => !d.some((y) => y !== x && x.endsWith('.' + y))) &&
    JSON.stringify(d) === JSON.stringify(d.slice().sort()) && ['s3.amazonaws.com', 'compute.amazonaws.com', 'us-east-1.amazonaws.com'].every((x) => d.includes(x)), d.length);
  ok('Keine Regel 85 für kadri-a.test, x.github.io, bbc.co.uk, 127.0.0.1', ['kadri-a.test', 'x.github.io', 'bbc.co.uk', '127.0.0.1'].every((s) => !boundFor(s).some((x) => x.id === 85)));
  let threw = false;
  try { boundFor('github.io'); } catch (e) { threw = /nicht ausdrückbar/.test(e.message); }
  ok('boundRules bricht für eine Site ohne ausdrückbare Grenze ab (fail closed)', threw);
}
const pass = out.every(Boolean);
console.log('ERGEBNIS: ' + out.filter(Boolean).length + ' von ' + out.length);
process.exitCode = pass ? 0 : 1;
