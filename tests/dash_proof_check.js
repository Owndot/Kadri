'use strict';
// Beleg am Videoelement (src/062): Aus Länge, Pufferkanten und beobachteten Abrufen folgt nur dann „passt“, wenn der Puffer
// genau an den Stückgrenzen DIESES Manifests wächst. Geprüft mit den echten Quelltexten (src/062, dfpTimes aus src/039):
//  - Entscheidung (dashProofDecide) mit gemessenen Kanten: richtiges Video, fremde Videos gleicher Länge, anderes Raster
//  - Mitlesen (dashProofSample): nur gewachsene, kurz stabile Kanten derselben Medienepoche
//  - Umfeld (dashProofFor): andere laufende Videos, DRM, unsichere Epoche, kein Manifest
//   node tests/dash_proof_check.js [ROOT]
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
const lib = require('./channel/lib.js');
const ok = (n, v, i) => lib.check(n, !!v, v || i === undefined ? '' : JSON.stringify(i).slice(0, 400));
const src = (f) => fs.readFileSync(path.join(root, 'src', f), 'utf8');

function world() {
  const W = { now: 1e6, ep: { gen: 1, safe: true, at: 1, by: 'loadstart' }, videos: [], timers: [] };
  const ctx = { console, Math, Number, Array, Object, Map, Set, WeakMap, WeakSet, JSON, isFinite, Float64Array,
    dashNow: () => W.now, dashEpochOf: () => W.ep, dashFromOf: () => 10, dashHitAdmit: (h, from, now) => h.s > from && h.s <= h.t && h.t <= now,
    allVideos: () => W.videos, vp: null, dashInfo: W.info = new Map(), setTimeout: (f, ms) => { W.timers.push({ f, ms }); return W.timers.length; } };
  vm.createContext(ctx);
  vm.runInContext(src('062-dash-beleg.js') + '\nglobalThis.P = { dashProofView, dashProofEdges, dashProofDecide, dashProofSample, dashProofFor, DASH_PROOF, vpSet: (x) => { vp = x; } };', ctx);
  W.P = ctx.P; W.ctx = ctx;
  return W;
}
const W0 = world(), decide = W0.P.dashProofDecide;
// Zeiten wie im Manifest: Bild 0..n-1 mit den Enden vEnds, Ton mit aEnds
const track = (kind, ends) => ({ kind, first: 0, count: ends.length, starts: Float64Array.from([0].concat(ends.slice(0, -1))), ends: Float64Array.from(ends) });
const V = [4.046, 8.092, 12.137, 16.183, 20.229, 24.275, 28.32, 32.366, 36.036], A = [4.001, 8.001, 12.001, 16.001, 20.001, 24.001, 28.001, 32.001, 36.001];
const T = { from: 0, duration: 36.036, reps: [track('video', V), track('audio', A)] };
const hits = (rep, n, t0, step) => Array.from({ length: n }, (_, i) => ({ rep, idx: i, s: t0 + i * step - 50, t: t0 + i * step }));
const H = hits(0, 5, 1000, 500).concat(hits(1, 5, 1010, 500));
const edge = (es, t0, step) => es.map((e, i) => ({ e, t: (t0 || 1050) + i * (step || 500) }));
const real = [3.988, 7.988, 11.988, 15.988, 19.988];   // gemessen im Browser: der Bereich endet beim Ton, kurz vor der Grenze
const base = (o) => Object.assign({ edges: edge(real), ranges: [[0, 19.988]], dur: 36.042, times: T, hits: H, others: false, drm: false }, o || {});
const why = (o) => { const r = decide(base(o)); return (r.ok ? 'JA' : 'nein') + '/' + r.reason; };

ok('richtiges Video, gemessene Kanten: passt', why() === 'JA/puffer-passt', decide(base()));
ok('Länge ± 0,5 s: 0,49 s daneben passt, 0,51 s nicht (beide Seiten)', why({ dur: 36.036 + 0.49 }) === 'JA/puffer-passt' && why({ dur: 36.036 - 0.49 }) === 'JA/puffer-passt'
  && why({ dur: 36.036 + 0.51 }) === 'nein/laenge' && why({ dur: 36.036 - 0.51 }) === 'nein/laenge');
ok('Länge unbekannt, unendlich, 0: nein', ['laenge'].every((r) => [NaN, Infinity, 0, undefined].every((d) => why({ dur: d }) === 'nein/' + r)));
ok('fremdes Video gleicher Länge, Stücke zu 5 s: nein (Kanten daneben)', why({ edges: edge([5, 10, 15, 20, 25]) }) === 'nein/puffer', decide(base({ edges: edge([5, 10, 15, 20, 25]) })));
ok('fremdes Video gleicher Länge, Stücke zu 2 s: jede zweite Kante passt zufällig – nein', why({ edges: edge([1.988, 3.988, 5.988, 7.988, 9.988, 11.988], 1050, 400) }) === 'nein/puffer');
ok('fremdes Video gleicher Länge, Raster 4,1 s: nein', why({ edges: edge([4.1, 8.2, 12.3, 16.4, 20.5]) }) === 'nein/puffer');
ok('fremdes Video 3 s länger mit demselben Raster: nein (Länge)', why({ dur: 39.04 }) === 'nein/laenge');
ok('zwei passende Kanten: noch zu wenig, drei genügen', why({ edges: edge(real.slice(0, 2)) }) === 'nein/zu-wenig' && why({ edges: edge(real.slice(0, 3)) }) === 'JA/puffer-passt');
ok('dieselbe Kante mehrfach zählt einmal', why({ edges: edge([3.988, 3.99, 3.987, 7.988, 7.989]) }) === 'nein/zu-wenig');
ok('Kante VOR dem Abruf ihres Stücks (andere Quelle füllt den Puffer): kein Beleg', why({ edges: edge(real, 100, 10) }) === 'nein/puffer');
ok('Kanten auf Stücken, die nie abgerufen wurden: kein Beleg', why({ hits: H.filter((h) => h.idx < 2).concat(hits(0, 5, 1e9, 1).slice(2)) }).startsWith('nein/'));
ok('nur Tonstücke in Folge (gemeinsame Tonspur mehrerer Manifeste): nein', why({ hits: hits(1, 5, 1010, 500) }) === 'nein/zu-wenig');
ok('Bildstücke mit Lücke (nie drei in Folge): nein', why({ hits: H.filter((h) => h.rep === 1 || h.idx % 2 === 0) }) === 'nein/zu-wenig');
ok('eine Kante daneben unter fünf passenden: noch zulässig; zwei: nicht', why({ edges: edge(real).concat([{ e: 13.3, t: 5000 }]) }) === 'JA/puffer-passt'
  && why({ edges: edge(real).concat([{ e: 13.3, t: 5000 }, { e: 17.9, t: 5001 }]) }) === 'nein/puffer');
ok('eine Kante daneben unter vier passenden: nein', why({ edges: edge(real.slice(0, 4)).concat([{ e: 13.3, t: 5000 }]) }) === 'nein/puffer');
ok('passende Kanten nur aus früherem, inzwischen geleertem Puffer: nein', why({ ranges: [[40, 44]] }) === 'nein/zu-wenig' && why({ ranges: [] }) === 'nein/zu-wenig');
ok('stückweise eingebracht, Abruf läuft noch: weder Beleg noch Gegenbeleg', why({ edges: edge(real).concat([1, 2, 3].map((x) => ({ e: 16.5 + x, t: 2990 }))),
  hits: H.map((h) => (h.rep === 0 && h.idx === 4 ? Object.assign({}, h, { s: 2900, t: 3000 }) : h.rep === 1 && h.idx === 4 ? Object.assign({}, h, { s: 2900, t: 3000 }) : h)) }) === 'JA/puffer-passt');
ok('alles geladen, aber zu wenige Kanten gesehen: eigener Grund (Neuladen statt Weiterspielen)', why({ edges: edge([19.988, 35.988]), ranges: [[0, 35.99]] }).startsWith('nein/')
  && why({ edges: edge([3.988, 19.988], 4000), ranges: [[0, 35.99]] }) === 'nein/alles-geladen' && why({ edges: edge([3.988, 19.988], 4000), ranges: [[0, 19.99]] }) === 'nein/zu-wenig');
{
  // Vorgeladene Stücke (Abruf vor der Epoche gesehen): ihre Kanten zählen weder dafür noch dagegen
  const h = [0, 1].flatMap((rep) => hits(rep, 7, 1000 + rep * 10, 500).slice(2)), e = hits(0, 2, 100, 10).concat(hits(1, 2, 105, 10));
  const k = { hits: h, edges: edge(real.concat([23.988, 27.988])), ranges: [[0, 27.988]] };
  const a = decide(base(Object.assign({ early: e }, k))), b = decide(base(k));
  ok('vorgeladene Stücke 1–2: neutral, Beleg aus den übrigen; ohne gesehenen Abruf sind ihre Kanten Gegenbelege', a.ok && a.off === 0 && a.n === 5 && b.off === 2 && !b.ok, { a, b });
  ok('nur vorgeladene Stücke: kein Beleg', why({ hits: [], early: H.map((x) => Object.assign({}, x, { t: 5, s: 1 })) }) === 'nein/zu-wenig');
  const N = { from: 0, duration: 36, reps: [Object.assign(track('video', [4, 8, 12, 16, 20, 24, 28, 32, 36]), { nominal: true }), Object.assign(track('audio', [4, 8, 12, 16, 20, 24, 28, 32, 36]), { nominal: true })] };
  const real2 = [3.925, 7.936, 11.925, 15.936, 19.947];
  ok('feste Stückdauer ohne Zeitleiste: Schnitte dürfen 0,15 s abweichen (gemessen 0,075) – mit Zeitleiste nicht', why({ times: N, dur: 36, edges: edge(real2) }) === 'JA/puffer-passt'
    && why({ times: Object.assign({}, N, { reps: N.reps.map((r) => Object.assign({}, r, { nominal: false })) }), dur: 36, edges: edge(real2.map((x) => x - 0.01)) }) === 'nein/puffer');
  ok('… 0,2 s daneben: nein', why({ times: N, dur: 36, edges: edge([3.8, 7.8, 11.8, 15.8]) }) === 'nein/puffer');
}
ok('letztes Stück: Ende darf am Ton etwas abweichen (0,25 s), mittlere nicht', (() => {
  const h = hits(0, 9, 1000, 500).concat(hits(1, 9, 1010, 500)), es = [3.988, 7.988, 11.988, 15.988, 19.988, 23.988, 27.988, 31.988];
  const all = (last) => decide(base({ hits: h, edges: edge(es.concat([last])), ranges: [[0, last]] }));
  return all(36.2).ok && all(36.2).off === 0 && decide(base({ hits: h, edges: edge(es.slice(0, 7).concat([32.2])), ranges: [[0, 32.2]] })).off === 1;
})());
ok('anderes laufendes Video: nein', why({ others: true }) === 'nein/mehrere-videos');
ok('DRM am Element: nein, auch wenn alles andere passt', why({ drm: true }) === 'nein/drm');
ok('ohne Zeiten des Manifests: nein', why({ times: null }) === 'nein/zeiten' && why({ times: { duration: 36.036, from: 0 } }) === 'nein/zeiten');
ok('ausgeschlossene Darstellung (null) und fremde Nummern: zählen nicht, kein Fehler', why({ times: Object.assign({}, T, { reps: [null, T.reps[1]] }) }) === 'nein/zu-wenig'
  && why({ hits: H.map((h) => Object.assign({}, h, { idx: h.idx + 100 })) }) === 'nein/zu-wenig');
ok('keine Kanten/keine Abrufe: nein', why({ edges: [] }) === 'nein/zu-wenig' && why({ hits: [] }) === 'nein/zu-wenig' && why({ hits: undefined, edges: undefined }) === 'nein/zu-wenig');

// ---------- Mitlesen am Element ----------
const video = (o) => Object.assign({ currentSrc: 'blob:x', srcObject: null, ls: [], r: [], duration: 36.042, mediaKeys: null, paused: false,
  addEventListener(t) { this.ls.push(t); }, get buffered() { const r = this.r; return { length: r.length, start: (i) => r[i][0], end: (i) => r[i][1] }; } }, o || {});
const run = (W, v, steps) => { let r = null; steps.forEach(([dt, ranges]) => { W.now += dt; v.r = ranges; r = W.P.dashProofSample(v); }); return r ? r.edges.map((x) => x.e) : null; };
{
  const W = world(), v = video();
  ok('gewachsen und stehen geblieben: Kante; Durchgang ohne Halt: keine', JSON.stringify(run(W, v, [[0, []], [100, [[0, 2]]], [50, [[0, 4]]], [250, [[0, 4]]], [50, [[0, 6]]], [50, [[0, 8]]], [250, [[0, 8]]]])) === '[4,8]');
  ok('dieselbe Kante beim nächsten Blick nicht noch einmal', JSON.stringify(run(W, v, [[500, [[0, 8]]], [500, [[0, 8]]]])) === '[4,8]');
  ok('gekürzter Bereich (vorne oder hinten entfernt): keine Kante', JSON.stringify(run(W, v, [[500, [[2, 8]]], [500, [[2, 7]]], [500, [[2, 7]]]])) === '[4,8]');
  ok('neuer Bereich nach einem Sprung zählt', JSON.stringify(run(W, v, [[50, [[2, 7], [20, 24]]], [300, [[2, 7], [20, 24]]]])) === '[4,8,24]');
  W.ep = { gen: 2, safe: true };
  ok('neue Medienepoche: alles vergessen', JSON.stringify(run(W, v, [[50, [[0, 4]]]])) === '[]');
  W.ep = { gen: 3, safe: false };
  ok('unsichere Epoche: kein Mitlesen', run(W, v, [[50, [[0, 4]]]]) === null);
  W.ep = { gen: 4, safe: true };
  ok('gewöhnliche Datei (kein Blob, kein srcObject): kein Mitlesen', run(W, video({ currentSrc: 'https://x/a.mp4' }), [[50, [[0, 4]]]]) === null);
  ok('ohne DASH-Manifest der Seite: kein häufigeres Ablesen', W.timers.length === 0);
  {
    const F = world(), w = video({ isConnected: true });
    F.info.set('m', {});
    const step = (dt, r) => { F.now += dt; w.r = r; const t = F.timers.shift(); if (t) t.f(); return F.P.dashProofSample(w); };
    F.P.dashProofSample(w);
    ok('mit Manifest: alle 25 ms, immer nur ein Zeitgeber', F.timers.length === 1 && F.timers[0].ms === 25 && (F.P.dashProofSample(w), F.timers.length === 1));
    for (let i = 1; i <= 5; i++) { step(25, [[0, i * 4]]); step(25, [[0, i * 4]]); }
    ok('… fünf Stücke in 0,25 s: alle fünf Kanten gesehen', JSON.stringify(step(1, [[0, 20]]).edges.map((x) => x.e)) === '[4,8,12,16,20]');
    F.now += 61000; F.timers = []; F.timers.length = 0;
    const late = world(), z = video({ isConnected: true }); late.info.set('m', {});
    for (let i = 0; i < 3000; i++) { late.now += 25; const t = late.timers.shift(); if (t) t.f(); else if (i === 0) late.P.dashProofSample(z); }
    ok('… endet nach einer Minute', late.timers.length === 0);
    const enough = world(), y = video({ isConnected: true }); enough.info.set('m', {}); enough.P.dashProofSample(y);
    for (let i = 1; i < 80; i++) { enough.now += 25; y.r = [[0, Math.ceil(i / 2)]]; const t = enough.timers.shift(); if (t) t.f(); }
    ok('… und sobald genug Kanten da sind', enough.timers.length === 0 && enough.P.dashProofSample(y).edges.length >= 24);
    const gone = world(), x = video({ isConnected: false }); gone.info.set('m', {}); gone.P.dashProofSample(x); gone.timers.shift().f();
    ok('… und sobald das Video weg ist', gone.timers.length === 0);
  }
  const many = []; for (let i = 1; i <= 400; i++) many.push([10, [[0, i]]], [200, [[0, i]]]);
  ok('Speicher begrenzt (160 Kanten)', run(W, video(), many).length === 160);
}
// ---------- Umfeld ----------
{
  const W = world(), v = video(), info = { dashTimes: T, dash: { type: 'static' }, dashHits: hits(0, 5, 1000, 500).concat(hits(1, 5, 1010, 500)) };
  W.now = 900; W.videos = [v];
  W.P.dashProofFor(v, info);
  real.forEach((e, i) => { W.now = 1050 + i * 500; v.r = [[0, e]]; W.P.dashProofSample(v); W.now += 250; W.P.dashProofSample(v); });
  const q = (i, vv) => W.P.dashProofFor(vv || v, i || info).reason;
  ok('Ganzer Weg: fünf Stücke geladen, Puffer folgt – passt', q() === 'puffer-passt', W.P.dashProofFor(v, info));
  ok('… hört selbst auf Pufferereignisse, jedes nur einmal', v.ls.includes('progress') && v.ls.includes('timeupdate') && new Set(v.ls).size === v.ls.length);
  const o = video(); W.videos = [v, o];
  ok('zweites laufendes Video der Seite: nein; angehalten oder beendet: ja', q() === 'mehrere-videos' && (o.paused = true, q() === 'puffer-passt') && (o.paused = false, o.ended = true, q() === 'puffer-passt'));
  o.ended = false; W.P.vpSet({ vid: o });
  ok('Kadris eigenes Video zählt nicht als zweites', q() === 'puffer-passt');
  W.videos = [v]; W.P.vpSet(null);
  v.mediaKeys = {}; ok('mediaKeys am Element: nein', q() === 'drm'); v.mediaKeys = null;
  ok('Live-Manifest oder ohne Zeiten: nein', q(Object.assign({}, info, { dash: { type: 'dynamic' } })) === 'unbekannt' && q(Object.assign({}, info, { dashTimes: null })) === 'unbekannt' && q({}) === 'unbekannt');
  ok('Abrufe außerhalb der Epoche zählen nicht', q(Object.assign({}, info, { dashHits: info.dashHits.map((h) => Object.assign({}, h, { s: 5 })) })) === 'zu-wenig');
  W.ep = { gen: 2, safe: true };
  ok('Quellenwechsel am selben Element: Beleg sofort weg', q() === 'zu-wenig');
  W.ep = { gen: 2, safe: false };
  ok('unsichere Epoche: nein', q() === 'unbekannt');
  ok('wirft das Element, dann nein statt Fehler', W.P.dashProofFor({ get currentSrc() { throw new Error('x'); }, addEventListener() {} }, info).ok === false && W.P.dashProofFor(null, info).ok === false);
}
// ---------- Nur Anzeige in der Diagnose: Länge und Kanten ohne Abrufe ----------
{
  const W = world(), v = video(), info = { dashTimes: T, dash: { type: 'static' }, dashHits: [] };
  W.now = 900; W.videos = [v]; const none = W.P.dashProofView(v, info);
  W.P.dashProofSample(v); real.concat([22.3]).forEach((e, i) => { W.now = 1050 + i * 500; v.r = [[0, e]]; W.P.dashProofSample(v); W.now += 250; W.P.dashProofSample(v); });
  const x = W.P.dashProofView(v, info);
  ok('Anzeige: zählt Kanten auf Bild- und Tonstück-Enden und nennt den Zufallsanteil, nur Zahlen', none === null && x && x.edges === 6 && x.audio === 5 && x.video < 5 && x.chance > 0 && x.chance < 15 && Object.values(x).every((y) => typeof y === 'number'), x);
  ok('… daraus folgt nie ein Beleg: ohne wiedererkannte Abrufe bleibt es bei nein', W.P.dashProofFor(v, info).ok === false && W.P.dashProofFor(v, info).reason === 'zu-wenig');
  const users = fs.readdirSync(path.join(root, 'src')).filter((f) => f.endsWith('.js') && src(f).includes('dashProofView('));
  ok('… und nur die Diagnose ruft sie auf', users.filter((f) => f !== '062-dash-beleg.js').join() === '280-diagnose.js' && src('062-dash-beleg.js').split('dashProofView(').length === 2, users);
}
// ---------- Länge und Kanten ohne wiedererkannte Abrufe (nur zusammen mit dem Bildvergleich, src/129) ----------
{
  const see = (es, o) => { const W = world(), v = video(o), info = { dashTimes: (o && o.T) || T, dash: { type: 'static' }, dashHits: [] }; W.now = 900; W.videos = [v]; W.P.dashProofSample(v);
    es.forEach((e, i) => { W.now = 1050 + i * 500; v.r = Array.isArray(e) ? e : [[0, e]]; W.P.dashProofSample(v); W.now += 250; W.P.dashProofSample(v); });
    const r = W.P.dashProofEdges(v, info); return (r.ok ? 'JA/' : 'nein/') + r.reason; };
  ok('Länge und Kanten allein: drei Kanten passen, zwei sind zu wenig', see(real.slice(0, 3)) === 'JA/puffer-passt' && see(real.slice(0, 2)) === 'nein/zu-wenig', [see(real.slice(0, 3)), see(real.slice(0, 2))]);
  ok('… eine von sechs daneben noch zulässig, zwei nicht', see(real.concat([22.3])) === 'JA/puffer-passt' && see(real.concat([22.3, 25.9])) === 'nein/puffer', [see(real.concat([22.3])), see(real.concat([22.3, 25.9]))]);
  ok('… Länge 0,51 s daneben: nein', see(real, { duration: 36.036 + 0.51 }) === 'nein/laenge' && see(real, { duration: 36.036 + 0.49 }) === 'JA/puffer-passt');
  const F = Array.from({ length: 90 }, (_, i) => (i + 1) * 0.4), dense = { from: 0, duration: 36, reps: [track('video', F), track('audio', F)] };
  ok('… sehr feines Raster (0,4 s): drei Treffer könnten Zufall sein – nein, viele genügen', see([4, 8, 12], { duration: 36, T: dense }) === 'nein/raster' && see([4, 8, 12, 16, 20, 24, 28, 32], { duration: 36, T: dense }) === 'JA/puffer-passt',
    [see([4, 8, 12], { duration: 36, T: dense }), see([4, 8, 12, 16, 20, 24, 28, 32], { duration: 36, T: dense })]);
  ok('… alles schon geladen, zu wenige Kanten gesehen: eigener Grund', see([3.988, 35.99]) === 'nein/alles-geladen', see([3.988, 35.99]));
  const users = fs.readdirSync(path.join(root, 'src')).filter((f) => f.endsWith('.js') && src(f).includes('dashProofEdges('));
  ok('… und nur der Bildvergleich benutzt sie', users.sort().join() === '062-dash-beleg.js,129-dash-bildvergleich.js', users);
}
// ---------- Vermerk im Quellenbestand (src/065) ----------
{
  const s = src('065-media-registry.js'), i = s.indexOf('  function dashObserveFor(v, ctx) {'), body = s.slice(i, s.indexOf('\n  }\n', i) + 4);
  const put = (proof, state) => { const L = []; const c = vm.createContext({ URL, sources: [], PLAYLIST_RE: /\.mpd/, dashUrlKey: (u) => u, mediaPut: (...a) => L.push(a[5]),
    dashBindingFor: () => ({ list: [{ key: 'k', p: { u: 'https://a.test/x.mpd' } }], res: { k: { state: state || 'bound', proof } } }) }); vm.runInContext(body + '; dashObserveFor({}, {});', c); return JSON.stringify(L); };
  ok('Vermerk „element-buffer“ nur mit gültigem Beleg, ohne Bindung gar kein Eintrag', put({ ok: true }) === '[["dash-segments","element-buffer"]]' && put({ ok: false }) === '[["dash-segments"]]' && put(null) === '[["dash-segments"]]'
    && put({ ok: true }, 'ambiguous') === '[]', [put({ ok: true }), put({ ok: false }), put({ ok: true }, 'ambiguous')]);
}
lib.summary('dash-proof');
