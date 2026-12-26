// Regeln für den Filmvorrat und das Aushalten von Netzaussetzern (src/170 ctlRoom/ctlPatience, src/230 lineThin/picsFirst), ohne Browser:
// die Funktionen unverändert aus dem Quelltext, mit gestellter Uhr, gestelltem Netz und gestelltem Vorrat.
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const src = (f) => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');
const cut = (t, a, b) => { const i = t.indexOf(a), j = t.indexOf(b, i + 1); if (i < 0 || j < 0) throw Error('nicht gefunden: ' + a); return t.slice(i, j); };
let pass = 0, fail = 0;
const check = (n, ok, info) => { ok ? pass++ : fail++; console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' — ' + JSON.stringify(info))); };
const L = src('170-player-laden.js'), P = src('230-player-vorschau.js');
const CODE = cut(L, '    const ROOM = ', "    addEventListener('online', netBack);") + cut(P, '    // Der große Filmvorrat', '    // Ist der Vorrat des Films') + cut(P, '    const thin = ', '    function idleStart()');
function world(o) {
  const w = Object.assign({ now: 100000, net: { save: false, slow: false, wifi: false, cell: false }, mem: 8, online: true, toasts: [], ahead: 60 }, o);
  const st = { ctlAt: 1, ctlDry: 0, mode: 'own' }, vid = { currentTime: 50, paused: false, buffered: { length: 1 } };
  const ctl = { duration: 600, total: 600 * 1e5, ahead: () => w.ahead }; st.ctl = ctl;
  const ctx = { st, vp: st, vid, CONFIG: { seekPreview: 'thumb' }, FIRST: 48, pk: { src: null, got: 0, grid: null }, document: { hidden: false }, performance: { now: () => w.now },
    navigator: { get deviceMemory() { return w.mem; }, get onLine() { return w.online; } }, netInfo: () => w.net, toast: (x) => w.toasts.push(x), Math, setTimeout, clearTimeout, aheadOf: () => w.ahead, Hls: { DefaultConfig: { fragLoadPolicy: { default: { maxLoadTimeMs: 120000, errorRetry: { maxNumRetry: 6, retryDelayMs: 1000, maxRetryDelayMs: 8000 } } } } } };
  vm.createContext(ctx);
  vm.runInContext(CODE + '\nthis.x = { ctlRoom, ctlPatience, lineThin, ROOM, thin, hlsPatience, hlsAgain, hlsRetry, netBack };', ctx);
  return Object.assign(w, { st, vid, ctl, ctx, x: ctx.x, room: () => ctx.x.ctlRoom(ctl), wait: (ms, why) => ctx.x.ctlPatience(ctl, ms, why || 'Netzfehler') });
}
// ----- Vorrat -----
{
  const w = world();
  check('R1 100 KB/s, WLAN oder unbekannt: 120 s voraus, 45 s zurück', w.room().ahead === 120 && w.room().behind === 45, w.room());
  w.ctl.total = 600 * 1e6;
  check('R2 1 MB/s (8 Mbit/s): 48 MB voraus = 48 s, 16 MB zurück = 16 s', w.room().ahead === 48 && w.room().behind === 16, w.room());
  w.mem = 2;
  check('R3 wenig Speicher: halb so viel', w.room().ahead === 24 && w.room().behind === 8, w.room());
  w.mem = 8; w.ctl.total = 600 * 1e5; w.net = { save: false, cell: true };
  check('R4 Mobilfunk: höchstens 60 s und 24 MB voraus', w.room().ahead === 60, w.room());
  w.ctl.total = 600 * 1e6; check('R4b Mobilfunk bei 8 Mbit/s: 24 MB', w.room().ahead === 24, w.room());
  w.net = { save: true, cell: false }; check('R5 Datensparmodus: Grundwerte', w.room() === null, w.room());
  w.net = { save: false }; w.st.ctlAt = w.now - 5000; check('R6 erste 8 s: noch kein großer Vorrat voraus', w.room().ahead === 0, w.room());
  w.st.ctlAt = 0; check('R6b noch nicht geöffnet: ebenso', w.room().ahead === 0);
  w.st.ctlAt = 1; w.ctl.duration = 0; check('R7 Länge unbekannt: Grundwerte', w.room() === null);
}
{
  const w = world(); w.ctx.pk.src = {}; w.ctx.pk.got = 5;
  check('B1 erste Vorschaubilder fehlen noch: der große Vorrat wartet', w.room().ahead === 0);
  w.now += 7900; const a = w.room().ahead; w.now += 200;
  check('B2 höchstens 8 s', a === 0 && w.room().ahead === 120);
  const v = world(); v.ctx.pk.src = {}; v.ctx.pk.got = 48; check('B3 Bilder da: sofort', v.room().ahead === 120);
  const h = world(); h.ctx.pk.src = {}; h.ctx.CONFIG.seekPreview = 'off'; check('B4 Vorschau aus: sofort', h.room().ahead === 120);
}
// ----- Netzaussetzer -----
{
  const w = world({ ahead: 40 }); let t = 0; const step = (d, why) => { const r = w.wait(t, why); t += d; w.now += d; return r; };
  const r = [step(5000), step(10000), step(50000)];
  check('N1 Vorrat da: ruhig weiter versuchen (1 bis 5 s), keine Meldung', r.every((x) => x >= 1000 && x <= 5000) && !w.toasts.length, r);
  w.ahead = 0; let n = 0, gone = 0;
  for (let i = 0; i < 100 && !gone; i++) { const x = step(1000); if (!x) gone = 1; else n++; }
  check('N2 Vorrat verbraucht: noch rund 30 s, eine einzige Meldung, dann die nächste Quelle', gone && n >= 29 && n <= 32 && w.toasts.length === 1, { n, toasts: w.toasts });
  const k = world({ ahead: 14 }); let u = 0, end = 0;
  for (; u < 200000 && !end; u += 1000, k.now += 1000) { k.ahead = Math.max(0, 14 - u / 1000); if (!k.wait(u)) end = u; }
  check('N2b kleiner Vorrat (kurz nach dem Öffnen): der Ausfall darf trotzdem rund 75 s dauern', end >= 75000 && end <= 77000 && k.toasts.length === 1, { end, toasts: k.toasts });
  const o = world({ ahead: 40, online: false }); o.wait(0); o.ahead = 0; o.now += 1000; o.wait(1000); o.now += 200000; const a = o.wait(201000); o.now += 200000;
  check('N3 Gerät meldet offline: fünf Minuten', a > 0 && o.wait(401000) === 0);
  const s = world({ ahead: 0 }); s.wait(0); s.now += 9000; const b = s.wait(9000); s.now += 2000;
  check('N4 gerade gespult, kein Vorrat: nur zehn Sekunden', b > 0 && s.wait(11000) === 0);
  const h = world({ ahead: 40 }); const c = h.wait(0, 'Serverfehler (HTTP 503)'); h.ahead = 0; h.now += 100; h.wait(100, 'Serverfehler (HTTP 503)'); h.now += 100;
  check('N5 Serverfehler: alle 10 s, nach dem Vorrat Schluss', c === 10000 && h.wait(200, 'Serverfehler (HTTP 503)') === 0, c);
  const g = world({ ahead: 0 }); g.st.bridge = {}; check('N6 das Bild der Seite läuft noch: höchstens 8 s, ohne Meldung', g.wait(0) === 1000 && g.wait(9000) === 0 && !g.toasts.length);
  const z = world({ ahead: 40 }); z.st.ctl = {}; check('N7 andere Quelle läuft: aufgeben', z.wait(0) === 0);
  const y = world({ ahead: 40 }); y.ctx.vp = null; check('N8 geschlossen: aufgeben', y.wait(0) === 0);
  const p = world({ ahead: 40 }); check('N9 langer Ausfall mit Vorrat (angehalten): alle 10 s, nach 30 Minuten Schluss', p.wait(130000) === 10000 && p.wait(18e5 + 1) === 0);
}
// ----- HLS -----
{
  const err = (details, code, type) => ({ type: type || 'networkError', details, response: code === undefined ? undefined : { code } }), ask = (o, e) => { const w = world(o); w.st.ctl = null; return w.x.hlsPatience({}, e); };
  check('H1 Netz weg, Vorrat da: noch einmal versuchen (Stück, Liste, Tonspur, Schlüssel)', ['fragLoadError', 'fragLoadTimeOut', 'levelLoadError', 'audioTrackLoadError', 'keyLoadError'].every((d) => ask({ ahead: 40 }, err(d, 0)) >= 1000));
  check('H2 klare Absage des Servers oder der Schutzregeln (401, 403, 404, 410): nie', [401, 403, 404, 410].every((c) => ask({ ahead: 40 }, err('fragLoadError', c)) === 0));
  check('H3 anderes als Netzfehler, Hauptliste und Dekodierfehler: nie', ask({ ahead: 40 }, err('manifestLoadError', 0)) === 0 && ask({ ahead: 40 }, err('fragParsingError', undefined, 'mediaError')) === 0 && ask({ ahead: 40 }, err('keySystemNoKeys', undefined, 'keySystemError')) === 0);
  check('H4 Serverfehler 503: alle 10 s, nur mit Vorrat', ask({ ahead: 40 }, err('fragLoadError', 503)) === 10000);
  const e = world({ ahead: 40 }); e.vid.buffered.length = 0; check('H5 noch kein Film geladen (beim Öffnen): gleich die nächste Quelle', e.x.hlsPatience({}, err('fragLoadError', 0)) === 0);
  const w = world({ ahead: 40 }), go = []; const h = { startLoad: (t) => go.push(t) };
  w.x.hlsAgain(() => true, h, 60000); w.x.netBack(); w.x.netBack();
  check('H6 Netz wieder da: sofort und genau einmal, an der laufenden Stelle', go.length === 1 && go[0] === 50, go);
  w.x.hlsAgain(() => false, h, 60000); w.x.netBack(); check('H7 inzwischen andere Quelle oder geschlossen: kein Abruf', go.length === 1);
  const r = w.x.hlsRetry().fragLoadPolicy.default; check('H8 Wiederholungen: Abstand höchstens 3 s, zusammen weiter rund eine halbe Minute, übrige Vorgaben unverändert', r.errorRetry.maxRetryDelayMs === 3000 && r.errorRetry.maxNumRetry === 10 && r.errorRetry.retryDelayMs === 1000 && r.maxLoadTimeMs === 120000, r);
}
// ----- Leitung knapp -----
{
  const w = world(), go = (ahead, dt) => { w.now += 700; w.vid.currentTime += dt === undefined ? 0.7 : dt; return w.x.lineThin(true, ahead); };
  check('K1 Vorrat läuft beim Abspielen fast leer: Film zuerst, eine Minute lang', !go(8) && !go(8) && !go(4) && go(1.5) && go(9) && (w.now += 61000, w.vid.currentTime += 1, !go(20)));
  const v = world(), gv = (ahead, dt) => { v.now += 700; v.vid.currentTime += dt === undefined ? 0.7 : dt; return v.x.lineThin(true, ahead); };
  check('K2 Sprung an eine leere Stelle zählt nicht', !gv(8) && !gv(8) && !gv(0.2, 40) && !gv(0.5) && !gv(1.5));
  const u = world(); u.x.lineThin(true, 8); u.x.lineThin(true, 8); u.vid.paused = true; check('K3 angehalten zählt nicht', !u.x.lineThin(true, 1));
}
console.log('RESULT buffer_policy ' + (fail ? 'FAIL' : 'PASS') + ' ' + pass + '/' + (pass + fail));
process.exit(fail ? 1 : 0);
