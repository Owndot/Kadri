// Facebook/Instagram: fertige Datei zum laufenden Datenstrom (src/060 playingAsset/assetFiles) – Modell aus dem echten
// Quelltext, ohne Browser. Geprüft wird vor allem, was NICHT angeboten werden darf: Nachbar-Reel, widersprechende Länge,
// Teilspur, veraltete Zuordnung nach einem Quellwechsel, bloße Vermutung.
//   node tests/asset_files_check.js [--mutations]
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
const SRC = (f) => fs.readFileSync(path.join(__dirname, '../src', f), 'utf8');
const cut = (t, a, b) => { const i = t.indexOf(a), j = t.indexOf(b, i); if (i < 0 || j < 0) throw new Error('Grenze: ' + a); return t.slice(i, j); };
const s40 = SRC('040-quellen-netzwerk.js'), s45 = SRC('045-media-source.js'), s50 = SRC('050-quellen-seitendaten.js'), s60 = SRC('060-quellen-zuordnung.js');
const fn = (t, n) => { const m = new RegExp('^  function ' + n + '\\([\\s\\S]*?^  }$', 'm').exec(t); if (!m) throw new Error(n); return m[0]; };
const efg = (d) => Buffer.from(JSON.stringify(d)).toString('base64url');
const file = (a, h, s) => 'https://cdn.fbcdn.net/m367/' + a + h + '.mp4?efg=' + efg(Object.assign({ vencode_tag: 'xpv_progressive.X.C3.' + h + '.progressive_' + h + 'p', xpv_asset_id: a }, s ? { duration_s: s } : {}));
const part = (a) => 'https://cdn.fbcdn.net/m69/' + a + '.mp4?efg=' + efg({ vencode_tag: 'dash_h264_video_720p', xpv_asset_id: a });
function world(text) {
  const W = { af: { asset: '', sure: false, via: '-' }, page: [], scans: 0 };
  const ctx = { URL, atob, JSON, Map, Set, WeakMap, Math, isFinite, String, Number, RegExp, Date, META: true, location: { href: 'https://www.facebook.com/reel/1' },
    SEGMENT_RE: /\.(m4s|ts)(\?|$)/i, SPLIT_CDN_RE: /fbcdn\.net$/i, hostOf: (u) => { try { return new URL(u).hostname; } catch (e) { return ''; } }, encTag: () => '',
    origLen: (o) => o.duration, metaMap: new Map(), hdCache: new Map(), assetFor: () => W.af, scanWholePage: (out) => { W.scans++; W.page.forEach((u) => out.push(ctx.classify(u))); } };
  vm.createContext(ctx);
  vm.runInContext(s45 + '\n' + ['efgInfo', 'isSplitTrack', 'assetOf'].map((n) => fn(s40, n)).join('\n') + '\n' + fn(s60, 'classify') + '\n' +
    s60.match(/^ {2}const byQuality = [^\n]+/m)[0] + '\n' + cut(s50, '  const assetIndex = ', '\n  }\n') + '\n  }\n' +
    cut(text, '  const assetSeen = ', "  let lastVia = ''") + '\nthis.classify = classify; this.T = { playingAsset, assetFiles, assetIndexAdd, assetIndex };', ctx);
  return Object.assign(W, { ctx, T: ctx.T });
}
const el = (o) => Object.assign({ currentSrc: 'blob:https://www.facebook.com/a', duration: 30, srcObject: null, error: null }, o);
const PUF = { asset: 'A1', sure: true, via: 'Puffer (9:1)' }, NET = { asset: 'A1', sure: true, via: 'Netzwerk (ohne Vorladen)' }, UNSURE = { asset: 'A1', sure: false, via: 'Netzwerk (unsicher)' };
function verify(text) {
  const bad = []; let n = 0;
  const ok = (name, c, i) => { n++; if (!c) bad.push(name + ' ' + JSON.stringify(i)); };
  const got = (W, v) => Array.from(W.T.assetFiles(v)).map((x) => x.u);
  let W = world(text), v = el();
  [file('A1', 720, 30), file('A1', 360, 30), file('B2', 720, 30), part('A1')].forEach((u) => W.T.assetIndexAdd(u));
  ok('ohne Zuordnung nichts', got(W, v).length === 0);
  W.af = UNSURE; ok('nur vermutet: nichts', got(W, v).length === 0);
  W.af = PUF; ok('sicher: genau die Dateien dieser Kennung, beste zuerst', JSON.stringify(got(W, v)) === JSON.stringify([file('A1', 720, 30), file('A1', 360, 30)]), got(W, v));
  W.af = UNSURE; ok('einmal sicher erkannt, gleiche Quelle: bleibt', got(W, v).length === 2);
  W.af = { asset: 'B2', sure: false, via: 'x' }; ok('unsichere Nachbarspur ändert nichts', got(W, v)[0] === file('A1', 720, 30));
  W.af = { asset: 'B2', sure: true, via: 'Puffer (9:1)' }; ok('neue sichere Kennung ersetzt die alte', got(W, v)[0] === file('B2', 720, 30) && got(W, v).length === 1);
  W.af = UNSURE; v.currentSrc = 'blob:https://www.facebook.com/b'; ok('neue Quelle im Element: alte Zuordnung gilt nicht', got(W, v).length === 0);
  v = el(); W.af = PUF; got(W, v); W.af = UNSURE; v.duration = 44; ok('andere Länge: alte Zuordnung gilt nicht', got(W, v).length === 0);
  W = world(text); W.T.assetIndexAdd(file('A1', 720)); v = el(); W.af = PUF; got(W, v); W.af = UNSURE; v.duration = 44;
  ok('andere Länge, Datei ohne Längenangabe: ebenso', got(W, v).length === 0);
  W = world(text); W.af = PUF; W.T.assetIndexAdd(file('A1', 720, 95)); ok('Länge widerspricht: nie', got(W, el()).length === 0);
  W = world(text); W.af = PUF; W.T.assetIndexAdd(file('A1', 720)); ok('sicher am Element, Länge unbekannt: angeboten', got(W, el()).length === 1);
  W = world(text); W.af = NET; W.T.assetIndexAdd(file('A1', 720)); ok('nur aus dem Netzverkehr, Länge unbekannt: nichts', got(W, el()).length === 0);
  W.T.assetIndexAdd(file('A1', 720, 30)); ok('nur aus dem Netzverkehr, Länge passt: angeboten', got(W, el()).length === 1);
  W = world(text); W.af = PUF; W.T.assetIndexAdd(part('A1')); ok('Teilspur nie', got(W, el()).length === 0);
  W = world(text); W.af = PUF; W.ctx.metaMap.set('A1', { hd: file('B2', 720, 30), sd: '' }); ok('Beitrag nennt fremde Datei: nie', got(W, el()).length === 0);
  W = world(text); W.af = PUF; W.page = [file('B2', 720, 30), file('A1', 540, 30)]; ok('Suche in der Seite: nur dieselbe Kennung', JSON.stringify(got(W, el())) === JSON.stringify([file('A1', 540, 30)]));
  W = world(text); W.af = PUF; W.ctx.hdCache.set('A1', { found: [{ u: file('A1', 1080, 30) }] }); ok('nachgeladene Datei', got(W, el())[0] === file('A1', 1080, 30));
  for (const o of [{ srcObject: {} }, { error: {} }, { currentSrc: '' }]) ok('kein laufender Datenstrom: nichts', got(W, el(o)).length === 0, o);
  W = world(text); W.T.assetIndexAdd(file('A1', 720, 30)); ok('Datei im Element nennt sich selbst', got(W, el({ currentSrc: file('A1', 360, 30) })).length === 1);
  ok('Teilspur im Element: nichts', got(W, el({ currentSrc: part('A1') })).length === 0);
  W.ctx.META = false; W.af = PUF; ok('andere Webseiten: nie', got(W, el()).length === 0);
  return { bad, n };
}
const r = verify(s60);
r.bad.forEach((b) => console.log('FAIL ' + b));
console.log('asset_files_check: ' + (r.n - r.bad.length) + '/' + r.n);
let fail = r.bad.length;
if (process.argv.includes('--mutations')) {
  const M = [['sicher nicht verlangt', 'if (af.sure && af.asset)', 'if (af.asset)'], ['Quellwechsel ignoriert', 'm.src !== v.currentSrc || ', ''],
    ['Länge der Zuordnung ignoriert', 'Math.abs(m.dur - dur) > 1', 'false'], ['Länge der Datei ignoriert', 'Math.abs(s - p.dur) > Math.max(2, p.dur * 0.02)', 'false'],
    ['schwacher Beleg reicht', 'if (!p.strong && !(s && p.dur)) return;', ''], ['Teilspur erlaubt', "c.kind === 'split' || isSplitTrack(u) || ", ''],
    ['fremde Kennung erlaubt', '(c.asset && c.asset !== p.asset) || ', ''], ['alle Seiten', '!META || ', '']];
  M.forEach(([n, a, b]) => { if (s60.split(a).length !== 2) { console.log('UNGÜLTIG ' + n); fail++; return; }
    let k = 0; try { k = verify(s60.replace(a, b)).bad.length; } catch (e) { k = 1; } if (!k) fail++; console.log((k ? 'ERKANNT ' : 'ÜBERLEBT ') + n); });
}
process.exitCode = fail ? 1 : 0;
