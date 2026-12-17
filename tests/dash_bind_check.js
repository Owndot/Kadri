'use strict';
// S2 DASH: reine Bindungsentscheidung (src/038 dashBindDecision) – „bound“ nur über beobachtete Stückfolgen.
//   node tests/dash_bind_check.js [ROOT]
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert/strict');
const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
let passed = 0;
function check(name, value, info) { assert.ok(value, name + (info === undefined ? '' : ' – ' + JSON.stringify(info))); passed++; console.log('PASS ' + name); }
// P0-B NO-GO B3: „jetzt“ ist in dashBindDecision immer dashNow() (Dokumentachse performance.timeOrigin + performance.now()),
// nicht mehr c.now. Die Testuhr CLK wird je Aufruf auf das bisherige „now“ gestellt – die Erwartungen bleiben unverändert.
const CLK = { v: 0 };
// H3 (N-B3-1): ein Rücksprung der Dokumentachse schließt seither jede Auswertung des Dokuments. Die Fälle hier sind voneinander
// unabhängige Szenarien mit eigenem „jetzt“ (teils früher als das vorige) – darum je Entscheidung ein frisches Dokument
// (eigener Kontext), damit kein Szenario die Uhr des nächsten bricht. Der Achsenbruch selbst: tests/dash_epoch_b3_check.js.
const SRC038 = fs.readFileSync(path.join(root, 'src/038-dash-manifest.js'), 'utf8') + '\nglobalThis.D = dashBindDecision;';
const D = (c) => {
  const ctx = { console, URL, Map, Set, Math, Number, String, Array, Object, JSON, isFinite, performance: { timeOrigin: 0, now: () => CLK.v } };
  vm.createContext(ctx);
  vm.runInContext(SRC038, ctx);
  return ctx.D(c);
};
const NOW = 1e6;
// (S4b-6 P1: jeder Treffer trägt seinen Anfragebeginn s – hier kurz vor der Ankunft; ohne s zählt ein Treffer nie, siehe unten)
const hits = (rep, idxs, t) => idxs.map((i, k) => ({ rep, idx: i, t: (t || NOW - 5000) + k * 100, s: (t || NOW - 5000) + k * 100 - 50 }));
// H3 (N-B4-1): wie im Produkt (src/060 dashBindingFor) trägt jeder Eintrag die zulässigen vollständigen Projektionen des Plans.
// Standard: EINE Projektion ohne BaseURL-Alternativen, die alle Darstellungen 0–7 anbietet (Prüfer-MPDs ohne Alternativen).
const ALL = () => [{ pick: new Map(), reps: new Set([0, 1, 2, 3, 4, 5, 6, 7]) }];
const man = (key, hs, extra) => Object.assign({ key, hits: hs, duration: 600, checkable: true, combos: ALL() }, extra || {});
const run = (ms, video, from) => (CLK.v = NOW, D)({ manifests: ms, from: from === undefined ? NOW - 60000 : from, now: NOW, video: Object.assign({ duration: 600, othersPlaying: false }, video || {}) });

let r = run([man('A', hits(0, [10, 11, 12]))]);
check('3 aufeinanderfolgende Stücke derselben Darstellung, kürzlich: bound (stueckfolge)', r.A.state === 'bound' && r.A.reason === 'stueckfolge' && r.A.run === 3 && r.A.hits === 3, r.A);
r = run([man('A', hits(0, [10, 11, 12, 13, 20]))]);
check('… längere Folge mit Lücke: bound, längste Folge 4', r.A.state === 'bound' && r.A.run === 4, r.A);
r = run([man('A', [])]);
check('keine Stück-Treffer (nur zeitliche Nähe): ambiguous (keine-treffer)', r.A.state === 'ambiguous' && r.A.reason === 'keine-treffer', r.A);
r = run([man('A', hits(0, [10, 11]))]);
check('nur 2 Folgestücke: ambiguous (zu-wenig-folge)', r.A.state === 'ambiguous' && r.A.reason === 'zu-wenig-folge', r.A);
r = run([man('A', hits(0, [10, 12, 14, 16]))]);
check('Treffer ohne Folge (10, 12, 14, 16): ambiguous (zu-wenig-folge)', r.A.state === 'ambiguous' && r.A.reason === 'zu-wenig-folge', r.A);
r = run([man('A', hits(0, [10, 12]).concat(hits(1, [11, 13])))]);
check('Folge nur über zwei Darstellungen verteilt: ambiguous (je Darstellung keine Folge)', r.A.state === 'ambiguous' && r.A.reps === 2, r.A);
r = run([man('A', hits(0, [10, 11]).concat(hits(1, [12, 13, 14])))]);
check('Qualitätswechsel: Folge in der neuen Darstellung zählt: bound', r.A.state === 'bound', r.A);
r = run([man('A', hits(0, [10, 11, 12], NOW - 90000))], {}, NOW - 60000);
check('Treffer vor dem Start dieses Mediums (Medienwechsel/Seitenwechsel): nicht gezählt', r.A.state === 'ambiguous' && r.A.hits === 0, r.A);
r = run([man('A', hits(0, [10, 11, 12])), man('B', hits(0, [3, 4, 5]))]);
check('zwei Manifeste mit aktueller Folge (konkurrierend): beide ambiguous (konkurrenz)', r.A.state === 'ambiguous' && r.B.state === 'ambiguous' && r.A.reason === 'konkurrenz' && r.B.reason === 'konkurrenz', r);
r = run([man('AD', hits(0, [0, 1, 2], NOW - 50000)), man('MAIN', hits(0, [7, 8, 9]))]);
check('Werbung zuvor (Folge, aber seit über 20 s nichts mehr) und Hauptfilm jetzt: nur der Hauptfilm bound',
  r.MAIN.state === 'bound' && r.AD.state === 'ambiguous' && r.AD.reason === 'nicht-aktiv', r);
r = run([man('A', hits(0, [10, 11, 12], NOW - 40000))]);
check('einzige Folge, aber seit 40 s keine Stücke mehr: ambiguous (nicht-aktiv)', r.A.state === 'ambiguous' && r.A.reason === 'nicht-aktiv', r.A);
r = run([man('A', hits(0, [10, 11, 12]))], { duration: 300 });
check('Dauer des Videos weicht deutlich von der des MPD ab: ambiguous (dauer-abweicht)', r.A.state === 'ambiguous' && r.A.reason === 'dauer-abweicht', r.A);
r = run([man('A', hits(0, [10, 11, 12]))], { duration: 602 });
check('… kleine Abweichung (Rundung): bound', r.A.state === 'bound', r.A);
r = run([man('A', hits(0, [10, 11, 12]))], { duration: Infinity });
check('… Videodauer unbekannt (Infinity): keine Dauerprüfung, bound', r.A.state === 'bound', r.A);
r = run([man('A', hits(0, [10, 11, 12]))], { othersPlaying: true });
check('weiteres Video spielt (MSE): ambiguous (mehrere-videos)', r.A.state === 'ambiguous' && r.A.reason === 'mehrere-videos', r.A);
r = run([man('A', hits(0, [10, 11, 12]), { checkable: false })]);
check('Stückfolge nicht prüfbar (SegmentBase/Einzeldatei): ambiguous (nicht-pruefbar)', r.A.state === 'ambiguous' && r.A.reason === 'nicht-pruefbar', r.A);
r = run([man('A', hits(0, [10, 11, 12]).concat(hits(0, [10, 11, 12])))]);
check('doppelte Abrufe derselben Stücke zählen einmal', r.A.hits === 3 && r.A.state === 'bound', r.A);
r = run([man('A', hits(0, [10, 11, 12])), man('B', [])]);
check('zweites Manifest ohne Treffer stört nicht: A bound, B keine-treffer', r.A.state === 'bound' && r.B.reason === 'keine-treffer', r);
// ---------- zeitliche Kohärenz der Folge (S2-Korrektur) ----------
const at = (rep, pairs) => pairs.map(([idx, t]) => ({ rep, idx, t, s: t - 50 }));
// (B3: eine Grenze ≤ 0 ist keine gültige Epoche mehr → „epoche-unsicher“; „ohne Grenze“ heißt hier: Grenze 1 ms nach Dokumentbeginn)
const runAt = (hs, now, from) => (CLK.v = now, D)({ manifests: [man('A', hs)], from: from || 1, now: now, video: { duration: 600, othersPlaying: false } }).A;
r = runAt(at(0, [[0, 5000], [1, 6000], [2, 98000]]), 100000);
check('Stück 0 bei 5 s, 1 bei 6 s, 2 bei 98 s (jetzt 100 s): KEINE Bindung – keine zusammenhängende Serie (zu-wenig-folge)', r.state === 'ambiguous' && r.reason === 'zu-wenig-folge' && r.run < 3, r);
r = run([man('A', at(0, [[11, NOW - 3000], [10, NOW - 2900], [12, NOW - 2800]]))]);
check('drei zusammengehörige Stücke, außer der Reihe geladen (11, 10, 12 binnen 0,2 s): bound', r.A.state === 'bound' && r.A.run === 3, r.A);
r = run([man('A', at(0, [[10, NOW - 50000], [11, NOW - 49000], [12, NOW - 1000]]))]);
check('zwei alte Stücke + ein neues benachbartes: keine Bindung aus alt + neu (zu-wenig-folge)', r.A.state === 'ambiguous' && r.A.reason === 'zu-wenig-folge', r.A);
r = run([man('A', at(0, [[10, NOW - 59000], [10, NOW - 3000], [11, NOW - 2000], [12, NOW - 1000]]))]);
check('Wiederholung eines alten Stücks (Retry) und dann zusammenhängende Serie: bound', r.A.state === 'bound', r.A);
r = run([man('A', at(0, [[10, NOW - 41000], [11, NOW - 21000], [12, NOW - 1000]]))]);
check('ruhiges Nachladen (alle 20 s, Serie 40 s): bound', r.A.state === 'bound', r.A);
r = run([man('A', at(0, [[10, NOW - 59000], [11, NOW - 29000], [12, NOW - 1000]]))]);
check('… alle 29 s (Serie 58 s, über 45 s): ambiguous – nicht als eine Serie nachweisbar', r.A.state === 'ambiguous' && r.A.reason === 'zu-wenig-folge', r.A);
r = run([man('A', at(0, [[10, NOW - 59000], [11, NOW - 58500], [12, NOW - 58000], [40, NOW - 1000]]))]);
check('zusammenhängende Serie nur früher, jetzt nur ein Einzelstück: ambiguous (nicht-aktiv)', r.A.state === 'ambiguous' && r.A.reason === 'nicht-aktiv', r.A);
// S4b-4: Zugehörigkeit zur Medien-Epoche nach ANFRAGEBEGINN (h.s): ein vor dem Epochenbeginn angefragter, aber erst danach
// eingetroffener Abruf zählt nicht. S4b-6 P1: ohne bekannten Anfragebeginn (h.s fehlt, null, 0) zählt er NIE – die Ankunft
// belegt die Epoche nicht (vorher: Rückfall auf die Ankunft → falsche Bindung möglich)
{
  const FROM = NOW - 10000;
  const late = [0, 1, 2].map((i) => ({ rep: 0, idx: i, t: FROM + 500 + i * 10, s: FROM - 2000 }));   // vorher angefragt, danach angekommen
  const inEp = [0, 1, 2].map((i) => ({ rep: 0, idx: i, t: FROM + 900 + i * 300, s: FROM + 800 + i * 300 }));
  const noS = [0, 1, 2].map((i) => ({ rep: 0, idx: i, t: FROM + 500 + i * 10 }));
  const r1 = run([man('ALT', late)], {}, FROM), r2 = run([man('NEU', inEp)], {}, FROM), r3 = run([man('OHNE', noS)], {}, FROM);
  check('Epoche: vor Beginn angefragt, danach angekommen → zählt nicht (keine-treffer)', r1.ALT.state === 'ambiguous' && r1.ALT.reason === 'keine-treffer', r1);
  check('Epoche: nach Beginn angefragt → bound', r2.NEU.state === 'bound', r2);
  check('Epoche: ohne Anfragebeginn (s fehlt) → keine Bindung, start-unknown, 3 unbekannt gezählt', r3.OHNE.state === 'ambiguous' && r3.OHNE.reason === 'start-unknown' && r3.OHNE.unknownStart === 3 && r3.OHNE.hits === 0, r3);
  const nul = noS.map((h) => Object.assign({}, h, { s: null })), zero = noS.map((h) => Object.assign({}, h, { s: 0 }));
  const r4 = run([man('N', nul), man('Z', zero)], {}, FROM);
  check('Epoche: s = null bzw. 0 (unbekannt) → beide nicht gebunden, start-unknown', r4.N.reason === 'start-unknown' && r4.Z.reason === 'start-unknown' && r4.N.state === 'ambiguous' && r4.Z.state === 'ambiguous', r4);
  const mixed = inEp.slice(0, 2).concat([{ rep: 0, idx: 2, t: FROM + 1600 }]);
  const r5 = run([man('M', mixed)], {}, FROM);
  check('Epoche: 2 Stücke mit bekanntem Beginn + 1 ohne → Folge nur 2: nicht gebunden (zu-wenig-folge), 1 unbekannt', r5.M.state === 'ambiguous' && r5.M.reason === 'zu-wenig-folge' && r5.M.unknownStart === 1, r5);
  const r6 = run([man('ALT', noS), man('NEU', inEp)], {}, FROM);
  check('Epoche: unbekannte Treffer eines anderen MPD konkurrieren nicht – nur das belegte MPD bound', r6.NEU.state === 'bound' && r6.ALT.reason === 'start-unknown', r6);
  const both = run([man('ALT', late), man('NEU', inEp)], {}, FROM);
  check('Epoche: Vorspann (vorher angefragt) konkurriert nicht mehr mit dem Hauptvideo', both.NEU.state === 'bound' && both.ALT.state === 'ambiguous', both);
}
// P0-B NO-GO B4: kein zulässiger Helper-Plan (Index ohne Planfenster) – eigener Grund, nie gebunden, auch mit Stückfolge
{
  const r = run([man('NP', hits(0, [10, 11, 12]), { noplan: true, checkable: false })]);
  check('kein zulässiger Helper-Plan: ambiguous (kein-plan), auch mit Folge', r.NP.state === 'ambiguous' && r.NP.reason === 'kein-plan', r.NP);
  const r2 = run([man('OK', hits(0, [10, 11, 12]), { noplan: false })]);
  check('… Kontrolle mit Plan: bound', r2.OK.state === 'bound', r2.OK);
}
// H3 (N-B4-1): Treffer mehrerer Darstellungen binden nur, wenn EINE zulässige vollständige Projektion alle getroffenen
// Darstellungen anbietet und die vereinigte Teilauswahl enthält (Audit-Fall y01: Video s0:0 aus s0:0;s1:1, Ton s1:0 aus
// s0:1;s1:0 – je für sich zulässig, zusammen s0:0;s1:0 = track-collision, keine zulässige Projektion).
{
  const altHits = (rep, idxs, alt) => hits(rep, idxs).map((h) => Object.assign(h, { alt }));
  const y01 = [{ pick: new Map([['s0', 0], ['s1', 1]]), reps: new Set([0, 1]) }, { pick: new Map([['s0', 1], ['s1', 0]]), reps: new Set([0, 1]) },
    { pick: new Map([['s0', 1], ['s1', 1]]), reps: new Set([0, 1]) }];   // s0:0;s1:0 abgelehnt (track-collision)
  const kombi = altHits(0, [10, 11, 12], 's0:0').concat(altHits(1, [10, 11, 12], 's1:0'));
  const r = run([man('K', kombi, { combos: y01 })]);
  check('N-B4-1: zwei je zulässige Teilauswahlen (s0:0 | s1:0), vereinigt s0:0;s1:0 ohne zulässige Projektion → kein-plan', r.K.state === 'ambiguous' && r.K.reason === 'kein-plan', r.K);
  const ok = altHits(0, [10, 11, 12], 's0:0').concat(altHits(1, [10, 11, 12], 's1:1'));
  const r2 = run([man('K', ok, { combos: y01 })]);
  check('N-B4-1 Positivkontrolle: vereinigt s0:0;s1:1 liegt in einer zulässigen Projektion → bound', r2.K.state === 'bound' && r2.K.alt === 's0:0;s1:1', r2.K);
  const split = [{ pick: new Map(), reps: new Set([0]) }, { pick: new Map(), reps: new Set([1]) }];
  const r3 = run([man('S', hits(0, [10, 11, 12]).concat(hits(1, [10, 11, 12])), { combos: split })]);
  check('N-B4-1: Darstellungen 0 und 1 nur in verschiedenen Projektionen → kein-plan', r3.S.reason === 'kein-plan' && r3.S.state === 'ambiguous', r3.S);
  const r4 = run([man('U', hits(0, [10, 11]).concat(hits(1, [12, 13, 14])), { combos: undefined })]);
  check('N-B4-1: ohne Projektionsliste über zwei Darstellungen → kein-plan (fail-closed)', r4.U.reason === 'kein-plan', r4.U);
  const r5 = run([man('U', hits(0, [10, 11, 12]), { combos: undefined })]);
  check('N-B4-1: ohne Projektionsliste, eine Darstellung (im Index einzeln zugelassen) → bound', r5.U.state === 'bound', r5.U);
  const r6 = run([man('E', hits(0, [10, 11, 12]), { combos: [] })]);
  check('N-B4-1: leere Projektionsliste (keine zulässige Projektion) → kein-plan', r6.E.reason === 'kein-plan', r6.E);
  const r7 = run([man('X', altHits(0, [10, 11, 12], 's2:0'), { combos: y01 })]);
  check('N-B4-1: Teilauswahl mit einem Schlüssel, den keine Projektion kennt → kein-plan', r7.X.reason === 'kein-plan', r7.X);
}
console.log('RESULT dash-bind PASS ' + passed + '/' + passed);
