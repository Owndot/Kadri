// Medienleser im Hintergrund (Zweck media-range): Vertrag, Grenzen und Regeln im echten Hintergrundcode, ohne Browser.
//   node tests/media_range_check.js            (chrome/background.js)
// Geprüft: nur anonym, nur GET, Bereich höchstens 2 MiB, ganze Ressource höchstens 24 MiB, kein eigenes Netz, keine
// gemischten Inhalte, keine Zugangsdaten in der Adresse, nur Inhaltsskripte aktiver Dokumente; Absender kann weder Kopfzeilen,
// Methode noch Sitzung bestimmen; Kopfregeln nur für eigene GET-Anfragen und danach wieder weg; nie mehr Bytes als angefragt.
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
process.exitCode = 3;
const ROOT = path.join(__dirname, '..'), file = process.argv[2] || path.join(ROOT, 'chrome', 'background.js');
const out = [];
const ok = (n, c, i) => { out.push(!!c); console.log((c ? 'OK   ' : 'FAIL ') + n + (c ? '' : '  – ' + JSON.stringify(i))); };

function world(answer) {
  const W = { rules: new Map(), fetches: [], onConnect: null };
  const ev = () => ({ addListener() {} });
  const chrome = { runtime: { id: 'x', getURL: (p) => 'chrome-extension://x/' + p, onConnect: { addListener: (f) => { W.onConnect = f; } }, onMessage: ev(), onInstalled: ev(), onStartup: ev(), getManifest: () => ({ version: '1' }) },
    action: { onClicked: ev() }, tabs: { onRemoved: ev(), sendMessage() {} },
    webRequest: { onHeadersReceived: ev(), onBeforeRequest: ev(), onBeforeSendHeaders: ev(), onCompleted: ev(), onErrorOccurred: ev(), onBeforeRedirect: ev() },
    storage: { local: { get: async () => ({}), set: async () => {}, remove: async () => {} }, session: { get: async () => ({}), set: async () => {} } },
    declarativeNetRequest: { updateSessionRules: async (o) => { (o.removeRuleIds || []).forEach((i) => W.rules.delete(i)); (o.addRules || []).forEach((r) => W.rules.set(r.id, JSON.parse(JSON.stringify(r)))); },
      getSessionRules: async () => Array.from(W.rules.values()) }, scripting: {} };
  const ctx = { chrome, console, URL, AbortController, setTimeout, clearTimeout, btoa, atob, TextEncoder, TextDecoder, crypto: globalThis.crypto, Uint8Array,
    fetch: async (u, o) => {
      const f = { u, o: { method: o.method || 'GET', credentials: o.credentials, redirect: o.redirect, headers: Object.assign({}, o.headers), referrerPolicy: o.referrerPolicy, signal: o.signal }, rules: Array.from(W.rules.values()).filter((r) => r.id >= 1000 && r.id < 899999).map((r) => JSON.parse(JSON.stringify(r))), read: 0 };
      W.fetches.push(f);
      const a = Object.assign({ status: 206, url: u, redirected: false, h: { 'content-type': 'video/mp4', 'content-range': 'bytes 0-9/100', 'set-cookie': 'geheim=1', 'x-geheim': '1' }, size: 10, piece: 65536 }, answer ? answer(u, o) : {});
      let left = a.size;
      return { status: a.status, statusText: '', url: a.url, redirected: a.redirected, headers: new Headers(a.h), body: { getReader: () => ({ cancel: async () => {}, read: async () => {
        if (o.signal && o.signal.aborted) throw Object.assign(new Error('x'), { name: 'AbortError' });
        if (left <= 0) return { done: true };
        const n = Math.min(a.piece, left); left -= n; f.read += n; return { done: false, value: new Uint8Array(n) }; } }) } };
    } };
  ctx.globalThis = ctx; vm.createContext(ctx);
  ctx.importScripts = (...l) => l.forEach((f) => { if (!/^channel\//.test(f)) vm.runInContext(fs.readFileSync(f === 'psl.js' ? path.join(ROOT, 'vendor', 'psl.js') : f, 'utf8'), ctx); });
  vm.runInContext(fs.readFileSync(file, 'utf8'), ctx);
  return W;
}
const PAGE = 'https://www.kadri-a.test/seite?geheim=1';
const top = (url = PAGE, o) => Object.assign({ id: 'x', frameId: 0, tab: { id: 7, url }, url, origin: new URL(url).origin, documentLifecycle: 'active', documentId: 'D0' }, o);
function ask(W, m, sender = top()) {
  return new Promise((res) => {
    const msgs = [], n = W.fetches.length, end = () => res({ msgs, last: msgs[msgs.length - 1] || {}, f: W.fetches.slice(n), bytes: msgs.filter((x) => x.t === 'chunk').reduce((s, x) => s + Buffer.from(x.b, 'base64').length, 0), head: msgs.find((x) => x.t === 'range') });
    const port = { name: 'kadri-xhr', sender, postMessage: (x) => { msgs.push(x); if (x.t === 'done' || x.t === 'error') setTimeout(end, 5); }, onDisconnect: { addListener() {} }, onMessage: { addListener: (f) => { port._f = f; } }, disconnect() {} };
    W.onConnect(port);
    if (!port._f) { res({ msgs, last: {}, f: [], bytes: 0, refused: true }); return; }
    port._f(Object.assign({ t: 'req', purpose: 'media-range', a: 0, b: 9 }, m));
    setTimeout(end, 500);
  });
}
const U = 'https://cdn.kadri-b.test/v.mp4';
(async () => {
  let W = world(); await new Promise((r) => setTimeout(r, 50));
  let r = await ask(W, { url: U });
  ok('Bereich wird gelesen, anonym, GET', r.last.t === 'done' && r.bytes === 10 && r.f.length === 1 && r.f[0].o.credentials === 'omit' && r.f[0].o.method === 'GET' && r.f[0].o.headers.Range === 'bytes=0-9', r);
  ok('Antwortkopf: nur feste Kopfzeilen', r.head && Object.keys(r.head.h).sort().join() === 'content-range,content-type', r.head);
  const rs = r.f[0].rules, ref = rs.find((x) => x.action.requestHeaders.some((h) => h.header === 'referer')), org = rs.find((x) => x.action.requestHeaders.some((h) => h.header === 'origin'));
  ok('Referer nur Origin der Seite und nur an die Zielorigin, Origin-Kopfzeile entfernt', ref && ref.action.requestHeaders[0].value === 'https://www.kadri-a.test/' && ref.condition.urlFilter === '|https://cdn.kadri-b.test/' && org && org.action.requestHeaders[0].operation === 'remove', rs);
  ok('Kopfregeln nur für eigene GET-Anfragen der Erweiterung', rs.every((x) => (x.condition.requestMethods || []).join() === 'get' && (x.condition.initiatorDomains || x.condition.tabIds)), rs);
  ok('Danach keine Kopfregel übrig', !Array.from(W.rules.keys()).some((i) => i >= 1000 && i < 899999), Array.from(W.rules.keys()));
  r = await ask(W, { url: U, method: 'POST', anonymous: false, session: true, credentials: 'include', headers: { Cookie: 'a=1', Authorization: 'x', Range: 'bytes=0-999999999' }, data: 'x' });
  ok('Absender kann Methode, Sitzung und Kopfzeilen nicht bestimmen', r.f.length === 1 && r.f[0].o.credentials === 'omit' && r.f[0].o.method === 'GET' && JSON.stringify(r.f[0].o.headers) === '{"Range":"bytes=0-9"}', r.f);
  r = await ask(W, { url: U, noref: true });
  ok('Seite ohne Referer: keiner gesetzt', r.f.length === 1 && !r.f[0].rules.some((x) => x.action.requestHeaders.some((h) => h.header === 'referer')), r.f);
  r = await ask(W, { url: U, pin: true });
  ok('Festgelegte Endadresse: keine Weiterleitung', r.f.length === 1 && r.f[0].o.redirect === 'error', r.f);
  for (const [n, m, s] of [
    ['Bereich über 2 MiB', { url: U, a: 0, b: 2 << 20 }], ['Bereich rückwärts', { url: U, a: 9, b: 0 }], ['Bereich negativ', { url: U, a: -1, b: 5 }], ['Bereich keine Zahl', { url: U, a: '0', b: '9' }], ['Bereich fehlt', { url: U, a: undefined, b: undefined }],
    ['eigenes Netz 192.168', { url: 'http://192.168.0.1/v.mp4' }, top('http://www.kadri-a.test/')], ['eigenes Gerät 127.0.0.1', { url: 'http://127.0.0.1:47811/v.mp4' }, top('http://www.kadri-a.test/')], ['localhost', { url: 'https://localhost/v.mp4' }], ['IPv6 ::1', { url: 'http://[::1]/v.mp4' }, top('http://www.kadri-a.test/')], ['Metadaten 169.254', { url: 'http://169.254.169.254/x' }, top('http://www.kadri-a.test/')],
    ['http aus https-Seite', { url: 'http://cdn.kadri-b.test/v.mp4' }], ['Zugangsdaten in der Adresse', { url: 'https://a:b@cdn.kadri-b.test/v.mp4' }], ['file:', { url: 'file:///etc/passwd' }], ['data:', { url: 'data:text/plain,x' }], ['Erweiterungsadresse', { url: 'chrome-extension://x/options.html' }], ['leere Adresse', { url: '' }],
    ['fremde Erweiterung', { url: U }, top(PAGE, { id: 'y' })], ['Absender ohne Tab', { url: U }, { id: 'x', url: PAGE, origin: 'https://www.kadri-a.test' }], ['nicht aktives Dokument', { url: U }, top(PAGE, { documentLifecycle: 'cached' })],
  ]) {
    r = await ask(W, m, s || top());
    ok('Verweigert ohne Abruf: ' + n, r.f.length === 0 && !r.head && !r.bytes, r);
  }
  // Eingebettetes Fenster derselben Herkunft (Browser nennt about:blank): anonym mit seiner Herkunft, sonst nichts
  const blank = (o) => Object.assign({ id: 'x', frameId: 4, tab: { id: 7, url: PAGE }, url: 'about:blank', origin: 'https://www.kadri-a.test', documentLifecycle: 'active', documentId: 'D4' }, o);
  r = await ask(W, { url: U, session: true, anonymous: false, credentials: 'include' }, blank());
  ok('Unterfenster mit about:blank: gelesen, anonym, Referer nur seine Herkunft', r.last.t === 'done' && r.f.length === 1 && r.f[0].o.credentials === 'omit' &&
    r.f[0].rules.some((x) => x.action.requestHeaders.some((h) => h.header === 'referer' && h.value === 'https://www.kadri-a.test/')), r);
  for (const [n, o, m] of [['undurchsichtiger Ursprung', { origin: 'null' }], ['Ursprung fehlt', { origin: undefined }], ['Hauptfenster', { frameId: 0 }], ['Kennung fehlt', { frameId: undefined }], ['fremde Erweiterung', { id: 'y' }],
    ['nicht aktiv', { documentLifecycle: 'cached' }], ['data:-Fenster', { url: 'data:text/html,x' }], ['http aus https-Herkunft', {}, { url: 'http://cdn.kadri-b.test/v.mp4' }], ['eigenes Gerät', { origin: 'http://www.kadri-a.test' }, { url: 'http://127.0.0.1:47811/v.mp4' }]]) {
    r = await ask(W, Object.assign({ url: U }, m), blank(o));
    ok('Unterfenster mit about:blank verweigert: ' + n, r.f.length === 0 && !r.head && !r.bytes, r);
  }
  for (const purpose of [undefined, 'save', 'helper-diag']) {
    const w2 = world(); await new Promise((x) => setTimeout(x, 30));
    r = await ask(w2, { purpose, url: 'https://www.kadri-a.test/v.mp4', a: undefined, b: undefined, anonymous: false, session: true }, blank());
    ok('about:blank zählt nie für eine Sitzung (' + purpose + ')', r.f.every((x) => x.o.credentials !== 'include'), r.f);
  }
  W = world(() => ({ size: 5 << 20 })); await new Promise((x) => setTimeout(x, 50));
  r = await ask(W, { url: U, a: 0, b: 999 });
  ok('Server schickt mehr als angefragt: verworfen, Übertragung abgebrochen', r.bytes <= 1000 && r.f[0].read <= 131072 && r.f[0].o.signal.aborted, { b: r.bytes, l: r.last, read: r.f[0].read });
  W = world(() => ({ status: 200, size: 50 << 20, h: { 'content-type': 'video/mp4' } })); await new Promise((x) => setTimeout(x, 50));
  r = await ask(W, { url: U, a: 0, b: 65535 });
  ok('Bereich ignoriert (200): nur der Anfang zur Typerkennung', r.bytes === 4096 && r.f[0].read <= 131072 && r.f[0].o.signal.aborted, { b: r.bytes, read: r.f[0].read });
  r = await ask(W, { url: U, a: 65536, b: 131071 });
  ok('Bereich ignoriert mitten in der Datei: keine Bytes', r.bytes === 0 && r.head && r.head.status === 200, r.last);
  r = await ask(W, { url: U, whole: true });
  ok('Ganze Ressource über 24 MiB: verworfen', r.last.t === 'error' && r.f[0].read <= (24 << 20) + 131072 && r.f[0].o.signal.aborted, { l: r.last, read: r.f[0].read });
  W = world(() => ({ url: 'http://cdn.kadri-b.test/v.mp4', redirected: true })); await new Promise((x) => setTimeout(x, 50));
  r = await ask(W, { url: U });
  ok('Weiterleitung auf unverschlüsseltes http: nichts aus der Antwort', r.last.t === 'error' && !r.bytes && !r.head, r.msgs);
  const n = out.filter(Boolean).length;
  console.log('ERGEBNIS: ' + n + ' von ' + out.length);
  process.exitCode = n === out.length ? 0 : 1;
})();
