// H2 P2-1 – Eingrenzungs-Hook des Inhaltsskripts (chrome/prelude.js, mediaScope) als Komponente.
// Der Block „const mediaScope = () => {…}“ läuft unverändert in einer VM mit nachgebildetem api.runtime.connect (Ports,
// deren Gegenseite der Prüfer spielt) und um den Faktor 100 verkürzten Zeitgebern (5 s → 50 ms).
// Zusage: Nach einem unerwarteten Trennen genau EIN neuer Port mit den zuletzt bestätigten Adressen (resume); nur dessen
// Bestätigung hält die Eingrenzung am Leben. In jedem anderen Fall endet sie (onLost genau einmal) und der Hintergrund
// wird geweckt. Positivkontrolle (Übernahme bestätigt) und Negativfälle stehen nebeneinander.
// Aufruf: node tests/h2_scope_hook_check.js [Pfad zu prelude.js]
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const { check, summary } = require('./channel/lib.js');

const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'prelude.js');
const src = fs.readFileSync(file, 'utf8');
const a = src.indexOf('    const mediaScope = () => {'), b = src.indexOf('    const KADRI_HOOKS = {');
if (a < 0 || b < a) throw new Error('mediaScope nicht gefunden');
const BLOCK = src.slice(a, b);
const tick = (ms = 120) => new Promise((r) => setTimeout(r, ms));

function make(opts = {}) {
  const ports = [], wakes = [], timers = [];
  let failConnect = 0;
  const api = { runtime: { id: 'kadri', connect: ({ name }) => {
    if (name === 'kadri-scope-wake') { wakes.push(1); return { disconnect() {} }; }
    if (failConnect > 0) { failConnect--; throw new Error('Kontext ungültig'); }
    const L = { msg: [], disc: [] };
    const p = { name, sent: [], closedByClient: false, L,
      postMessage: (m) => { if (m.t === 'ping' && opts.pingThrows) throw new Error('getrennt'); p.sent.push(m); if (opts.auto && m.t === 'set') setTimeout(() => p.reply(opts.auto(m, ports.indexOf(p))), 1); },
      disconnect: () => { p.closedByClient = true; },
      onMessage: { addListener: (f) => L.msg.push(f) },
      onDisconnect: { addListener: (f) => L.disc.push(f) },
      reply: (m) => { if (m) L.msg.forEach((f) => f(m)); },
      drop: () => L.disc.forEach((f) => f()) };
    ports.push(p);
    return p;
  } } };
  const ctx = vm.createContext({ api, Promise, Map, Array, String,
    setTimeout: (f, ms) => setTimeout(f, Math.max(1, Math.round(ms / 100))),
    setInterval: (f, ms) => { const t = setInterval(f, Math.max(1, Math.round(ms / 100))); timers.push(t); return t; }, clearInterval: (t) => clearInterval(t) });
  vm.runInContext(BLOCK + '\n;globalThis.__ms = mediaScope;', ctx);
  const h = ctx.__ms();
  let lost = 0, atLost = null;
  // (H2-Korrektur: Zustand der Ports im Moment von onLost – der Player entlädt dort; getrennt werden darf erst danach)
  h.onLost(() => { lost++; atLost = ports.map((p) => p.closedByClient); });
  return { h, ports, wakes, api, stop: () => timers.forEach((t) => clearInterval(t)), get lost() { return lost; }, get atLost() { return atLost; }, failNext: (n = 1) => { failConnect = n; } };
}
const okAll = (m) => ({ t: 'ok', q: m.q });
const U = ['http://cdn.kadri-a.test/v/1.mp4'];

(async () => {
  // 1 Positivkontrolle: bestätigtes set, Trennen, neuer Port meldet dieselben Adressen mit resume → Eingrenzung bleibt
  let m = make({ auto: okAll });
  let ok = await m.h.set(U);
  m.ports[0].drop();
  await tick();
  const rs = m.ports[1] && m.ports[1].sent.find((x) => x.t === 'set');
  check('Positivkontrolle: Trennen nach Bestätigung → genau ein neuer Port mit resume und denselben Adressen, bestätigt → kein onLost',
    ok === true && m.ports.length === 2 && rs && rs.resume === true && JSON.stringify(rs.urls) === JSON.stringify(U) && m.lost === 0,
    { ports: m.ports.length, rs, lost: m.lost });
  ok = await m.h.set(U.concat(['http://cdn.kadri-a.test/v/2.mp4']));
  check('nach der Übernahme arbeitet set normal weiter (neuer Port, ohne resume)', ok === true && m.ports[1].sent.filter((x) => x.t === 'set').length === 2 &&
    m.ports[1].sent[1].resume === false, m.ports[1].sent);

  // 2 Übernahme abgelehnt → onLost genau einmal, Hintergrund geweckt
  m = make({ auto: (msg, i) => ({ t: i === 0 ? 'ok' : 'fail', q: msg.q }) });
  await m.h.set(U);
  m.ports[0].drop();
  await tick();
  check('Übernahme abgelehnt (fail): onLost genau einmal, Hintergrund geweckt', m.lost === 1 && m.wakes.length === 1, { lost: m.lost, wakes: m.wakes.length });
  check('H2-Korrektur: onLost (Player entlädt) VOR dem Trennen des Ports; danach getrennt',
    !!m.atLost && m.atLost[1] === false && m.ports[1].closedByClient === true, { atLost: m.atLost, after: m.ports.map((p) => p.closedByClient) });

  // 3 Übernahme ohne Antwort (5 s) → onLost
  m = make({ auto: (msg, i) => (i === 0 ? { t: 'ok', q: msg.q } : null) });
  await m.h.set(U);
  m.ports[0].drop();
  await tick(30);
  const early = m.lost;
  await tick(120);
  check('Übernahme ohne Antwort: nach der Frist (5 s) onLost, vorher nicht', early === 0 && m.lost === 1, { early, lost: m.lost });

  // 4 Erneutes Trennen während der Übernahme → onLost, kein dritter Port
  m = make({ auto: (msg, i) => (i === 0 ? { t: 'ok', q: msg.q } : null) });
  await m.h.set(U);
  m.ports[0].drop();
  await tick(5);
  m.ports[1].drop();
  await tick();
  check('zweites Trennen während der Übernahme: onLost, kein weiterer Port', m.lost === 1 && m.ports.length === 2, { lost: m.lost, ports: m.ports.length });

  // 5 Trennen vor jeder Bestätigung → sofort onLost, kein neuer Port
  m = make({});
  const pend = m.h.set(U);
  m.ports[0].drop();
  const r5 = await pend;
  check('Trennen vor einer Bestätigung: set → false, onLost, kein neuer Port', r5 === false && m.lost === 1 && m.ports.length === 1, { r5, lost: m.lost, ports: m.ports.length });

  // 6 Ablehnung durch den Hintergrund (fail), danach Trennen → kein Wiederaufbau
  m = make({ auto: (msg) => ({ t: m && m.ports[0].sent.filter((x) => x.t === 'set').length > 1 ? 'fail' : 'ok', q: msg.q }) });
  await m.h.set(U);
  const r6 = await m.h.set(U.concat(['http://cdn.kadri-a.test/v/3.mp4']));
  m.ports[0].drop();
  await tick();
  check('nach einer Ablehnung (fail) und Trennen: kein Wiederaufbau, onLost', r6 === false && m.ports.length === 1 && m.lost === 1, { r6, ports: m.ports.length, lost: m.lost });

  // 7 Neuer Port nicht möglich (Kontext ungültig) → onLost
  m = make({ auto: okAll });
  await m.h.set(U);
  m.failNext(1);
  m.ports[0].drop();
  await tick();
  check('neuer Port nicht möglich: onLost', m.lost === 1 && m.ports.length === 1, { lost: m.lost });

  // 8 set während der Übernahme → false (nichts überholt die Übernahme)
  m = make({ auto: (msg, i) => (i === 0 ? { t: 'ok', q: msg.q } : null) });
  await m.h.set(U);
  m.ports[0].drop();
  const r8 = await m.h.set(U);
  check('set während der Übernahme: false', r8 === false, r8);

  // 9 close durch den Player: kein Wiederaufbau, kein onLost
  m = make({ auto: okAll });
  await m.h.set(U);
  m.h.close();
  m.ports[0].drop();   // (Gegenseite meldet das Ende)
  await tick();
  check('close durch den Player: Port beendet, kein Wiederaufbau, kein onLost', m.ports[0].closedByClient && m.ports.length === 1 && m.lost === 0,
    { ports: m.ports.length, lost: m.lost });

  // 10 Erweiterung neu geladen/entfernt: runtime.id fehlt (verwaistes Skript, ohne onDisconnect) → onLost binnen ~1 s, kein neuer Port
  m = make({ auto: okAll });
  await m.h.set(U);
  await tick(30);
  const before10 = m.lost;
  delete m.api.runtime.id;
  await tick(60);
  check('Lebendprüfung: runtime.id fehlt (verwaistes Inhaltsskript) → onLost, kein neuer Port; vorher kein onLost (Positivkontrolle)',
    before10 === 0 && m.lost === 1 && m.ports.length === 1, { before10, lost: m.lost, ports: m.ports.length });
  m.stop();

  // 11 Lebenszeichen scheitert → onLost
  m = make({ auto: okAll, pingThrows: true });
  await m.h.set(U);
  await tick(260);   // 20 Takte à 10 ms
  check('Lebenszeichen scheitert → onLost, erst danach getrennt (H2-Korrektur)', m.lost === 1 && !!m.atLost && m.atLost[0] === false && m.ports[0].closedByClient === true,
    { lost: m.lost, atLost: m.atLost });
  m.stop();

  summary('h2_scope_hook');
  process.exit(process.exitCode || 0);
})().catch((e) => { console.error('ABBRUCH', e); process.exitCode = 1; });
