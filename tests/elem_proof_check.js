// H2: Woran erkennt Kadri, dass ein Videoelement der Seite genau eine Datei lädt (src/040 elemLoadsOneFile)? Nur dann darf Kadri es spulen und
// starten. Geprüft werden die Belege für weitergeleitete Dateien, vor allem (3) „Inhalt gesehen“ (Firefox, große Dateien): Kadri hat unter
// derselben Adresse selbst eine Einzeldatei gelesen, und das Element zeigt genau deren Länge und Bildmaße.
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const text = fs.readFileSync(path.join(__dirname, '..', 'src', '040-quellen-netzwerk.js'), 'utf8');
const a = text.indexOf('  const elemPath = '), b = text.indexOf('  function seeUrl(');
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else fail++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : ' — ' + JSON.stringify(info))); };
check('Funktionen in src/040 auffindbar', a > 0 && b > a, { a, b });

const SRC = 'https://seite.example/get_file/7/film.mp4/', GO = 'https://cdn.example/remote_control.php?time=';
// eine Lage: srcs = {Adresse: Beginn}, urls = [[Adresse, erster, letzter Abruf]], meta = Zeitpunkt der Bildmaße, seen = Kadris Lesung
function judge(o) {
  const ctx = { Map, Array, Math, isFinite, URL, elemSrcs: new Map(Object.entries(o.srcs || { [SRC]: 100 })), elemFinals: new Map(o.final ? [[SRC, o.final]] : []),
    elemMeta: new Map(o.meta === undefined ? [[SRC, 300]] : o.meta ? [[SRC, o.meta]] : []), elemUrls: new Map(o.urls.map(([u, x, y]) => [u, [x, y || x]])), elemPics: new Map(),
    elemWatch: o.watch !== false, elemOverflow: !!o.overflow, dashUrlKey: (u) => String(u || '').split('#')[0], mediaTypeOf: () => o.type || 'file', noteElems() {}, noteElemSrc() {}, out: null, seen: o.seen,
    v: Object.assign({ currentSrc: SRC, srcObject: null, readyState: 4, duration: 100, videoWidth: 2560, videoHeight: 1440 }, o.v) };
  vm.runInNewContext(text.slice(a, b) + '\nif (seen) noteElemFile(...seen); out = [elemLoadsOneFile(v), elemWhy];', ctx);
  return ctx.out;
}
const seen = [SRC, GO + '55', 100.02, 2560, 1440];
// Firefox liest schon vor dem ersten Bild mehrere Stellen, jede Umleitung mit neuer Kennung
const early = [[GO + '1', 120], [GO + '2', 180], [GO + '3', 250], [GO + '4', 400]];
const yes = (name, o) => { const r = judge(o); check('ja: ' + name, r[0] === true, r); };
const no = (name, o) => { const r = judge(o); check('nein: ' + name, r[0] === false, r); };
yes('ohne Umleitung, eine Datei', { urls: [] });
yes('Umleitungen vor dem Bild, Kadri hat die Datei gelesen', { urls: early, seen });
yes('… Hochkant (gedrehtes Video)', { urls: early, seen, v: { videoWidth: 1440, videoHeight: 2560 } });
yes('… Kadri wurde selbst nicht umgeleitet: Ziel gleich Quelle, danach nur Abrufe dort', { urls: [], seen: [SRC, '', 100, 2560, 1440] });
yes('Umleitungen erst nach dem Bild (Beleg 1, wie bisher)', { urls: [[GO + '1', 320], [GO + '2', 500]] });
no('dieselbe Lage ohne Kadris Lesung', { urls: early });
no('andere Länge', { urls: early, seen: [SRC, GO + '55', 101, 2560, 1440] });
no('andere Bildmaße', { urls: early, seen: [SRC, GO + '55', 100, 1920, 1080] });
no('Länge des Elements unbekannt', { urls: early, seen, v: { duration: NaN } });
no('Element ohne Bild', { urls: early, seen, v: { videoWidth: 0, videoHeight: 0 } });
no('eine Adresse an anderem Ort (Pfad)', { urls: early.concat([['https://cdn.example/stueck/1.m4s', 200]]), seen });
no('eine Adresse auf anderem Server', { urls: early.concat([['https://zwei.example/remote_control.php?time=9', 200]]), seen });
no('Abruf vor dem Beginn dieser Quelle', { urls: [[GO + '0', 50, 420]].concat(early), seen });
no('Beginn der Quelle unbekannt', { urls: early, seen, srcs: { [SRC]: 0 } });
no('Kadri las eine andere Adresse', { urls: early, seen: ['https://seite.example/get_file/8/anders.mp4/', GO + '55', 100, 2560, 1440] });
no('Kadri landete an anderem Ort', { urls: early, seen: [SRC, 'https://cdn.example/anders.php?x=1', 100, 2560, 1440] });
no('Lesung ohne Bildmaße zählt nicht', { urls: early, seen: [SRC, GO + '55', 100, 0, 0] });
no('Bildzeit unbekannt', { urls: early, seen, meta: 0 });
no('HLS-Liste als Quelle', { urls: early, seen, type: 'hls' });
no('DASH-Manifest als Quelle', { urls: early, seen, type: 'dash' });
no('Datenstrom der Seite (blob:)', { urls: [], seen, v: { currentSrc: 'blob:https://seite.example/1' } });
no('Beobachtung unvollständig', { urls: early, seen, overflow: true });
no('Beobachtung fehlt', { urls: early, seen, watch: false });
console.log(`ERGEBNIS: ${pass} von ${pass + fail}`);
process.exitCode = fail ? 1 : 0;
