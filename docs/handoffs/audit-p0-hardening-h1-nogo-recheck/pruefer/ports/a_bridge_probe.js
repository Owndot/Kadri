// Unabhängiger Auditprüfer H1 (P2-2/P3-2): echter Hintergrundcode (chrome/background.js bzw. firefox/background.js) in einer
// eigenen vm-Welt mit EIGENEM Browser-Nachbau (nicht aus den Entwicklerprüfern übernommen). Der Nachbau hält jede
// asynchrone Stelle (storage.session, DNR-Aufrufe) steuerbar, damit Porttrennung, DNR-Fehler und Wettläufe genau an
// einer bestimmten Stelle ausgelöst werden können.
//   node a_bridge_probe.js <repo> [chrome|firefox]
// Messgrößen je Fall: Anzahl fetch-Aufrufe, credentials, ob das AbortSignal beim Aufruf schon abgebrochen war (dann sendet
// ein echter Browser nichts), übergebene Köpfe, Regelstand (80/81/Freigaben) zum Zeitpunkt des Aufrufs und danach.
// Ausgabe: OK/FAIL/INFO je Zusicherung; „INFO“ = beobachtetes Verhalten ohne vorab festgelegte Erwartung (Befundgrundlage).
// Exit 0 nur bei vollständigem Lauf ohne FAIL; 1 bei FAIL; 3 unvollständig.
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
process.exitCode = 3;
const repo = path.resolve(process.argv[2] || '.');
const which = process.argv[3] || 'chrome';
const FF = which === 'firefox';
const file = path.join(repo, which, 'background.js');
const PSL = path.join(repo, 'vendor', 'psl.js');

const res = { ok: 0, fail: 0, info: 0 };
const ok = (name, cond, info) => { res[cond ? 'ok' : 'fail']++; console.log((cond ? 'OK   ' : 'FAIL ') + name + (cond ? '' : '  – ' + JSON.stringify(info))); };
const note = (name, info) => { res.info++; console.log('INFO ' + name + '  – ' + JSON.stringify(info)); };

function world() {
  const W = { rules: new Map(), store: new Map(), calls: [], onConnect: null, listeners: {}, hooks: {} };
  const ev = (n) => ({ addListener: (f) => { (W.listeners[n] = W.listeners[n] || []).push(f); } });
  const delay = async (k) => { const h = W.hooks[k]; if (h) await h(); };
  const clone = (x) => JSON.parse(JSON.stringify(x));
  const dnr = {
    updateSessionRules: async (o) => {
      await delay('dnr:before');
      if (W.hooks['dnr:fail'] && W.hooks['dnr:fail'](o)) throw new Error('DNR-Fehler (simuliert)');
      for (const id of o.removeRuleIds || []) W.rules.delete(id);
      for (const r of o.addRules || []) W.rules.set(r.id, clone(r));
      await delay('dnr:after');
    },
    getSessionRules: async () => { await delay('dnr:get'); return Array.from(W.rules.values()).map(clone); },
  };
  const chrome = {
    runtime: { id: 'ext', getURL: (p) => (FF ? 'moz-extension://ext/' : 'chrome-extension://ext/') + p,
      onConnect: { addListener: (f) => { W.onConnect = f; } }, onMessage: ev('msg'), onInstalled: ev('inst'), onStartup: ev('start') },
    action: { onClicked: ev('click') }, tabs: { onRemoved: ev('tabrm'), sendMessage: async () => null, get: async () => null },
    webRequest: { onHeadersReceived: ev('wr:hr'), onBeforeRequest: ev('wr:br'), onBeforeSendHeaders: ev('wr:bsh'), onCompleted: ev('wr:c'), onErrorOccurred: ev('wr:e') },
    storage: { local: { get: async () => ({}), set: async () => {}, remove: async () => {} }, session: {
      get: async (k) => { await delay('store:get'); const o = {}; (Array.isArray(k) ? k : [k]).forEach((x) => { if (W.store.has(x)) o[x] = clone(W.store.get(x)); }); return o; },
      set: async (o) => { await delay('store:set'); Object.keys(o).forEach((x) => W.store.set(x, clone(o[x]))); } } },
    declarativeNetRequest: FF ? undefined : dnr, scripting: {},
  };
  const FTYP = new Uint8Array([0, 0, 0, 0x18, 0x66, 0x74, 0x79, 0x70, 0x69, 0x73, 0x6f, 0x6d]);
  const ctx = { chrome, browser: FF ? chrome : undefined, console: { log() {}, warn() {}, error() {} }, URL, AbortController, setTimeout, clearTimeout, btoa, atob,
    TextEncoder, TextDecoder, crypto: globalThis.crypto, performance,
    fetch: async (u, o) => {
      const c = { u, cred: o.credentials, aborted: !!(o.signal && o.signal.aborted), headers: Object.assign({}, o.headers || {}), redirect: o.redirect,
        rules: Array.from(W.rules.values()).map(clone), t: Date.now() };
      W.calls.push(c);
      if (c.aborted) throw new Error('abgebrochen (Signal)');
      await delay('fetch');
      let i = 0;
      return { status: 206, statusText: '', url: u, headers: new Map([['content-type', 'video/mp4']]), text: async () => 'ok', arrayBuffer: async () => new ArrayBuffer(0),
        body: { getReader: () => ({ read: async () => (i++ ? { done: true } : { done: false, value: FTYP }), cancel: async () => {} }) } };
    } };
  ctx.globalThis = ctx; ctx.self = ctx;
  vm.createContext(ctx);
  ctx.importScripts = (...fl) => fl.forEach((f) => { if (!/^channel\//.test(f)) vm.runInContext(fs.readFileSync(f === 'psl.js' ? PSL : path.join(repo, which, f), 'utf8'), ctx); });
  if (FF) ctx.importScripts('psl.js');
  vm.runInContext(fs.readFileSync(file, 'utf8'), ctx, { filename: file });
  W.ctx = ctx;
  return W;
}

// Port wie runtime.Port: sender (vom Browser), onDisconnect auslösbar
function open(W, sender) {
  const p = { name: 'kadri-xhr', sender, msgs: [], dis: [], on: null,
    postMessage: (x) => { p.msgs.push(x); }, onDisconnect: { addListener: (f) => p.dis.push(f) }, onMessage: { addListener: (f) => { p.on = f; } },
    disconnect: () => p.dis.forEach((f) => f()) };
  W.onConnect(p);
  return p;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function send(W, sender, m, wait = 120) {
  const n = W.calls.length;
  const p = open(W, sender);
  p.on(Object.assign({ t: 'req', method: 'GET', headers: {}, anonymous: false }, m));
  await sleep(wait);
  const c = W.calls.slice(n);
  return { p, calls: c, sent: c.filter((x) => !x.aborted), cred: c.length ? c[c.length - 1].cred : null, msgs: p.msgs.map((x) => x.t + (x.msg ? ':' + x.msg : '') + (x.type ? ':' + x.type : '')) };
}
const rulesNow = (W) => Array.from(W.rules.values());
const r80 = (W) => W.rules.get(80), r81 = (W) => W.rules.get(81);

const A = 'https://www.audit-a.example/seite', AO = 'https://www.audit-a.example';
const TGT = 'https://cdn.audit-a.example/datei';
const top = (o) => Object.assign({ id: 'ext', frameId: 0, tab: { id: 3, url: A }, url: A, origin: AO, documentLifecycle: 'active', documentId: 'DOC-1' }, o || {});

(async () => {
  let W = world();
  await sleep(30);
  if (!FF) {
    // ---------- Positivkontrolle ----------
    let r = await send(W, top(), { url: TGT + '?p', purpose: 'subtitle' });
    ok('Positiv: Hauptfenster, subtitle, dieselbe Site → genau ein Abruf mit include', r.sent.length === 1 && r.cred === 'include', r);
    ok('Positiv: nach dem Abruf Regel 80 ohne Ausnahme, keine Regel 81', r80(W) && !r80(W).condition.excludedRequestDomains && !r81(W), rulesNow(W));
    r = await send(W, top(), { url: TGT + '?d', purpose: 'diagnose' });
    ok('Positiv: Diagnose C im Erstkontext → include', r.sent.length === 1 && r.cred === 'include', r);

    // ---------- P3-2: documentId ----------
    for (const [label, o] of [['documentId fehlt', { documentId: undefined }], ['documentId Zahl', { documentId: 5 }], ['documentId leer', { documentId: '' }]]) {
      r = await send(W, top(o), { url: TGT + '?doc', purpose: 'subtitle' });
      note('P3-2 ' + label + ' (Hauptfenster sonst vollständig) → credentials', { sent: r.sent.length, cred: r.cred });
    }
    // ---------- P3-2: falsche Typen / Schreibweisen der Absenderangaben ----------
    const neg = [
      ['frameId "0" (Text)', { frameId: '0' }], ['frameId -1', { frameId: -1 }], ['frameId 0.5', { frameId: 0.5 }], ['frameId NaN', { frameId: NaN }],
      ['frameId fehlt', { frameId: undefined }], ['tab.id "3"', { tab: { id: '3', url: A } }], ['tab.id -1', { tab: { id: -1, url: A } }],
      ['tab fehlt', { tab: undefined }], ['tab.url fehlt', { tab: { id: 3 } }], ['tab.url about:blank', { tab: { id: 3, url: 'about:blank' } }],
      ['documentLifecycle "Active"', { documentLifecycle: 'Active' }], ['documentLifecycle fehlt', { documentLifecycle: undefined }],
      ['documentLifecycle prerender', { documentLifecycle: 'prerender' }], ['documentLifecycle cached', { documentLifecycle: 'cached' }],
      ['documentLifecycle pending_deletion', { documentLifecycle: 'pending_deletion' }],
      ['origin mit Schrägstrich', { origin: AO + '/' }], ['origin Großschreibung', { origin: 'HTTPS://WWW.AUDIT-A.EXAMPLE' }], ['origin "null"', { origin: 'null' }],
      ['origin fehlt', { origin: undefined }], ['origin http statt https', { origin: 'http://www.audit-a.example' }],
      ['origin andere Origin derselben Site', { origin: 'https://cdn.audit-a.example' }],
      ['sender.url Objekt mit toString', { url: { toString: () => A } }], ['sender.url fehlt', { url: undefined }],
      ['sender.url blob:', { url: 'blob:' + AO + '/0b1c', origin: AO }], ['sender.url about:blank (Origin geerbt)', { url: 'about:blank', origin: AO }],
      ['sender.url data:', { url: 'data:text/html,x', origin: 'null' }], ['sender.id fremd', { id: 'other' }], ['sender.id fehlt', { id: undefined }],
      ['Tab-Adresse andere Origin derselben Site', { tab: { id: 3, url: 'https://cdn.audit-a.example/' } }],
      ['Tab-Adresse http (Dokument https)', { tab: { id: 3, url: 'http://www.audit-a.example/seite' } }],
      ['iframe frameId 4 (sonst vollständig, Tab derselben Origin)', { frameId: 4 }],
    ];
    for (const [label, o] of neg) {
      r = await send(W, top(o), { url: TGT + '?n', purpose: 'subtitle' });
      ok('P3-2 ' + label + ' → keine Sitzung (omit) oder kein Abruf', r.sent.every((c) => c.cred === 'omit'), { cred: r.cred, msgs: r.msgs });
      const d = await send(W, top(o), { url: TGT + '?nd', purpose: 'diagnose' });
      ok('P3-2 ' + label + ' → Diagnose C: kein Abruf', d.sent.length === 0, { cred: d.cred, msgs: d.msgs });
    }
    // Origin mit Standardport ist dieselbe Origin
    r = await send(W, top({ url: 'https://www.audit-a.example:443/seite' }), { url: TGT + '?port', purpose: 'subtitle' });
    note('P3-2 sender.url mit :443 (Origin gleich) → credentials', { cred: r.cred });

    // ---------- P2-2: Zweck- und anonymous-Verwechslungen ----------
    const purp = [['Array ["subtitle"]', ['subtitle']], ['"Subtitle"', 'Subtitle'], ['" subtitle"', ' subtitle'], ['"__proto__"', '__proto__'],
      ['"constructor"', 'constructor'], ['"hasOwnProperty"', 'hasOwnProperty'], ['null', null], ['Zahl 1', 1], ['Objekt', { toString: () => 'subtitle' }], ['fehlt', undefined]];
    for (const [label, p] of purp) {
      r = await send(W, top(), { url: TGT + '?pp', purpose: p });
      ok('P2-2 Zweck ' + label + ' → anonym', r.sent.length === 1 && r.cred === 'omit', { cred: r.cred, msgs: r.msgs });
    }
    for (const [label, a] of [['true', true], ['"true"', 'true'], ['1', 1], ['false', false], ['null', null]]) {
      r = await send(W, top(), { url: TGT + '?an', purpose: 'subtitle', anonymous: a });
      note('P2-2 anonymous=' + label + ' (Erstkontext, subtitle) → credentials', { cred: r.cred });
    }
    r = await send(W, top(), { url: 'https://user:pw@cdn.audit-a.example/x', purpose: 'subtitle' });
    ok('P2-2 Ziel mit Zugangsdaten in der URL → keine Sitzung', r.sent.every((c) => c.cred === 'omit'), r);
    r = await send(W, top(), { url: 'http://cdn.audit-a.example/x', purpose: 'subtitle' });
    ok('P2-2 https-Dokument → http-Ziel derselben Site → anonym', r.sent.every((c) => c.cred === 'omit'), r);
    r = await send(W, top(), { url: 'https://cdn.audit-b.example/x', purpose: 'subtitle' });
    ok('P2-2 Ziel fremde Site → anonym', r.sent.every((c) => c.cred === 'omit'), r);
    r = await send(W, top({ url: 'https://alice.github.io/s', origin: 'https://alice.github.io', tab: { id: 3, url: 'https://alice.github.io/s' } }), { url: 'https://bob.github.io/x', purpose: 'subtitle' });
    ok('P2-2 PSL: alice.github.io → bob.github.io → anonym', r.sent.every((c) => c.cred === 'omit'), r);

    // ---------- P2-2: Köpfe des Aufrufers ----------
    const hdr = { cookie: 'a=1', COOKIE: 'b=1', CoOkIe2: 'c', authorization: 'Basic eDp5', 'PROXY-AUTHORIZATION': 'x', 'Proxy-Authorization': 'y', 'X-Cookie': 'z', Referer: 'https://www.audit-a.example/r' };
    for (const anon of [false, true]) {
      r = await send(W, top(), { url: TGT + '?h' + anon, purpose: 'subtitle', anonymous: anon, headers: hdr });
      const names = r.sent.length ? Object.keys(r.sent[0].headers) : [];
      ok('P2-2 Aufrufer-Köpfe (anonymous ' + anon + '): keine Cookie/Cookie2/Authorization/Proxy-Authorization in beliebiger Schreibweise',
        r.sent.length === 1 && !names.some((n) => /^(cookie2?|authorization|proxy-authorization)$/i.test(n.trim())), names);
      note('P2-2 Aufrufer-Köpfe (anonymous ' + anon + '): übrig', names);
    }
    // Namen mit Leerraum: fetch würde ungültige Namen ablehnen; hier nur, ob Kadri sie durchreicht
    r = await send(W, top(), { url: TGT + '?ws', purpose: 'subtitle', headers: { ' cookie': 'a', 'cookie ': 'b', 'authorization\t': 'c' } });
    note('P2-2 Kopfnamen mit Leerraum (ungültige Namen; echter fetch wirft) → an fetch übergeben', r.sent.length ? Object.keys(r.sent[0].headers) : r.msgs);

    // ---------- Lebensdauer: Porttrennung an jeder asynchronen Stelle ----------
    const stages = [
      ['während der Reservierung der Typprobe (storage.session)', 'store:get', { purpose: 'media-type-probe', url: TGT + '?tp1' }],
      ['während der DNR-Installation (Regel 80/81)', 'dnr:before', { purpose: 'subtitle', url: TGT + '?s1' }],
      ['nach der DNR-Installation, vor Referer-Regel', 'dnr:after', { purpose: 'subtitle', url: TGT + '?s2', headers: { Referer: A } }],
    ];
    for (const [label, hook, m] of stages) {
      W = world(); await sleep(30);
      let port = null, fired = false;
      W.hooks[hook] = async () => { if (!fired && port) { fired = true; port.disconnect(); } };
      const n = W.calls.length;
      port = open(W, top());
      port.on(Object.assign({ t: 'req', method: 'GET', headers: {}, anonymous: false }, m));
      await sleep(200);
      const c = W.calls.slice(n);
      ok('Lebensdauer: Trennung ' + label + ' → keine gesendete Anfrage (fetch nicht oder nur mit abgebrochenem Signal)', fired && c.every((x) => x.aborted), { fired, calls: c.map((x) => ({ cred: x.cred, aborted: x.aborted })) });
      ok('Lebensdauer: Trennung ' + label + ' → danach Regel 80 ohne Ausnahme, keine Regel 81', !r81(W) && (!r80(W) || !r80(W).condition.excludedRequestDomains), rulesNow(W).map((x) => x.id));
    }
    // Trennung während der Wartezeit am Kopf-Tor: Anfrage 1 hält die Kopfphase, Anfrage 2 wartet und wird getrennt
    W = world(); await sleep(30);
    let release = null;
    W.hooks.fetch = () => new Promise((r) => { release = r; });
    const p1 = open(W, top()); p1.on({ t: 'req', method: 'GET', headers: {}, anonymous: false, purpose: 'subtitle', url: TGT + '?hold' });
    await sleep(60);
    const p2 = open(W, top()); p2.on({ t: 'req', method: 'GET', headers: {}, anonymous: false, purpose: 'subtitle', url: TGT + '?queued' });
    await sleep(40); p2.disconnect(); W.hooks.fetch = null; release(); await sleep(150);
    const q = W.calls.filter((x) => /queued/.test(x.u));
    ok('Lebensdauer: Trennung während der Wartezeit am Kopf-Tor → wartende Anfrage nie gesendet', q.every((x) => x.aborted), q);
    // Nebenläufigkeit: anonyme Anfrage an fremde Site während einer Sitzungsausnahme
    W = world(); await sleep(30);
    release = null; W.hooks.fetch = () => new Promise((r) => { release = r; });
    const s1 = open(W, top()); s1.on({ t: 'req', method: 'GET', headers: {}, anonymous: false, purpose: 'subtitle', url: TGT + '?sess' });
    await sleep(60);
    const exc = r80(W) && r80(W).condition.excludedRequestDomains;
    const s2 = open(W, top({ frameId: 2 })); s2.on({ t: 'req', method: 'GET', headers: {}, anonymous: false, purpose: 'subtitle', url: 'https://cdn.audit-b.example/x' });
    await sleep(60);
    const before = W.calls.filter((x) => /audit-b/.test(x.u)).length;
    W.hooks.fetch = null; release(); await sleep(150);
    const b2 = W.calls.filter((x) => /audit-b/.test(x.u));
    ok('Nebenläufigkeit: während der Sitzungsausnahme (Regel 80 nimmt die Site aus) startet keine weitere Anfrage', JSON.stringify(exc) === '["audit-a.example"]' && before === 0, { exc, before });
    ok('Nebenläufigkeit: die zweite Anfrage startet erst nach dem Zurücksetzen (Regel 80 ohne Ausnahme, keine 81) und anonym',
      b2.length === 1 && b2[0].cred === 'omit' && !b2[0].rules.some((x) => x.id === 81) && !b2[0].rules.find((x) => x.id === 80).condition.excludedRequestDomains, b2);

    // ---------- Regel 81: Form und Lebensdauer ----------
    W = world(); await sleep(30);
    release = null; W.hooks.fetch = () => new Promise((r) => { release = r; });
    const h = open(W, top()); h.on({ t: 'req', method: 'GET', headers: {}, anonymous: false, purpose: 'subtitle', url: TGT + '?r81' });
    await sleep(60);
    const R81 = r81(W), R80 = r80(W);
    ok('Regel 81 während der Kopfphase einer https-Sitzung vorhanden (regexFilter ^http://, requestDomains Site, OWN, Priorität > 80)',
      R81 && R81.condition.regexFilter === '^http://' && JSON.stringify(R81.condition.requestDomains) === '["audit-a.example"]' &&
      JSON.stringify(R81.condition.tabIds) === '[-1]' && JSON.stringify(R81.condition.initiatorDomains) === '["ext"]' && R81.priority > R80.priority, R81);
    W.hooks.fetch = null; release(); await sleep(100);
    ok('Regel 81 nach der Kopfphase entfernt', !r81(W), rulesNow(W).map((x) => x.id));
    // http-Dokument: keine Regel 81
    W = world(); await sleep(30);
    release = null; W.hooks.fetch = () => new Promise((r) => { release = r; });
    const hp = 'http://www.audit-a.example/s';
    const h2 = open(W, top({ url: hp, origin: 'http://www.audit-a.example', tab: { id: 3, url: hp } })); h2.on({ t: 'req', method: 'GET', headers: {}, anonymous: false, purpose: 'subtitle', url: 'http://cdn.audit-a.example/x' });
    await sleep(60);
    ok('http-Dokument: Sitzung (include) ohne Regel 81', W.calls.length === 1 && W.calls[0].cred === 'include' && !r81(W), { calls: W.calls.map((x) => x.cred), rules: rulesNow(W).map((x) => x.id) });
    W.hooks.fetch = null; release(); await sleep(100);

    // ---------- DNR-Fehler ----------
    W = world(); await sleep(30);
    W.hooks['dnr:fail'] = (o) => (o.addRules || []).some((x) => x.id === 81);
    r = await send(W, top(), { url: TGT + '?df', purpose: 'subtitle' });
    ok('DNR-Fehler beim Setzen von Regel 80/81 → kein Abruf', r.sent.length === 0, r);
    W.hooks['dnr:fail'] = null;
    r = await send(W, top({ frameId: 1 }), { url: TGT + '?after', purpose: 'subtitle' });
    ok('DNR-Fehler: nächste Anfrage nach Wiederherstellung anonym, Regel 80 ohne Ausnahme, keine 81', r.sent.length === 1 && r.cred === 'omit' && !r.sent[0].rules.some((x) => x.id === 81) && !r.sent[0].rules.find((x) => x.id === 80).condition.excludedRequestDomains, r.sent.map((x) => x.rules.map((y) => y.id)));
    W = world(); await sleep(30);
    let n80 = 0;
    W.hooks['dnr:fail'] = (o) => (o.removeRuleIds || []).includes(81) && !(o.addRules || []).some((x) => x.id === 81) && ++n80 === 1;
    r = await send(W, top(), { url: TGT + '?rf', purpose: 'subtitle' });
    note('DNR-Fehler beim Zurücksetzen (Regel 81 bleibt stehen) → Meldungen', r.msgs);
    const stuck = !!r81(W);
    r = await send(W, top({ frameId: 1 }), { url: 'http://cdn.audit-a.example/y', purpose: 'subtitle' });
    ok('DNR-Fehler beim Zurücksetzen: folgende Anfrage erst nach erneuter Grundstellung (keine Regel 81, keine Ausnahme)', r.sent.length === 1 && !r.sent[0].rules.some((x) => x.id === 81), { stuck, rules: r.sent.map((x) => x.rules.map((y) => y.id)) });

    // ---------- Neustart des Service Workers: hängende Regeln ----------
    W = world();
    W.rules.set(81, { id: 81, priority: 31, condition: { regexFilter: '^http://', requestDomains: ['audit-a.example'], tabIds: [-1], initiatorDomains: ['ext'] }, action: { type: 'modifyHeaders', requestHeaders: [] } });
    W.rules.set(80, { id: 80, priority: 30, condition: { tabIds: [-1], initiatorDomains: ['ext'], excludedRequestDomains: ['audit-a.example'] }, action: { type: 'modifyHeaders', requestHeaders: [] } });
    W.rules.set(1234, { id: 1234, priority: 20, condition: { regexFilter: '^x$' }, action: { type: 'allow' } });
    // (W ist schon geladen; Neustart = neue Welt mit vorbelegten Regeln)
    const W2 = world();
    for (const [k, v] of W.rules) W2.rules.set(k, v);
    W2.hooks['dnr:get'] = null;
    const before81 = !!r81(W2);
    r = await send(W2, top({ frameId: 2 }), { url: 'https://cdn.audit-b.example/z', purpose: 'subtitle' });
    ok('Neustart: hängende Regel 81, Ausnahme in 80 und Freigabe 1234 vor dem ersten Abruf entfernt', r.sent.length === 1 && !r.sent[0].rules.some((x) => x.id === 81 || x.id === 1234) && !r.sent[0].rules.find((x) => x.id === 80).condition.excludedRequestDomains, { before81, rules: r.sent.map((x) => x.rules.map((y) => y.id)) });
  } else {
    // ---------- Firefox ----------
    const ffTop = (o) => Object.assign({ id: 'ext', frameId: 0, tab: { id: 3, url: A }, url: A }, o || {});   // Firefox-typische Angaben (ohne origin/documentLifecycle)
    // Firefox-Prelude: kein Zweck. Diagnose C (anonymous false) aus dem Erstkontext
    let r = await send(W, ffTop(), { url: TGT + '?ffc', anonymous: false });
    note('Firefox: Anfrage in Firefox-Prelude-Form (kein Zweck, anonymous false) → credentials / Ausführung', { sent: r.sent.length, cred: r.cred, msgs: r.msgs });
    ok('Firefox: ohne Zweck nie mit Sitzung', r.sent.every((c) => c.cred === 'omit'), r);
    r = await send(W, ffTop(), { url: TGT + '?ffd', anonymous: false, purpose: 'diagnose' });
    note('Firefox: Zweck diagnose mit Firefox-Absenderangaben (ohne documentLifecycle) → Ausführung', { sent: r.sent.length, cred: r.cred, msgs: r.msgs });
    r = await send(W, top(), { url: TGT + '?ffe', anonymous: false, purpose: 'diagnose' });
    note('Firefox: Zweck diagnose mit vollständigen Angaben (Komponentenannahme) → Ausführung', { sent: r.sent.length, cred: r.cred });
    r = await send(W, top({ frameId: 2 }), { url: TGT + '?fff', anonymous: false, purpose: 'diagnose' });
    ok('Firefox: Zweck diagnose aus iframe → kein Abruf', r.sent.length === 0, r);
    // onBeforeSendHeaders: Herabstufung und Rückkehr
    const bsh = (W.listeners['wr:bsh'] || [])[0], br = (W.listeners['wr:br'] || [])[0];
    if (bsh && br) {
      const hops = [['https://cdn.audit-a.example/a', 'https→https dieselbe Site'], ['http://cdn.audit-a.example/b', 'https→http dieselbe Site'],
        ['https://cdn.audit-a.example/c', 'http→https zurück'], ['https://cdn.audit-b.example/d', 'fremde Site']];
      const own = { tabId: -1, originUrl: 'moz-extension://ext/background.js', documentUrl: 'moz-extension://ext/background.js' };
      br(Object.assign({ requestId: 'R1', url: hops[0][0] }, own));
      for (const [u, label] of hops) {
        const out = bsh(Object.assign({ requestId: 'R1', url: u, requestHeaders: [{ name: 'Cookie', value: 'x' }, { name: 'Authorization', value: 'y' }] }, own));
        const kept = out && out.requestHeaders ? out.requestHeaders.map((x) => x.name) : ['Cookie', 'Authorization'];
        note('Firefox onBeforeSendHeaders Schritt ' + label + ' → behaltene Köpfe', kept);
      }
    } else note('Firefox: webRequest-Listener nicht registriert', Object.keys(W.listeners));
  }
  console.log('ERGEBNIS: ' + res.ok + ' von ' + (res.ok + res.fail) + ' (INFO ' + res.info + ')');
  process.exitCode = res.fail ? 1 : 0;
})().catch((e) => { console.log('ABBRUCH ' + (e && e.stack || e)); process.exitCode = 3; });
