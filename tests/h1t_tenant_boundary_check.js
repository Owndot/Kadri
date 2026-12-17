// H1-Mandantengrenzen (Audit 41c610e): Kadris ausdrückliche Hosting-Endungen (SHARED_SUFFIX in src/070) gelten neben der
// Public Suffix List in JEDER Site-Entscheidung – strengere Trennung gewinnt.
//   node tests/h1t_tenant_boundary_check.js            (nach node tools/build.js)
// Orakel ist die Liste selbst, nicht psl.js: Für jede Endung T sind a.T und b.T verschiedene Sites, a.T und cdn.a.T
// dieselbe, T selbst hat keine darstellbare Sitzungsgrenze. Geprüft am echten Code:
//   1  Regelquelle   psl.js trägt genau die Liste aus src/070; das Inhaltsskript bettet dieselbe psl.js ein
//   2  Strenge       gegenüber der reinen PSL nie gröber (alle Regeln, 3 Ebenen); gegenüber der alten Heuristik bei allen
//                    Mandantenhosts nie gröber; Abweichungen von der reinen PSL nur unter Mandantenendungen
//   3  Aufrufer      ownSite/needsResolve im gebauten Inhaltsskript (dist/chrome, dist/firefox)
//   4  Chrome        guard + sessionContractRefusal (direkt), sessionAllowed, typeProbeRefusal, Sperrregeln 82/85 vor
//                    dem Versand (DNR-Suffixsemantik), inSessionBoundary (Endadressprüfung)
//   5  Firefox       sessionContractRefusal, Kopfzeilenschutz bei Weiterleitung (onBeforeSendHeaders)
//   6  Gegenkontrollen  ausdrücklich anonym bleibt zulässig; normale Sites (kadri-a.test, bbc.co.uk) behalten die Sitzung
// Exitcode 0 nur ohne FAIL, 1 bei FAIL, 3 unvollständig.
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
process.exitCode = 3;
const ROOT = path.join(__dirname, '..');
const out = [];
const ok = (name, cond, info) => { out.push(!!cond); console.log((cond ? 'OK   ' : 'FAIL ') + name + (info !== undefined ? '  – ' + JSON.stringify(info) : '')); };
const fails = (label, list) => ok(label + ' (' + list.n + ' Fälle)', list.bad.length === 0, list.bad.length ? list.bad.slice(0, 5) : undefined);
const tally = () => ({ n: 0, bad: [] });
const want = (t, cond, info) => { t.n++; if (!cond) t.bad.push(info); };

// ---------- Orakel: die bisherige Schutzliste ----------
const s070 = fs.readFileSync(path.join(ROOT, 'src', '070-extern-ytdlnis.js'), 'utf8');
const TEN = eval(/const SHARED_SUFFIX = (\[[^\]]*\]);/.exec(s070)[1]);
ok('Schutzliste src/070: 34 Hosting-Endungen, ohne Doppelte', TEN.length === 34 && new Set(TEN).size === 34, TEN.length);
// alte Heuristik (Userscript, ohne PSL) – Originalfunktion aus src/070
const heur = vm.runInNewContext(s070.slice(s070.indexOf('  const SHARED_SUFFIX ='), s070.indexOf('  // Sitzungswunsch der Aufrufer')) + '\n;baseDomain', {});
ok('alte Heuristik trennt a.T/b.T für alle 34 (Referenz)', TEN.every((t) => heur('a.' + t) !== heur('b.' + t) && heur('cdn.a.' + t) === heur('a.' + t)));

// ---------- 1 Regelquelle ----------
const pslSrc = fs.readFileSync(path.join(ROOT, 'vendor', 'psl.js'), 'utf8');
const inPsl = JSON.parse(/const KADRI_TENANT_SUFFIXES = (".*?");/.exec(pslSrc)[1]).split(',');
ok('vendor/psl.js trägt genau die Liste aus src/070 (Reihenfolge, Inhalt)', JSON.stringify(inPsl) === JSON.stringify(TEN));
const merged = vm.runInNewContext(pslSrc + '\n;({ pslBase, pslBoundary })', {});
const pureSrc = pslSrc.replace(/^const KADRI_TENANT_SUFFIXES = .*$/m, 'const KADRI_TENANT_SUFFIXES = "";')
  .replace("for (const t of KADRI_TENANT_SUFFIXES.split(',')) R.add(t);", '');
ok('Gegenprobe-Aufbau: reine PSL ohne Mandantenregeln ableitbar', pureSrc !== pslSrc && !/R\.add\(t\)/.test(pureSrc));
const pure = vm.runInNewContext(pureSrc + '\n;({ pslBase, pslBoundary })', {});
for (const d of ['chrome', 'firefox', 'test', 'test-firefox']) {
  const f = path.join(ROOT, 'dist', d, 'content.js');
  if (!fs.existsSync(f)) continue;
  const c = fs.readFileSync(f, 'utf8');
  ok('dist/' + d + ': psl.js eingebettet und kopiert, Mandantenliste darin', c.split(pslSrc).length === 2 && fs.readFileSync(path.join(ROOT, 'dist', d, 'psl.js'), 'utf8') === pslSrc);
}

// ---------- 2 Strenge ----------
{
  const ts = tally(), tp = tally(), tdiff = tally(), th = tally();
  for (const t of TEN) {
    const [a, b, c] = ['a.' + t, 'b.' + t, 'cdn.a.' + t];
    want(ts, merged.pslBase(a) === a && merged.pslBase(b) === b && merged.pslBase(c) === a && merged.pslBase(t) === t, t);
    want(ts, merged.pslBoundary(t) === null && !!merged.pslBoundary(a), t + ' Grenze');
    for (const h of [t, a, b, c, 'www.' + t, 'x.cdn.a.' + t]) {
      const m = merged.pslBase(h), o = heur(h);
      want(th, m === o || m.endsWith('.' + o), { h, neu: m, alt: o });
    }
  }
  const LIST = JSON.parse(/const PSL_LIST = (".*?");/.exec(pslSrc)[1]).split(',');
  const under = (h) => TEN.some((t) => h === t || h.endsWith('.' + t));
  for (const r of LIST.concat(TEN)) {
    const x = r.replace(/^!/, '').replace(/^\*\./, '');
    for (const h of [x, 'a.' + x, 'b.a.' + x]) {
      const m = merged.pslBase(h), p = pure.pslBase(h);
      want(tp, m === p || m.endsWith('.' + p), { h, neu: m, psl: p });
      if (m !== p) want(tdiff, under(h), { h, neu: m, psl: p });
      const bm = merged.pslBoundary(m), bp = pure.pslBoundary(m);
      if (bm && bp) want(tp, bp.nested.every((d) => bm.nested.includes(d)), { site: m, fehlt: bp.nested.filter((d) => !bm.nested.includes(d)) });
    }
  }
  fails('je Endung: a.T ≠ b.T, cdn.a.T = a.T, T ohne darstellbare Grenze', ts);
  fails('nie gröber als die reine PSL (Site und eingebettete Teilbäume, alle Regeln × 3 Ebenen)', tp);
  fails('Abweichung von der reinen PSL nur unter Mandantenendungen', tdiff);
  fails('nie gröber als die alte Heuristik bei Mandantenhosts', th);
  const changed = TEN.filter((t) => pure.pslBase('a.' + t) !== merged.pslBase('a.' + t));
  ok('wirksam neu gegenüber der gebündelten PSL genau: glitch.me, wordpress.com, tumblr.com, neocities.org, b-cdn.net',
    JSON.stringify(changed.slice().sort()) === JSON.stringify(['b-cdn.net', 'glitch.me', 'neocities.org', 'tumblr.com', 'wordpress.com']), changed);
}

// ---------- 3 Aufrufer im gebauten Inhaltsskript ----------
for (const d of ['chrome', 'firefox']) {
  const f = path.join(ROOT, 'dist', d, 'content.js');
  if (!fs.existsSync(f)) { ok('dist/' + d + '/content.js vorhanden', false); continue; }
  const c = fs.readFileSync(f, 'utf8');
  const part = (a, b) => { const i = c.indexOf(a), j = c.indexOf(b, i + 1); if (i < 0 || j < 0) throw new Error(a); return c.slice(i, j); };
  const code = part('let kadriPslCache', '// ===== Ende Public Suffix List') + '\n' + part('const SHARED_SUFFIX =', '// Strict origin comparison') +
    '\n;({ ownSite, needsResolve, baseDomain, setHost: (h) => { location = new URL("https://" + h + "/seite"); } })';
  const box = { URL, location: null, PLAYLIST_RE: /\.m3u8/i, META: false, hostOf: (u) => { try { return new URL(u).hostname; } catch (e) { return ''; } } };
  const C = vm.runInNewContext(code, box);
  const t = tally(), ctl = tally();
  for (const s of TEN) {
    C.setHost('a.' + s);
    want(t, C.ownSite('https://b.' + s + '/x') === false && C.needsResolve('https://b.' + s + '/v.mp4') === false, 'fremd ' + s);
    want(t, C.ownSite('https://cdn.a.' + s + '/x') === true, 'eigen ' + s);
    C.setHost(s);
    want(t, C.ownSite('https://a.' + s + '/x') === false, 'Endung → Mandant ' + s);
  }
  for (const [p, q, w] of [['www.kadri-a.test', 'cdn.kadri-a.test', true], ['www.bbc.co.uk', 'cdn.bbc.co.uk', true], ['a.eu.org', 'b.eu.org', false], ['www.abc.de', 'cdn.abc.de', true]]) {
    C.setHost(p); want(ctl, C.ownSite('https://' + q + '/x') === w, [p, q, w]);
  }
  fails('dist/' + d + ' Aufrufer: Sitzungswunsch nur für den eigenen Mandanten (ownSite, needsResolve)', t);
  fails('dist/' + d + ' Aufrufer: Gegenkontrollen normale Sites unverändert', ctl);
}

// ---------- 4 Chrome-Hintergrund ----------
function loadBg(which) {
  const FF = which === 'firefox';
  const ev = () => ({ addListener() {} });
  const rules = new Map(), hooks = {};
  const wr = (k) => ({ addListener: (f) => { hooks[k] = f; } });
  const chrome = { runtime: { id: 'x', getURL: (p) => (FF ? 'moz-extension://x/' : 'chrome-extension://x/') + p, onConnect: ev(), onMessage: ev(), onInstalled: ev(), onStartup: ev() },
    action: { onClicked: ev() }, browserAction: { onClicked: ev() }, tabs: { onRemoved: ev(), sendMessage() {} },
    storage: { local: { get: async () => ({}), set: async () => {}, remove: async () => {} }, session: { get: async () => ({}), set: async () => {} } },
    declarativeNetRequest: FF ? undefined : {
      updateSessionRules: async (o) => { (o.removeRuleIds || []).forEach((id) => rules.delete(id)); (o.addRules || []).forEach((r) => rules.set(r.id, JSON.parse(JSON.stringify(r)))); },
      getSessionRules: async () => Array.from(rules.values()) },
    webRequest: FF ? { onBeforeRequest: wr('req'), onBeforeSendHeaders: wr('hdr'), onCompleted: ev(), onErrorOccurred: ev() } : undefined, scripting: {} };
  const ctx = { chrome, browser: FF ? chrome : undefined, console, URL, AbortController, setTimeout, clearTimeout, btoa, atob, TextEncoder, TextDecoder, crypto: globalThis.crypto, fetch: async () => { throw new Error('kein Netz'); } };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  const pslFile = path.join(ROOT, 'dist', which, 'psl.js');
  ctx.importScripts = (...fl) => fl.forEach((f) => { if (!/^channel\//.test(f)) vm.runInContext(fs.readFileSync(f === 'psl.js' ? pslFile : f, 'utf8'), ctx); });
  if (FF) ctx.importScripts('psl.js');
  vm.runInContext(fs.readFileSync(path.join(ROOT, which, 'background.js'), 'utf8'), ctx);
  return { G: (e) => vm.runInContext(e, ctx), hooks };
}
const sender = (url) => ({ id: 'x', frameId: 0, tab: { id: 7, url }, url, origin: new URL(url).origin, documentLifecycle: 'active', documentId: 'D0' });
const dom = (h, d) => h === d || h.endsWith('.' + d);
function blockedBy(rs, h) {
  for (const r of rs) {
    const c = r.condition;
    if (r.action.type !== 'block') continue;
    if (c.requestDomains && !c.requestDomains.some((d) => dom(h, d))) continue;
    if (c.excludedRequestDomains && c.excludedRequestDomains.some((d) => dom(h, d))) continue;
    if (c.regexFilter && !new RegExp(c.regexFilter, 'i').test('https://' + h + '/')) continue;
    return r.id;
  }
  return 0;
}
{
  const { G } = loadBg('chrome');
  const decide = (doc, target, wish, purpose = 'subtitle') => {
    const m = { url: target, method: 'GET', anonymous: wish, purpose };
    const g = G('guard')(m, doc);
    if (g) return 'guard: ' + g;
    return G('sessionContractRefusal')(m, wish, sender(doc));
  };
  const boundFor = (site) => { G('credSites').clear(); G('credSites').set(site, 'https:'); try { return G('boundRules()'); } finally { G('credSites').clear(); } };
  const tDir = tally(), tPos = tally(), tAnon = tally(), tRoot = tally(), tDnr = tally(), tEnd = tally(), tType = tally();
  for (const s of TEN) {
    const A = 'https://a.' + s + '/seite', B = 'https://b.' + s + '/m.mp4', OWN = 'https://cdn.a.' + s + '/m.mp4';
    for (const p of ['subtitle', 'player-resolve', 'attachment-probe', 'browser-download', 'helper-pull', 'diagnose']) {
      const r = decide(A, B, false, p);
      want(tDir, r === 'Ziel außerhalb der Sitzungsgrenze (andere Site)', { s, p, r });
      want(tAnon, decide(A, B, true, p) === '', { s, p });
      want(tPos, decide(A, OWN, false, p) === '' && G('sessionAllowed')(Object.assign({ url: OWN, purpose: p, site: G('baseDomain')('a.' + s) }), false, sender(A)), { s, p, r: decide(A, OWN, false, p) });
    }
    const rr = decide('https://' + s + '/seite', 'https://' + s + '/m.mp4', false);
    want(tRoot, rr === 'Sitzungsgrenze nicht darstellbar', { s, rr });
    want(tRoot, decide('https://' + s + '/seite', 'https://a.' + s + '/m.mp4', false) === 'Ziel außerhalb der Sitzungsgrenze (andere Site)', s);
    // Weiterleitungsschutz vor dem Versand: Regeln für eine laufende Sitzung von a.T
    const rs = boundFor('a.' + s);
    want(tDnr, blockedBy(rs, 'b.' + s) && blockedBy(rs, s) && blockedBy(rs, 'x.b.' + s) && !blockedBy(rs, 'a.' + s) && !blockedBy(rs, 'cdn.a.' + s), { s, rs: rs.map((r) => r.id) });
    let threw = false;
    try { boundFor(s); } catch (e) { threw = /nicht ausdrückbar/.test(e.message); }
    want(tDnr, threw, s + ': Regeln für die Endung selbst verweigert');
    // Endadressprüfung (Antwort nach Weiterleitung)
    want(tEnd, !G('inSessionBoundary')('a.' + s, 'b.' + s) && !G('inSessionBoundary')('a.' + s, s) && G('inSessionBoundary')('a.' + s, 'cdn.a.' + s), s);
    // Typprobe
    const mt = { url: B, anonymous: false, site: 'a.' + s };
    want(tType, G('typeProbeRefusal')(mt, sender(A), A) === 'andere Site', s);
  }
  fails('Chrome direkt: Sitzungswunsch a.T → b.T vor dem Abruf abgelehnt (6 Zwecke × 34)', tDir);
  fails('Chrome direkt: ausdrücklich anonym a.T → b.T zulässig (Gegenkontrolle)', tAnon);
  fails('Chrome direkt: Sitzung a.T → cdn.a.T zulässig, sessionAllowed (Positivkontrolle)', tPos);
  fails('Chrome: Dokument auf der Endung selbst → keine Sitzung', tRoot);
  fails('Chrome Weiterleitung vor Versand: Regeln sperren b.T, T, x.b.T; lassen a.T, cdn.a.T', tDnr);
  fails('Chrome Endadressprüfung: inSessionBoundary nur im eigenen Mandanten', tEnd);
  fails('Chrome Typprobe: anderer Mandant = andere Site', tType);
  const ctl = tally();
  for (const [doc, tg] of [['https://www.kadri-a.test/s', 'https://cdn.kadri-a.test/x'], ['https://www.bbc.co.uk/s', 'https://cdn.bbc.co.uk/x'], ['https://www.abc.de/s', 'https://cdn.abc.de/x']]) {
    want(ctl, decide(doc, tg, false) === '', [doc, tg, decide(doc, tg, false)]);
  }
  want(ctl, decide('https://a.eu.org/s', 'https://b.eu.org/x', false) === 'Ziel außerhalb der Sitzungsgrenze (andere Site)', 'eu.org');
  fails('Chrome Gegenkontrollen: normale Sites behalten die Sitzung, eu.org bleibt getrennt', ctl);
}

// ---------- 5 Firefox-Hintergrund ----------
{
  const { G, hooks } = loadBg('firefox');
  const tDir = tally(), tHdr = tally();
  ok('Firefox: Kopfzeilenschutz registriert', typeof hooks.req === 'function' && typeof hooks.hdr === 'function');
  let id = 0;
  const step = (first, next) => {
    const rid = 'r' + (++id), base = { tabId: -1, originUrl: 'moz-extension://x/_generated_background_page.html', requestId: rid };
    hooks.req(Object.assign({ url: first }, base));
    const hd = [{ name: 'Cookie', value: 'k=1' }, { name: 'Accept', value: '*/*' }];
    const r = hooks.hdr(Object.assign({ url: next, requestHeaders: hd }, base));
    return !(r && r.requestHeaders) || r.requestHeaders.some((h) => /^cookie$/i.test(h.name));
  };
  for (const s of TEN) {
    for (const p of ['subtitle', 'browser-download']) {
      const m = { url: 'https://b.' + s + '/m.mp4', method: 'GET', anonymous: false, purpose: p };
      const g = G('guard')(m, 'https://a.' + s + '/seite');
      want(tDir, !g && G('sessionContractRefusal')(m, false) === 'Ziel außerhalb der Sitzungsgrenze (andere Site)', { s, p, g });
    }
    want(tHdr, step('https://a.' + s + '/m', 'https://b.' + s + '/m') === false && step('https://a.' + s + '/m', 'https://cdn.a.' + s + '/m') === true, s);
  }
  fails('Firefox direkt: Sitzungswunsch a.T → b.T abgelehnt „andere Site“', tDir);
  fails('Firefox Weiterleitung: Cookie nur innerhalb des eigenen Mandanten (onBeforeSendHeaders)', tHdr);
}

const pass = out.every(Boolean);
console.log('ERGEBNIS: ' + out.filter(Boolean).length + ' von ' + out.length);
process.exitCode = pass ? 0 : 1;
