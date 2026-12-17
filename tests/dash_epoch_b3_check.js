'use strict';
// P0-B B3 (NO-GO-Korrektur): strikte Medienepochen – echte Quelltexte src/060 (Medien-Epoche) und src/038 (dashBindDecision,
// gemeinsamer Evidenzvertrag). Geprüft wird, welche beobachteten Stückabrufe der aktuellen Epoche zugerechnet werden.
// Zwei GETRENNTE Testuhren: die dokumentbezogene monotone Achse (performance.timeOrigin + performance.now(), dieselbe Achse wie
// Resource Timing startTime/responseEnd) und die Wanduhr Date.now(). Uhrensprünge sind TESTUHREN (kein realer Systemuhrtest).
// Eine Bindung ist im Produkt nie ein Freigabebeweis (P0-A); hier geht es nur um die Qualität der Kandidatenevidenz.
//   node tests/dash_epoch_b3_check.js [ROOT]
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
const lib = require('./channel/lib.js'), summary = lib.summary;
const ok = (name, value, info) => lib.check(name, !!value, value || info === undefined ? '' : JSON.stringify(info).slice(0, 600));
const s060 = fs.readFileSync(path.join(root, 'src/060-quellen-zuordnung.js'), 'utf8');
const s038 = fs.readFileSync(path.join(root, 'src/038-dash-manifest.js'), 'utf8');
const ea = s060.indexOf('  // ---------- S4b-4: Medien-Epoche'), eb = s060.indexOf('\n', s060.indexOf('const dashFromOf = (v) =>'));
const da = s038.indexOf('  const DASH_RUN = 3'), db = s038.indexOf('  // =====', da);
if (ea < 0 || eb < ea || da < 0 || db < da) { console.error('ABBRUCH (kein Ergebnis): Abschnitte nicht gefunden'); process.exit(2); }

const ORIGIN = 1.7e12;   // performance.timeOrigin der Testseite
// skew: Date.now() − (timeOrigin + performance.now()) – verschiedene Achsen; 0 = deckungsgleich
function world(opt) {
  opt = opt || {};
  const docL = {}, clock = { p: 10000, skew: opt.skew || 0 };
  const document = { addEventListener: (t, f) => { (docL[t] = docL[t] || []).push(f); }, dispatchEvent: () => true };
  const D = function () { return new Date(ORIGIN + clock.p + clock.skew); }; D.now = () => ORIGIN + clock.p + clock.skew;
  const performance = { get timeOrigin() { return ORIGIN; }, now: () => clock.p };
  const ctx = { document, performance, Date: D, navAt: ORIGIN + (opt.navP || 0) + clock.skew, WeakMap, WeakSet, Map, Set, Event: function (t) { this.type = t; },
    isFinite, Math, Number, Array, Object, String, console };
  vm.createContext(ctx);
  vm.runInContext(s060.slice(ea, eb) + '\n' + s038.slice(da, db) + '\nglobalThis.E = { dashEpochNote, dashEpochOf, dashFromOf, dashBindDecision,' +
    ' dashHitAdmit: typeof dashHitAdmit === "function" ? dashHitAdmit : null, dashNow: typeof dashNow === "function" ? dashNow : null,' +
    ' dashNavMark: typeof dashNavMark === "function" ? dashNavMark : null };', ctx);
  // Videoelement mit eigenen Listenern (Ereignis nur am Element = z. B. im Shadow-DOM; das Dokument sieht es nicht)
  const video = (src) => { const L = {}; return { tagName: 'VIDEO', currentSrc: src === undefined ? 'blob:x' : src, _L: L,
    addEventListener: (t, f) => { (L[t] = L[t] || []).push(f); }, removeEventListener: () => {} }; };
  // Ereignis: trusted = vom Browser erzeugt (Standard), sonst synthetisch (dispatchEvent der Seite)
  const fire = (type, target, extra) => {
    const e = Object.assign({ type, target, isTrusted: true }, extra || {});
    (docL[type] || []).forEach((f) => f(e));
    ((target && target._L && target._L[type]) || []).forEach((f) => f(e));
  };
  const fireEl = (type, target, extra) => { const e = Object.assign({ type, target, isTrusted: true }, extra || {}); ((target._L && target._L[type]) || []).forEach((f) => f(e)); };
  const decide = (v, hs) => ctx.E.dashBindDecision({ manifests: [{ key: 'M', hits: hs, duration: 0, checkable: true }], from: ctx.E.dashFromOf(v),
    now: D.now(), video: { duration: 0, othersPlaying: false } }).M;
  return { E: ctx.E, fire, fireEl, clock, video, decide, T: (p) => ORIGIN + p };
}
// Treffer: Darstellung 0, Stück idx, Anfragebeginn s, Antwortende t (performance-Achse in ms seit timeOrigin)
const hitAt = (idx, s, t) => ({ rep: 0, idx, s: s === null || s === undefined || s === 0 ? s : ORIGIN + s, t: ORIGIN + t });
const at = (w, p) => { w.clock.p = p; };
const has = (w, k) => typeof w.E[k] === 'function';

// ---------- bisherige Fälle (gleiche Achsen, skew 0) ----------
{
  const w = world(), v = w.video();
  at(w, 10000); w.fire('loadstart', v); at(w, 10200);
  const r = w.decide(v, [hitAt(0, 9600, 9650), hitAt(1, 9700, 9750), hitAt(2, 9800, 9850)]);
  ok('B3-01 Epochenbeginn 10000, Anfragen 9600/9700/9800 (+50) – 0 Treffer, keine Bindung', r.hits === 0 && r.state !== 'bound', r);
}
{
  const w = world(), v = w.video();
  at(w, 30000); w.fire('loadstart', v); at(w, 31000);
  const r = w.decide(v, [hitAt(0, 29990, 30100), hitAt(1, 29995, 30200), hitAt(2, 29999, 30300)]);
  ok('B3-02 Anfragebeginn vor, Antwort (verspätet) nach der Grenze – 0 Treffer', r.hits === 0, r);
}
{
  const w = world(), v = w.video();
  at(w, 40000); w.fire('loadstart', v); at(w, 40500);
  const r = w.decide(v, [hitAt(0, 40000, 40100), hitAt(1, 40000, 40150), hitAt(2, 40000, 40200)]);
  ok('B3-03 Anfragebeginn exakt auf der Grenze (s == from) – 0 Treffer', r.hits === 0, r);
}
{
  const w = world(), v = w.video();
  at(w, 50000); w.fire('loadstart', v); at(w, 51000);
  const r = w.decide(v, [hitAt(0, null, 50100), hitAt(1, undefined, 50200), hitAt(2, 0, 50300)]);
  ok('B3-04 fehlender Anfragebeginn – 0 Treffer, nur start-unknown', r.hits === 0 && r.reason === 'start-unknown', r);
}
{
  const w = world(), v = w.video();
  at(w, 60000); w.fire('loadstart', v); at(w, 61000);
  const r = w.decide(v, [hitAt(0, 60500, 60100), hitAt(1, 60600, 60200), hitAt(2, 60700, 60300)]);
  ok('B3-05 Anfragebeginn nach dem Antwortende – 0 Treffer', r.hits === 0, r);
}
{
  const w = world(), v = w.video();
  at(w, 70000); w.fire('loadstart', v);
  const old = [hitAt(0, 70100, 70150), hitAt(1, 70200, 70250), hitAt(2, 70300, 70350)];
  at(w, 71000); w.fire('loadstart', v); at(w, 71500);
  const r = w.decide(v, old.concat([hitAt(1, 71100, 71150)]));
  ok('B3-06 identische Stücke in zwei Epochen – nur der Abruf der neuen Epoche zählt (1, keine Bindung)', r.hits === 1 && r.state !== 'bound', r);
}
{
  const w = world(), v = w.video();
  at(w, 80000); w.fire('loadstart', v);
  const before = [hitAt(0, 80100, 80150), hitAt(1, 80200, 80250), hitAt(2, 80300, 80350)];
  at(w, 80400); w.fire('emptied', v); at(w, 80600);
  ok('B3-07 emptied beendet die Epoche – Stücke davor zählen nicht', w.decide(v, before).hits === 0);
}
{
  const w = world(), v1 = w.video('blob:a');
  at(w, 130000); w.fire('loadstart', v1);
  const hs = [hitAt(0, 130100, 130150), hitAt(1, 130200, 130250), hitAt(2, 130300, 130350)];
  at(w, 131000);
  const v2 = w.video('blob:b');
  const r = w.decide(v2, hs), e1 = w.E.dashEpochOf(v1), e2 = w.E.dashEpochOf(v2);
  ok('B3-08 Elementersatz – Stücke des alten Elements zählen nicht, neue Generation', r.hits === 0 && Number.isInteger(e1.gen) && Number.isInteger(e2.gen) && e1.gen !== e2.gen, { r, e1, e2 });
}
{
  const w = world(), v = w.video();
  at(w, 140000); w.fire('loadstart', v); at(w, 141500);
  const r = w.decide(v, [hitAt(0, 139900, 140050), hitAt(1, 140100, 140150), hitAt(2, 140200, 140250), hitAt(3, 140300, 140350)]);
  ok('B3-09 Backfill (MPD später gelesen) – nur nach der Grenze angefragte Stücke (3), gebunden', r.hits === 3 && r.state === 'bound', r);
}
{
  const w = world(), v = w.video();
  at(w, 150000); w.fire('loadstart', v); at(w, 150500);
  const hs = [hitAt(0, 150100, 150200), hitAt(1, 150300, 150400)];
  const r1 = w.decide(v, hs);
  at(w, 151000);
  const r2 = w.decide(v, hs.concat([hitAt(2, 150700, 150800)]));
  ok('B3-10 Live-Beobachtung – zwei Stücke zu wenig, das dritte ergibt die Folge', r1.state !== 'bound' && r2.state === 'bound' && r2.hits === 3, { r1, r2 });
}
{
  const w = world(), v = w.video();
  at(w, 160000); w.fire('emptied', v); at(w, 160010); w.fire('loadstart', v); at(w, 161000);
  const r = w.decide(v, [hitAt(0, 160020, 160300), hitAt(1, 160310, 160600), hitAt(2, 160610, 160900)]);
  ok('B3-11 Positivkontrolle: neue MediaSource, drei nach Epochenstart angeforderte Stücke – gebunden', r.state === 'bound' && r.hits === 3, r);
}

// ---------- NO-GO F-B3-1/2/3: Epochenidentität, Zeitachse, Seitenmeldungen ----------
{
  const w = world({ skew: -600 }), v = w.video();
  at(w, 9600); const hs = [hitAt(0, 9600, 9620), hitAt(1, 9700, 9720), hitAt(2, 9800, 9820)];
  at(w, 10000); w.fire('loadstart', v); at(w, 10300);
  const r = w.decide(v, hs);
  ok('B3-12 Achsen: Date.now 600 ms hinter Resource Timing – vor dem loadstart angefragte Stücke zählen nicht', r.hits === 0 && r.state !== 'bound', { r, from: w.E.dashFromOf(v) });
}
{
  const w = world({ skew: 2000 }), v = w.video();
  at(w, 10000); w.fire('loadstart', v); at(w, 10500);
  const r = w.decide(v, [hitAt(0, 10100, 10150), hitAt(1, 10200, 10250), hitAt(2, 10300, 10350)]);
  ok('B3-13 Achsen: Date.now 2 s vor Resource Timing – Positivkontrolle bleibt gebunden (eine Achse)', r.state === 'bound' && r.hits === 3, { r, from: w.E.dashFromOf(v) });
}
{
  const w = world(), v = w.video();
  at(w, 20000); w.fire('loadstart', v); const e1 = w.E.dashEpochOf(v);
  w.fire('loadstart', v); const e2 = w.E.dashEpochOf(v);   // zweiter Wechsel in derselben Millisekunde
  w.fire('emptied', v); const e3 = w.E.dashEpochOf(v);
  ok('B3-14 zwei Wechsel in derselben ms – jede Epoche hat eine eigene Generation', Number.isInteger(e1.gen) && e1.gen !== e2.gen && e2.gen !== e3.gen && e1.gen !== e3.gen, { e1, e2, e3 });
}
{
  const w = world(), v = w.video();
  at(w, 30000); w.fire('loadstart', v);
  const old = [hitAt(0, 30100, 30150), hitAt(1, 30200, 30250), hitAt(2, 30300, 30350)];
  at(w, 30400); const ea_ = w.E.dashEpochOf(v);
  at(w, 29000); w.fire('loadstart', v);   // Testuhr läuft zurück, neues Medium
  at(w, 29500);
  const eb_ = w.E.dashEpochOf(v), r = w.decide(v, old);
  ok('B3-15 Testuhr rückwärts: neues Medium erhält neue Generation, keine monotone Kappung auf die alte Grenze', Number.isInteger(eb_.gen) && eb_.gen !== ea_.gen && !(eb_.at === ea_.at && eb_.by === ea_.by), { ea_, eb_ });
  ok('B3-16 Testuhr rückwärts: Stücke des alten Mediums zählen nicht für das neue (nicht prüfbar statt gebunden)', r.hits === 0 && r.state !== 'bound', r);
}
{
  const w = world(), v = w.video();
  at(w, 30000); w.fire('loadstart', v);
  const ea_ = w.E.dashEpochOf(v);
  w.clock.skew = -2000;   // nur die Wanduhr springt zurück (Date.now), die Dokumentachse läuft weiter
  at(w, 30050); w.fire('loadstart', v);
  const eb_ = w.E.dashEpochOf(v);
  at(w, 30500);
  const r = w.decide(v, [hitAt(0, 30100, 30150), hitAt(1, 30200, 30250), hitAt(2, 30300, 30350)]);
  ok('B3-17 Wanduhr −2 s (Testuhr): neues Medium erkennbar neu (Generation/at verschieden), Stücke danach zählen (3)', eb_.gen !== ea_.gen && eb_.at !== ea_.at && r.hits === 3 && r.state === 'bound', { ea_, eb_, r });
}
{
  const w = world(), v = w.video();
  at(w, 40000); w.fire('loadstart', v);
  at(w, 140000);   // Testuhr springt vorwärts
  const r = w.decide(v, [hitAt(0, 139000, 139100), hitAt(1, 139200, 139300), hitAt(2, 139400, 139500)]);
  ok('B3-18 Testuhr vorwärts: Stücke nach der Grenze bleiben gültig (Positivkontrolle)', r.hits === 3 && r.state === 'bound', r);
}
{
  const w = world(), v = w.video();
  at(w, 50000); w.fire('loadstart', v);
  at(w, 50050); w.fire('loadstart', v, { isTrusted: false });   // synthetisch (dispatchEvent der Seite)
  at(w, 51000);
  const r = w.decide(v, [hitAt(0, 50100, 50200), hitAt(1, 50300, 50400), hitAt(2, 50500, 50600)]);
  ok('B3-19 synthetisches loadstart autorisiert keine positive Evidenz (danach angefragte Stücke binden nicht)', r.state !== 'bound' && r.hits === 0, { r, e: w.E.dashEpochOf(v) });
}
{
  const w = world(), v = w.video();
  at(w, 52000); w.fire('loadstart', v);
  const hs = [hitAt(0, 52100, 52150), hitAt(1, 52200, 52250), hitAt(2, 52300, 52350)];
  at(w, 52400); w.fire('emptied', v, { isTrusted: false });
  at(w, 52500);
  ok('B3-20 synthetisches emptied invalidiert restriktiv (frühere Stücke zählen nicht mehr)', w.decide(v, hs).hits === 0);
}
{
  const w = world(), v = w.video();
  at(w, 53000); w.fire('emptied', v, { isTrusted: false }); at(w, 53100); w.fire('loadstart', v);
  at(w, 53800);
  const r = w.decide(v, [hitAt(0, 53200, 53250), hitAt(1, 53300, 53350), hitAt(2, 53400, 53450)]);
  ok('B3-21 nach synthetischem Ereignis stellt ein echtes loadstart die Positivevidenz wieder her (gebunden)', r.state === 'bound' && r.hits === 3, r);
}
{
  const w2 = world(), u = w2.video();   // Element bisher nicht beobachtet
  at(w2, 60000); w2.fire('kadri-ls', u, { detail: ORIGIN + 1 });   // gefälschte frühe Seitenmeldung, loadstart unterdrückt
  at(w2, 60100); const hs = [hitAt(0, 60100, 60150), hitAt(1, 60200, 60250), hitAt(2, 60300, 60350)];
  at(w2, 60500);
  const r = w2.decide(u, hs), e = w2.E.dashEpochOf(u);
  ok('B3-22 unterdrücktes loadstart + gefälschte frühe kadri-ls – keine Rückdatierung, 0 Treffer', r.hits === 0 && e.by !== 'seite-loadstart', { r, e });
}
{
  const w = world(), v = w.video();
  at(w, 90000); w.E.dashEpochNote(v);
  const e1 = w.E.dashEpochOf(v);
  at(w, 90500); w.fire('kadri-ls', v, { detail: ORIGIN + 90400 });   // spätere Seitenmeldung
  const e2 = w.E.dashEpochOf(v);
  ok('B3-23 kadri-ls ist nur Diagnose: keine Übernahme, die Epoche bleibt unverändert', JSON.stringify(e1) === JSON.stringify(e2), { e1, e2 });
}
{
  const w = world(), v = w.video();
  at(w, 95000); w.fire('loadstart', v); const e1 = w.E.dashEpochOf(v);
  at(w, 95500); w.fire('kadri-ls', v, { detail: ORIGIN + 94000 });
  ok('B3-24 Seitenmeldung nach gesehenem loadstart ändert nichts', JSON.stringify(w.E.dashEpochOf(v)) === JSON.stringify(e1));
}
{
  const w = world(), v = w.video('blob:a');
  at(w, 100000); w.E.dashEpochNote(v);   // Element gefunden (z. B. im Shadow-DOM): Beobachtungsbeginn
  const hs = [hitAt(0, 100100, 100150), hitAt(1, 100200, 100250), hitAt(2, 100300, 100350)];
  at(w, 100400); w.fireEl('loadstart', v);   // loadstart nur am Element sichtbar (nicht komponiert, Dokument sieht es nicht)
  at(w, 100500);
  const r = w.decide(v, hs), e = w.E.dashEpochOf(v);
  ok('B3-25 Shadow-DOM: loadstart nur am Element – neue Epoche, frühere Stücke zählen nicht', r.hits === 0 && e.by === 'loadstart', { r, e });
}
{
  const w = world(), v = w.video('');
  at(w, 110000); w.E.dashEpochNote(v);   // beobachtet ohne Quelle
  const hs = [hitAt(0, 110100, 110150), hitAt(1, 110200, 110250), hitAt(2, 110300, 110350)];
  at(w, 110400); v.currentSrc = 'blob:neu';   // neue MediaSource, loadstart nicht gesehen
  at(w, 110500);
  const r = w.decide(v, hs);
  ok('B3-26 Quelle leer → neue MediaSource ohne gesehenes loadstart – neue Epoche (quellwechsel), frühere Stücke zählen nicht', r.hits === 0, { r, e: w.E.dashEpochOf(v) });
}
{
  const w = world(), v = w.video();
  at(w, 120000); w.fire('loadstart', v);
  const hs = [hitAt(0, 120100, 120150), hitAt(1, 120200, 120250), hitAt(2, 120300, 120350)];
  at(w, 120350); const e1 = w.E.dashEpochOf(v);
  at(w, 120400); if (has(w, 'dashNavMark')) w.E.dashNavMark();   // Seitenwechsel zwischen Beobachtung und Verarbeitung
  at(w, 120500);
  const r = w.decide(v, hs), e2 = w.E.dashEpochOf(v);
  ok('B3-27 Navigation zwischen Beobachtung und Verarbeitung – neue Generation, frühere Stücke zählen nicht', has(w, 'dashNavMark') && r.hits === 0 && e2.gen !== e1.gen, { r, e1, e2 });
  at(w, 121500);
  const r2 = w.decide(v, hs.concat([hitAt(3, 120600, 120650), hitAt(4, 120700, 120750), hitAt(5, 120800, 120850)]));
  ok('B3-28 nach der Navigation: neu angefragte Stücke binden wieder (Positivkontrolle)', r2.state === 'bound' && r2.hits === 3, r2);
}
{
  const w = world(), v = w.video();
  at(w, 170000); w.fire('loadstart', v); at(w, 170500);
  const r = w.decide(v, [hitAt(0, 170100, 170600), hitAt(1, 170200, 170700), hitAt(2, 170300, 170800)]);
  ok('B3-29 Antwortende in der Zukunft (t > jetzt) – 0 Treffer (keine Zukunftstoleranz)', r.hits === 0 && r.state !== 'bound', r);
  const r2 = w.decide(v, [hitAt(0, 170600, 170650), hitAt(1, 170700, 170750), hitAt(2, 170800, 170850)]);
  ok('B3-30 Anfragebeginn in der Zukunft – 0 Treffer', r2.hits === 0, r2);
}
{
  // Wanduhr 2 s VOR der Dokumentachse: Antwortenden liegen auf der Dokumentachse in der Zukunft, nach Date.now aber in der
  // Vergangenheit – die Zukunftsgrenze des Entscheiders muss die Dokumentachse sein (keine Achsenvermischung bei „jetzt“)
  const w = world({ skew: 2000 }), v = w.video();
  at(w, 180000); w.fire('loadstart', v); at(w, 180500);
  const r = w.decide(v, [hitAt(0, 180100, 181000), hitAt(1, 180200, 181100), hitAt(2, 180300, 181200)]);
  ok('B3-35 Achsen: Date.now 2 s vor der Dokumentachse – Antwortende in der Zukunft der Dokumentachse zählt nicht', r.hits === 0 && r.state !== 'bound', r);
  at(w, 181300);
  const r2 = w.decide(v, [hitAt(0, 180100, 181000), hitAt(1, 180200, 181100), hitAt(2, 180300, 181200)]);
  ok('B3-36 Achsen: dieselben Stücke, sobald die Dokumentachse ihr Antwortende erreicht hat – gebunden (Positivkontrolle)', r2.state === 'bound' && r2.hits === 3, r2);
}
{
  const w = world();
  const A = w.E.dashHitAdmit, F = ORIGIN + 1000, N = ORIGIN + 5000;
  const cases = A ? [
    [A({ s: F, t: F + 10 }, F, N), false, 's == from'], [A({ s: F + 0.001, t: F + 10 }, F, N), true, 's knapp danach'],
    [A({ s: F - 1, t: F + 10 }, F, N), false, 's vor from'], [A({ s: F + 5, t: F + 4 }, F, N), false, 's > t'],
    [A({ s: F + 5, t: N + 0.001 }, F, N), false, 't > now'], [A({ s: F + 5, t: N }, F, N), true, 't == now'],
    [A({ s: null, t: F + 10 }, F, N), false, 's fehlt'], [A({ s: F + 5, t: NaN }, F, N), false, 't NaN'],
    [A({ s: F + 5, t: F + 10 }, Infinity, N), false, 'Epoche unsicher (from = Infinity)'], [A({ s: F + 5, t: F + 10 }, NaN, N), false, 'from NaN'],
    [A({ s: F + 5, t: F + 10 }, 0, N), false, 'from 0 (keine Epoche)'], [A({ s: F + 5, t: F + 10 }, F, NaN), false, 'now NaN']] : [];
  ok('B3-31 gemeinsamer Evidenzvertrag dashHitAdmit vorhanden und exakt (Grenze, Achse, Zukunft, fehlende Werte)', !!A && cases.every((c) => c[0] === c[1]),
    cases.filter((c) => c[0] !== c[1]).map((c) => c[2]));
  ok('B3-32 dashNow = timeOrigin + performance.now() (Dokumentachse, nicht Date.now)', has(w, 'dashNow') && (at(w, 4321), w.E.dashNow() === ORIGIN + 4321));
}
{
  const w = world(), v = w.video();
  at(w, 180000); w.fire('loadstart', v);
  const e = w.E.dashEpochOf(v);
  ok('B3-33 Epoche trägt Generation und Sicherheitsangabe (gen ganzzahlig, safe true nach echtem loadstart, from = at)', Number.isInteger(e.gen) && e.safe === true && e.from === e.at, e);
}
// ---------- H3: N-B3-1 (Achsenbruch erst im dashNow() derselben Auswertung) ----------
{
  const w = world(), v = w.video();
  at(w, 200000); w.fire('loadstart', v); at(w, 201000);
  const hs = [hitAt(0, 200100, 200150), hitAt(1, 200200, 200250), hitAt(2, 200300, 200350)];
  const ctl = w.decide(v, hs);
  ok('B3-H1 Kontrolle: sichere Epoche, drei Folgestücke → bound', ctl.state === 'bound' && ctl.hits === 3, ctl);
  // Grenze noch sicher gelesen (dashFromOf), dann springt die Achse zurück – bemerkt erst im dashNow() der Auswertung
  const from = w.E.dashFromOf(v);
  at(w, 200900);
  const r = w.E.dashBindDecision({ manifests: [{ key: 'M', hits: hs, duration: 0, checkable: true }], from: from, video: { duration: 0, othersPlaying: false } }).M;
  ok('B3-H2 N-B3-1: Achsenbruch im dashNow() derselben Auswertung → diese Auswertung epoche-unsicher, 0 Treffer', r.state !== 'bound' && r.reason === 'epoche-unsicher' && r.hits === 0, { from, r });
  ok('B3-H3 N-B3-1: dashHitAdmit nach dem Bruch → nie zulässig (gemeinsamer Vertrag aller Verbraucher)', has(w, 'dashHitAdmit') && w.E.dashHitAdmit({ s: ORIGIN + 200950, t: ORIGIN + 200960 }, ORIGIN + 200000, ORIGIN + 201000) === false);
}
// ---------- H3: N-B3-2 (Seitenwechsel macht eine unsichere Epoche nicht wieder sicher) ----------
{
  const w = world(), v = w.video();
  at(w, 210000); w.fire('loadstart', v);
  at(w, 210100); w.fire('loadstart', v, { isTrusted: false });   // synthetisch: Epoche unsicher
  at(w, 210200); if (has(w, 'dashNavMark')) w.E.dashNavMark();   // pushState der Seite, kein Medienereignis
  const e = w.E.dashEpochOf(v);   // Seitenwechsel erkannt (Grenze = jetzt); danach angefragte Stücke
  at(w, 211000);
  const r = w.decide(v, [hitAt(0, 210300, 210350), hitAt(1, 210400, 210450), hitAt(2, 210500, 210550)]);
  ok('B3-H4 N-B3-2: synthetisches Ereignis, dann Seitenwechsel ohne Medienereignis → Epoche bleibt unsicher, keine Bindung', has(w, 'dashNavMark') && e.by === 'navigation' && e.safe === false && r.state !== 'bound' && r.hits === 0, { e, r });
  at(w, 212000); w.fire('loadstart', v);   // echtes Medienereignis
  at(w, 213000);
  const r2 = w.decide(v, [hitAt(0, 212100, 212150), hitAt(1, 212200, 212250), hitAt(2, 212300, 212350)]);
  ok('B3-H5 N-B3-2 Positivkontrolle: erst ein echtes loadstart macht die Epoche wieder sicher → bound', r2.state === 'bound' && r2.hits === 3, r2);
}
{
  const w = world(), v = w.video();
  at(w, 220000); w.fire('loadstart', v);
  at(w, 220200); if (has(w, 'dashNavMark')) w.E.dashNavMark();   // Seitenwechsel aus sicherer Epoche
  const e = w.E.dashEpochOf(v);
  at(w, 221000);
  const r = w.decide(v, [hitAt(0, 220300, 220350), hitAt(1, 220400, 220450), hitAt(2, 220500, 220550)]);
  ok('B3-H6 Kontrolle: Seitenwechsel aus sicherer Epoche → neue sichere Generation ab Erkennen, danach angefragte Stücke binden', e.by === 'navigation' && e.safe === true && r.state === 'bound', { e, r });
}
summary('B3 Medienepochen');
