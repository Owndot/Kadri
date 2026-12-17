// Angemeldete Typprobe im Hintergrund (chrome/background.js, Port kadri-xhr, Zweck media-type-probe) ohne Browser:
// echter Hintergrundcode mit nachgebauter Browser-Schnittstelle (wie guard_check.js). Ergänzt den End-zu-Ende-Prüfer
// tests/test_p0a_auth_type_probe_ext.py um Vertragsdetails, die dort nicht beobachtbar sind: feste Anfrage, PSL-Grenzen,
// Absender, Lesegrenze im Hintergrund, Form der Antwortnachricht, Regeln nach Erfolg, Fehler und Zeitüberschreitung.
//   node tests/type_probe_bridge_check.js chrome/background.js
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'background.js');
let onConnect = null;
const ev = () => ({ addListener() {} });
const rules = new Map();
const session = new Map();   // nachgebauter chrome.storage.session (überlebt das Neuladen des Hintergrunds)
let storeFail = false;
// Re-Audit MA6: chrome.storage.session ist in Chrome asynchron (IPC). storeDelay > 0 bildet diese Latenz nach – ein sofort
// antwortender Mock deckt fehlende Serialisierung der Reservierung nicht auf.
let storeDelay = 0;
const lag = () => (storeDelay > 0 ? new Promise((r) => setTimeout(r, storeDelay)) : null);
const sessionApi = {
  get: async (k) => { await lag(); if (storeFail) throw new Error('Speicher'); const o = {}; (Array.isArray(k) ? k : [k]).forEach((x) => { if (session.has(x)) o[x] = JSON.parse(session.get(x)); }); return o; },
  set: async (o) => { await lag(); if (storeFail) throw new Error('Speicher'); Object.keys(o).forEach((x) => session.set(x, JSON.stringify(o[x]))); },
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
// Absender wie von Chrome für das Inhaltsskript im Hauptfenster geliefert (H1: vollständige Angaben sind Pflicht für eine Sitzung)
const tab = (url) => ({ url, tab: { id: 7, url }, id: 'x', frameId: 0, origin: new URL(url).origin, documentLifecycle: 'active', documentId: 'D0' });
const probe = (url, extra) => Object.assign({ t: 'req', purpose: 'media-type-probe', url }, extra || {});
const out = [];
const ok = (name, cond, info) => { out.push(cond); console.log((cond ? 'OK   ' : 'FAIL ') + name + (cond ? '' : '  – ' + JSON.stringify(info))); };
const temp = () => Array.from(rules.keys()).filter((id) => id >= 1000 && id <= 900000);
const NONE = { o: {}, excluded: [], stats: {} };
const lastSince = (n) => (calls.length > n ? calls[calls.length - 1] : NONE);
const strip = () => (rules.get(80) || { condition: {} }).condition.excludedRequestDomains || [];

(async () => {
  await new Promise((r) => setTimeout(r, 50));
  // ---------- Erfolg: fester Vertrag, nur Typ zurück ----------
  respond = answer(206, FTYP);
  let n0 = calls.length;
  let msgs = await req(tab('https://www.example.com/watch'), probe('https://cdn.example.com/v.mp4?sig=1',
    { method: 'POST', headers: { Cookie: 'a=1', Authorization: 'Bearer x', Referer: 'https://evil.example/', Range: 'bytes=0-' }, data: 'x', anonymous: false, site: 'evil.example', responseType: 'arraybuffer', timeout: 999999 }));
  let c = lastSince(n0);
  ok('gleiche Site (Subdomain): genau ein Abruf, GET, nur Range 0-4095, credentials include, redirect error, no-store, kein Referrer',
    calls.length === n0 + 1 && c.o.method === 'GET' && JSON.stringify(c.o.headers) === '{"Range":"bytes=0-4095"}' && c.o.body === undefined &&
    c.o.credentials === 'include' && c.o.redirect === 'error' && c.o.cache === 'no-store' && c.o.referrerPolicy === 'no-referrer', c && c.o);
  ok('während des Abrufs: Regel 80 nimmt nur genau diese Site aus', JSON.stringify(c.excluded) === '["example.com"]', c.excluded);
  ok('Antwort: genau eine Nachricht {t:"type", type:"file"} – keine Köpfe, Stücke, Texte oder Adressen',
    msgs.length === 1 && JSON.stringify(msgs[0]) === '{"t":"type","type":"file"}', msgs);
  ok('nach dem Abruf: keine temporären Regeln, Regel 80 ohne Ausnahme', temp().length === 0 && strip().length === 0, { temp: temp(), strip: strip() });

  // Typen
  for (const [label, status, head, want] of [['EBML', 206, EBML, 'file'], ['#EXTM3U', 206, enc('#EXTM3U\n#EXT-X-VERSION:3\n'), 'hls'],
    ['BOM + #EXTM3U', 200, enc('﻿#EXTM3U\n'), 'hls'], ['MPD', 206, enc('<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011">'), 'dash'],
    ['HTML', 200, enc('<!doctype html><html>'), 'unknown'], ['403', 403, FTYP, 'unknown'], ['500', 500, FTYP, 'unknown'], ['404', 404, FTYP, 'unknown']]) {
    respond = answer(status, head);
    msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/t.mp4?case=' + encodeURIComponent(label + status)));
    ok('Klassifikation %s (HTTP %d) → %s'.replace('%s', label).replace('%d', status).replace('%s', want), msgs.length === 1 && msgs[0].t === 'type' && msgs[0].type === want, msgs);
  }

  // ---------- Lesegrenze: Range ignoriert, großer Körper ----------
  respond = answer(200, FTYP, { size: 65536, chunks: 512 });
  n0 = calls.length;
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/big.mp4'));
  c = lastSince(n0);
  ok('Range ignoriert (32 MiB in 64-KiB-Stücken): nach dem ersten Stück abgebrochen, Leser beendet, kein Vollpuffer, Typ file',
    !!c.stats && c.stats.reads === 1 && c.stats.cancelled && c.stats.aborted && !c.stats.full && msgs.length === 1 && msgs[0].type === 'file', c.stats);
  respond = answer(206, FTYP, { size: 1000, chunks: 10 });
  n0 = calls.length;
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/small.mp4'));
  c = lastSince(n0);
  ok('kleine Stücke: höchstens 4096 Bytes gelesen (5 Stücke à 1000), dann Abbruch', c.stats.reads === 5 && c.stats.cancelled, c.stats);

  // ---------- Kein Abruf: andere Site, PSL, Schema, privat, Absender, Zugangsdaten ----------
  const refused = [
    ['andere Site', tab('https://www.example.com/'), 'https://cdn.other.net/v.mp4'],
    ['github.io: andere Unterseite', tab('https://opfer.github.io/v'), 'https://angreifer.github.io/v.mp4'],
    ['eu.org: andere Unterseite', tab('https://alice.eu.org/v'), 'https://bob.eu.org/v.mp4'],
    ['co.uk: andere Site', tab('https://www.bbc.co.uk/'), 'https://other.co.uk/v.mp4'],
    ['https-Seite, http-Quelle (Herabstufung)', tab('https://www.example.com/'), 'http://cdn.example.com/v.mp4'],
    ['http-Seite, https-Quelle (anderes Schema)', tab('http://www.example.com/'), 'https://cdn.example.com/v.mp4'],
    ['privates Ziel von öffentlicher Seite', tab('https://www.example.com/'), 'http://192.168.0.1/v.mp4'],
    ['127.0.0.1 von öffentlicher Seite', tab('https://www.example.com/'), 'http://127.0.0.1:8791/v.mp4'],
    ['Absender ohne Tab (Erweiterungsseite)', { url: 'chrome-extension://x/popup.html', id: 'x' }, 'https://cdn.example.com/v.mp4'],
    ['Absender einer anderen Erweiterung', { url: 'https://www.example.com/', tab: { id: 1 }, id: 'fremd' }, 'https://cdn.example.com/v.mp4'],
    ['Zugangsdaten in der Adresse', tab('https://www.example.com/'), 'https://u:p@cdn.example.com/v.mp4'],
    ['kein http(s)', tab('https://www.example.com/'), 'file:///etc/passwd'],
    ['Adresse ist kein Text', tab('https://www.example.com/'), { toString: () => 'https://cdn.example.com/v.mp4' }],
  ];
  for (const [label, sender, url] of refused) {
    respond = answer(206, FTYP);
    n0 = calls.length;
    msgs = await req(sender, probe(url));
    ok('kein Abruf: ' + label, calls.length === n0 && msgs.length === 1 && (msgs[0].t === 'type' ? msgs[0].type === 'unknown' : msgs[0].t === 'error') &&
      !JSON.stringify(msgs).includes('example') && !JSON.stringify(msgs).includes('github'), { fetched: calls.length - n0, msgs });
  }
  ok('nach den Ablehnungen: keine temporären Regeln, Regel 80 ohne Ausnahme', temp().length === 0 && strip().length === 0, { temp: temp(), strip: strip() });
  respond = answer(206, FTYP);
  n0 = calls.length;
  msgs = await req(tab('http://192.168.0.5:8096/web'), probe('http://192.168.0.5:8096/Videos/1.mp4'));
  ok('Seite selbst im eigenen Netz, gleiche Adresse: erlaubt (bestehende exakte Freigabe), danach zurückgesetzt',
    calls.length === n0 + 1 && msgs[0] && msgs[0].type === 'file' && temp().length === 0 && strip().length === 0, { msgs, temp: temp() });
  n0 = calls.length;
  msgs = await req(tab('http://127.0.0.1:8790/mp4.html'), probe('http://127.0.0.1:8791/videos/login.mp4?auth=1'));
  ok('IP-Seite, anderer Port derselben IP: gleiche Site, angemeldet', calls.length === n0 + 1 && lastSince(n0).o.credentials === 'include' && msgs[0] && msgs[0].type === 'file', msgs);

  // ---------- Fehler, Zeitgrenze: Regeln zurückgesetzt ----------
  respond = answer(0, FTYP, { throws: true });
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/x.mp4'));
  // (Fehlerweg: die Meldung geht vor dem finally-Zweig hinaus, der die Regeln zurücksetzt; headerGate bleibt bis dahin
  // belegt, kein anderer Abruf nutzt die Ausnahme. Darum kurz warten, dann den Endzustand prüfen.)
  await new Promise((r) => setTimeout(r, 100));
  ok('Abruf scheitert (z. B. Weiterleitung bei redirect:error): Fehlermeldung ohne Adresse, Regeln zurückgesetzt',
    msgs.length === 1 && msgs[0].t === 'error' && !/example/.test(JSON.stringify(msgs)) && temp().length === 0 && strip().length === 0, { msgs, strip: strip() });
  respond = answer(0, FTYP, { never: true });
  const t0 = Date.now();
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/slow.mp4'), 12000);
  const elapsed = Date.now() - t0;
  await new Promise((r) => setTimeout(r, 100));
  ok('Zeitgrenze 10 s: abgebrochen (%d ms), Regeln zurückgesetzt'.replace('%d', elapsed),
    msgs.length === 1 && msgs[0].t === 'error' && msgs[0].timeout === true && elapsed < 11500 && temp().length === 0 && strip().length === 0, { msgs, strip: strip() });

  // ---------- Gedächtnis: höchstens ein angemeldeter Versuch je Adresse ----------
  for (const [label, resp, url] of [['nach Erfolg (file)', answer(206, FTYP), 'https://cdn.example.com/once-ok.mp4'],
    ['nach 403', answer(403, FTYP), 'https://cdn.example.com/once-403.mp4'], ['nach Fehler', answer(0, FTYP, { throws: true }), 'https://cdn.example.com/once-err.mp4']]) {
    respond = resp;
    n0 = calls.length;
    const first = await req(tab('https://www.example.com/'), probe(url));
    await new Promise((r) => setTimeout(r, 50));
    respond = answer(206, enc('#EXTM3U\n'));
    const again = await req(tab('https://other.example.com/'), probe(url + '#t=1'));
    // B-1: das Gedächtnis drosselt nur – ein früheres 'file' wird nie zurückgegeben (sonst gäbe es einen fremden Vorgang frei)
    const want = first[0] && first[0].t === 'type' && (first[0].type === 'hls' || first[0].type === 'dash') ? first[0].type : 'unknown';
    ok('Gedächtnis %s: zweiter Versuch (anderes Dokument, Fragment) ohne Abruf, nie ein früheres file'.replace('%s', label),
      calls.length === n0 + 1 && again.length === 1 && !!again[0] && again[0].t === 'type' && again[0].type === want, { fetched: calls.length - n0, first, again });
  }
  respond = answer(206, FTYP);
  n0 = calls.length;
  await req(tab('https://www.other.net/'), probe('https://cdn.example.com/once-ok.mp4'));
  ok('Gedächtnis ersetzt nicht die Site-Prüfung: fremdes Dokument erhält keinen Abruf und keinen gemerkten Typ', calls.length === n0, {});

  // ---------- B-1: restriktives Gedächtnis bleibt verschärfend ----------
  respond = answer(206, enc('#EXTM3U\n'));
  n0 = calls.length;
  await req(tab('https://www.example.com/'), probe('https://cdn.example.com/mem-hls.mp4'));
  respond = answer(206, FTYP);
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/mem-hls.mp4'));
  ok('B-1 Gedächtnis hls: zweiter Versuch ohne Abruf liefert hls (verschärfend), nie file', calls.length === n0 + 1 && msgs[0] && msgs[0].type === 'hls', msgs);

  // ---------- B-4: Drosselung im Sitzungsspeicher, Neustart, Parallelität, Fehler, TTL ----------
  respond = answer(206, FTYP);
  n0 = calls.length;
  await req(tab('https://www.example.com/'), probe('https://cdn.example.com/restart.mp4?sig=geheim'));
  restartWorker();
  await new Promise((r) => setTimeout(r, 50));
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/restart.mp4?sig=geheim'));
  ok('B-4 Neustart des Service Workers: kein zweiter Abruf innerhalb der Sperrzeit, Ergebnis unknown', calls.length === n0 + 1 && msgs[0] && msgs[0].type === 'unknown', { fetched: calls.length - n0, msgs });
  const stored = JSON.stringify(Array.from(session.entries()));
  ok('B-4 Sitzungsspeicher ohne Adresse, Query, Cookie oder positiven Typ', !/restart|geheim|example|file|cookie/i.test(stored) && stored.length > 2, stored.slice(0, 200));
  // parallel
  respond = (u, o, c) => new Promise((res) => setTimeout(() => res(answer(206, FTYP)(u, o, c)), 300));
  n0 = calls.length;
  const par = await Promise.all([1, 2, 3, 4].map(() => req(tab('https://www.example.com/'), probe('https://cdn.example.com/par.mp4'), 2000)));
  ok('B-4 vier gleichzeitige Anfragen derselben Adresse: genau ein Abruf', calls.length === n0 + 1 && par.filter((m) => m[0] && m[0].type === 'file').length === 1,
    { fetched: calls.length - n0, types: par.map((m) => m[0] && m[0].type) });
  // Re-Audit MA6: dieselbe Gleichzeitigkeit mit asynchronem Speicher (15 ms je Zugriff) und vier bzw. acht Reservierungen
  for (const k of [4, 8]) {
    storeDelay = 15;
    n0 = calls.length;
    const parA = await Promise.all(Array.from({ length: k }, () => req(tab('https://www.example.com/'), probe('https://cdn.example.com/par-async-' + k + '.mp4'), 2500)));
    storeDelay = 0;
    ok('B-4 %d gleichzeitige Reservierungen bei asynchronem Speicher (15 ms): genau ein Abruf, genau eine file-Antwort'.replace('%d', k),
      calls.length === n0 + 1 && parA.filter((m) => m[0] && m[0].type === 'file').length === 1, { fetched: calls.length - n0, types: parA.map((m) => m[0] && m[0].type) });
  }
  // Speicherfehler: kein Abruf
  respond = answer(206, FTYP);
  storeFail = true;
  n0 = calls.length;
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/storefail.mp4'));
  storeFail = false;
  ok('B-4 Speicherfehler: kein Abruf, unknown (das Limit öffnet sich nicht)', calls.length === n0 && msgs[0] && msgs[0].type === 'unknown', { fetched: calls.length - n0, msgs });
  // TTL – H2 (Wiederöffnen): Die volle Sperre von 10 min gilt für jeden Versuch ohne bestätigte Datei (hier 403). Nach einer
  // bestätigten Datei ist ein neuer Versuch frühestens nach 30 s möglich (eigener Fall darunter; tests/h2_probe_throttle_check.js).
  respond = answer(403, FTYP);
  n0 = calls.length;
  await req(tab('https://www.example.com/'), probe('https://cdn.example.com/ttl.mp4'));
  clockShift = 599000;
  await req(tab('https://www.example.com/'), probe('https://cdn.example.com/ttl.mp4'));
  const before = calls.length - n0;
  respond = answer(206, FTYP);
  clockShift = 601000;
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/ttl.mp4'));
  clockShift = 0;
  ok('B-4 Sperrzeit ohne bestätigte Datei (403): nach 9:59 kein Abruf, nach 10:01 ein neuer zulässiger Versuch', before === 1 && calls.length - n0 === 2 && msgs[0] && msgs[0].type === 'file', { before, total: calls.length - n0 });
  // H2 Wiederöffnen nach bestätigter Datei: vor 30 s gesperrt (kein früheres file als Ergebnis), ab 30 s genau ein neuer Abruf
  n0 = calls.length;
  await req(tab('https://www.example.com/'), probe('https://cdn.example.com/reopen.mp4'));
  clockShift = 29000;
  const early = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/reopen.mp4'));
  const beforeR = calls.length - n0;
  clockShift = 31000;
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/reopen.mp4'));
  clockShift = 0;
  ok('H2 Wiederöffnen nach bestätigter Datei: nach 29 s kein Abruf (unknown), nach 31 s genau ein neuer Abruf (file)',
    beforeR === 1 && early[0] && early[0].type === 'unknown' && calls.length - n0 === 2 && msgs[0] && msgs[0].type === 'file',
    { beforeR, early: early[0] && early[0].type, total: calls.length - n0 });
  // voll: aktive Einträge werden nicht verdrängt
  respond = answer(403, FTYP);
  for (let i = 0; i < 300; i++) await req(tab('https://www.example.com/'), probe('https://cdn.example.com/full/' + i + '.mp4'), 200);
  respond = answer(206, FTYP);
  n0 = calls.length;
  msgs = await req(tab('https://www.example.com/'), probe('https://cdn.example.com/full/0.mp4'));
  ok('B-4 volle Sperrliste: ältester aktiver Eintrag bleibt gesperrt (kein Verdrängen), kein Abruf', calls.length === n0 && msgs[0] && msgs[0].type === 'unknown', { fetched: calls.length - n0 });
  session.clear();

  // ---------- Re-Audit MA5: Regel 80 nach hartem Stopp in der Kopfphase – der neue Hintergrund bereinigt die Ausnahme ----------
  // (Geprüft wird der Regelzustand selbst, nicht nur das Fehlen eines Folgeabrufs.)
  respond = answer(206, FTYP, { never: true });
  req(tab('https://www.example.com/'), probe('https://cdn.example.com/hardstop.mp4'), 300);
  await new Promise((r) => setTimeout(r, 100));
  const duringStop = strip().slice();
  respond = answer(206, FTYP);
  restartWorker();
  await new Promise((r) => setTimeout(r, 100));
  ok('MA5 Regel 80: Ausnahme der Kopfphase stand (Voraussetzung) und ist nach dem Start des neuen Hintergrunds entfernt',
    duringStop.length === 1 && strip().length === 0 && temp().length === 0, { during: duringStop, after: strip(), temp: temp() });
  session.clear();

  // ---------- B-2: nur Erstkontext; player-resolve aus eingebetteten Dokumenten anonym ----------
  const frame = (url, top, extra) => Object.assign({ url, tab: { id: 7, url: top }, id: 'x', frameId: 3 }, extra || {});
  for (const [label, sender] of [
    ['iframe derselben Site unter fremder Hauptseite', frame('https://www.example.com/v', 'https://www.other.net/')],
    ['iframe derselben Site unter Hauptseite derselben Site (verschachtelt nicht nachweisbar)', frame('https://www.example.com/v', 'https://www.example.com/')],
    ['Hauptfenster mit opaker Herkunft (Sandbox)', Object.assign(tab('https://www.example.com/'), { origin: 'null' })],
    ['Hauptfenster, Tab-Adresse anderer Site (Navigation)', { url: 'https://www.example.com/', tab: { id: 7, url: 'https://www.other.net/' }, id: 'x', frameId: 0 }],
    ['Dokument nicht aktiv (z. B. Vorab-Rendering)', Object.assign(tab('https://www.example.com/'), { documentLifecycle: 'prerender' })],
  ]) {
    respond = answer(206, FTYP);
    n0 = calls.length;
    msgs = await req(sender, probe('https://cdn.example.com/b2-' + label.length + '.mp4'));
    ok('B-2 Typprobe abgelehnt ohne Abruf: ' + label, calls.length === n0 && msgs[0] && msgs[0].type === 'unknown', { fetched: calls.length - n0, msgs });
  }
  respond = (u, o, cc) => Promise.resolve({ status: 206, statusText: '', url: u, headers: new Map([['content-type', 'video/mp4']]), text: async () => 'x' });
  // H1-Abschluss: Sitzungsauftrag (anonymous false) aus eingebettetem/opakem Dokument → vor dem Abruf abgelehnt (bis 2068173:
  // anonym ausgeführt); ausdrücklich anonym → omit; Erstkontext derselben Site → angemeldet
  for (const [label, sender, anon, want] of [
    ['player-resolve aus iframe unter fremder Hauptseite: Sitzungsauftrag abgelehnt', frame('https://www.example.com/v', 'https://www.other.net/'), false, 'refused'],
    ['player-resolve aus iframe unter fremder Hauptseite, ausdrücklich anonym: anonym', frame('https://www.example.com/v', 'https://www.other.net/'), true, 'omit'],
    ['player-resolve aus Hauptfenster derselben Site: angemeldet', tab('https://www.example.com/'), false, 'include'],
    ['player-resolve aus opakem Hauptfenster: Sitzungsauftrag abgelehnt', Object.assign(tab('https://www.example.com/'), { origin: 'null' }), false, 'refused'],
    ['player-resolve aus opakem Hauptfenster, ausdrücklich anonym: anonym', Object.assign(tab('https://www.example.com/'), { origin: 'null' }), true, 'omit'],
  ]) {
    n0 = calls.length;
    msgs = await req(sender, { t: 'req', method: 'GET', url: 'https://cdn.example.com/res.mp4', headers: { Range: 'bytes=0-1' }, purpose: 'player-resolve', anonymous: anon });   // wie prelude.js: !!o.anonymous
    if (want === 'refused') { ok('B-2 ' + label, calls.length === n0 && msgs.length === 1 && msgs[0].t === 'error' && /keine Sitzung in diesem Kontext/.test(msgs[0].msg), { fetched: calls.length - n0, msgs }); continue; }
    c = lastSince(n0);
    ok('B-2 ' + label, calls.length === n0 + 1 && c.o.credentials === want, { cred: c && c.o.credentials });
  }

  // ---------- Normale Aufrufer unverändert ----------
  respond = (u, o, cc) => Promise.resolve({ status: 200, statusText: 'OK', url: u, headers: new Map([['content-type', 'text/plain']]), text: async () => 'ok' });
  n0 = calls.length;
  // H1-Vertragsabschluss: prelude.js gibt anonymous nur als Boolean weiter – ein normaler (anonymer) GM-Abruf trägt true
  msgs = await req(tab('https://www.example.com/'), { t: 'req', method: 'GET', url: 'https://cdn.example.com/a.vtt', headers: {}, anonymous: true });
  c = lastSince(n0);
  ok('normaler GM-Abruf (ausdrücklich anonym) unverändert: folgt Weiterleitungen, liefert head/done mit Text',
    c && c.o.redirect === 'follow' && msgs.some((x) => x.t === 'head') && msgs.some((x) => x.t === 'done' && x.text === 'ok'), { o: c && c.o, msgs: msgs.map((x) => x.t) });
  n0 = calls.length;
  msgs = await req(tab('https://www.example.com/'), { t: 'req', method: 'GET', url: 'https://cdn.example.com/b.vtt', headers: {} });
  ok('GM-Abruf ohne anonymous (unklarer Wunsch): abgelehnt („Sitzungswunsch unklar“), kein Abruf',
    calls.length === n0 && msgs.length === 1 && msgs[0].t === 'error' && msgs[0].msg === 'nicht erlaubt: Sitzungswunsch unklar' && msgs[0].code === 'session', msgs);

  const pass = out.filter(Boolean).length;
  console.log('ERGEBNIS: %d von %d', pass, out.length);
  process.exit(pass === out.length ? 0 : 1);
})();
