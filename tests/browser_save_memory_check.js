'use strict';
// Merkzettel „Server lässt Kadri Helper nicht zu“ (src/095): echte Funktionen, künstlicher Speicher.
const fs = require('fs'), path = require('path'), vm = require('vm');
const read = (p) => fs.readFileSync(path.join(__dirname, '..', p), 'utf8');
const src = read('src/095-browser-speichern.js'), part = src.slice(src.indexOf('  let bsJob = null'), src.indexOf('  const bsNo ='));
const hash = read('src/030-eingebettete-fenster.js'), h0 = hash.indexOf('  function sha256hex('), sha = hash.slice(h0, hash.indexOf('\n  }\n', h0) + 5);
let ok = 0, n = 0;
const check = (name, v, info) => { n++; if (v) ok++; console.log((v ? 'OK   ' : 'FAIL ') + name + (v || info === undefined ? '' : ' – ' + JSON.stringify(info))); };
const store = {}; let writes = 0;
function doc(priv, now, forms) {
  const ctx = { hdlCapsSeen: forms === undefined ? null : { forms: forms }, URL, crypto: require('crypto').webcrypto, TextEncoder, Uint8Array, Uint32Array, KADRI_HOOKS: { privateTab: priv }, Date: { now: () => now || Date.now() },
    bgMediaHook: () => true, mediaUrlOk: (u) => /^https:/.test(u), baseDomain: (h) => h.split('.').slice(-2).join('.'),
    GM_getValue: (k, d) => (k in store ? JSON.parse(store[k]) : d), GM_setValue: (k, v) => { writes++; store[k] = JSON.stringify(v); } };
  vm.createContext(ctx); vm.runInContext(sha + part + '\nglobalThis.api = { bsKnown, bsRemember, bsEndKnown, bsEndRemember };', ctx);
  return ctx.api;
}
const u = (s) => 'https://cdn7.' + s + '/a/video.mp4?token=GEHEIM', book = () => JSON.parse(store.saveSites || '{"m":{}}');
let d = doc(false);
check('unbekannt: Kadri Helper bleibt der erste Weg', !d.bsKnown(u('eins.test')));
d.bsRemember(u('eins.test'), true);
check('gemerkt: andere Unterdomain und andere Datei desselben Servers, neues Dokument', doc(false).bsKnown('https://cdn9.eins.test/b.mp4') && !doc(false).bsKnown(u('zwei.test')));
check('Speicher: keine Adresse, keine Domain, nur Prüfsumme und Zeit', !/eins|cdn|http|GEHEIM/.test(store.saveSites) && Object.keys(book().m).every((k) => /^[0-9a-f]{24}$/.test(k)), store.saveSites);
const w = writes, p = doc(true); p.bsRemember(u('privat.test'), true);
check('privates Fenster: gilt nur im Dokument, nichts wird gespeichert', p.bsKnown(u('privat.test')) && writes === w && !doc(false).bsKnown(u('privat.test')));
p.bsRemember(u('eins.test'), false);
check('privates Fenster ändert auch bestehende Einträge nicht', writes === w && doc(false).bsKnown(u('eins.test')));
check('14 Tage gültig, danach nicht mehr', doc(false, Date.now() + 13 * 864e5).bsKnown(u('eins.test')) && !doc(false, Date.now() + 15 * 864e5).bsKnown(u('eins.test')));
check('Zeit aus der Zukunft gilt nicht', !doc(false, Date.now() - 864e5).bsKnown(u('eins.test')));
for (let i = 0; i < 60; i++) doc(false, Date.now() + i).bsRemember(u('n' + i + '.test'), true);
check('höchstens 40 Einträge, die jüngsten bleiben', Object.keys(book().m).length === 40 && doc(false, Date.now() + 99).bsKnown(u('n59.test')) && !doc(false, Date.now() + 99).bsKnown(u('n3.test')), Object.keys(book().m).length);
d = doc(false, Date.now() + 99); d.bsRemember(u('n59.test'), false);
check('vergessen gilt sofort und dauerhaft', !d.bsKnown(u('n59.test')) && !doc(false, Date.now() + 99).bsKnown(u('n59.test')));
for (const bad of ['"x"', '{"s":"kurz","m":{}}', '{"s":1}', 'null', '{"s":"' + 'a'.repeat(32) + '","m":{"__proto__":5,"zz":1}}']) { store.saveSites = bad; doc(false).bsRemember(u('neu.test'), true); if (!doc(false).bsKnown(u('neu.test')) || Object.keys(book().m).length !== 1) { check('beschädigter Speicher: ' + bad, false, store.saveSites); } }
check('beschädigter Speicher wird ersetzt, ohne Fehler', doc(false).bsKnown(u('neu.test')));
// Neue Kadri Helper (weitere Anfrageformen): darf einmal versuchen, was die alte nicht bekam; ihre eigene Abweisung gilt für beide
delete store.saveSites; doc(false, 0, 0).bsRemember(u('alt.test'), true);
check('von einer älteren App gemerkt: die ältere fragt nicht mehr, die neue versucht es', doc(false, 0, 0).bsKnown(u('alt.test')) && !doc(false, 0, 1).bsKnown(u('alt.test')));
doc(false, 0, 1).bsRemember(u('alt.test'), true);
check('auch die neue App abgewiesen: gilt für neue, ältere und unbekannte App', doc(false, 0, 1).bsKnown(u('alt.test')) && doc(false, 0, 0).bsKnown(u('alt.test')) && doc(false).bsKnown(u('alt.test')));
check('Stufe 1 abgewiesen: eine App mit der Netzschicht von Android darf es noch einmal versuchen', !doc(false, 0, 2).bsKnown(u('alt.test')));
doc(false, 0, 2).bsRemember(u('alt.test'), true);
check('auch diese abgewiesen: gilt für alle', [0, 1, 2, 9, undefined].every((l) => doc(false, 0, l).bsKnown(u('alt.test'))));
// Endadresse: eigenes Merkmal, unabhängig vom Merkmal „abgewiesen“
check('Endadresse: zunächst unbekannt', !doc(false).bsEndKnown(u('alt.test')));
{ const w1 = writes; doc(false).bsEndRemember(u('alt.test'), false); check('Endadresse: Vergessen ohne Eintrag schreibt nichts', writes === w1); }
doc(false).bsEndRemember(u('weiter.test'), true);
check('Endadresse gemerkt: gilt für die Site, ohne Adresse im Speicher, sperrt die App nicht', doc(false).bsEndKnown('https://cdn2.weiter.test/x.mp4') && !doc(false).bsKnown(u('weiter.test')) && !/weiter|http|GEHEIM/.test(store.saveSites));
{ const w1 = writes, q = doc(true); q.bsEndRemember(u('still.test'), true); check('Endadresse im privaten Fenster: nur für dieses Dokument', q.bsEndKnown(u('still.test')) && writes === w1 && !doc(false).bsEndKnown(u('still.test'))); }
doc(false).bsEndRemember(u('weiter.test'), false);
check('Endadresse vergessen', !doc(false).bsEndKnown(u('weiter.test')) && doc(false).bsKnown(u('alt.test')));
doc(false, 0, 1).bsRemember(u('alt.test'), false);
check('vergessen löscht alle Stufen', !Object.keys(book().m).length && !doc(false, 0, 0).bsKnown(u('alt.test')), store.saveSites);
check('nicht zulässige Adresse wird nie als bekannt geführt', !doc(false).bsKnown('http://cdn.neu.test/a.mp4') && !doc(false).bsKnown('quatsch'));
console.log('ERGEBNIS: ' + ok + ' von ' + n); process.exit(ok === n ? 0 : 1);
