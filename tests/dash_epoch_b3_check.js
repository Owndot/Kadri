'use strict';
// P0-B B3: strikte Medienepochen – echte Quelltexte src/060 (Medien-Epoche: loadstart, emptied, kadri-ls, Beobachtung)
// und src/038 (dashBindDecision). Geprüft wird, welche beobachteten Stückabrufe der aktuellen Epoche zugerechnet werden
// (hits/state der Entscheidung) – mit einer nachgebauten Uhr und nachgebauten Ereignissen am Element.
// Diese Prüfung betrifft nur die Qualität der Kandidatenevidenz; eine Bindung ist im Produkt nie ein Freigabebeweis (P0-A).
//   node tests/dash_epoch_b3_check.js [ROOT]
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
const out = [];
function ok(name, value, info) { out.push(!!value); console.log((value ? 'OK   ' : 'FAIL ') + name + (value || info === undefined ? '' : '  – ' + JSON.stringify(info))); }
const s060 = fs.readFileSync(path.join(root, 'src/060-quellen-zuordnung.js'), 'utf8');
const s038 = fs.readFileSync(path.join(root, 'src/038-dash-manifest.js'), 'utf8');
const ea = s060.indexOf('  // ---------- S4b-4: Medien-Epoche'), eb = s060.indexOf('\n', s060.indexOf('const dashFromOf = (v) =>'));
const da = s038.indexOf('  const DASH_RUN = 3'), db = s038.indexOf('  // =====', da);
if (ea < 0 || eb < ea || da < 0 || db < da) { console.error('ABBRUCH (kein Ergebnis): Abschnitte nicht gefunden'); process.exit(2); }

function world(navAt) {
  const ls = {}, clock = { t: 10000 };
  const document = { addEventListener: (t, f) => { (ls[t] = ls[t] || []).push(f); }, dispatchEvent: () => true };
  const fire = (type, target, extra) => (ls[type] || []).forEach((f) => f(Object.assign({ type, target }, extra || {})));
  const D = function () { return new Date(clock.t); }; D.now = () => clock.t;
  const ctx = { document, Date: D, navAt: navAt || 0, WeakMap, Map, Set, Event: function (t) { this.type = t; }, isFinite, Math, Number, Array, Object, String };
  vm.createContext(ctx);
  vm.runInContext(s060.slice(ea, eb) + '\n' + s038.slice(da, db) + '\nglobalThis.E = { dashEpochNote, dashEpochOf, dashFromOf, dashBindDecision };', ctx);
  const video = (src) => ({ tagName: 'VIDEO', currentSrc: src || 'blob:x' });
  // Entscheidung für ein MPD mit den Treffern hs zum aktuellen Zeitpunkt, Epoche des Elements v
  const decide = (v, hs) => ctx.E.dashBindDecision({ manifests: [{ key: 'M', hits: hs, duration: 0, checkable: true }], from: ctx.E.dashFromOf(v), now: clock.t,
    video: { duration: 0, othersPlaying: false } }).M;
  return { E: ctx.E, fire, clock, video, decide };
}
// Treffer: Darstellung 0, Stücke idx, Anfragebeginn s, Ankunft t
const hit = (idx, s, t) => ({ rep: 0, idx, s, t });

// ---------- Rotnachweis (Auftrag): Start 10000, Anfragen 9600/9700/9800, Abschluss +50 → null gültige Epochentreffer ----------
{
  const w = world(0), v = w.video();
  w.clock.t = 10000; w.fire('loadstart', v);
  w.clock.t = 10200;
  const r = w.decide(v, [hit(0, 9600, 9650), hit(1, 9700, 9750), hit(2, 9800, 9850)]);
  ok('B3 Rotnachweis: Epochenbeginn 10000, Anfragen 9600/9700/9800 (+50) – null gültige Epochentreffer, keine Bindung', r.hits === 0 && r.state !== 'bound', r);
}
// drei vor loadstart abgeschlossene Segmente
{
  const w = world(0), v = w.video();
  w.clock.t = 20000; w.fire('loadstart', v); w.clock.t = 20500;
  const r = w.decide(v, [hit(0, 19000, 19100), hit(1, 19200, 19300), hit(2, 19400, 19900)]);
  ok('B3: drei vor loadstart abgeschlossene Segmente – 0 Treffer', r.hits === 0, r);
}
// Anfragebeginn vor, Antwort nach der Grenze
{
  const w = world(0), v = w.video();
  w.clock.t = 30000; w.fire('loadstart', v); w.clock.t = 31000;
  const r = w.decide(v, [hit(0, 29990, 30100), hit(1, 29995, 30200), hit(2, 29999, 30300)]);
  ok('B3: Anfragebeginn vor, Antwort nach der Grenze – 0 Treffer', r.hits === 0, r);
}
// Grenzwert s == from
{
  const w = world(0), v = w.video();
  w.clock.t = 40000; w.fire('loadstart', v); w.clock.t = 40500;
  const r = w.decide(v, [hit(0, 40000, 40100), hit(1, 40000, 40150), hit(2, 40000, 40200)]);
  ok('B3: Anfragebeginn genau an der Grenze (s == from, keine gesicherte gemeinsame Zeitachse) – 0 Treffer', r.hits === 0, r);
}
// fehlender Anfragebeginn
{
  const w = world(0), v = w.video();
  w.clock.t = 50000; w.fire('loadstart', v); w.clock.t = 51000;
  const r = w.decide(v, [hit(0, null, 50100), hit(1, undefined, 50200), hit(2, 0, 50300)]);
  ok('B3: fehlender Anfragebeginn – 0 Treffer (nur als start-unknown gezählt)', r.hits === 0 && r.reason === 'start-unknown', r);
}
// unklarer Uhrenbezug: Anfragebeginn nach der Ankunft bzw. in der Zukunft
{
  const w = world(0), v = w.video();
  w.clock.t = 60000; w.fire('loadstart', v); w.clock.t = 61000;
  const r = w.decide(v, [hit(0, 60500, 60100), hit(1, 60600, 60200), hit(2, 99999, 60300)]);
  ok('B3: unklarer Uhrenbezug (Anfragebeginn nach Ankunft / in der Zukunft) – 0 Treffer', r.hits === 0, r);
}
// identische Adressen (gleiche Stücknummern) in zwei Epochen
{
  const w = world(0), v = w.video();
  w.clock.t = 70000; w.fire('loadstart', v);
  const old = [hit(0, 70100, 70150), hit(1, 70200, 70250), hit(2, 70300, 70350)];
  w.clock.t = 71000; w.fire('loadstart', v);   // neue MediaSource im selben Element
  w.clock.t = 71500;
  const r = w.decide(v, old.concat([hit(1, 71100, 71150)]));
  ok('B3: identische Stücke in zwei Epochen – nur der Abruf der neuen Epoche zählt (1 Treffer, keine Bindung)', r.hits === 1 && r.state !== 'bound', r);
}
// emptied als Grenze
{
  const w = world(0), v = w.video();
  w.clock.t = 80000; w.fire('loadstart', v);
  const before = [hit(0, 80100, 80150), hit(1, 80200, 80250), hit(2, 80300, 80350)];
  w.clock.t = 80400; w.fire('emptied', v); w.clock.t = 80600;
  const r = w.decide(v, before);
  ok('B3: emptied beendet die Epoche – Stücke davor zählen nicht', r.hits === 0, Object.assign({ epoch: w.E.dashEpochOf(v) }, r));
}
// verspätete / frühere Seitenmeldung (kadri-ls) verschiebt die Grenze nicht nach vorn
{
  const w = world(0), v = w.video();
  w.clock.t = 90000; w.E.dashEpochNote(v);   // Kadri beobachtet das Element erst jetzt
  w.clock.t = 90500; w.fire('kadri-ls', v, { detail: 85000 });   // Seite meldet ein früheres loadstart
  const e = w.E.dashEpochOf(v);
  const r = w.decide(v, [hit(0, 86000, 86100), hit(1, 87000, 87100), hit(2, 88000, 88100)]);
  ok('B3: frühere Seitenmeldung nach Beobachtungsbeginn – Grenze bleibt (keine Rückdatierung), 0 Treffer', e.from === 90000 && r.hits === 0, Object.assign({ epoch: e }, r));
}
{
  const w = world(0), v = w.video();
  w.clock.t = 95000; w.fire('loadstart', v);
  w.clock.t = 95500; w.fire('kadri-ls', v, { detail: 94000 });
  ok('B3: Seitenmeldung nach selbst gesehenem loadstart ändert nichts', w.E.dashEpochOf(v).from === 95000, w.E.dashEpochOf(v));
}
// Navigation: Grenze nie vor dem Seitenwechsel
{
  const w = world(120000), v = w.video();
  w.clock.t = 100000; w.fire('loadstart', v); w.clock.t = 121000;
  const r = w.decide(v, [hit(0, 110000, 110100), hit(1, 111000, 111100), hit(2, 112000, 112100)]);
  ok('B3: Navigation nach loadstart – Grenze = Seitenwechsel, frühere Stücke zählen nicht', w.E.dashFromOf(v) === 120000 && r.hits === 0, r);
}
// Elementersatz: neues Element hat eigene Epoche (Beobachtungsbeginn), Stücke des alten Elements zählen nicht
{
  const w = world(0), v1 = w.video('blob:a');
  w.clock.t = 130000; w.fire('loadstart', v1);
  const hs = [hit(0, 130100, 130150), hit(1, 130200, 130250), hit(2, 130300, 130350)];
  w.clock.t = 131000;
  const v2 = w.video('blob:b');
  const r = w.decide(v2, hs);
  ok('B3: Elementersatz – Stücke des alten Elements zählen für das neue nicht', r.hits === 0, r);
}
// Backfill: MPD später gelesen – Treffer tragen ihren ursprünglichen Anfragebeginn; vor der Grenze bleibt ausgeschlossen
{
  const w = world(0), v = w.video();
  w.clock.t = 140000; w.fire('loadstart', v); w.clock.t = 141000;
  const recent = [hit(0, 139900, 140050), hit(1, 140100, 140150), hit(2, 140200, 140250), hit(3, 140300, 140350)];
  w.clock.t = 141500;   // MPD jetzt gelesen, Treffer nachträglich zugeordnet
  const r = w.decide(v, recent);
  ok('B3: Backfill bei später gelesenem MPD – nur nach der Grenze angefragte Stücke (3), Bindung aus diesen', r.hits === 3 && r.state === 'bound', r);
}
// Live-Beobachtung: Folge wächst nach der Grenze – vorher zu wenig, dann gebunden (nur Kandidatenevidenz)
{
  const w = world(0), v = w.video();
  w.clock.t = 150000; w.fire('loadstart', v);
  w.clock.t = 150500;
  const hs = [hit(0, 150100, 150200), hit(1, 150300, 150400)];
  const r1 = w.decide(v, hs);
  w.clock.t = 151000;
  const r2 = w.decide(v, hs.concat([hit(2, 150700, 150800)]));
  ok('B3: Live-Beobachtung – zwei Stücke zu wenig, das dritte nach der Grenze ergibt die Folge', r1.state !== 'bound' && r2.state === 'bound' && r2.hits === 3, { r1, r2 });
}
// Positivkontrolle: echte neue MediaSource, drei nach Epochenstart angeforderte und verarbeitete Stücke
{
  const w = world(0), v = w.video();
  w.clock.t = 160000; w.fire('emptied', v); w.clock.t = 160010; w.fire('loadstart', v);
  w.clock.t = 161000;
  const r = w.decide(v, [hit(0, 160020, 160300), hit(1, 160310, 160600), hit(2, 160610, 160900)]);
  ok('B3 Positivkontrolle: neue MediaSource, drei nach Epochenstart angeforderte Stücke – gebunden (Kandidatenevidenz)', r.state === 'bound' && r.hits === 3, r);
}

const pass = out.filter(Boolean).length;
console.log('ERGEBNIS: %d von %d', pass, out.length);
process.exit(pass === out.length ? 0 : 1);
