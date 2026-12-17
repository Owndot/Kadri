// H1-NOGO (N-H1-1, N-H1-4…N-H1-8): Weiterleitungsgrenze und Sitzungsabsicht im echten Hintergrundcode, ohne Browser.
//   node tests/h1n_bridge_boundary_check.js chrome/background.js
//   node tests/h1n_bridge_boundary_check.js firefox/background.js   (nur Sitzungsabsicht/Zweck; Firefox bleibt gesperrt)
// Nachgebaute Browser-Schnittstelle wie tests/h1_bridge_context_check.js, dazu ein kleiner Auswerter für
// declarativeNetRequest (Teilmenge: tabIds, initiatorDomains, requestDomains, excludedRequestDomains, regexFilter,
// requestMethods; Priorität, bei Gleichstand allow > allowAllRequests > block > upgradeScheme > redirect). Der nachgebaute
// fetch geht eine Weiterleitungskette Schritt für Schritt und prüft JEDEN Schritt gegen die in diesem Augenblick
// gesetzten Sitzungsregeln, so wie Chrome eine Anfrage der Erweiterung (tabId -1, Initiator = Erweiterung) bewertet:
// ein gesperrter Schritt wird NICHT gesendet, fetch scheitert (TypeError). Gemessen: welche Schritte gesendet wurden.
// Der Nachbau ersetzt den echten Browser nicht (tests/test_h1n_redirect_boundary_ext.py misst beim Server).
// Exitcode: 0 nur bei vollständigem Lauf ohne FAIL, 1 bei FAIL, 3 unvollständig.
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
process.exitCode = 3;
const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'background.js');
const FF = /firefox/.test(file);
const ROOT = path.join(path.dirname(file), '..');
const out = [];
const ok = (name, cond, info) => { out.push(!!cond); console.log((cond ? 'OK   ' : 'FAIL ') + name + (cond ? '' : '  – ' + JSON.stringify(info))); };

// ---------- DNR-Auswerter ----------
const hostOf = (u) => { try { return new URL(u).hostname.toLowerCase(); } catch (e) { return ''; } };
const dom = (h, d) => h === d || h.endsWith('.' + d);
function matches(r, q) {
  const c = r.condition || {};
  if (c.tabIds && !c.tabIds.includes(q.tabId)) return false;
  if (c.excludedTabIds && c.excludedTabIds.includes(q.tabId)) return false;
  if (c.initiatorDomains && !c.initiatorDomains.includes(q.initiator)) return false;
  const h = hostOf(q.url);
  if (c.requestDomains && !c.requestDomains.some((d) => dom(h, d))) return false;
  if (c.excludedRequestDomains && c.excludedRequestDomains.some((d) => dom(h, d))) return false;
  if (c.requestMethods && !c.requestMethods.includes(String(q.method || 'GET').toLowerCase())) return false;
  if (c.regexFilter && !new RegExp(c.regexFilter, c.isUrlFilterCaseSensitive ? '' : 'i').test(q.url)) return false;
  if (c.urlFilter) return false;   // (von Kadri nicht verwendet)
  return true;
}
const RANK = { allow: 5, allowAllRequests: 4, block: 3, upgradeScheme: 2, redirect: 1 };
function decide(rs, q) {
  let best = null;
  for (const r of rs) {
    const t = r.action && r.action.type;
    if (!RANK[t] || !matches(r, q)) continue;
    if (!best || r.priority > best.priority || (r.priority === best.priority && RANK[t] > RANK[best.action.type])) best = r;
  }
  return best ? best.action.type : 'none';
}
const blocked = (rs, q) => decide(rs, q) === 'block';

// ---------- Nachgebaute Browser-Schnittstelle ----------
function world(opts = {}) {
  const W = { rules: opts.rules || new Map(), session: opts.session || new Map(), hops: [], fetches: [], chains: opts.chains || {}, hang: opts.hang || null,
    failAdd: null, dropAdd: null, onConnect: null, updates: 0 };
  const ev = () => ({ addListener() {} });
  const chrome = { runtime: { id: 'x', getURL: (p) => (FF ? 'moz-extension://x/' : 'chrome-extension://x/') + p, onConnect: { addListener: (f) => { W.onConnect = f; } }, onMessage: ev(), onInstalled: ev(), onStartup: ev() },
    action: { onClicked: ev() }, tabs: { onRemoved: ev(), sendMessage() {} },
    webRequest: { onHeadersReceived: ev(), onBeforeRequest: ev(), onBeforeSendHeaders: ev(), onCompleted: ev(), onErrorOccurred: ev(), onBeforeRedirect: ev() },
    storage: { local: { get: async () => ({}), set: async () => {}, remove: async () => {} }, session: {
      get: async (k) => { const o = {}; (Array.isArray(k) ? k : [k]).forEach((x) => { if (W.session.has(x)) o[x] = JSON.parse(W.session.get(x)); }); return o; },
      set: async (o) => { Object.keys(o).forEach((x) => W.session.set(x, JSON.stringify(o[x]))); } } },
    declarativeNetRequest: {
      updateSessionRules: async (o) => {
        W.updates++;
        await null;
        if (W.failAdd && (o.addRules || []).some(W.failAdd)) throw new Error('DNR-Fehler (Nachbau)');
        (o.removeRuleIds || []).forEach((id) => W.rules.delete(id));
        (o.addRules || []).forEach((r) => { if (!(W.dropAdd && W.dropAdd(r))) W.rules.set(r.id, JSON.parse(JSON.stringify(r))); });
        if (W.afterUpdate) W.afterUpdate(o);
      },
      getSessionRules: async () => Array.from(W.rules.values()).map((r) => JSON.parse(JSON.stringify(r))) }, scripting: {} };
  const FTYP = new Uint8Array([0, 0, 0, 0x18, 0x66, 0x74, 0x79, 0x70, 0x69, 0x73, 0x6f, 0x6d]);
  const ctx = { chrome, browser: FF ? chrome : undefined, globalThis: null, console, URL, AbortController, setTimeout, clearTimeout, btoa, atob, TextEncoder, TextDecoder, crypto: globalThis.crypto,
    fetch: async (u, o) => {
      const rec = { u, cred: o.credentials, redirect: o.redirect, steps: [], rules: Array.from(W.rules.values()).map((r) => JSON.parse(JSON.stringify(r))) };
      W.fetches.push(rec);
      if (o.signal && o.signal.aborted) { const e = new Error('abgebrochen'); e.name = 'AbortError'; throw e; }
      if (W.hang && W.hang(u)) return new Promise(() => {});
      let cur = u;
      for (let n = 0; n < 21; n++) {
        const rs = Array.from(W.rules.values()).filter((r) => !(W.ignore && W.ignore(r)));   // ignore: Browser wertet eine Regel anders aus
        const q = { url: cur, method: o.method || 'GET', tabId: -1, initiator: 'x' };
        if (blocked(rs, q)) { rec.steps.push({ u: cur, sent: false }); W.hops.push({ u: cur, sent: false }); throw new TypeError('Failed to fetch'); }
        rec.steps.push({ u: cur, sent: true }); W.hops.push({ u: cur, sent: true });
        const next = W.chains[cur];
        if (!next) break;
        if (o.redirect === 'error') throw new TypeError('Failed to fetch');
        cur = new URL(next, cur).href;
      }
      let i = 0;
      return { status: 206, statusText: '', url: cur, headers: new Map([['content-type', 'video/mp4']]), text: async () => 'MARKE',
        arrayBuffer: async () => new ArrayBuffer(0),
        body: { getReader: () => ({ read: async () => (i++ ? { done: true } : { done: false, value: FTYP }), cancel: async () => {} }) } };
    } };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  const PSL = path.join(ROOT, 'vendor', 'psl.js');
  ctx.importScripts = (...fl) => fl.forEach((f) => { if (!/^channel\//.test(f)) vm.runInContext(fs.readFileSync(f === 'psl.js' ? PSL : f, 'utf8'), ctx); });
  if (FF) ctx.importScripts('psl.js');
  vm.runInContext(fs.readFileSync(file, 'utf8'), ctx);
  W.ctx = ctx;
  return W;
}
function req(W, sender, m, o = {}) {
  return new Promise((res) => {
    const msgs = [];
    let disc = null;
    const port = { name: 'kadri-xhr', sender, postMessage: (x) => { msgs.push(x); if (x.t === 'type' || x.t === 'done' || x.t === 'error') res(msgs); },
      onDisconnect: { addListener: (f) => { disc = f; } }, onMessage: { addListener: (f) => { port._f = f; } }, disconnect() {} };
    W.onConnect(port);
    if (o.disconnectOn) { const prev = W.afterUpdate; W.afterUpdate = (u) => { if (o.disconnectOn(u) && disc) { const d = disc; disc = null; d(); } if (prev) prev(u); }; }
    port._f(Object.assign({ t: 'req', method: 'GET', headers: {} }, m));
    setTimeout(() => res(msgs), o.wait || 400);
  });
}
async function run(W, sender, m, o) {
  const n = W.fetches.length, h = W.hops.length;
  const msgs = await req(W, sender, m, o);
  if (o && o.disconnectOn) W.afterUpdate = null;
  const f = W.fetches.slice(n);
  return { fetched: f.length, cred: f.length ? f[f.length - 1].cred : null, redirect: f.length ? f[f.length - 1].redirect : null, fetch: f[f.length - 1] || null,
    hops: W.hops.slice(h), sent: W.hops.slice(h).filter((x) => x.sent).map((x) => x.u), unsent: W.hops.slice(h).filter((x) => !x.sent).map((x) => x.u),
    msgs: msgs.map((x) => x.t + (x.msg ? ':' + x.msg : '') + (x.type ? ':' + x.type : '')), raw: msgs };
}
const leaks = (r) => r.raw.some((x) => x.t === 'head' || x.t === 'done' || x.t === 'chunk' || /MARKE/.test(JSON.stringify(x)));

const DOCS = 'https://www.kadri-a.test/seite', DOCH = 'http://www.kadri-a.test/seite';
const top = (url = DOCS, o) => Object.assign({ id: 'x', frameId: 0, tab: { id: 7, url }, url, origin: new URL(url).origin, documentLifecycle: 'active', documentId: 'D0' }, o);
const iframe = Object.assign(top(), { frameId: 4, tab: { id: 7, url: 'https://www.kadri-b.test/' } });
let seq = 0;
const P = (u) => u + (u.includes('?') ? '&' : '?') + 'n=' + (++seq);
const BASE = [40, 51, 52, 53, 54, 55, 56, 57, 58, 70, 80];
const baseline = (W) => { const ids = Array.from(W.rules.keys()).sort((a, b) => a - b); const r80 = W.rules.get(80); return JSON.stringify(ids) === JSON.stringify(BASE) && r80 && !r80.condition.excludedRequestDomains; };
const tick = (ms = 30) => new Promise((r) => setTimeout(r, ms));

(async () => {
  if (!FF) {
    // ---------- N-H1-1: jeder Schritt einer Sitzungsanfrage bleibt in Schema und Site ----------
    const W = world();
    await tick(50);
    ok('Grundstellung nach dem Start (40, 51–58, 70, 80)', baseline(W), Array.from(W.rules.keys()));
    const chain = async (label, sender, start, rest, purpose, want) => {
      const urls = [P(start)].concat(rest.map(P)).map((u) => new URL(u).href);
      for (let i = 0; i < urls.length - 1; i++) W.chains[urls[i]] = urls[i + 1];
      const r = await run(W, sender, { url: urls[0], purpose, anonymous: false });
      const sent = urls.map((u) => r.sent.includes(u));
      ok(label + ': gesendete Schritte ' + JSON.stringify(want), JSON.stringify(sent) === JSON.stringify(want), { sent, msgs: r.msgs });
      if (want.includes(false)) ok(label + ': Aufrufer erhält nur einen Fehler, nichts aus einer Antwort', !leaks(r) && r.msgs.some((x) => /^error/.test(x)), r.msgs);
      else ok(label + ': erlaubte Kette liefert die Antwort (Positivkontrolle)', r.msgs.some((x) => /^done/.test(x)), r.msgs);
      ok(label + ': danach Grundstellung', baseline(W), Array.from(W.rules.keys()));
      return r;
    };
    const S = 'https://cdn.kadri-a.test/r', SW = 'https://www.kadri-a.test/x', SH = 'http://cdn.kadri-a.test/x', SB = 'https://cdn.kadri-b.test/x';
    for (const p of ['subtitle', 'attachment-probe', 'browser-download', 'helper-pull', 'player-resolve', 'diagnose']) {
      await chain('Zweck ' + p + ' https A → https B', top(), S, [SB], p, [true, false]);
      await chain('Zweck ' + p + ' https A → http A', top(), S, [SH], p, [true, false]);
      await chain('Zweck ' + p + ' https A → https www.A (Positivkontrolle)', top(), S, [SW], p, [true, true]);
    }
    await chain('A → B → A', top(), S, ['https://cdn.kadri-b.test/r', SW], 'subtitle', [true, false, false]);
    await chain('https → http → https', top(), S, ['http://cdn.kadri-a.test/r', SW], 'subtitle', [true, false, false]);
    await chain('erlaubte Kette, späterer Verstoß', top(), S, ['https://x.cdn.kadri-a.test:444/r', 'https://www.kadri-a.test/r', SB], 'subtitle', [true, true, true, false]);
    await chain('Großschreibung fremde Site', top(), S, ['https://CDN.KADRI-B.TEST/x'], 'subtitle', [true, false]);
    await chain('Unterdomain-Täuschung kadri-a.test.kadri-b.test', top(), S, ['https://kadri-a.test.kadri-b.test/x'], 'subtitle', [true, false]);
    await chain('Endung-Täuschung evilkadri-a.test', top(), S, ['https://evilkadri-a.test/x'], 'subtitle', [true, false]);
    await chain('http-Dokument: http A → https A', top(DOCH), 'http://cdn.kadri-a.test/r', ['https://www.kadri-a.test/x'], 'subtitle', [true, false]);
    await chain('http-Dokument: Positivkontrolle http A → http www.A', top(DOCH), 'http://cdn.kadri-a.test/r', ['http://www.kadri-a.test/x'], 'subtitle', [true, true]);
    await chain('PSL: x.github.io → y.github.io', top('https://x.github.io/s'), 'https://x.github.io/r', ['https://y.github.io/x'], 'subtitle', [true, false]);
    await chain('PSL: Positivkontrolle x.github.io → x.github.io', top('https://x.github.io/s'), 'https://x.github.io/r', ['https://x.github.io/x'], 'subtitle', [true, true]);
    // H1 A2-1: eingebettete öffentliche Endungen – DNR vergleicht per Domain-Suffix, die Site kommt aus der PSL
    const AWS = top('https://www.amazonaws.com/s');
    for (const p of ['subtitle', 'diagnose', 'player-resolve']) {
      await chain('A2-1 Zweck ' + p + ': www.amazonaws.com → evil.s3.amazonaws.com', AWS, 'https://www.amazonaws.com/r', ['https://evil.s3.amazonaws.com/x'], p, [true, false]);
    }
    for (const [label, from, to] of [['x.execute-api.us-east-1.amazonaws.com', 'https://www.amazonaws.com/r', 'https://x.execute-api.us-east-1.amazonaws.com/x'],
      ['Platzhalter a.b.compute.amazonaws.com', 'https://www.amazonaws.com/r', 'https://a.b.compute.amazonaws.com/x'],
      ['erst gleiche Site, dann s3-Bucket', 'https://www.amazonaws.com/r', 'https://cdn.amazonaws.com/r'],
      ['fastly.net → x.global.ssl.fastly.net', 'https://www.fastly.net/r', 'https://x.global.ssl.fastly.net/x'],
      ['hedmark.no → x.os.hedmark.no', 'https://www.hedmark.no/r', 'https://x.os.hedmark.no/x'],
      ['bubble.io → x.cdn.bubble.io', 'https://www.bubble.io/r', 'https://x.cdn.bubble.io/x']]) {
      const doc = top(new URL(from).origin + '/s');
      if (label.startsWith('erst')) await chain('A2-1 ' + label, doc, from, [to, 'https://evil.s3.amazonaws.com/x'], 'subtitle', [true, true, false]);
      else await chain('A2-1 ' + label, doc, from, [to], 'subtitle', [true, false]);
    }
    await chain('A2-1 Positivkontrolle www.amazonaws.com → cdn.amazonaws.com', AWS, 'https://www.amazonaws.com/r', ['https://cdn.amazonaws.com/x'], 'subtitle', [true, true]);
    await chain('A2-1 Positivkontrolle www.fastly.net → cdn.fastly.net', top('https://www.fastly.net/s'), 'https://www.fastly.net/r', ['https://cdn.fastly.net/x'], 'subtitle', [true, true]);
    // H1-Abschluss (Vertrag): Dokument auf einer öffentlichen Endung (github.io, s3.amazonaws.com) bzw. unter *.site –
    // die Sitzungsgrenze ist nicht darstellbar. Ein Sitzungsauftrag wird VOR dem ersten Abruf abgelehnt (früher, H1-Härtung
    // 2068173: anonym ausgeführt, Weiterleitung gefolgt). Ausdrücklich anonym bleibt der anonyme Vertrag (Gegenprobe).
    for (const [label, doc] of [['github.io', 'https://github.io/s'], ['s3.amazonaws.com (Pfad-Bucket)', 'https://s3.amazonaws.com/b/s'], ['sch.uk (Regel *.sch.uk)', 'https://sch.uk/s']]) {
      const o = new URL(doc).origin;
      const u = P(o + '/r'); W.chains[u] = P('https://evil.' + new URL(doc).hostname + '/x');
      const n0 = W.updates;
      const r = await run(W, top(doc), { url: u, purpose: 'subtitle', anonymous: false });
      ok('Vertrag: Dokument auf ' + label + ': Sitzungsauftrag abgelehnt (Grenze nicht darstellbar), kein Abruf, keine Regeländerung', r.fetched === 0 && W.updates === n0 &&
        r.raw.length === 1 && r.raw[0].t === 'error' && r.raw[0].msg === 'nicht erlaubt: Sitzungsgrenze nicht darstellbar' && baseline(W), r);
      const d = await run(W, top(doc), { url: P(o + '/d'), purpose: 'diagnose', anonymous: false });
      ok('Vertrag: Dokument auf ' + label + ': Diagnose C abgelehnt, kein Abruf', d.fetched === 0 && d.msgs.some((x) => /Sitzungsgrenze nicht darstellbar/.test(x)), d);
      const a = P(o + '/a'), b = P('https://evil.' + new URL(doc).hostname + '/x'); W.chains[a] = b;
      const x = await run(W, top(doc), { url: a, purpose: 'subtitle', anonymous: true });
      ok('Vertrag: Dokument auf ' + label + ': ausdrücklich anonym → anonymer Vertrag (omit, Weiterleitung gefolgt, Antwort)', x.fetched === 1 && x.cred === 'omit' &&
        x.sent.length === 2 && x.msgs.some((m) => /^done/.test(m)) && !x.fetch.rules.some((y) => y.id >= 81 && y.id <= 85) && baseline(W), x);
    }
    // Ziel = reiner Namensknoten Q eines Platzhalters (*.compute.amazonaws.com): gehört zur Site, liegt aber im gesperrten
    // Teilbaum → Sitzungsauftrag abgelehnt (früher: anonym ausgeführt); ausdrücklich anonym bleibt möglich
    {
      const n0 = W.updates;
      const r = await run(W, AWS, { url: P('https://compute.amazonaws.com/x'), purpose: 'subtitle', anonymous: false });
      ok('Vertrag: Ziel compute.amazonaws.com (Platzhalter-Knoten): Sitzungsauftrag abgelehnt, kein Abruf, keine Regeländerung', r.fetched === 0 && W.updates === n0 &&
        r.msgs.length === 1 && r.msgs[0] === 'error:nicht erlaubt: Ziel außerhalb der Sitzungsgrenze', r);
      const a = await run(W, AWS, { url: P('https://compute.amazonaws.com/x'), purpose: 'subtitle', anonymous: true });
      ok('Vertrag: Ziel compute.amazonaws.com ausdrücklich anonym → omit, Antwort geliefert', a.fetched === 1 && a.cred === 'omit' && a.msgs.some((x) => /^done/.test(x)), a);
    }
    // Vertragsmatrix: jeder Zweck mit Sitzungsvertrag × jede nicht darstellbare bzw. nicht zulässige Lage → null Abrufe,
    // keine Regeländerung, benannter Grund; je Zweck Positivkontrolle (Sitzung) und Gegenprobe ausdrücklich anonym.
    {
      const WM = world();
      await tick(50);
      const ifr = (url) => Object.assign(top(url), { frameId: 4, tab: { id: 7, url: 'https://www.kadri-b.test/' } });
      const cases = [
        ['Dokument github.io → github.io', top('https://github.io/s'), 'https://github.io/x', 'Sitzungsgrenze nicht darstellbar'],
        ['Dokument s3.amazonaws.com → s3.amazonaws.com', top('https://s3.amazonaws.com/b/s'), 'https://s3.amazonaws.com/b/x', 'Sitzungsgrenze nicht darstellbar'],
        ['Dokument x.compute.amazonaws.com (Regel *.compute)', top('https://x.compute.amazonaws.com/s'), 'https://x.compute.amazonaws.com/x', 'Sitzungsgrenze nicht darstellbar'],
        ['Dokument a.sch.uk (Regel *.sch.uk)', top('https://a.sch.uk/s'), 'https://a.sch.uk/x', 'Sitzungsgrenze nicht darstellbar'],
        ['Ziel compute.amazonaws.com', top('https://www.amazonaws.com/s'), 'https://compute.amazonaws.com/x', 'Ziel außerhalb der Sitzungsgrenze'],
        ['Ziel compute-1.amazonaws.com (Platzhalter-Knoten)', top('https://www.amazonaws.com/s'), 'https://compute-1.amazonaws.com/x', 'Ziel außerhalb der Sitzungsgrenze'],
        ['https-Dokument → http derselben Site', top(), 'http://cdn.kadri-a.test/x', 'Ziel außerhalb der Sitzungsgrenze (Schema)'],
        ['Zugangsdaten in der Adresse', top(), 'https://u:p@cdn.kadri-a.test/x', 'Zugangsdaten in der Adresse'],
        ['iframe (kein Erstkontext)', ifr(DOCS), 'https://cdn.kadri-a.test/x', 'keine Sitzung in diesem Kontext'],
        ['iframe auf github.io', ifr('https://github.io/s'), 'https://github.io/x', 'Sitzungsgrenze nicht darstellbar'],
        ['documentId fehlt', top(undefined, { documentId: '' }), 'https://cdn.kadri-a.test/x', 'keine Sitzung in diesem Kontext'],
        ['Dokument im BFCache (documentLifecycle cached)', top(undefined, { documentLifecycle: 'cached' }), 'https://cdn.kadri-a.test/x', 'keine Sitzung in diesem Kontext'],
        ['Absender ohne Dokumentadresse', Object.assign(top(), { url: undefined }), 'https://cdn.kadri-a.test/x', 'Dokument unbekannt'],
      ];
      for (const p of ['subtitle', 'attachment-probe', 'browser-download', 'helper-pull', 'player-resolve', 'diagnose']) {
        for (const [label, sender, url, why] of cases) {
          const n0 = WM.updates;
          const r = await run(WM, sender, { url: P(url), purpose: p, anonymous: false });
          ok('Vertrag ' + p + ': ' + label + ' → Ablehnung „' + why + '“, null Abrufe, keine Regeländerung', r.fetched === 0 && WM.updates === n0 && r.raw.length === 1 &&
            r.raw[0].t === 'error' && r.raw[0].msg === 'nicht erlaubt: ' + why && baseline(WM), { msgs: r.msgs, fetched: r.fetched, updates: WM.updates - n0 });
        }
        for (const [label, a] of [['fehlt', undefined], ['"false"', 'false'], ['null', null]]) {
          const m = { url: P('https://cdn.kadri-a.test/x'), purpose: p };
          if (a !== undefined) m.anonymous = a;
          const r = await run(WM, top(), m);
          ok('Vertrag ' + p + ': anonymous ' + label + ' → „Sitzungswunsch unklar“, null Abrufe', r.fetched === 0 && r.msgs.length === 1 && r.msgs[0] === 'error:nicht erlaubt: Sitzungswunsch unklar', r.msgs);
        }
        const pos = await run(WM, top(), { url: P('https://cdn.kadri-a.test/x'), purpose: p, anonymous: false });
        ok('Vertrag ' + p + ': Positivkontrolle Erstkontext, eigene Site → mit Sitzung (include), Antwort', pos.fetched === 1 && pos.cred === 'include' && pos.msgs.some((x) => /^done/.test(x)), pos.msgs);
        const an = await run(WM, top('https://github.io/s'), { url: P('https://github.io/x'), purpose: p, anonymous: true });
        ok('Vertrag ' + p + ': ausdrücklich anonym auf github.io → omit, Antwort', an.fetched === 1 && an.cred === 'omit' && an.msgs.some((x) => /^done/.test(x)), an.msgs);
        // H1-Vertragsabschluss (Audit 619d387 #1): Sitzungswunsch an eine fremde Site → Ablehnung vor dem Abruf, mit Fehlerart
        // 'session' (früher: still anonym ausgeführt). Ausdrücklich anonym an dieselbe fremde Site bleibt der anonyme Vertrag.
        const n1 = WM.updates;
        const fr = await run(WM, top(), { url: P('https://cdn.kadri-b.test/x'), purpose: p, anonymous: false });
        ok('Vertrag ' + p + ': Sitzungswunsch an fremde Site → Ablehnung „Ziel außerhalb der Sitzungsgrenze (andere Site)“, Fehlerart session, null Abrufe, keine Regeländerung',
          fr.fetched === 0 && WM.updates === n1 && fr.raw.length === 1 && fr.raw[0].msg === 'nicht erlaubt: Ziel außerhalb der Sitzungsgrenze (andere Site)' && fr.raw[0].code === 'session', fr.raw);
        const fa = await run(WM, top(), { url: P('https://cdn.kadri-b.test/x'), purpose: p, anonymous: true });
        ok('Vertrag ' + p + ': fremde Site ausdrücklich anonym → omit, Antwort (Gegenprobe)', fa.fetched === 1 && fa.cred === 'omit' && fa.msgs.some((x) => /^done/.test(x)), fa.msgs);
        if (p === 'subtitle') {
          for (const [label, purpose] of [['leer', ''], ['unbekannt', 'xyz'], ['fehlt', undefined], ['Zahl', 7]]) {
            const m = { url: P('https://github.io/x'), anonymous: false };
            if (purpose !== undefined) m.purpose = purpose;
            const np = await run(WM, top('https://github.io/s'), m);
            ok('Vertrag: Zweck ' + label + ' mit Sitzungswunsch → Ablehnung „Zweck ohne Sitzungsvertrag“, null Abrufe (früher: anonym)', np.fetched === 0 && np.raw.length === 1 &&
              np.raw[0].msg === 'nicht erlaubt: Zweck ohne Sitzungsvertrag' && np.raw[0].code === 'session', np.raw);
            const na = await run(WM, top('https://github.io/s'), Object.assign({}, m, { anonymous: true }));
            ok('Vertrag: Zweck ' + label + ' ausdrücklich anonym → omit, Antwort (Gegenprobe)', na.fetched === 1 && na.cred === 'omit' && na.msgs.some((x) => /^done/.test(x)), na.msgs);
          }
        }
      }
      // Alle Platzhalterknoten der gebündelten PSL (Regel *.Q, Q selbst gehört zu einer darstellbaren Site): Sitzungsauftrag
      // von www.<Site> an Q → abgelehnt, null Abrufe (vollständig, nicht nur Stichprobe)
      {
        const [pslBase, pslBoundary] = vm.runInContext('[pslBase, pslBoundary]', WM.ctx);
        const dat = fs.readFileSync(path.join(ROOT, 'vendor', 'public_suffix_list.dat'), 'utf8').split('\n');
        const Q = dat.filter((l) => l.startsWith('*.')).map((l) => l.slice(2).trim()).filter((q) => { const b = pslBase(q); return b && b !== q && pslBoundary(b); });
        let bad = [], f0 = WM.fetches.length, n0 = WM.updates;
        for (const q of Q) {
          const site = pslBase(q);
          const r = await run(WM, top('https://www.' + site + '/s'), { url: P('https://' + q + '/x'), purpose: 'subtitle', anonymous: false });
          if (r.fetched !== 0 || r.msgs.length !== 1 || r.msgs[0] !== 'error:nicht erlaubt: Ziel außerhalb der Sitzungsgrenze') bad.push([q, r.msgs]);
        }
        ok('Vertrag: alle ' + Q.length + ' Platzhalterknoten der PSL → Sitzungsauftrag abgelehnt, null Abrufe, keine Regeländerung', Q.length === 165 && !bad.length &&
          WM.fetches.length === f0 && WM.updates === n0, { n: Q.length, bad: bad.slice(0, 5) });
      }
      // Typprobe (fester Vertrag): auf nicht darstellbarer Grenze keine Anfrage, Antwort nur 'unknown'
      for (const [label, sender, url] of [['github.io', top('https://github.io/s'), 'https://github.io/v.mp4'], ['compute.amazonaws.com', top('https://www.amazonaws.com/s'), 'https://compute.amazonaws.com/v.mp4']]) {
        const n0 = WM.updates;
        const r = await run(WM, sender, { url: P(url), purpose: 'media-type-probe' });
        ok('Vertrag media-type-probe: ' + label + ' → keine Anfrage, Typ unknown, keine Regeländerung', r.fetched === 0 && WM.updates === n0 && r.raw.length === 1 && r.raw[0].t === 'type' && r.raw[0].type === 'unknown', r.msgs);
      }
    }
    // Regel 85 steht in der Kopfphase einer Sitzung unter amazonaws.com, nicht unter kadri-a.test
    {
      const u = P('https://www.amazonaws.com/r');
      const r = await run(W, AWS, { url: u, purpose: 'subtitle', anonymous: false });
      const r85 = r.fetch && r.fetch.rules.find((x) => x.id === 85);
      ok('A2-1 Regel 85 während der Kopfphase (block, Priorität 9, OWN, s3.amazonaws.com enthalten)', r85 && r85.action.type === 'block' && r85.priority === 9 &&
        r85.condition.requestDomains.includes('s3.amazonaws.com') && JSON.stringify(r85.condition.tabIds) === '[-1]' && JSON.stringify(r85.condition.initiatorDomains) === '["x"]', r85);
      const k = await run(W, top(), { url: P('https://cdn.kadri-a.test/x'), purpose: 'subtitle', anonymous: false });
      ok('A2-1 Site ohne eingebettete Endung: keine Regel 85', k.fetch && !k.fetch.rules.some((x) => x.id === 85) && k.fetch.rules.some((x) => x.id === 82), k.fetch && k.fetch.rules.map((x) => x.id));
      ok('A2-1 danach Grundstellung', baseline(W), Array.from(W.rules.keys()));
    }
    // Regel 85 wird vom Browser nicht übernommen → Kontrolllesen scheitert, kein Abruf (fail closed)
    {
      const W5 = world();
      await tick(50);
      W5.dropAdd = (x) => x.id === 85;
      const u = P('https://www.amazonaws.com/r'), v = P('https://evil.s3.amazonaws.com/x');
      W5.chains[u] = v;
      const r = await run(W5, AWS, { url: u, purpose: 'subtitle', anonymous: false });
      ok('A2-1 ohne bestätigte Regel 85: kein Abruf (Kontrolllesen scheitert)', r.fetched === 0 && r.msgs.some((x) => /^error/.test(x)) && !leaks(r), { msgs: r.msgs, fetched: r.fetched, steps: r.fetch && r.fetch.steps });
      ok('A2-1 ohne bestätigte Regel 85: danach Grundstellung', baseline(W5), Array.from(W5.rules.keys()));
    }
    // Zweite Linie: Der Browser wertet Regel 85 anders aus (steht, sperrt aber nicht) – der Schritt geht hinaus, doch der
    // Aufrufer erhält weder Status, Köpfe, Adresse noch Inhalt der fremden Antwort
    {
      const W6 = world();
      await tick(50);
      W6.ignore = (x) => x.id === 85;
      for (const p of ['subtitle', 'diagnose', 'player-resolve']) {
        const u = P('https://www.amazonaws.com/r'), v = P('https://evil.s3.amazonaws.com/x');
        W6.chains[u] = v;
        const r = await run(W6, AWS, { url: u, purpose: p, anonymous: false });
        ok('A2-1 zweite Linie (' + p + '): Regel 85 unwirksam → Schritt gesendet, Aufrufer erhält nur Fehler', r.sent.includes(v) && !leaks(r) && r.raw.length === 1 && r.raw[0].t === 'error' && !/amazonaws|https?:/.test(JSON.stringify(r.raw)), r.raw);
        ok('A2-1 zweite Linie (' + p + '): danach Grundstellung', baseline(W6), Array.from(W6.rules.keys()));
      }
    }
    // Typprobe: fester Vertrag, redirect 'error' (keine Weiterleitung, auch nicht zu derselben Site)
    {
      const u = P('https://cdn.kadri-a.test/probe.mp4');
      W.chains[u] = P(SW);
      const r = await run(W, top(), { url: u, purpose: 'media-type-probe' });
      ok('Typprobe: angemeldet (include), redirect error, Folgeschritt nicht gesendet', r.fetched === 1 && r.cred === 'include' && r.redirect === 'error' && r.sent.length === 1 && r.raw.length === 1 && r.raw[0].t === 'error' && !/kadri|https?:/.test(JSON.stringify(r.raw)), r);
    }
    // Anonyme Anfragen behalten Weiterleitungen (auch fremde Site, Schema) – ohne Sitzung. (iframe mit Sitzungswunsch:
    // seit H1-Abschluss abgelehnt, siehe Vertragsmatrix; hier die ausdrücklich anonyme Anfrage aus dem iframe.)
    for (const [label, sender, m] of [['anonym verlangt', top(), { purpose: 'subtitle', anonymous: true }],
      ['iframe, ausdrücklich anonym', iframe, { purpose: 'subtitle', anonymous: true }], ['ohne Zweck, ausdrücklich anonym', top(), { purpose: '', anonymous: true }]]) {
      const a = P(S), b = P(SB), c = P(SH);
      W.chains[a] = b; W.chains[b] = c;
      const r = await run(W, sender, Object.assign({ url: a }, m));
      ok('anonym (' + label + '): Weiterleitung A → B → http A gesendet, credentials omit', r.cred === 'omit' && r.sent.length === 3 && r.msgs.some((x) => /^done/.test(x)), r);
    }
    // Regelbild während der Kopfphase einer Sitzung: wer wird gesperrt?
    {
      let snap = null;
      const u = P('https://cdn.kadri-a.test/hold');
      W.hang = (x) => x === u;
      const pending = req(W, top(), { url: u, purpose: 'subtitle', anonymous: false }, { wait: 150 });
      await tick(120);
      snap = Array.from(W.rules.values());
      const q = (url, o) => Object.assign({ url, method: 'GET', tabId: -1, initiator: 'x' }, o || {});
      ok('Kopfphase: eigener Schritt zu fremder Site gesperrt', blocked(snap, q('https://cdn.kadri-b.test/a')), decide(snap, q('https://cdn.kadri-b.test/a')));
      ok('Kopfphase: eigener Schritt zu http derselben Site gesperrt', blocked(snap, q('http://cdn.kadri-a.test/a')), '');
      ok('Kopfphase: eigener Schritt zu https derselben Site erlaubt', !blocked(snap, q('https://cdn.kadri-a.test/a')), '');
      ok('Kopfphase: Helfer-Kanal POST /p1/ch/hs auf 127.0.0.1:47899 erlaubt (bestehende Ausnahme)', decide(snap, q('http://127.0.0.1:47899/p1/ch/hs', { method: 'POST' })) === 'allow', '');
      ok('Kopfphase: Helfer-Kanal POST /p1/pair/m0 und /p1/ch/rec erlaubt', decide(snap, q('http://127.0.0.1:47899/p1/pair/m0', { method: 'POST' })) === 'allow' && decide(snap, q('http://127.0.0.1:47899/p1/ch/rec', { method: 'POST' })) === 'allow', '');
      for (const [l, x] of [['GET /p1/ch/hs', q('http://127.0.0.1:47899/p1/ch/hs')], ['POST anderer Pfad', q('http://127.0.0.1:47899/p1/x', { method: 'POST' })],
        ['POST alter Port 47811', q('http://127.0.0.1:47811/p1/ch/hs', { method: 'POST' })], ['POST localhost:47899', q('http://localhost:47899/p1/ch/hs', { method: 'POST' })],
        ['POST [::1]:47899', q('http://[::1]:47899/p1/ch/hs', { method: 'POST' })], ['POST 127.0.0.1:47899 mit Zugangsdaten', q('http://u@127.0.0.1:47899/p1/ch/hs', { method: 'POST' })]])
        ok('Kopfphase: Helfer-Kanal ' + l + ' gesperrt (keine allgemeine Loopback-Ausnahme)', blocked(snap, x), decide(snap, x));
      ok('Kopfphase: Anfrage einer Webseite (Tab) zu B nicht betroffen', !blocked(snap, q('https://cdn.kadri-b.test/a', { tabId: 7, initiator: 'www.kadri-b.test' })), '');
      ok('Kopfphase: Service Worker einer Webseite (ohne Tab, fremder Initiator) zu B nicht betroffen', !blocked(snap, q('https://cdn.kadri-b.test/a', { initiator: 'www.kadri-b.test' })), '');
      const ids = snap.filter((r) => r.action.type === 'block' && !BASE.includes(r.id));
      ok('Kopfphase: Sperrregeln nur für Kadris eigene Anfragen (OWN: tabIds [-1] + Initiator)', ids.length >= 1 && ids.every((r) => JSON.stringify(r.condition.tabIds) === '[-1]' && JSON.stringify(r.condition.initiatorDomains) === '["x"]'), ids);
      ok('Kopfphase: Sperrregeln unter der Priorität des Helfer-Kanals (10) und der genauen Freigabe (20)', ids.length >= 1 && ids.every((r) => r.priority < 10), ids.map((r) => [r.id, r.priority]));
      W.hang = null;
      await pending;
      // (die hängende Anfrage bleibt offen: Porttrennung räumt im echten Browser auf; hier neue Welt)
    }
    // Lebenszyklus: Installationsfehler, stille Ablehnung, Abbruch an jeder Stelle, Neustart mit verwaisten Regeln
    {
      const W2 = world();
      await tick(50);
      W2.failAdd = (r) => r.action && r.action.type === 'block' && !BASE.includes(r.id);
      const u = P(S); W2.chains[u] = P(SW);
      let r = await run(W2, top(), { url: u, purpose: 'subtitle', anonymous: false });
      ok('Installationsfehler der Sperrregel → kein Abruf, Fehler', r.fetched === 0 && r.msgs.some((x) => /^error/.test(x)), r);
      // H1-Vertragsabschluss: Fehler in der Regelphase heißt Schutzfehler (nie „Netzwerkfehler“): Fehlerart protection
      ok('Installationsfehler der Sperrregel → Fehlerart protection', r.raw.length >= 1 && r.raw.every((x) => x.t === 'error' && x.code === 'protection'), r.raw);
      W2.failAdd = null;
      r = await run(W2, top(), { url: P(SB), purpose: 'subtitle', anonymous: true });
      ok('danach: Grundstellung wiederhergestellt, anonyme Anfrage läuft', r.fetched === 1 && baseline(W2), [r.msgs, Array.from(W2.rules.keys())]);
      W2.dropAdd = (r) => r.action && r.action.type === 'block' && !BASE.includes(r.id);
      r = await run(W2, top(), { url: P(S), purpose: 'subtitle', anonymous: false });
      ok('Sperrregel still nicht übernommen (Prüfung) → kein Abruf', r.fetched === 0 && r.msgs.some((x) => /^error/.test(x)), r);
      ok('Sperrregel still nicht übernommen → Fehlerart protection', r.raw.length >= 1 && r.raw.every((x) => x.t === 'error' && x.code === 'protection'), r.raw);
      W2.dropAdd = null;
      r = await run(W2, top(), { url: P(S), purpose: 'subtitle', anonymous: false });
      ok('Positivkontrolle danach: Sitzungsanfrage läuft wieder', r.fetched === 1 && r.cred === 'include', r);
      for (const [label, pred] of [['beim Setzen der Sperrregel', (o) => (o.addRules || []).some((x) => x.action.type === 'block' && !BASE.includes(x.id))],
        ['beim Setzen von Regel 80 mit Ausnahme', (o) => (o.addRules || []).some((x) => x.id === 80 && x.condition.excludedRequestDomains)]]) {
        const v = P(S);
        r = await run(W2, top(), { url: v, purpose: 'subtitle', anonymous: false }, { disconnectOn: pred });
        ok('Porttrennung ' + label + ' → nie gesendet', !r.sent.includes(v) && r.fetched === 0, r);
        await tick(60);
        ok('Porttrennung ' + label + ' → danach Grundstellung', baseline(W2), Array.from(W2.rules.keys()));
      }
      // Neustart des Service Workers mitten in der Kopfphase: Sitzungsregeln überleben, die neue Welt räumt vor dem ersten Abruf auf
      const W3 = world();
      await tick(50);
      const h = P(S);
      W3.hang = (x) => x === h;
      req(W3, top(), { url: h, purpose: 'subtitle', anonymous: false }, { wait: 100 });
      await tick(150);
      const orphan = Array.from(W3.rules.values()).filter((x) => !BASE.includes(x.id) || (x.id === 80 && x.condition.excludedRequestDomains));
      const W4 = world({ rules: W3.rules, session: W3.session });
      const v = P(SB);
      r = await run(W4, top('https://www.kadri-b.test/'), { url: v, purpose: 'subtitle', anonymous: true });
      ok('Neustart mit verwaisten Regeln der Kopfphase (' + orphan.map((x) => x.id).join(',') + '): erste Anfrage zu B gesendet', orphan.length > 0 && r.sent.includes(v), [orphan.map((x) => x.id), r]);
      ok('Neustart: danach Grundstellung', baseline(W4), Array.from(W4.rules.keys()));
    }
  }

  // ---------- N-H1-8: Rücksetzfehler der Schutzregeln nach dem Abruf → wahrheitsgemäßer Fehler, Antwort verworfen ----------
  if (!FF) {
    const W7 = world();
    await tick(50);
    const f0 = W7.ctx.fetch;
    let armed = false;
    W7.ctx.fetch = async (u, o) => { if (armed) W7.failAdd = (r) => r.id === 80 && !(r.condition && r.condition.excludedRequestDomains); return f0(u, o); };
    armed = true;
    const r = await run(W7, top(), { url: P('https://cdn.kadri-a.test/x'), purpose: 'subtitle', anonymous: false });
    armed = false; W7.failAdd = null;
    ok('N-H1-8 Rücksetzfehler nach dem Abruf: nur „Schutzregeln konnten nicht zurückgesetzt werden“, keine Köpfe/Antwort', r.fetched === 1 &&
      r.raw.length === 1 && r.raw[0].t === 'error' && r.raw[0].msg === 'Schutzregeln konnten nicht zurückgesetzt werden' && !leaks(r), r.msgs);
    ok('N-H1-8 Rücksetzfehler (dauerhaft): Fehlerart protection', r.raw.length === 1 && r.raw[0].code === 'protection', r.raw);
    // H1-Vertragsabschluss: Rücksetzen scheitert GENAU EINMAL (der zweite Versuch im catch gelingt) – Fehlerart bleibt protection
    // (vorher Fehlerart network → Oberfläche hätte „Netzwerkfehler“ gemeldet)
    {
      let once = 0;
      W7.ctx.fetch = async (u, o) => { if (armed) { once = 1; W7.failAdd = (x) => { if (x.id === 80 && !(x.condition && x.condition.excludedRequestDomains) && once > 0) { once--; return true; } return false; }; } return f0(u, o); };
      armed = true;
      const r1 = await run(W7, top(), { url: P('https://cdn.kadri-a.test/x1'), purpose: 'subtitle', anonymous: false });
      armed = false; W7.failAdd = null; W7.ctx.fetch = f0;
      ok('N-H1-8 Rücksetzfehler genau einmal: nur „Schutzregeln konnten nicht zurückgesetzt werden“, Fehlerart protection, keine Antwort', r1.fetched === 1 &&
        r1.raw.length === 1 && r1.raw[0].t === 'error' && r1.raw[0].msg === 'Schutzregeln konnten nicht zurückgesetzt werden' && r1.raw[0].code === 'protection' && !leaks(r1), r1.raw);
    }
    const r2 = await run(W7, top(), { url: P('https://cdn.kadri-a.test/x'), purpose: 'subtitle', anonymous: false });
    ok('N-H1-8 danach: nächste Sitzungsanfrage läuft (Grundstellung neu hergestellt)', r2.fetched === 1 && r2.cred === 'include' && r2.msgs.some((x) => /^done/.test(x)) && baseline(W7), [r2.msgs, Array.from(W7.rules.keys())]);
  }

  // ---------- N-H1-6: Sitzungsabsicht nur bei booleschem anonymous: false ----------
  {
    const W = world();
    await tick(50);
    const T = 'https://cdn.kadri-a.test/x';
    if (!FF) {
      let r = await run(W, top(), { url: P(T), purpose: 'subtitle', anonymous: false });
      ok('anonymous: false (boolesch) → Sitzung', r.fetched === 1 && r.cred === 'include', r);
    }
    for (const [label, a] of [['fehlt', undefined], ['"false"', 'false'], ['0', 0], ['null', null], ['"true"', 'true'], ['1', 1], ['{}', {}]]) {
      const m = { url: P(T), purpose: 'subtitle' };
      if (a !== undefined) m.anonymous = a;
      let r = await run(W, top(), m);
      // H1-Abschluss: unklarer Wunsch bei einem Zweck mit Sitzungsvertrag → gar keine Anfrage (früher: anonym, omit)
      ok('anonymous ' + label + ' (Zweck subtitle) → nie Sitzung: keine Anfrage', r.fetched === 0 && r.msgs.some((x) => /^error:nicht erlaubt: Sitzungswunsch unklar/.test(x)), r);
      const d = { url: P(T), purpose: 'diagnose' };
      if (a !== undefined) d.anonymous = a;
      r = await run(W, top(), d);
      ok('anonymous ' + label + ' (Zweck diagnose, refuse) → keine Anfrage (nie scheinbar angemeldet anonym)', r.fetched === 0 && r.msgs.some((x) => /^error:nicht erlaubt/.test(x)), r);
    }
    const r = await run(W, top(), { url: P(T), purpose: 'diagnose', anonymous: true });
    ok('Diagnose A/B (anonymous: true) bleibt möglich (omit)', r.fetched === 1 && r.cred === 'omit', r);
  }

  // ---------- N-H1-5: Dokumentidentität (documentId) ----------
  if (!FF) {
    const W = world();
    await tick(50);
    const T = 'https://cdn.kadri-a.test/x';
    for (const [label, s] of [['fehlt', top(undefined, { documentId: undefined })], ['leer', top(undefined, { documentId: '' })], ['Zahl', top(undefined, { documentId: 5 })], ['Objekt', top(undefined, { documentId: {} })]]) {
      if (label === 'fehlt') delete s.documentId;
      const r = await run(W, s, { url: P(T), purpose: 'subtitle', anonymous: false });
      // H1-Abschluss: Sitzungsauftrag ohne Dokumentkennung → Ablehnung vor dem Abruf (früher: anonym, omit)
      ok('documentId ' + label + ' → keine Sitzung (kein Ersatz über die Tab-Adresse): keine Anfrage', r.fetched === 0 && r.msgs.some((x) => /keine Sitzung in diesem Kontext/.test(x)), r);
      const d = await run(W, s, { url: P(T), purpose: 'diagnose', anonymous: false });
      ok('documentId ' + label + ' → Diagnose C keine Anfrage', d.fetched === 0, d);
    }
    const r = await run(W, top(), { url: P(T), purpose: 'subtitle', anonymous: false });
    ok('documentId vorhanden (Zeichenkette) → Sitzung (Positivkontrolle)', r.fetched === 1 && r.cred === 'include', r);
  }

  // ---------- N-H1-4: Firefox-Prelude gibt den Zweck weiter; Diagnose C nie scheinbar angemeldet ----------
  if (FF) {
    // echte Funktion GM_xmlhttpRequest aus firefox/prelude.js (Klammerabgleich), mit nachgebautem Port
    const pre = fs.readFileSync(path.join(ROOT, 'firefox', 'prelude.js'), 'utf8');
    const posted = [];
    let gm = null;
    try {
      const at = pre.indexOf('function GM_xmlhttpRequest(o) {');
      let i = pre.indexOf('{', at), depth = 0, end = -1;
      for (; i < pre.length; i++) { if (pre[i] === '{') depth++; else if (pre[i] === '}' && --depth === 0) { end = i + 1; break; } }
      const purposes = /const PURPOSES = \[[^\]]*\];/.exec(pre);
      const port = { onMessage: { addListener() {} }, onDisconnect: { addListener() {} }, postMessage: (x) => posted.push(x), disconnect() {} };
      const pctx = { api: { runtime: { id: 'x', connect: () => port } }, console, setTimeout, clearTimeout, btoa, atob, URL };
      vm.createContext(pctx);
      vm.runInContext('const toB64 = (u8) => ""; const binOf = (d) => null; const fromB64 = (s) => new Uint8Array(0);\n' + (purposes ? purposes[0] : '') + '\n' + pre.slice(at, end) + '\n;globalThis.gm = GM_xmlhttpRequest;', pctx);
      gm = pctx.gm;
    } catch (e) { console.log('INFO Firefox-Prelude im Nachbau nicht ausführbar: ' + String(e.message || e).slice(0, 120)); }
    ok('Firefox-Prelude: GM_xmlhttpRequest im Nachbau ausführbar', !!gm, '');
    if (gm) {
      gm({ method: 'GET', url: 'https://cdn.kadri-a.test/x', kadriPurpose: 'diagnose', anonymous: false });
      gm({ method: 'GET', url: 'https://cdn.kadri-a.test/x', kadriPurpose: 'unbekannt' });
      ok('Firefox-Prelude: Zweck diagnose wird an den Hintergrund weitergegeben', posted[0] && posted[0].purpose === 'diagnose', posted[0]);
      ok('Firefox-Prelude: unbekannter Zweck → leer', posted[1] && posted[1].purpose === '', posted[1]);
      // H1-Vertragsabschluss: der Prelude gibt den Wunsch unverändert weiter (Boolean) oder als null (unklar) – nie geraten
      ok('Firefox-Prelude: anonymous false bleibt false, fehlend → null (unklar, Hintergrund lehnt ab)', posted[0].anonymous === false && posted[1].anonymous === null, posted);
      const more = [['true', true, true], ['"false"', 'false', null], ['0', 0, null], ['1', 1, null], ['"true"', 'true', null]];
      for (const [label, a, want] of more) {
        gm({ method: 'GET', url: 'https://cdn.kadri-a.test/x', kadriPurpose: 'subtitle', anonymous: a });
        ok('Firefox-Prelude: anonymous ' + label + ' → ' + JSON.stringify(want), posted[posted.length - 1].anonymous === want, posted[posted.length - 1]);
      }
    }
    const W = world();
    await tick(50);
    const r = await run(W, top(undefined, { documentLifecycle: undefined }), { url: 'https://cdn.kadri-a.test/d', purpose: 'diagnose', anonymous: false });
    ok('Firefox: Diagnose C (ohne documentLifecycle) → keine Anfrage, Ablehnung', r.fetched === 0 && r.msgs.some((x) => /keine Sitzung in diesem Kontext/.test(x)), r);
  }

  // ---------- H1-Vertragsabschluss: Prelude-Vertrag der eigenen Plattform (Wunsch und Fehlerart unverändert weiter) ----------
  {
    const pf = FF ? 'firefox' : 'chrome';
    const pre = fs.readFileSync(path.join(ROOT, pf, 'prelude.js'), 'utf8');
    const ports = [];
    let gm = null;
    try {
      const at = pre.indexOf('function GM_xmlhttpRequest(o) {');
      let i = pre.indexOf('{', at), depth = 0, end = -1;
      for (; i < pre.length; i++) { if (pre[i] === '{') depth++; else if (pre[i] === '}' && --depth === 0) { end = i + 1; break; } }
      const purposes = /const PURPOSES = \[[^\]]*\];/.exec(pre);
      const connect = () => { const p = { posted: [], msg: [], disc: [], onMessage: { addListener: (f) => p.msg.push(f) }, onDisconnect: { addListener: (f) => p.disc.push(f) },
        postMessage: (x) => p.posted.push(x), disconnect() {} }; ports.push(p); return p; };
      const pctx = { api: { runtime: { id: 'x', connect } }, console, setTimeout, clearTimeout, btoa, atob, URL, Blob: globalThis.Blob, Uint8Array };
      vm.createContext(pctx);
      vm.runInContext('const toB64 = (u8) => ""; const binOf = (d) => null; const fromB64 = (s) => new Uint8Array(0);\n' + (purposes ? purposes[0] : '') + '\n' + pre.slice(at, end) + '\n;globalThis.gm = GM_xmlhttpRequest;', pctx);
      gm = pctx.gm;
    } catch (e) { console.log('INFO ' + pf + '-Prelude im Nachbau nicht ausführbar: ' + String(e.message || e).slice(0, 120)); }
    ok(pf + '-Prelude: GM_xmlhttpRequest im Nachbau ausführbar', !!gm, '');
    if (gm) {
      const MISSING = {};
      for (const [label, a, want] of [['true', true, true], ['false', false, false], ['fehlt', MISSING, null], ['null', null, null], ['0', 0, null], ['1', 1, null], ['"false"', 'false', null], ['"true"', 'true', null], ['Objekt', {}, null]]) {
        const o = { method: 'GET', url: 'https://cdn.kadri-a.test/x', kadriPurpose: 'subtitle' };
        if (a !== MISSING) o.anonymous = a;
        gm(o);
        const sent = ports[ports.length - 1].posted[0];
        ok(pf + '-Prelude: anonymous ' + label + ' → ' + JSON.stringify(want) + ' (unverändert oder unklar, nie geraten)', sent && sent.anonymous === want, sent && sent.anonymous);
      }
      const err = (m) => { const seen = []; gm({ url: 'https://cdn.kadri-a.test/x', anonymous: true, onerror: (r) => seen.push(['error', r.kadriError, r.error]), ontimeout: (r) => seen.push(['timeout', r.kadriError, r.error]) });
        const p = ports[ports.length - 1]; if (m === 'disconnect') p.disc.forEach((f) => f()); else p.msg.forEach((f) => f(m)); return seen; };
      for (const code of ['session', 'guard', 'protection', 'boundary', 'network', 'aborted']) {
        const r = err({ t: 'error', timeout: false, msg: 'x', code });
        ok(pf + '-Prelude: Fehlerart ' + code + ' des Hintergrunds kommt unverändert beim Aufrufer an (kadriError)', r.length === 1 && r[0][0] === 'error' && r[0][1] === code, r);
      }
      let r = err({ t: 'error', timeout: true, msg: 'timeout', code: 'timeout' });
      ok(pf + '-Prelude: Zeitüberschreitung → ontimeout mit Fehlerart timeout', r.length === 1 && r[0][0] === 'timeout' && r[0][1] === 'timeout', r);
      r = err({ t: 'error', timeout: false, msg: 'x' });
      ok(pf + '-Prelude: Fehler ohne Fehlerart → protection (Ausgang unbekannt, nie „Netzwerkfehler“)', r.length === 1 && r[0][1] === 'protection', r);
      r = err('disconnect');
      ok(pf + '-Prelude: Verbindung getrennt vor dem Ende → „getrennt“, Fehlerart protection', r.length === 1 && r[0][1] === 'protection' && r[0][2] === 'getrennt', r);
    }
  }

  // ---------- N-H1-8: wahrheitsgemäßer Diagnosetext bei Kontextverweigerung (src/080) ----------
  if (!FF) {
    const src = fs.readFileSync(path.join(ROOT, 'src', '080-helper-app.js'), 'utf8');
    // H1-Vertragsabschluss: echte Fehlerart-Funktionen mitnehmen (kadriErrKind, kadriErrText, protectionErrText)
    const m = /function hdlDiagErr\([\s\S]*?\n {2}\}\n/.exec(src), ms = /function sessionRefusalText\([\s\S]*?\n {2}\}\n/.exec(src);
    const mk = /function kadriErrKind\([\s\S]*?\n {2}\}\n/.exec(src), mt = /const kadriErrText = [^\n]*\n/.exec(src), mp = /function protectionErrText\([\s\S]*?\n {2}\}\n/.exec(src);
    let f = null, g = null;
    try { if (m && ms && mk && mt && mp) { const c = { }; vm.createContext(c); vm.runInContext(mk[0] + mt[0] + mp[0] + ms[0] + m[0] + ';globalThis.f = hdlDiagErr; globalThis.g = sessionRefusalText;', c); f = c.f; g = c.g; } } catch (e) { f = null; }
    ok('Diagnose: Fehlertext-Funktion hdlDiagErr vorhanden', !!f, 'fehlt');
    if (f) {
      const ctxRef = f('nicht erlaubt: keine Sitzung in diesem Kontext');
      ok('Diagnose: Kontextverweigerung → „nicht zulässig …“, nicht „Netzschutz“', /nicht zulässig/.test(ctxRef) && !/Netzschutz/.test(ctxRef), ctxRef);
      ok('Diagnose: eigenes Netz → „gesperrt (Netzschutz)“', f('nicht erlaubt: Adresse im eigenen Netz') === 'gesperrt (Netzschutz)', f('nicht erlaubt: Adresse im eigenen Netz'));
      const rd = f('Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt');
      ok('Diagnose: gesperrte Weiterleitung → benannt, ohne Adresse', /Weiterleitung/.test(rd) && !/https?:/.test(rd), rd);
      ok('Diagnose: sonstiger Fehler → „Netzwerkfehler“', f('Failed to fetch') === 'Netzwerkfehler', f('Failed to fetch'));
      // H1-Abschluss: Ablehnung eines Sitzungsauftrags verständlich, ohne „Netzschutz“, mit „kein Abruf“
      for (const why of ['Sitzungsgrenze nicht darstellbar', 'Ziel außerhalb der Sitzungsgrenze', 'Ziel außerhalb der Sitzungsgrenze (Schema)', 'Zugangsdaten in der Adresse',
        'keine Sitzung in diesem Kontext', 'Sitzungswunsch unklar', 'Dokument unbekannt']) {
        const t = f('nicht erlaubt: ' + why);
        ok('Diagnose: „' + why + '“ → „nicht zulässig (… – kein Abruf)“, nicht „Netzschutz“', /^nicht zulässig \(.*kein Abruf\)$/.test(t) && !/Netzschutz/.test(t) && g('nicht erlaubt: ' + why) === t, t);
      }
      ok('Diagnose: Grenze nicht darstellbar wird als solche benannt', /Anmeldegrenze dieser Seite nicht darstellbar/.test(f('nicht erlaubt: Sitzungsgrenze nicht darstellbar')), '');
      ok('Diagnose: Rücksetzfehler der Schutzregeln → benannt, nicht „Netzwerkfehler“', f('Schutzregeln konnten nicht zurückgesetzt werden') === 'Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)', f('Schutzregeln konnten nicht zurückgesetzt werden'));
      ok('Ablehnungstext nur für Gründe der Sitzungsgrenze (Netzschutz, Netzwerkfehler → leer)', g('nicht erlaubt: Adresse im eigenen Netz') === '' && g('Failed to fetch') === '' && g('') === '', '');
      // H1-Vertragsabschluss: die Fehlerart (Feld kadriError aus Hintergrund/Prelude) bestimmt den Text, nicht der Wortlaut
      const E = (k, e) => ({ kadriError: k, error: e });
      ok('Fehlerart session + „Zweck ohne Sitzungsvertrag“ → „Anmeldewunsch unklar – kein Abruf“', f(E('session', 'nicht erlaubt: Zweck ohne Sitzungsvertrag')) === 'nicht zulässig (Anmeldewunsch unklar – kein Abruf)', f(E('session', 'nicht erlaubt: Zweck ohne Sitzungsvertrag')));
      ok('Fehlerart session + „andere Site“ → „Ziel außerhalb der Anmeldegrenze – kein Abruf“', f(E('session', 'nicht erlaubt: Ziel außerhalb der Sitzungsgrenze (andere Site)')) === 'nicht zulässig (Ziel außerhalb der Anmeldegrenze – kein Abruf)', '');
      ok('Fehlerart protection (Text beliebig) → „abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)“', f(E('protection', 'Failed to fetch')) === 'abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)', f(E('protection', 'Failed to fetch')));
      ok('Fehlerart protection, Prelude „getrennt“ → abgebrochen, nicht „Netzwerkfehler“', f(E('protection', 'getrennt')) === 'abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)', '');
      ok('Fehlerart boundary → Weiterleitung benannt', f(E('boundary', 'x')) === 'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt', '');
      ok('Fehlerart guard → „gesperrt (Netzschutz)“', f(E('guard', 'nicht erlaubt: x')) === 'gesperrt (Netzschutz)', '');
      ok('Fehlerart timeout/aborted/network', f(E('timeout', '')) === 'Zeitüberschreitung' && f(E('aborted', '')) === 'abgebrochen' && f(E('network', 'Schutzregeln fehlen')) === 'Netzwerkfehler', '');
      ok('Ohne Fehlerart (Altpfad): „getrennt“ gilt als Schutzfehler, nicht als Netzwerkfehler', f({ error: 'getrennt' }) === 'abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)', f({ error: 'getrennt' }));
    }
    // Hintergrund: gescheiterte Sitzungsanfrage meldet die Möglichkeit einer gesperrten Weiterleitung (ohne Adresse)
    const W = world();
    await tick(50);
    const a = P('https://cdn.kadri-a.test/r'); W.chains[a] = P('https://cdn.kadri-b.test/x');
    const r = await run(W, top(), { url: a, purpose: 'diagnose', anonymous: false });
    ok('Hintergrund: gesperrter Schritt → Fehlertext nennt die Weiterleitung, ohne Adresse', r.msgs.length === 1 && /Weiterleitung/.test(r.msgs[0]) && !/kadri-b/.test(r.msgs[0]), r.msgs);
  }

  const pass = out.filter(Boolean).length;
  console.log('ERGEBNIS: ' + pass + ' von ' + out.length);
  process.exitCode = pass === out.length && out.length ? 0 : 1;
})().catch((e) => { console.error(e); process.exitCode = 1; });
