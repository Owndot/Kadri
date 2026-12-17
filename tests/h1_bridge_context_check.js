// H1 (P2-2, P3-2): zentrale Sitzungsgrenze ALLER Brückenzwecke im echten Hintergrundcode, ohne Browser.
//   node tests/h1_bridge_context_check.js chrome/background.js
//   node tests/h1_bridge_context_check.js firefox/background.js
// Nachgebaute Browser-Schnittstelle wie guard_check.js / type_probe_bridge_check.js; der Absender (runtime.Port.sender)
// wird so übergeben, wie Chrome ihn für ein Inhaltsskript liefert (id, tab, frameId, url, origin, documentLifecycle,
// documentId). Gemessen wird, ob und mit welchem credentials-Wert der Hintergrund fetch aufruft und welche Köpfe er
// mitgibt – die Brücke selbst ist hier Mock; die echte Netzwirkung prüft tests/test_h1_cookie_context_ext.py.
// Positivkontrollen: Erstkontext mit freigegebenem Zweck → 'include' (bleibt erhalten). Jede Negativzeile hat eine
// Positivzeile mit genau einem geänderten Merkmal. Exitcode: 0 nur bei vollständigem Lauf ohne FAIL, 1 bei FAIL, 3 unvollständig.
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
process.exitCode = 3;
const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'background.js');
const FF = /firefox/.test(file);
let onConnect = null;
const ev = () => ({ addListener() {} });
const rules = new Map();
const session = new Map();
const calls = [];
const chrome = { runtime: { id: 'x', getURL: (p) => (FF ? 'moz-extension://x/' : 'chrome-extension://x/') + p, onConnect: { addListener: (f) => { onConnect = f; } }, onMessage: ev(), onInstalled: ev(), onStartup: ev() },
  action: { onClicked: ev() }, tabs: { onRemoved: ev(), sendMessage() {} },
  webRequest: { onHeadersReceived: ev(), onBeforeRequest: ev(), onBeforeSendHeaders: ev(), onCompleted: ev(), onErrorOccurred: ev() },
  storage: { local: { get: async () => ({}), set: async () => {}, remove: async () => {} }, session: {
    get: async (k) => { const o = {}; (Array.isArray(k) ? k : [k]).forEach((x) => { if (session.has(x)) o[x] = JSON.parse(session.get(x)); }); return o; },
    set: async (o) => { Object.keys(o).forEach((x) => session.set(x, JSON.stringify(o[x]))); } } },
  declarativeNetRequest: {
    updateSessionRules: async (o) => { (o.removeRuleIds || []).forEach((id) => rules.delete(id)); (o.addRules || []).forEach((r) => rules.set(r.id, JSON.parse(JSON.stringify(r)))); },
    getSessionRules: async () => Array.from(rules.values()).map((r) => JSON.parse(JSON.stringify(r))) }, scripting: {} };
const FTYP = new Uint8Array([0, 0, 0, 0x18, 0x66, 0x74, 0x79, 0x70, 0x69, 0x73, 0x6f, 0x6d]);
const ctx = { chrome, browser: undefined, globalThis: null, console, URL, AbortController, setTimeout, clearTimeout, btoa, atob, TextEncoder, TextDecoder, crypto: globalThis.crypto,
  fetch: async (u, o) => {
    calls.push({ u, cred: o.credentials, headers: Object.assign({}, o.headers || {}), rules: Array.from(rules.values()).map((r) => JSON.parse(JSON.stringify(r))) });
    let i = 0;
    return { status: 206, statusText: '', url: u, headers: new Map([['content-type', 'video/mp4']]), text: async () => 'ok',
      arrayBuffer: async () => new ArrayBuffer(0),
      body: { getReader: () => ({ read: async () => (i++ ? { done: true } : { done: false, value: FTYP }), cancel: async () => {} }) } };
  } };
ctx.globalThis = ctx;
vm.createContext(ctx);
const PSL = path.join(path.dirname(file), '..', 'vendor', 'psl.js');
ctx.importScripts = (...fl) => fl.forEach((f) => { if (!/^channel\//.test(f)) vm.runInContext(fs.readFileSync(f === 'psl.js' ? PSL : f, 'utf8'), ctx); });
if (FF) ctx.importScripts('psl.js');
vm.runInContext(fs.readFileSync(file, 'utf8'), ctx);

function req(sender, m, wait = 400) {
  return new Promise((res) => {
    const msgs = [];
    const port = { name: 'kadri-xhr', sender, postMessage: (x) => { msgs.push(x); if (x.t === 'type' || x.t === 'done' || x.t === 'error') res(msgs); },
      onDisconnect: { addListener() {} }, onMessage: { addListener: (f) => { port._f = f; } } };
    onConnect(port);
    // H1-NOGO N-H1-6: Sitzungswunsch wie vom Inhaltsskript (prelude.js: anonymous: !!o.anonymous) immer boolesch
    port._f(Object.assign({ t: 'req', method: 'GET', headers: {}, anonymous: false }, m));
    setTimeout(() => res(msgs), wait);
  });
}
async function run(sender, m) {
  const n = calls.length;
  const msgs = await req(sender, m);
  const c = calls.length > n ? calls[calls.length - 1] : null;
  return { fetched: calls.length - n, cred: c ? c.cred : null, headers: c ? c.headers : null, rules: c ? c.rules : [], msgs: msgs.map((x) => x.t + (x.msg ? ':' + x.msg : '') + (x.type ? ':' + x.type : '')) };
}
const out = [];
const ok = (name, cond, info) => { out.push(!!cond); console.log((cond ? 'OK   ' : 'FAIL ') + name + (cond ? '' : '  – ' + JSON.stringify(info))); };

// Absender wie von Chrome geliefert: Hauptfenster https://www.kadri-a.test (aktiv, Tab mit derselben Adresse)
const A = 'https://www.kadri-a.test/seite', AO = 'https://www.kadri-a.test';
const top = (o) => Object.assign({ id: 'x', frameId: 0, tab: { id: 7, url: A }, url: A, origin: AO, documentLifecycle: 'active', documentId: 'D0' }, o);
const frame = (url, tabUrl, o) => Object.assign({ id: 'x', frameId: 5, tab: { id: 7, url: tabUrl }, url, origin: new URL(url).origin, documentLifecycle: 'active', documentId: 'D5' }, o);
const SAME = 'https://cdn.kadri-a.test/datei';   // dieselbe Site, andere Origin
const SESSION = ['player-resolve', 'subtitle', 'attachment-probe', 'browser-download', 'helper-pull', 'diagnose'];
let seq = 0;
const tgt = () => SAME + (++seq);

(async () => {
  await new Promise((r) => setTimeout(r, 50));
  // ---------- Positivkontrollen: Erstkontext, freigegebener Zweck, dieselbe Site/Schema → Sitzung ----------
  if (!FF) {
    for (const p of SESSION) {
      const r = await run(top(), { url: tgt(), purpose: p });
      ok('positiv: Hauptfenster, Zweck ' + p + ', dieselbe Site → mit Sitzung (include)', r.fetched === 1 && r.cred === 'include', r);
    }
    let r = await run(top({ url: 'http://www.kadri-a.test/seite', origin: 'http://www.kadri-a.test', tab: { id: 7, url: 'http://www.kadri-a.test/seite' } }), { url: 'http://cdn.kadri-a.test/x.vtt', purpose: 'subtitle' });
    ok('positiv: http-Hauptfenster, http-Ziel derselben Site → mit Sitzung', r.fetched === 1 && r.cred === 'include', r);
    r = await run(top(), { url: 'https://cdn.kadri-a.test/typ' + (++seq) + '.mp4', purpose: 'media-type-probe' });
    ok('positiv: Typprobe im Erstkontext → genau ein angemeldeter Abruf', r.fetched === 1 && r.cred === 'include', r);
    r = await run(top({ url: 'https://a.github.io/v', origin: 'https://a.github.io', tab: { id: 7, url: 'https://a.github.io/v' } }), { url: 'https://a.github.io/x.vtt', purpose: 'subtitle' });
    ok('positiv: PSL a.github.io → eigene Adresse mit Sitzung', r.fetched === 1 && r.cred === 'include', r);
  }
  // ---------- Zweck: leer/unbekannt nie mit Sitzung (auch im Erstkontext) ----------
  // H1-Vertragsabschluss: Sitzungswunsch (false) ohne Sitzungsvertrag → Ablehnung ohne Abruf (keine Zustimmung zu anonym);
  // ausdrücklich anonym (true) → anonym (omit), wie bisher.
  for (const [label, p] of [['leer', ''], ['unbekannt', 'irgendwas'], ['fehlt', undefined], ['Objekt', { toString: () => 'subtitle' }]]) {
    const r = await run(top(), { url: tgt(), purpose: p });
    ok('Zweck ' + label + ' aus dem Hauptfenster, Sitzungswunsch → abgelehnt („Zweck ohne Sitzungsvertrag“), kein Abruf', r.fetched === 0 && r.msgs.join() === 'error:nicht erlaubt: Zweck ohne Sitzungsvertrag', r);
    const a = await run(top(), { url: tgt(), purpose: p, anonymous: true });
    ok('Zweck ' + label + ' aus dem Hauptfenster, ausdrücklich anonym → anonym (omit)', a.fetched === 1 && a.cred === 'omit', a);
  }
  const r0 = await run(top(), { url: tgt(), purpose: 'subtitle', anonymous: true });
  ok('anonymous:true des Aufrufers bleibt anonym (Erstkontext, freigegebener Zweck)', r0.fetched === 1 && r0.cred === 'omit', r0);
  // ---------- Kontexte: jeder freigegebene Zweck ohne Sitzung ----------
  const contexts = [
    ['iframe A unter fremder Hauptseite B (A→B)', frame('https://www.kadri-a.test/embed', 'https://www.kadri-b.test/')],
    ['verschachtelt A→B→A (iframe A, Tab A)', frame('https://www.kadri-a.test/embed', A)],
    ['iframe derselben Site, andere Origin', frame('https://sub.kadri-a.test/embed', A)],
    ['iframe derselben Origin', frame('https://www.kadri-a.test/embed2', A)],
    ['opakes Hauptfenster (CSP sandbox, origin "null")', top({ origin: 'null' })],
    ['Hauptfenster ohne sender.origin', top({ origin: undefined })],
    ['Hauptfenster ohne documentLifecycle', top({ documentLifecycle: undefined })],
    ['Hauptfenster ohne sender.url (kein Rückfall auf tab.url)', top({ url: undefined })],
    ['origin einer anderen Site als sender.url', top({ origin: 'https://evil.test' })],
    ['origin derselben Site, andere Origin als sender.url', top({ origin: 'https://cdn.kadri-a.test' })],
    ['origin mit anderem Schema als sender.url', top({ origin: 'http://www.kadri-a.test' })],
    ['documentLifecycle prerender', top({ documentLifecycle: 'prerender' })],
    ['documentLifecycle cached (Back/Forward-Cache)', top({ documentLifecycle: 'cached' })],
    ['documentLifecycle pending_deletion (Entladen)', top({ documentLifecycle: 'pending_deletion' })],
    ['frameId fehlt', top({ frameId: undefined })],
    ['frameId als Text "0"', top({ frameId: '0' })],
    ['kein Tab (Erweiterungsseite)', top({ tab: undefined })],
    ['Tab ohne Kennung', top({ tab: { url: A } })],
    ['Tab-Adresse fehlt', top({ tab: { id: 7 } })],
    ['Tab-Adresse andere Site (Navigation zwischen Port und Anfrage)', top({ tab: { id: 7, url: 'https://www.kadri-b.test/' } })],
    ['Tab-Adresse dieselbe Site, andere Origin', top({ tab: { id: 7, url: 'https://m.kadri-a.test/' } })],
    ['http-Dokument in https-Tab (inkonsistent)', top({ url: 'http://www.kadri-a.test/seite', origin: 'http://www.kadri-a.test' })],
    ['Absender einer anderen Erweiterung', top({ id: 'fremd' })],
  ];
  for (const [label, sender] of contexts) {
    for (const p of ['subtitle', 'browser-download', 'attachment-probe', 'helper-pull', 'player-resolve']) {
      const r = await run(sender, { url: tgt(), purpose: p });
      ok(label + ', Zweck ' + p + ' → keine Sitzung', r.cred !== 'include' && (r.fetched === 0 || r.cred === 'omit'), r);
    }
    const d = await run(sender, { url: tgt(), purpose: 'diagnose', anonymous: false });
    ok(label + ', Diagnose „mit Browsersitzung“ → gar keine Anfrage (anonym wäre irreführend)', d.fetched === 0, d);
    const da = await run(sender, { url: tgt(), purpose: 'diagnose', anonymous: true });
    ok(label + ', Diagnose ohne Sitzung (Variante A/B) → keine Sitzung', da.cred !== 'include', da);
    const tp = await run(sender, { url: 'https://cdn.kadri-a.test/tp' + (++seq) + '.mp4', purpose: 'media-type-probe' });
    ok(label + ', Typprobe → kein angemeldeter Abruf', tp.cred !== 'include', tp);
  }
  // ---------- Ziel: Schema, Site, PSL ----------
  for (const [label, url] of [['https-Dokument → http-Ziel derselben Site', 'http://cdn.kadri-a.test/x.vtt'],
    ['fremde Site', 'https://cdn.kadri-b.test/x.vtt'], ['PSL: github.io-Nachbar', 'https://b.github.io/x.vtt']]) {
    const s = /github/.test(label) ? top({ url: 'https://a.github.io/v', origin: 'https://a.github.io', tab: { id: 7, url: 'https://a.github.io/v' } }) : top();
    const r = await run(s, { url, purpose: 'subtitle' });
    ok('Ziel ' + label + ' → keine Sitzung', r.cred !== 'include', r);
  }
  // ---------- Kopfzeilen mit Anmeldedaten setzt Kadri nie (auch nicht anonym) ----------
  // (iframe: ausdrücklich anonym – ein Sitzungsauftrag würde seit H1-Abschluss vor dem Abruf abgelehnt)
  for (const [label, sender, p, anon] of [['Erstkontext', top(), 'subtitle', false], ['iframe, ausdrücklich anonym', frame('https://www.kadri-a.test/embed', 'https://www.kadri-b.test/'), 'subtitle', true], ['Zweck leer, ausdrücklich anonym', top(), '', true]]) {
    const r = await run(sender, { url: tgt(), purpose: p, anonymous: anon, headers: { Authorization: 'Basic eDp5', Cookie: 'a=b', 'Proxy-Authorization': 'x', cookie2: 'c' } });
    const hk = Object.keys(r.headers || {}).map((k) => k.toLowerCase());
    ok('Aufrufer-Köpfe Authorization/Cookie/Proxy-Authorization/Cookie2 (' + label + ') werden nicht gesendet', r.fetched === 1 && !hk.some((k) => /^(authorization|cookie|cookie2|proxy-authorization)$/.test(k)), r);
  }
  const rr = await run(top(), { url: tgt(), purpose: 'subtitle', headers: { Range: 'bytes=0-9', Referer: A } });
  ok('Positivkontrolle Köpfe: Range bleibt erhalten', rr.fetched === 1 && rr.headers && rr.headers.Range === 'bytes=0-9', rr);
  // ---------- Weiterleitung https → http derselben Site: Regel streicht die Anmeldung (nur Chrome/DNR) ----------
  if (!FF) {
    const r = await run(top(), { url: tgt(), purpose: 'subtitle' });
    const plain = r.rules.find((x) => x.id === 81);
    const rx = plain && new RegExp(plain.condition.regexFilter);
    ok('https-Sitzung: während der Kopfphase entfernt eine Regel Cookie/Authorization für http-Schritte zur selben Site',
      r.cred === 'include' && !!plain && rx.test('http://cdn.kadri-a.test/x') && !rx.test('https://cdn.kadri-a.test/x') &&
      (plain.condition.requestDomains || []).join() === 'kadri-a.test' && JSON.stringify(plain.action).includes('cookie') &&
      (plain.condition.initiatorDomains || []).join() === 'x' && (plain.condition.tabIds || []).join() === '-1', { cred: r.cred, plain });
    const r80 = r.rules.find((x) => x.id === 80);
    ok('Positivkontrolle: Regel 80 nimmt während der https-Sitzung genau diese Site aus', !!r80 && (r80.condition.excludedRequestDomains || []).join() === 'kadri-a.test', r80);
    await new Promise((res) => setTimeout(res, 50));
    ok('nach der Anfrage: keine Regel 81 mehr, Regel 80 ohne Ausnahme', !rules.has(81) && !((rules.get(80) || {}).condition || {}).excludedRequestDomains, Array.from(rules.keys()));
    const h = await run(top({ url: 'http://www.kadri-a.test/seite', origin: 'http://www.kadri-a.test', tab: { id: 7, url: 'http://www.kadri-a.test/seite' } }), { url: 'http://cdn.kadri-a.test/h.vtt', purpose: 'subtitle' });
    ok('http-Sitzung: keine http-Streichregel (sonst ginge die Sitzung der http-Seite verloren)', h.cred === 'include' && !h.rules.find((x) => x.id === 81), h);
  }
  // ---------- Firefox-Fassung: Absender ohne documentLifecycle/origin (Firefox) → nie Sitzung ----------
  if (FF) {
    const ffSender = { id: 'x', frameId: 0, tab: { id: 7, url: A }, url: A };
    for (const p of ['', 'subtitle', 'player-resolve']) {
      // H1-Vertragsabschluss: Sitzungswunsch ohne darstellbaren Kontext → Ablehnung ohne Abruf; ausdrücklich anonym → omit
      const r = await run(ffSender, { url: tgt(), purpose: p });
      ok('Firefox: Hauptfenster mit Firefox-Absenderangaben (ohne origin/documentLifecycle), Zweck "' + p + '", Sitzungswunsch → abgelehnt, kein Abruf (fail closed)', r.fetched === 0 && /^error:nicht erlaubt: (keine Sitzung in diesem Kontext|Zweck ohne Sitzungsvertrag)$/.test(r.msgs.join()), r);
      const a = await run(ffSender, { url: tgt(), purpose: p, anonymous: true });
      ok('Firefox: dieselben Angaben, Zweck "' + p + '", ausdrücklich anonym → anonym (omit)', a.fetched === 1 && a.cred === 'omit', a);
    }
    const r = await run(top(), { url: tgt(), purpose: 'subtitle' });
    ok('Firefox: vollständige Angaben + Zweck → dieselbe Grenze wie Chrome (include)', r.fetched === 1 && r.cred === 'include', r);
  }
  const pass = out.filter(Boolean).length;
  console.log('ERGEBNIS: ' + pass + ' von ' + out.length);
  process.exitCode = out.length && pass === out.length ? 0 : 1;
})().catch((e) => { console.log('ABBRUCH ' + ((e && e.stack) || e)); process.exitCode = 3; });
