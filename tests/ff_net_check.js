// Firefox: Schutz auf Netzwerk-Ebene (webRequest, jede Weiterleitung, DNS) – mit nachgebauter Browser-Schnittstelle geprüft.
// Jede Anfrage hat eine requestId, die über alle Weiterleitungen gleich bleibt: Ausnahmen gelten nur für die erste Adresse
// der Anfrage, für die sie gedacht sind; Cookies/Authorization nur innerhalb der Seite der ersten Adresse.
const fs = require('fs'), path = require('path'), vm = require('vm');
const file = process.argv[2];
const src = fs.readFileSync(file, 'utf8');
const psl = fs.readFileSync(path.join(path.dirname(file), '..', 'vendor', 'psl.js'), 'utf8');
function load(withWebRequest, extra) {
  const L = {};
  const on = (k) => ({ addListener: (f) => { L[k] = f; } });
  let onConnect = null;
  const api = {
    runtime: { getURL: (p) => 'moz-extension://abc/' + p, onConnect: { addListener: (f) => { onConnect = f; } }, onMessage: { addListener() {} }, id: 'x' },
    webRequest: withWebRequest ? { onBeforeRequest: on('req'), onBeforeSendHeaders: on('hdr'), onCompleted: on('done'), onErrorOccurred: on('err'), onHeadersReceived: { addListener() {} } }
      : { onHeadersReceived: { addListener() {} } },
    dns: { resolve: async (h) => ({ addresses: h === 'rebind.example' ? ['192.168.1.5'] : ['93.184.216.34'] }) },
    tabs: { onRemoved: { addListener() {} } }, declarativeNetRequest: {}, contextMenus: { create() {}, onClicked: { addListener() {} } }, menus: null,
    storage: { local: { get: async () => ({}), set: async () => {} } }, action: null, browserAction: { onClicked: { addListener() {} } },
  };
  const fetched = [];
  const ctx = { browser: api, chrome: api, console, URL, AbortController, crypto: globalThis.crypto, setTimeout, clearTimeout, btoa, atob, TextEncoder,
    fetch: async (u, o) => { fetched.push(u); return { status: 200, statusText: 'OK', url: u, headers: new Map(), text: async () => 'ok' }; } };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(psl, ctx); vm.runInContext(src, ctx); if (extra) vm.runInContext(extra, ctx);
  const ask = (from, m) => new Promise((res) => {
    const msgs = [];
    const port = { name: 'kadri-xhr', sender: { url: from }, postMessage: (x) => { msgs.push(x); if (x.t === 'done' || x.t === 'error') res(msgs); },
      onDisconnect: { addListener() {} }, onMessage: { addListener: (f) => { port._f = f; } } };
    // H1-Vertragsabschluss: prelude.js sendet anonymous immer boolesch – hier ausdrücklich anonym (Schutz unabhängig vom Wunsch)
    onConnect(port); port._f(Object.assign({ t: 'req', method: 'GET', headers: {}, anonymous: true }, m));
    setTimeout(() => res(msgs), 300);
  });
  return { L, ask, fetched, ctx };
}
// P0-B NO-GO F-T-2: Exitcode 0 nur, wenn der Lauf vollständig endet und kein Check fehlschlägt (vorher 3 = unvollständig)
process.exitCode = 3;
const said = [];
const say = (ok, name, info) => { said.push(!!ok); console.log((ok ? 'OK   ' : 'FAIL ') + name + (ok ? '' : '  – ' + JSON.stringify(info))); };
const own = (requestId, url) => ({ requestId, tabId: -1, originUrl: 'moz-extension://abc/_generated_background_page.html', url });
const H = (names) => names.map((name) => ({ name, value: 'x' }));
(async () => {
  const { L, ask, ctx } = load(true);
  let msgs;
  let id = 1;
  // einzelne Anfragen (jeweils erste Adresse)
  for (const [u, want] of [['https://example.com/a.vtt', false], ['http://192.168.1.1/', true], ['http://127.0.0.1:47811/x', true], ['http://127.0.0.1:47899/p1/ch/hs', true], ['https://rebind.example/x', true], ['http://user@10.0.0.1/', true]]) {
    const r = await L.req(own(id++, u)); say((!!(r && r.cancel)) === want, (want ? 'gesperrt: ' : 'erlaubt: ') + u, r);
  }
  const page = await L.req({ requestId: id++, tabId: 5, originUrl: 'https://site/', url: 'http://192.168.1.1/' });
  say(!(page && page.cancel), 'Anfragen der Seiten selbst unberührt', page);
  // Weiterleitung einer öffentlichen Anfrage zum alten Helfer-Port: gesperrt
  let rid = id++;
  await L.req(own(rid, 'https://evil.example/r'));
  let r = await L.req(own(rid, 'http://127.0.0.1:47811/download?u=x'));
  say(r && r.cancel, 'Weiterleitung zum alten Helfer-Port: gesperrt', r);
  // Medienserver: genau seine Adresse ist während der Anfrage frei – aber nur für die Anfrage, die dort BEGINNT
  ctx.allowExact('http://192.168.0.5:8096/Videos/1');
  r = await L.req(own(id++, 'http://192.168.0.5:8096/Videos/1'));
  say(!(r && r.cancel), 'Medienserver: die angefragte Adresse ist erreichbar', r);
  rid = id++;
  await L.req(own(rid, 'https://evil.example/r2'));
  r = await L.req(own(rid, 'http://192.168.0.5:8096/Videos/1'));
  say(r && r.cancel, 'gleichzeitige fremde Anfrage, die zur selben Adresse weiterleitet: gesperrt', r);
  r = await L.req(own(id++, 'http://192.168.0.5:8096/admin'));
  say(r && r.cancel, 'andere Adresse desselben Servers: gesperrt', r);
  rid = id++;
  await L.req(own(rid, 'http://192.168.0.5:8096/Videos/1'));
  r = await L.req(own(rid, 'http://192.168.0.5:8096/Videos/2'));
  say(r && r.cancel, 'Weiterleitung des Medienservers selbst: gesperrt (unerwartet)', r);
  ctx.dropExact('http://192.168.0.5:8096/Videos/1');
  r = await L.req(own(id++, 'http://192.168.0.5:8096/Videos/1'));
  say(r && r.cancel, 'nach der Anfrage: wieder gesperrt', r);
  // Cookies/Authorization: bleiben innerhalb der Seite, fallen beim Schritt zu einer anderen Seite weg (vor dem Absenden)
  rid = id++;
  await L.req(own(rid, 'https://www.site.example/a'));
  let h = L.hdr(Object.assign(own(rid, 'https://www.site.example/a'), { requestHeaders: H(['Cookie', 'Authorization', 'Range']) }));
  say(!h.requestHeaders, 'erste Adresse: Cookie und Authorization bleiben', h);
  h = L.hdr(Object.assign(own(rid, 'https://cdn.site.example/b'), { requestHeaders: H(['Cookie', 'Authorization', 'Range']) }));
  say(!h.requestHeaders, 'Weiterleitung innerhalb der Seite (cdn.): bleiben', h);
  h = L.hdr(Object.assign(own(rid, 'https://other.example/c'), { requestHeaders: H(['Cookie', 'Authorization', 'Proxy-Authorization', 'Range']) }));
  say(h.requestHeaders && h.requestHeaders.map((x) => x.name).join() === 'Range', 'Weiterleitung zu einer anderen Seite: Cookie/Authorization entfernt, Rest bleibt', h);
  rid = id++;
  await L.req(own(rid, 'https://alice.eu.org/a'));
  h = L.hdr(Object.assign(own(rid, 'https://bob.eu.org/c'), { requestHeaders: H(['Cookie']) }));
  say(h.requestHeaders && h.requestHeaders.length === 0, 'eu.org: alice → bob gilt als andere Seite', h);
  L.done({ requestId: rid });
  // Medienleser: jede Anfrage trägt ihre Kennung; der Wächter entfernt sie auf jedem Schritt und wendet den Vertrag dieser Anfrage an
  const bind = vm.runInContext('bind', ctx), contracts = vm.runInContext('contracts', ctx);
  const K = (k, more) => [{ name: 'X-Kadri-Bind', value: k }].concat(H(['Cookie', 'Cookie2', 'Authorization', 'Proxy-Authorization', 'Origin', 'Referer', 'Range'].concat(more || [])));
  const kv = (x) => (x.requestHeaders || []).map((y) => y.name + (y.name === 'Referer' ? '=' + y.value : '')).join();
  const k = bind({ origin: 'https://media.example', ref: 'https://www.site.example/', https: true });
  say(/^[0-9a-f]{32}$/.test(k), 'Bindung: Kennung ist zufällig, 32 Hexzeichen', k);
  rid = id++;
  await L.req(own(rid, 'https://media.example/a.mp4'));
  h = L.hdr(Object.assign(own(rid, 'https://media.example/a.mp4'), { requestHeaders: K(k) }));
  say(kv(h) === 'Range,Referer=https://www.site.example/', 'Bindung, erste Adresse: keine Anmeldung, keine Herkunft, keine Kennung; Referer nur die Herkunft der Seite', h);
  h = L.hdr(Object.assign(own(rid, 'https://edge.example/a.mp4'), { requestHeaders: K(k) }));
  say(kv(h) === 'Range', 'Bindung, Umleitung zu einem anderen Server: auch kein Referer mehr', h);
  h = L.hdr(Object.assign(own(rid, 'http://media.example/a.mp4'), { requestHeaders: K(k) }));
  say(h.cancel === true, 'Bindung, Umleitung von https zu http: gesperrt', h);
  h = L.hdr(Object.assign(own(id++, 'https://media.example/a.mp4'), { requestHeaders: K('0'.repeat(32)) }));
  say(h.cancel === true, 'unbekannte Kennung: Anfrage geht nicht hinaus', h);
  contracts.delete(k);
  h = L.hdr(Object.assign(own(rid, 'https://media.example/a.mp4'), { requestHeaders: K(k) }));
  say(h.cancel === true, 'beendeter Auftrag: seine Kennung gilt nicht mehr', h);
  // Testpaket mit Kadri Helper (firefox-helfer/background-kanal.js): genau eine Ausnahme mehr, wie Regel 40 in Chrome
  const kanal = load(true, fs.readFileSync(path.join(path.dirname(file), '..', 'firefox-helfer', 'background-kanal.js'), 'utf8'));
  const post = (url, o) => Object.assign(own(id++, url), { method: 'POST', type: 'xmlhttprequest' }, o || {}), C = 'http://127.0.0.1:47899/p1/';
  say((await kanal.ctx.KadriChannel.networkPrecondition()) === true, 'Kanal: Wächter steht');
  for (const x of ['pair/m0', 'pair/m2', 'ch/hs', 'ch/rec']) { r = await kanal.L.req(post(C + x)); say(!(r && r.cancel), 'Kanal: POST /p1/' + x + ' erlaubt', r); }
  for (const [n, q] of [['GET', post(C + 'ch/hs', { method: 'GET' })], ['anderer Pfad', post(C + 'x')], ['Pfad mit Zusatz', post(C + 'ch/hs?x=1')], ['pair/m1', post(C + 'pair/m1')], ['alter Port 47811', post('http://127.0.0.1:47811/p1/ch/hs')],
    ['localhost', post('http://localhost:47899/p1/ch/hs')], ['[::1]', post('http://[::1]:47899/p1/ch/hs')], ['mit Zugangsdaten', post('http://u@127.0.0.1:47899/p1/ch/hs')], ['Router', post('http://192.168.1.1/p1/ch/hs')]]) {
    r = await kanal.L.req(q); say(r && r.cancel === true, 'Kanal: ' + n + ' gesperrt', r);
  }
  rid = id++;
  await kanal.L.req(Object.assign(own(rid, 'https://evil.example/r'), { method: 'POST', type: 'xmlhttprequest' }));
  r = await kanal.L.req(Object.assign(own(rid, C + 'ch/hs'), { method: 'POST', type: 'xmlhttprequest' }));
  say(r && r.cancel === true, 'Kanal: Umleitung dorthin gesperrt', r);
  msgs = await kanal.ask('https://www.example.com/', { url: C + 'ch/hs', method: 'POST' });
  say(!kanal.fetched.length && msgs.some((x) => x.t === 'error'), 'Kanal: über den allgemeinen Abrufweg der Seite weiter unerreichbar', msgs);
  const zu = load(false, fs.readFileSync(path.join(path.dirname(file), '..', 'firefox-helfer', 'background-kanal.js'), 'utf8'));
  say((await zu.ctx.KadriChannel.networkPrecondition()) === false, 'Kanal: ohne Wächter geht nichts zur App');
  // ohne webRequest (Schutz nicht aktiv): keine Anfragen hinaus, auch nicht zum alten Helfer-Port
  const off = load(false);
  msgs = await off.ask('https://www.example.com/', { url: 'https://www.example.com/a.vtt' });
  say(!off.fetched.length && msgs.some((x) => x.t === 'error' && /Schutzregeln/.test(x.msg)), 'Schutz nicht aktiv: Anfrage wird nicht gestellt', msgs);
  msgs = await off.ask('https://www.example.com/', { url: 'http://127.0.0.1:47811/version' });
  say(!off.fetched.length && msgs.some((x) => x.t === 'error'), '… alter Helfer-Port ebenfalls nicht', msgs);
  const pass = said.filter(Boolean).length;
  console.log('ERGEBNIS: %d von %d', pass, said.length);
  process.exitCode = said.length && pass === said.length ? 0 : 1;
})();
