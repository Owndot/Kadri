// Angemeldete Typprobe im Hintergrund (chrome/background.js, Port kadri-xhr, Zweck media-type-probe) ohne Browser:
// echter Hintergrundcode mit nachgebauter Browser-Schnittstelle (wie guard_check.js). Ergänzt den End-zu-Ende-Prüfer
// tests/test_p0a_auth_type_probe_ext.py um Vertragsdetails, die dort nicht beobachtbar sind: feste Anfrage, PSL-Grenzen,
// Absender, Lesegrenze im Hintergrund, Form der Antwortnachricht, Regeln nach Erfolg, Fehler und Zeitüberschreitung.
//   (Harness übernommen aus tests/type_probe_bridge_check.js @ f6a0d75, unverändert bis Zeile 95)
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'background.js');
let onConnect = null;
const ev = () => ({ addListener() {} });
const rules = new Map();
const session = new Map();   // nachgebauter chrome.storage.session (überlebt das Neuladen des Hintergrunds)
let storeFail = false, storeDelay = 0;   // storeDelay: asynchroner Speicher wie in Chrome (IPC), ms
const sdelay = () => (storeDelay ? new Promise((r) => setTimeout(r, storeDelay)) : null);
const sessionApi = {
  get: async (k) => { await sdelay(); if (storeFail) throw new Error('Speicher'); const o = {}; (Array.isArray(k) ? k : [k]).forEach((x) => { if (session.has(x)) o[x] = JSON.parse(session.get(x)); }); return o; },
  set: async (o) => { await sdelay(); if (storeFail) throw new Error('Speicher'); Object.keys(o).forEach((x) => session.set(x, JSON.stringify(o[x]))); },
  remove: async (k) => { (Array.isArray(k) ? k : [k]).forEach((x) => session.delete(x)); },
};
let clockShift = 0;
const RealDate = Date;
class FakeDate extends RealDate { static now() { return RealDate.now() + clockShift; } }
const calls = [];
let respond = null;   // (url, opts) => Antwort
const chrome = { runtime: { id: 'x', getURL: (p) => 'chrome-extension://x/' + p, onConnect: { addListener: (f) => { onConnect = f; } }, onMessage: ev(), onInstalled: ev(), onStartup: ev() },
  action: { onClicked: ev() }, tabs: { onRemoved: ev(), sendMessage() {} }, storage: { local: { get: async () => ({}), set: async () => {} }, session: sessionApi },
  declarativeNetRequest: {
    updateSessionRules: async (o) => { (o.removeRuleIds || []).forEach((id) => rules.delete(id)); (o.addRules || []).forEach((r) => rules.set(r.id, JSON.parse(JSON.stringify(r)))); },
    getSessionRules: async () => Array.from(rules.values()).map((r) => JSON.parse(JSON.stringify(r))) }, scripting: {} };
const ctx = { chrome, globalThis: null, console, URL, AbortController, setTimeout, clearTimeout, btoa, atob, TextEncoder, TextDecoder, crypto: globalThis.crypto, Date: FakeDate,
  fetch: (u, o) => {
    const strip = rules.get(80);
    const c = { u, o: Object.assign({}, o, { signal: undefined }), excluded: (strip && strip.condition.excludedRequestDomains) || [], signal: o.signal };
    calls.push(c);
    return respond(u, o, c);
  } };
ctx.globalThis = ctx;
vm.createContext(ctx);
const PSL = path.join(path.dirname(file), '..', 'vendor', 'psl.js');
ctx.importScripts = (...fl) => fl.forEach((f) => { if (!/^channel\//.test(f)) vm.runInContext(fs.readFileSync(f === 'psl.js' ? PSL : f, 'utf8'), ctx); });
vm.runInContext(fs.readFileSync(file, 'utf8'), ctx);
// Neustart des Service Workers: frischer Kontext (Speicher im Arbeitsspeicher verloren), Sitzungsspeicher und Regeln bleiben
function restartWorker() {
  const c2 = Object.assign({}, ctx, { globalThis: null });
  c2.globalThis = c2;
  vm.createContext(c2);
  c2.importScripts = (...fl) => fl.forEach((f) => { if (!/^channel\//.test(f)) vm.runInContext(fs.readFileSync(f === 'psl.js' ? PSL : f, 'utf8'), c2); });
  vm.runInContext(fs.readFileSync(file, 'utf8'), c2);
}

// Antwortkörper als Strom: n Stücke zu je size Bytes, Kopf head; zählt gelesene Stücke und Abbruch
function body(head, size, n, stats) {
  let i = 0;
  return { getReader: () => ({
    read: async () => {
      if (i >= n) return { done: true };
      const u8 = new Uint8Array(size);
      if (i === 0) u8.set(head.subarray(0, Math.min(size, head.length)));
      i++; stats.reads = i;
      return { done: false, value: u8 };
    },
    cancel: async () => { stats.cancelled = true; },
  }) };
}
const enc = (s) => new TextEncoder().encode(s);
const FTYP = new Uint8Array([0, 0, 0, 0x18, 0x66, 0x74, 0x79, 0x70, 0x69, 0x73, 0x6f, 0x6d]);
const EBML = new Uint8Array([0x1a, 0x45, 0xdf, 0xa3, 0x9f]);
function answer(status, head, opt = {}) {
  return (u, o, c) => {
    c.stats = { reads: 0, cancelled: false };
    if (opt.never) return new Promise((res, rej) => { o.signal.addEventListener('abort', () => rej(new Error('abgebrochen'))); });
    if (opt.throws) return Promise.reject(new TypeError('Failed to fetch'));
    o.signal.addEventListener('abort', () => { c.stats.aborted = true; });
    return Promise.resolve({ status, statusText: '', url: opt.final || u, headers: new Map([['content-type', 'video/mp4']]),
      body: body(head, opt.size || 65536, opt.chunks || 1, c.stats), text: async () => { c.stats.full = true; return ''; },
      arrayBuffer: async () => { c.stats.full = true; return new ArrayBuffer(0); } });
  };
}
function req(sender, m, wait = 600) {
  return new Promise((res) => {
    const msgs = [];
    const port = { name: 'kadri-xhr', sender, postMessage: (x) => { msgs.push(x); if (x.t === 'type' || x.t === 'done' || x.t === 'error') res(msgs); },
      onDisconnect: { addListener() {} }, onMessage: { addListener: (f) => { port._f = f; } } };
    onConnect(port);
    port._f(m);
    setTimeout(() => res(msgs), wait);
  });
}
const tab = (url) => ({ url, tab: { id: 7, url }, id: 'x', frameId: 0 });
const probe = (url, extra) => Object.assign({ t: 'req', purpose: 'media-type-probe', anonymous: false, url }, extra || {});
const out = [];
const ok = (name, cond, info) => { out.push(cond); console.log((cond ? 'OK   ' : 'FAIL ') + name + (cond ? '' : '  – ' + JSON.stringify(info))); };
const temp = () => Array.from(rules.keys()).filter((id) => id >= 1000 && id <= 900000);
const NONE = { o: {}, excluded: [], stats: {} };
const lastSince = (n) => (calls.length > n ? calls[calls.length - 1] : NONE);
const strip = () => (rules.get(80) || { condition: {} }).condition.excludedRequestDomains || [];
// ===== Audit-Fälle (unabhängiger Prüfer; Aufruf: node x_bridge_audit.js <kadri>/chrome/background.js) =====
// Jede Zeile meldet BEOBACHTET (Ist-Verhalten) – erwartete Sicherheitsaussagen stehen als OK/FAIL, reine
// Beschreibungen des Verhaltens als INFO (nicht gezählt).
const info = (name, v) => console.log('INFO ' + name + ' :: ' + JSON.stringify(v));
const S = (o) => Object.assign({ id: 'x', frameId: 0, tab: { id: 7, url: 'https://www.example.com/' }, url: 'https://www.example.com/', origin: 'https://www.example.com', documentLifecycle: 'active', documentId: 'audit-doc-1' }, o);
let seq = 0;
const fresh = () => 'https://cdn.example.com/a' + (++seq) + '.mp4';
async function fetched(sender, m) { const n = calls.length; const msgs = await req(sender, m); return { n: calls.length - n, cred: calls.length > n ? calls[calls.length - 1].o.credentials : null, msgs }; }
(async () => {
  await new Promise((r) => setTimeout(r, 50));
  respond = answer(206, FTYP);
  // ---------- B-2: firstPartyContext-Randfälle (Typprobe) ----------
  let r;
  r = await fetched(S({ origin: undefined }), probe(fresh()));
  info('B2a Hauptfenster OHNE sender.origin (ältere Chromium/Firefox): Typprobe', r.n);
  r = await fetched(S({ documentLifecycle: undefined }), probe(fresh()));
  info('B2b Hauptfenster OHNE documentLifecycle: Typprobe', r.n);
  r = await fetched(S({ url: undefined }), probe(fresh()));
  info('B2c Hauptfenster ohne sender.url (Rückfall auf tab.url): Typprobe', r.n);
  r = await fetched(S({ frameId: 3, url: undefined }), probe(fresh()));
  ok('B2d iframe ohne sender.url (Rückfall tab.url): keine Typprobe', r.n === 0, r);
  r = await fetched(S({ frameId: undefined }), probe(fresh()));
  ok('B2e frameId fehlt: keine Typprobe', r.n === 0, r);
  r = await fetched(S({ origin: 'null' }), probe(fresh()));
  ok('B2f opakes Hauptfenster: keine Typprobe', r.n === 0, r);
  for (const lc of ['prerender', 'cached', 'pending_deletion']) { r = await fetched(S({ documentLifecycle: lc }), probe(fresh())); ok('B2g documentLifecycle=' + lc + ': keine Typprobe', r.n === 0, r); }
  r = await fetched(S({ url: 'http://www.example.com/', origin: 'http://www.example.com' }), probe('http://cdn.example.com/m.mp4'));
  ok('B2h Hauptfenster http, Tab-Adresse https (inkonsistent): keine Typprobe', r.n === 0, r);
  r = await fetched(S({ url: 'https://a.github.io/', origin: 'https://a.github.io', tab: { id: 7, url: 'https://a.github.io/' } }), probe('https://b.github.io/v.mp4'));
  ok('B2i PSL: a.github.io → b.github.io keine Typprobe', r.n === 0, r);
  r = await fetched(S({ url: 'https://a.github.io/', origin: 'https://a.github.io', tab: { id: 7, url: 'https://a.github.io/' } }), probe('https://a.github.io/v.mp4'));
  ok('B2j PSL positiv: a.github.io eigene Adresse → Typprobe', r.n === 1, r);
  r = await fetched(S({ origin: 'https://evil.test' }), probe(fresh()));
  info('B2k sender.origin ≠ sender.url (Site) – wird origin mit url verglichen? Typprobe', r.n);
  // ---------- B-2: alle Brückenzwecke außer Typprobe/player-resolve ----------
  const frame = S({ frameId: 5, url: 'https://www.example.com/embed', origin: 'https://www.example.com', tab: { id: 7, url: 'https://evil.test/' } });
  const opaqueTop = S({ origin: 'null' });
  for (const [label, sender] of [['iframe unter fremder Hauptseite', frame], ['opakes Hauptfenster (CSP sandbox)', opaqueTop]]) {
    respond = answer(200, enc('WEBVTT\n'));
    r = await fetched(sender, { t: 'req', method: 'GET', url: 'https://cdn.example.com/sub.vtt', purpose: '' });
    info('B2-Zweck "" (Untertitel/Laden über den Browser/sonstige GM-Abrufe) aus ' + label + ': credentials', r.cred);
    r = await fetched(sender, { t: 'req', method: 'GET', url: 'https://cdn.example.com/sub.vtt', purpose: 'player-resolve' });
    ok('B2 player-resolve aus ' + label + ': anonym', r.cred === 'omit', r);
    r = await fetched(sender, { t: 'req', method: 'GET', url: 'https://cdn.example.com/sub.vtt', purpose: 'irgendwas' });
    info('B2-Zweck unbekannt aus ' + label + ': credentials', r.cred);
  }
  respond = answer(206, FTYP);
  // ---------- B-4: Speicherinhalt, Pseudonymität ----------
  const u1 = 'https://cdn.example.com/geheim.mp4?token=abc#frag';
  r = await fetched(S({}), probe(u1));
  const raw = session.get('kadriTypeProbeThrottle') || '{}';
  const crypto = require('crypto');
  const guess = crypto.createHash('sha256').update('kadri-media-type-probe\n' + 'https://cdn.example.com/geheim.mp4?token=abc').digest('hex').slice(0, 40);
  info('B4 Speicher', JSON.parse(raw)[guess] ? 'Schlüssel für bekannte Adresse wörterbuchprüfbar (deterministisch, ungesalzen)' : 'nicht gefunden');
  ok('B4 Speicherschlüssel ist nicht anonym: Kandidatenadresse lässt sich offline bestätigen (Wörterbuchangriff)', !!JSON.parse(raw)[guess], Object.keys(JSON.parse(raw)));
  // URL-Varianten: gleiche Ressource, anderer Schlüssel
  const variants = ['https://cdn.example.com/v9.mp4', 'https://cdn.example.com/v9.mp4?', 'https://cdn.example.com/v9.mp4?x=1', 'https://cdn.example.com/./v9.mp4', 'https://CDN.example.com/v9.mp4', 'https://cdn.example.com:443/v9.mp4', 'https://cdn.example.com/v9.mp4#a', 'https://cdn.example.com/v9.mp4#b'];
  let n0 = calls.length;
  for (const v of variants) await fetched(S({}), probe(v));
  info('B4 URL-Varianten derselben Ressource (8, davon 2 nur Fragment): angemeldete Abrufe', calls.length - n0);
  // ungültige gespeicherte Daten → Tabelle leer → neuer Abruf?
  const u2 = fresh();
  await fetched(S({}), probe(u2));
  session.set('kadriTypeProbeThrottle', JSON.stringify('kaputt'));
  r = await fetched(S({}), probe(u2));
  info('B4 ungültige gespeicherte Daten (String statt Objekt): erneuter Abruf derselben Adresse', r.n);
  // Systemzeit zurück: Einträge in der Zukunft werden verworfen
  session.delete('kadriTypeProbeThrottle');
  const u3 = fresh();
  await fetched(S({}), probe(u3));
  clockShift = -60000;
  r = await fetched(S({}), probe(u3));
  info('B4 Systemzeit 60 s zurück: erneuter Abruf derselben Adresse innerhalb der Sperrzeit', r.n);
  clockShift = 0;
  // volle Tabelle: 256 fremde Adressen sperren jede andere Site
  session.delete('kadriTypeProbeThrottle');
  n0 = calls.length;
  for (let i = 0; i < 256; i++) await fetched(S({}), probe('https://cdn.example.com/fill' + i + '.mp4'));
  const filled = calls.length - n0;
  r = await fetched(S({ url: 'https://www.other.test/', origin: 'https://www.other.test', tab: { id: 9, url: 'https://www.other.test/' } }), probe('https://cdn.other.test/legit.mp4'));
  info('B4 Tabelle voll (256 Abrufe von example.com in < 10 min): unabhängige Site other.test angemeldete Probe', { filled, other: r.n, msgs: r.msgs });
  // B-4 Gleichzeitigkeit mit asynchronem Speicher (Chrome: storage.session ist IPC). Ohne Serialisierung lesen zwei
  // gleichzeitige Reservierungen dieselbe leere Tabelle und rufen beide ab.
  session.delete('kadriTypeProbeThrottle');
  storeDelay = 15;
  respond = (u, o, c) => new Promise((res) => setTimeout(() => res(answer(206, FTYP)(u, o, c)), 200));
  n0 = calls.length;
  const parU = fresh();
  await Promise.all([1, 2, 3, 4].map(() => req(S({}), probe(parU), 2500)));
  ok('B4 vier gleichzeitige Anfragen derselben Adresse bei asynchronem Speicher (15 ms): genau ein Abruf', calls.length - n0 === 1, { fetched: calls.length - n0 });
  storeDelay = 0;
  respond = answer(206, FTYP);
  // ---------- B-5: Regel 80 nach hartem Stopp in der Kopfphase, Neustart: wann verschwindet die Ausnahme? ----------
  session.delete('kadriTypeProbeThrottle');
  respond = answer(206, FTYP, { never: true });
  const pend = req(S({}), probe(fresh()), 300);
  await new Promise((r2) => setTimeout(r2, 100));
  const during = strip().slice();
  // harter Stopp: Kontext wird verworfen, Regeln bleiben; Neustart lädt den Hintergrund neu
  respond = answer(206, FTYP);
  restartWorker();
  const right = strip().slice();
  await new Promise((r2) => setTimeout(r2, 50));
  info('B5 Regel 80: während Kopfphase / direkt nach Neustart (synchron) / nach Start-netGuard', { during, rightAfterLoad: right, afterInit: strip().slice() });
  ok('B5 Regel 80: Ausnahme aus der Kopfphase ist nach dem Start-netGuard des neuen Hintergrunds entfernt', during.length === 1 && strip().length === 0, { during, afterInit: strip().slice() });
  await pend;
  const fails = out.filter((x) => !x).length;
  console.log('ERGEBNIS: ' + (out.length - fails) + ' von ' + out.length);
  process.exit(fails ? 1 : 0);
})();
