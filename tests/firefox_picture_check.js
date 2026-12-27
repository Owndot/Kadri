'use strict';
// Firefox auf dem Handy (src/061 Bildtest, src/129 dashPicProof): echter Produktcode in Node.
//  - Bildtest: Nur ein nachweislich vorhandenes Bild schaltet frei. Leer, schwarz, gesperrt, verrauscht und kopiergeschützt: nie.
//  - DASH-Vorschau dort: genau der Beleg des Downloads für unveränderte Adressen – fehlt oder kippt ein Teil davon, kein Bild.
//   node tests/firefox_picture_check.js [ROOT]
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.resolve(process.argv[2] || path.join(__dirname, '..')), src = (f) => fs.readFileSync(path.join(ROOT, 'src', f), 'utf8') + '\n';
const S061 = src('061-firefox-bildtest.js'), S129 = src('129-dash-bildvergleich.js');

// c2d/cgl: was beim Kopieren ankommt: 'bild' | 'leer' | 'schwarz' | 'fehler' | 'gesperrt' (und bei WebGL 'fehlt')
function world(s061, s129, o) {
  const W = Object.assign({ mobile: true, c2d: 'bild', cgl: 'bild', noise: false, now: 1e5, log: [], bind: null, others: false, cands: null, timers: 0 }, o);
  const px = (k) => ({ bild: [90, 120, 60, 255], leer: [0, 0, 0, 0], schwarz: [2, 3, 2, 255] })[k];
  const copy = (kind, tainted) => { if (kind === 'fehler') throw new Error('x'); if (kind === 'gesperrt') { tainted(); return 'bild'; } return kind; };
  const canvas = () => { const c = { width: 0, height: 0, now: 'leer', taint: false };
    c.getContext = (k) => { if (k === 'webgl') { W.log.push('webgl'); if (W.cgl === 'fehlt') return null;
      return new Proxy({}, { get: (t, n) => (n === 'isContextLost' ? () => false : n === 'getProgramParameter' ? () => true : n === 'texImage2D' ? () => { if (W.cgl === 'gesperrt') throw Object.assign(new Error('x'), { name: 'SecurityError' }); if (W.cgl === 'fehler') throw new Error('x'); c.now = W.cgl; } : n === 'getExtension' ? () => ({ loseContext: () => { W.log.push('frei'); } }) : /^[A-Z_0-9]+$/.test(String(n)) ? 1 : () => ({})) }); }
      return { clearRect() { c.now = 'leer'; }, drawImage(s) { if (s.tagName === 'VIDEO') W.log.push('2d'); c.now = s.tagName === 'VIDEO' ? copy(W.c2d, () => { c.taint = true; }) : s.now; },
        getImageData(x, y, w, h) { if (c.taint) throw Object.assign(new Error('x'), { name: 'SecurityError' }); const d = new Uint8ClampedArray(w * h * 4), p = px(c.now); for (let i = 0; i < d.length; i += 4) d.set(p, i); if (W.noise && c.now === 'leer') { d[4] = 77; d[7] = 255; } return { data: d }; } }; };
    return c; };
  const ctx = { console, Math, Number, Array, Object, Map, Set, WeakMap, WeakSet, JSON, Float32Array, Float64Array, Uint8Array, Promise, isFinite, FF_MOBILE: W.mobile, performance: { now: () => W.now }, setTimeout: (f) => { W.end = f; return ++W.timers; }, clearTimeout() {}, document: { createElement: canvas },
    HlsPeek: class {}, dashBindingFor: () => W.bind, dashProofOthers: () => W.others };
  vm.createContext(ctx);
  vm.runInContext(s061 + s129 + '\nglobalThis.P = { ffPicSay, ffPicHow, ffPicWhy, vidDraw, dashPicProof, set: (f) => { dashPicCands = f; } };', ctx);
  W.P = ctx.P; W.P.set(() => W.cands || []);
  return W;
}
const video = (o) => Object.assign({ tagName: 'VIDEO', currentSrc: 'blob:1', videoWidth: 640, videoHeight: 360, readyState: 4, seeking: false, mediaKeys: null }, o);

function run(s061, s129) {
  const out = [], ok = (n, v, i) => out.push([n, !!v, i]), W = (o) => world(s061, s129, o), how = (o, v, must) => W(o).P.ffPicHow(v || video(), must);
  // ---------- Bildtest ----------
  const P = W().P, dots = (...L) => Uint8ClampedArray.from(L.flat());
  ok('Bildpunkte: Farbe → Bild, deckend schwarz → unklar, durchsichtig → leer', P.ffPicSay(dots([0, 0, 0, 255], [0, 40, 0, 255])) === 1 && P.ffPicSay(dots([0, 0, 0, 255], [9, 9, 9, 255])) === -1 && P.ffPicSay(dots([0, 0, 0, 0], [0, 0, 0, 0])) === 0);
  ok('… Farbe ohne Deckung (Rest eines leeren Bildes) zählt nicht', P.ffPicSay(dots([200, 200, 200, 10])) === 0);
  { const w = W(); ok('direkt kopierbar: gewöhnlicher Weg, kein WebGL', w.P.ffPicHow(video()) === '2d' && !w.log.includes('webgl')); }
  ok('direkt leer, WebGL gibt ein Bild: dieser Weg', how({ c2d: 'leer' }) === 'gl');
  ok('direkt schwarz, WebGL gibt ein Bild: dieser Weg', how({ c2d: 'schwarz' }) === 'gl');
  ok('direkt Fehler, WebGL gibt ein Bild: dieser Weg', how({ c2d: 'fehler' }) === 'gl');
  ok('beides leer: nein', how({ c2d: 'leer', cgl: 'leer' }) === '' && how({ c2d: 'leer', cgl: 'fehlt' }) === '' && how({ c2d: 'leer', cgl: 'fehler' }) === '');
  ok('beides schwarz: noch keine Aussage', how({ c2d: 'schwarz', cgl: 'schwarz' }) === '');
  { const w = W({ c2d: 'gesperrt' }), v = video(); ok('fremdes Video ohne Freigabe: gesperrt, kein zweiter Weg, keine Wiederholung', w.P.ffPicHow(v) === '' && !w.log.includes('webgl') && (w.now += 1e6, w.P.ffPicHow(v, true) === '') && w.log.length === 1 && /gesperrt/.test(w.P.ffPicWhy(v)), w.log);
    w.c2d = 'bild'; ok('… ein anderes Video wird davon nicht berührt', w.P.ffPicHow(video()) === '2d'); }
  ok('Browser verrauscht leere Flächen: kein Bild vortäuschen lassen', how({ c2d: 'leer', cgl: 'leer', noise: true }) === '');
  { const w = W(); ok('kopiergeschützt oder noch kein Bild: nicht einmal versuchen', [{ mediaKeys: {} }, { readyState: 1 }, { seeking: true }, { videoWidth: 0 }].every((o) => w.P.ffPicHow(video(o), true) === '') && !w.log.length, w.log); }
  { const w = W({ c2d: 'leer', cgl: 'leer' }), v = video(); for (let i = 0; i < 40; i++) { w.P.ffPicHow(v); w.now += 1000; } const n = w.log.filter((x) => x === '2d').length;
    ok('leer: höchstens fünf Versuche im Abstand', n === 5, n); w.c2d = 'bild'; ok('… auf Verlangen (Standbild) sofort noch einmal', w.P.ffPicHow(v) === '' && w.P.ffPicHow(v, true) === '2d'); }
  { const w = W({ c2d: 'schwarz', cgl: 'schwarz' }), v = video(); for (let i = 0; i < 40; i++) { w.P.ffPicHow(v); w.now += 1000; } w.c2d = 'bild'; ok('schwarzer Vorspann: später doch erkannt', w.P.ffPicHow(v) === '2d'); }
  { const w = W(), v = video(); w.P.ffPicHow(v); w.c2d = w.cgl = 'leer'; const same = w.P.ffPicHow(v); v.currentSrc = 'blob:2'; const other = w.P.ffPicHow(v); w.c2d = 'bild'; w.now += 1e5; const size = (w.P.ffPicHow(v), w.c2d = 'leer', v.videoHeight = 720, w.P.ffPicHow(v)); ok('gilt genau für diese Quelle in dieser Größe', same === '2d' && other === '' && size === '', [same, other, size]); }
  { const say = [{}, { c2d: 'leer' }, { c2d: 'leer', cgl: 'leer' }, { c2d: 'schwarz', cgl: 'schwarz' }, { c2d: 'gesperrt' }].map((o) => { const w = W(o), v = video(); w.P.ffPicHow(v); return w.P.ffPicWhy(v); });
    ok('Diagnose: nur feste Texte, keine Adresse', say.join() === 'ja (direkt),ja (WebGL),nein (leer),nein (schwarz),nein (gesperrt)' && W().P.ffPicWhy(null) === 'noch nicht geprüft', say); }
  { const w = W({ mobile: false, c2d: 'leer' }); ok('andere Browser: kein Test, wie bisher', w.P.ffPicHow(video()) === '2d' && !w.log.length); }
  { const w = W({ c2d: 'leer' }), v = video(); w.P.ffPicHow(v); const seen = []; w.P.vidDraw({ drawImage: (s) => seen.push(s.tagName || 'fläche') }, v, 0, 0, 64, 36); w.end(); ok('Zeichnen nimmt den erkannten Weg, danach wird die Grafik freigegeben', seen.join() === 'fläche' && w.log.includes('frei'), [seen, w.log]);
    w.cgl = 'fehler'; let e = ''; try { w.P.vidDraw({ drawImage: () => {} }, v, 0, 0, 64, 36); } catch (x) { e = x.message; } ok('… kommt dann doch nichts, gibt es kein Bild statt eines falschen', e === 'kein Bild', e); }
  // ---------- DASH-Vorschau mit dem Beleg des Downloads ----------
  const info = {}, other = {}, good = () => ({ state: 'bound', reason: 'segmente', alt: 'b1', proof: { ok: true, reason: 'puffer-passt' } }), miss = (o) => Object.assign(good(), o);
  const proof = (r, more, had, v) => { const w = W(Object.assign({ cands: [info], bind: { list: [{ key: 'k', p: info }, { key: 'x', p: other }], res: { k: r, x: { state: 'open', reason: 'keine-treffer' } } } }, more)); return w.P.dashPicProof(v || video(), info, had); };
  const yes = proof(good()); ok('Adressen, Folge, Länge und Stückgrenzen belegt: ja, mit genau diesem Server', yes.ok === true && yes.alt === 'b1' && yes.proof === true, yes);
  for (const [n, r] of [['nicht gebunden (Adressen)', { state: 'open', reason: 'keine-treffer' }], ['zu wenig Stücke in Folge', { state: 'open', reason: 'zu-wenig-folge' }], ['Konkurrenz', { state: 'open', reason: 'konkurrenz' }], ['Länge', { proof: { ok: false, reason: 'laenge' } }], ['Stückgrenzen', { proof: { ok: false, reason: 'puffer' } }], ['zu wenige Grenzen', { proof: { ok: false, reason: 'zu-wenig' } }], ['kein Pufferbeleg', { proof: undefined }], ['nur durch Bildvergleich gebunden (eigener Weg)', { reason: 'bildvergleich' }]])
    ok('fehlt: ' + n + ' → nein', !proof(miss(r)).ok, proof(miss(r)));
  ok('Länge passt nicht zum Video (kein Kandidat): nein', !proof(good(), { cands: [other] }).ok); ok('kopiergeschützt: nein', !proof(good(), {}, null, video({ mediaKeys: {} })).ok);
  ok('Auskunft bricht ab: nein', !proof(good(), { bind: null }).ok);
  const had = { ok: true, alt: 'b1' }, soft = { proof: { ok: false, reason: 'zu-wenig' } };
  ok('schon belegt, nach einem Sprung nur kurz ohne Kante: bleibt, mit demselben Server', proof(miss(Object.assign({ alt: 'b2' }, soft)), {}, had).alt === 'b1' && proof(miss({ state: 'open', reason: 'nicht-aktiv', proof: { ok: false, reason: 'zu-wenig' } }), {}, had).ok);
  for (const [n, r, more] of [['Konkurrenz', { state: 'open', reason: 'konkurrenz' }], ['Länge', { proof: { ok: false, reason: 'laenge' } }], ['Kanten daneben', { proof: { ok: false, reason: 'puffer' } }], ['DRM', { proof: { ok: false, reason: 'drm' } }], ['zweites Video', soft, { others: true }]]) ok('schon belegt, dann ' + n + ': nein', !proof(miss(r), more, had).ok, proof(miss(r), more, had));
  return out;
}
const MUT = [
  [0, 'Bildtest immer ja', "if (!FF_MOBILE) return '2d';", "return '2d';"],
  [0, 'Bildtest fehlt in anderen Browsern nicht', "if (!FF_MOBILE) return '2d';", ''],
  [0, 'schwarz gilt als Bild', 'if (a === 1) {', 'if (a) {'],
  [0, 'leer gilt als Bild (WebGL)', 'if (b === 1) {', 'if (b !== 5) {'],
  [0, 'Gegenprobe', 'if (ffPicSay(read()) !== 0) return 0;', ''],
  [0, 'Deckung', 'if (d[i + 3] < 200) continue;', ''],
  [0, 'Kopierschutz', "v.tagName !== 'VIDEO' || v.mediaKeys", "v.tagName !== 'VIDEO'"],
  [0, 'gesperrt', "if (e && e.name === 'SecurityError') {", 'if (false) {'],
  [0, 'Quelle und Größe', '!r || r.key !== key', '!r'],
  [0, 'Obergrenze der Versuche', 'r.n >= FF_PIC.TRIES || ', ''],
  [0, 'WebGL ohne Ergebnis', "if (!c) throw new Error('kein Bild');", 'if (!c) return;'],
  [1, 'Bindung an die Adressen', "if (r.state === 'bound' && p.ok === true)", 'if (p.ok === true)'],
  [1, 'Länge und Stückgrenzen', "if (r.state === 'bound' && p.ok === true)", "if (r.state === 'bound')"],
  [1, 'Kandidat', 'v.mediaKeys || !dashPicCands(v, true).includes(info)', 'v.mediaKeys'],
  [1, 'Bildvergleich zählt hier nicht', "if (!r || r.reason === 'bildvergleich') return no;", 'if (!r) return no;'],
  [1, 'Kopierschutz (Vorschau)', 'if (!v || v.mediaKeys || !dashPicCands(v, true).includes(info)) return no;', 'if (!v || !dashPicCands(v, true).includes(info)) return no;'],
  [1, 'Gegenbeleg nach dem Beleg', '(p.ok || DASH_PIC_SOFT.includes(p.reason)) && ', ''],
  [1, 'Konkurrenz nach dem Beleg', 'had && calm && ', 'had && '],
  [1, 'zweites Video nach dem Beleg', '&& !dashProofOthers(v) ? { ok: true', '? { ok: true'],
];
let bad = 0;
const L = run(S061, S129);
L.forEach(([n, v, i]) => { console.log((v ? 'ok   ' : 'ROT  ') + n + (v || i === undefined ? '' : ' → ' + JSON.stringify(i).slice(0, 400))); if (!v) bad++; });
if (!bad && process.env.MUT !== '0') for (const [f, n, a, b] of MUT) {
  const S = [S061, S129];
  if (S[f].split(a).length !== 2) { console.log('ROT  Rückbau „' + n + '“: Stelle nicht (genau einmal) gefunden'); bad++; continue; }
  S[f] = S[f].replace(a, () => b);
  let hit = ''; try { hit = (run(...S).find((x) => !x[1]) || [''])[0]; } catch (e) { hit = 'Abbruch ' + String(e.message).slice(0, 60); }
  console.log((hit ? 'ok   ' : 'ROT  ') + 'Rückbau „' + n + '“ fällt auf' + (hit ? ' (' + hit.slice(0, 80) + ')' : '')); if (!hit) bad++;
}
console.log(bad ? bad + ' ROT' : 'ALLE GRÜN (' + L.length + ' Prüfungen, ' + MUT.length + ' Rückbauten)');
process.exit(bad ? 1 : 0);
