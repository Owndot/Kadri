'use strict';
// Bildvergleich (src/129): Belegt er dasselbe Video und nur dasselbe? Echter Produktcode mit wirklich kodierten Filmen:
//  - Entscheidung (dashPicDecide): dasselbe Video in viel schlechterer Qualität gegen andere Videos, auch mit gleichem Studio,
//    gleichem Vorspann, stehendem oder schwarzem Bild
//  - Adressen (dashPicFrags): nur, was das Manifest nennt und Kadri umgekehrt als genau dieses Stück erkennt
//  - Umfeld (dashPicFor): Länge, Pufferkanten, zweites Video, zweites Manifest, DRM, neue Medienepoche
//  - Ablauf (dashPicRun): liest wenige Stücke, nie bei unzulässiger Adresse, endet bei Ablehnung; mehrere Läufe setzen fort
//  - Mehrere Server im Manifest: immer genau einer verglichen, Belege nie gemischt, das Ergebnis nennt ihn
//   node tests/dash_pictures_check.js [ROOT]
const fs = require('fs'), os = require('os'), path = require('path'), vm = require('vm'), cp = require('child_process');
const ROOT = path.resolve(process.argv[2] || path.join(__dirname, '..')), T = fs.mkdtempSync(path.join(os.tmpdir(), 'kadri-pics-'));
const ff = (...a) => { const r = cp.spawnSync('ffmpeg', ['-nostdin', '-v', 'error', '-y', ...a], { maxBuffer: 1 << 28 }); if (r.status) throw new Error(String(r.stderr)); return r.stdout; };
const src = (f) => fs.readFileSync(path.join(ROOT, 'src', f), 'utf8') + '\n';
const S129 = src('129-dash-bildvergleich.js'), S062 = src('062-dash-beleg.js'), S061 = src('061-firefox-bildtest.js');
const D = 40, N = 64 * 36;
// Filme (40 s, 320x180): zwei bewegte, Testbild, Studio 1/2 (gleiche Kulisse, andere Person; k: kleine Person), stehendes Bild
const fa = (...a) => new Promise((res, rej) => { const p = cp.spawn('ffmpeg', ['-nostdin', '-v', 'error', '-y', '-threads', '1', ...a], { stdio: ['ignore', 'pipe', 'pipe'] }), L = [], E = []; p.stdout.on('data', (x) => L.push(x)); p.stderr.on('data', (x) => E.push(x)); p.on('close', (c) => (c ? rej(new Error(String(Buffer.concat(E)))) : res(Buffer.concat(L)))); });
const HQ = {}, LQ = {};
async function films() {
  const kul = 'gradients=s=320x180:r=25:d=1:c0=0x203050:c1=0xb0a080:x0=0:y0=0:x1=320:y1=180:speed=0.00001:seed=3,drawgrid=w=40:h=30:t=2:c=0x8090a0';
  ff('-f', 'lavfi', '-i', kul, '-frames:v', '1', T + '/kulisse.png');
  ff('-f', 'lavfi', '-i', "color=c=black:s=130x150:d=1,format=rgba,geq=r='if(lt(hypot(X-65,Y-50),36),215+20*sin(X/5),70)':g='if(lt(hypot(X-65,Y-50),36),180,60)':b='if(lt(hypot(X-65,Y-50),36),160,90)':a='if(lt(hypot(X-65,Y-50),36),255,if(lt(hypot((X-65)/1.4,Y-150),46),255,0))'", '-frames:v', '1', T + '/person.png');
  ff('-i', T + '/person.png', '-vf', 'scale=62:72', T + '/klein.png');
  const st = (x, y, p) => ['-loop', '1', '-framerate', '25', '-i', T + '/kulisse.png', '-loop', '1', '-framerate', '25', '-i', T + '/' + (p || 'person') + '.png', '-filter_complex', "[0][1]overlay=x='95+" + x + "':y='30+" + y + "'"];
  const mb = (x, y, z) => ['-f', 'lavfi', '-i', 'mandelbrot=s=320x180:r=25:maxiter=300:start_scale=3:end_scale=' + z + ':start_x=' + x + ':start_y=' + y + ':end_pts=1000'];
  const SRC = { a: mb(-0.743643887037158704752191506114774, -0.131825904205311970493132056385139, 0.05), b: mb(-0.2, -0.8, 0.05), t: ['-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25'],
    s1: st('30*sin(t*0.9)', '7*sin(t*2.3)'), s2: st('28*sin(t*0.7+2)', '8*cos(t*1.9)'),
    k1: st('30+70*sin(t*0.9)', '70+7*sin(t*2.3)', 'klein'), k2: st('30+65*sin(t*0.7+2)', '70+8*cos(t*1.9)', 'klein'), still: ['-loop', '1', '-framerate', '25', '-i', T + '/kulisse.png'] };
  await Promise.all(Object.keys(SRC).map(async (k) => {
    await fa(...SRC[k], '-t', String(D), '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '16', T + '/' + k + '-hq.mp4');
    await fa('-i', T + '/' + k + '-hq.mp4', '-vf', 'scale=256:144', '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '60k', '-maxrate', '90k', '-bufsize', '120k', T + '/' + k + '-lq.webm');
    for (const [M, f] of [[HQ, '-hq.mp4'], [LQ, '-lq.webm']]) { const b = await fa('-i', T + '/' + k + f, '-vf', 'scale=64:36:flags=area,format=gray', '-f', 'rawvideo', '-'); M[k] = (t) => { const i = Math.min(Math.round(t * 25), D * 25 - 1); return new Uint8Array(b.subarray(i * N, (i + 1) * N)); }; }
  }));
}

function world(code) {
  const W = { now: 1000, ep: { gen: 1, safe: true, at: 1, by: 'loadstart', from: 1 }, videos: [], log: [], allow: () => true, fail: '', decode: true };
  class HlsPeek {
    constructor(o) { this.o = o; this.L = o.frags; }
    group(t, cap) { const i = this.L.findIndex((f) => t >= f.start && t < f.start + f.duration); return i < 0 ? null : { id: 'g' + i, a: this.L[i].start, b: this.L[i].start + this.L[i].duration, i: i }; }
    reader() { return { read: 0, dead: false, halt() { this.dead = true; } }; }
    async pics(g, r) { const f = this.L[g.i]; if (!this.o.allowed(f.url)) { W.log.push('GESPERRT'); throw Object.assign(new Error('x'), { kind: 'stale' }); } W.log.push(f.url); await new Promise((x) => setTimeout(x, 2)); if (typeof W.fail === 'function' ? W.fail(f.url) : W.fail) throw Object.assign(new Error('x'), { kind: typeof W.fail === 'function' ? 'access' : W.fail }); r.read += 1000; return { cfg: {}, g: g }; }
  }
  const ctx = { console, Math, Number, Array, Object, Map, Set, WeakMap, WeakSet, JSON, isFinite, Float32Array, Float64Array, Uint8Array, Promise, URL, setTimeout, clearTimeout, performance: { now: () => performance.now() },
    dashAltGate: (p, alt) => (p.gates || {})[alt] || null, FF_MOBILE: false, dashNow: () => W.now, dashEpochOf: () => W.ep, dashFromOf: () => W.ep.from, dashHitAdmit: () => true, allVideos: () => W.videos, vp: null, dashInfo: W.info = new Map(), HlsPeek,
    PeekRun: class { static can() { return true; } async run(p, see) { if (!W.decode) return false; for (let i = 0; i < p.g.b * 25 - p.g.a * 25; i++) if (see({ film: W.stream, t: p.g.a + i / 25 }, p.g.a + i / 25) === false) break; return true; } close() {} },
    mediaRegistry: { contextFor: () => ({}), playbackAllowed: (c, u) => W.allow(u) },
    document: { hidden: false, createElement: () => ({ getContext: () => ({ drawImage(s) { this.y = (s.film === undefined ? HQ : LQ)[s.film === undefined ? W.film : s.film](s.film === undefined ? s.currentTime : s.t); }, getImageData() { const d = new Uint8Array(N * 4); this.y.forEach((v, i) => { d[4 * i] = d[4 * i + 1] = d[4 * i + 2] = v; }); return { data: d }; } }) }) } };
  vm.createContext(ctx);
  const M = src('038-dash-manifest.js'), fn = (n) => { const a = M.indexOf('  function ' + n + '('), b = M.indexOf('\n  }\n', a); return M.slice(a, b + 4); };
  vm.runInContext(S061 + S062 + fn('dashMatchOne') + code + '\nglobalThis.P = { dashPicDecide, dashPicFrags, dashPicFor, dashPicRun, dashPicNote, dashPicRec, dashPicCands, dashPicSource, dashProofSample, dashProofEdges, dashPicNorm, dashPicDot, DASH_PIC };', ctx);
  W.P = ctx.P;
  return W;
}
const seg = (t) => Math.floor(t / 4);
const list = (film, stream, ts, off) => ts.map((t) => ({ t: t, seg: seg(t), a: HQ[film](t), b: [-0.08, -0.04, 0, 0.04, 0.08].map((d) => LQ[stream](Math.max(0, t + d + (off || 0)))) }));
const range = (a, b) => Array.from({ length: Math.round(b - a) }, (_, i) => a + i + 0.3);

async function run(code) {
  const out = [], ok = (n, v, i) => out.push([n, !!v, i]);
  let W = world(code); const P = W.P, why = (L) => { const r = P.dashPicDecide(L, D); return (r.ok ? 'JA/' : 'nein/') + r.reason + ' ' + [r.hits, r.bad, r.calm].join(); }, is = (x, y) => x.startsWith(y + ' ');
  // ---------- Entscheidung ----------
  const full = range(0, 24);
  for (const k of ['a', 'b', 't', 's1', 's2', 'k1', 'k2']) ok('dasselbe Video in 144p mit 60 kbit/s: passt (' + k + ')', is(why(list(k, k, full)), 'JA/bild-passt'), why(list(k, k, full)));
  const cross = []; for (const x of ['a', 'b', 't', 's1', 's2', 'k1', 'k2', 'still']) for (const y of ['a', 'b', 't', 's1', 's2', 'k1', 'k2', 'still']) if (x !== y) cross.push([x, y, why(list(x, y, full))]);
  ok('jedes andere Video: nie (56 Paare, auch gleiches Studio mit anderer Person)', cross.every((c) => c[2].startsWith('nein/')), cross.filter((c) => c[2].startsWith('JA')));
  ok('gleiches Studio, andere Person: als anderes Video erkannt', is(why(list('s1', 's2', full)), 'nein/bild-anders'), why(list('s1', 's2', full)));
  { const r = P.dashPicDecide(list('k1', 'k2', full), D), sim = list('k1', 'k2', full).filter((x) => P.dashPicDot(P.dashPicNorm(x.a).o, P.dashPicNorm(x.b[2]).o) >= P.DASH_PIC.NCC).length;
    ok('… auch wenn die Bilder im Ganzen fast gleich sind (kleine Person vor gleicher Kulisse)', !r.ok && sim > full.length / 2, [r, sim]); }
  ok('stehendes Bild: auch beim richtigen Video keine Aussage', is(why(list('still', 'still', full)), 'nein/bild-ruhig'), why(list('still', 'still', full)));
  ok('dasselbe Video, 3 s versetzt: nein', why(list('a', 'a', full, 3)).startsWith('nein/') && why(list('s1', 's1', full, 3)).startsWith('nein/'), [why(list('a', 'a', full, 3)), why(list('s1', 's1', full, 3))]);
  { const mix = (ts) => ts.map((t) => list('a', t < 10 ? 'a' : 'b', [t])[0]);
    ok('gleicher Vorspann (10 s), dann verschieden: nein – auch, solange nur der Vorspann gesehen ist', why(mix(range(0, 10))).startsWith('nein/bild-wenig') && is(why(mix(range(0, 18))), 'nein/bild-anders') && why(mix(range(0, 12))).startsWith('nein/'), [why(mix(range(0, 10))), why(mix(range(0, 12))), why(mix(range(0, 18)))]);
    ok('… Vorspann von zwölf Sekunden, nur er gesehen: nein', why(range(0, 12).map((t) => list('a', 'a', [t])[0])).startsWith('nein/bild-wenig'), why(range(0, 12).map((t) => list('a', 'a', [t])[0])));
    const end = (ts) => ts.map((t) => list('a', t > 30 ? 'a' : 'b', [t])[0]); ok('gleicher Abspann (10 s): nein', why(end(range(30, 40))).startsWith('nein/bild-wenig'), why(end(range(30, 40)))); }
  ok('zu wenig gesehen: 9 s, ein Stück, fünf Stellen', why(list('a', 'a', range(12, 20))).startsWith('nein/bild-wenig') && why(list('a', 'a', range(12, 16))).startsWith('nein/bild-wenig') && why(list('a', 'a', [2, 6, 11, 15, 22])).startsWith('nein/bild-wenig')
    && is(why(list('a', 'a', [2, 6, 11, 15, 19, 22])), 'JA/bild-passt'), [why(list('a', 'a', range(12, 20))), why(list('a', 'a', [2, 6, 11, 15, 19, 22]))]);
  { const L = list('a', 'a', full); const one = L.map((x, i) => (i === 7 ? Object.assign({}, x, { b: [HQ.t(3)] }) : x)), many = L.map((x, i) => (i % 4 === 3 ? Object.assign({}, x, { b: [HQ.t(3)] }) : x));
    ok('ein Ausreißer unter vielen: noch zulässig; jede vierte Stelle anders: nein', is(why(one), 'JA/bild-passt') && why(many).startsWith('nein/'), [why(one), why(many)]);
    const black = L.map((x) => Object.assign({}, x, { a: new Uint8Array(N).fill(16) })); ok('schwarzes Bild (geschützt oder ausgeblendet): keine Aussage', is(why(black), 'nein/bild-ruhig') && P.dashPicDecide(black, D).bad === 0 && is(why(L.map((x, i) => (i % 4 === 3 ? black[i] : x))), 'JA/bild-passt'), why(black));
    ok('heller, dunkler, weniger Kontrast: gleich', is(why(L.map((x) => Object.assign({}, x, { a: x.a.map((v) => 40 + v * 0.7) }))), 'JA/bild-passt'));
    ok('leer, unvollständig: nein, kein Fehler', why([]).startsWith('nein/bild-wenig') && why(L.map((x) => Object.assign({}, x, { b: [] }))).startsWith('nein/') && P.dashPicDecide(undefined, D).ok === false); }
  // ---------- Adressen ----------
  const starts = Array.from({ length: 10 }, (_, i) => i * 4), rep = (kind) => ({ kind, first: 0, count: 10, starts: Float64Array.from(starts), ends: Float64Array.from(starts.map((x) => x + 4)), nominal: false, shift: 0 });
  const idx = (o) => Object.assign({ i: 0, alt: '', kind: 'video', mode: 'number', prefix: 'https://cdn/m/v-', suffix: '.webm?x=1', re: /^https:\/\/cdn\/m\/v-(\d{1,20})\.webm\?x=1$/, width: 5, start: 1, times: null, dur: 0, list: null, init: 'https://cdn/m/v-init.webm', lo: 0, hi: 10, webm: true }, o);
  const info = (o) => Object.assign({ dash: { type: 'static', duration: D }, dashTimes: { reps: [rep('video'), rep('audio')], duration: D, from: 0 }, dashIdx: { reps: [idx(), idx({ i: 1, kind: 'audio', prefix: 'https://cdn/m/a-', re: /^https:\/\/cdn\/m\/a-(\d{1,20})\.webm\?x=1$/ })] },
    dashFp: { fp: 'F1', url: 'https://cdn/m/x.mpd', multi: false, gate: { ok: true, video: [{ index: 0, width: 426, height: 240, bandwidth: 2e5 }], audio: [] } }, dashHits: [] }, o);
  { const f = P.dashPicFrags(info(), 0);
    ok('Adressen: Nummer mit Stellen und Rest der Vorlage, Zeiten aus dem Manifest', f && f.length === 10 && f[2].url === 'https://cdn/m/v-00003.webm?x=1' && f[2].start === 8 && f[2].duration === 4 && f[2].initSegment.url === 'https://cdn/m/v-init.webm' && f[2].webm === true, f && f[2]);
    const times = new Map(starts.map((s, i) => [String(s * 1000), i])), g = P.dashPicFrags(info({ dashIdx: { reps: [idx({ mode: 'time', width: 0, start: 0, times: times })] } }), 0), l = new Map(starts.map((s, i) => ['https://cdn/' + 'abc'[i % 3] + i, i])), h = P.dashPicFrags(info({ dashIdx: { reps: [idx({ mode: 'list', list: l })] } }), 0);
    ok('… mit Zeitangabe und als Liste', g && g[3].url === 'https://cdn/m/v-12000.webm?x=1' && h && h[4].url === 'https://cdn/b4', [g && g[3], h && h[4]]);
    ok('… nur, was umgekehrt als dieses Stück gilt; keine Tonspur, keine Alternativen, kein fehlender Kopf', P.dashPicFrags(info({ dashIdx: { reps: [idx({ hi: 9 })] } }), 0) === null && P.dashPicFrags(info(), 1) === null && P.dashPicFrags(info({ dashIdx: { reps: [idx({ alt: 'm:0' })] } }), 0) === null
      && P.dashPicFrags(info({ dashIdx: { reps: [idx({ alt: 'm:0' }), idx({ alt: 'm:1' })] } }), 0) === null && P.dashPicFrags(info({ dashIdx: { reps: [idx({ init: '' })] } }), 0) === null && P.dashPicFrags(info({ dashTimes: null }), 0) === null && P.dashPicFrags({}, 0) === null); }
  // ---------- Ganzer Weg am Element ----------
  const mk = (film, stream) => { const w = world(code); w.film = film; w.stream = stream;
    const v = { currentSrc: 'blob:x', srcObject: null, duration: D + 0.02, mediaKeys: null, paused: true, seeking: false, readyState: 4, videoWidth: 640, isConnected: true, currentTime: 0, r: [], addEventListener() {}, get buffered() { const r = this.r; return { length: r.length, start: (i) => r[i][0], end: (i) => r[i][1] }; } };
    w.v = v; w.videos = [v]; w.inf = info(); w.info.set('m', w.inf);
    w.edges = (L) => L.forEach((e) => { w.now += 100; v.r = [[0, e]]; w.P.dashProofSample(v); w.now += 100; w.P.dashProofSample(v); });
    w.play = (a, b) => { for (let t = a; t < b; t += 0.5) { v.currentTime = t; w.P.dashPicNote(v); } };
    w.q = () => w.P.dashPicFor(v, w.inf); return w; };
  const E = [3.99, 7.99, 11.99, 15.99, 19.99, 23.99];
  W = mk('a', 'a'); W.edges(E); W.play(0, 22); let r = await W.P.dashPicRun(W.v, 1500);
  ok('ganzer Weg: Bilder gemerkt, Stücke gelesen, passt', r && r.ok && r.reason === 'bild-wenig' === false && W.q().ok && W.log.length >= 2 && W.log.length <= 6, [r, W.log.length]);
  ok('… gelesen wird nur aus der genannten Stufe, jedes Stück höchstens einmal', W.log.every((u) => /^https:\/\/cdn\/m\/v-\d{5}\.webm\?x=1$/.test(u)) && new Set(W.log).size === W.log.length, W.log);
  { const n = W.log.length; await W.P.dashPicRun(W.v, 1500); ok('… Ergebnis bleibt, kein zweites Lesen', W.log.length === n && W.q().ok);
    const o = { currentSrc: 'blob:y', paused: false, getRootNode: () => null }; W.videos.push(o); ok('… zweites laufendes Video: sofort gesperrt; angehalten: wieder gut', !W.q().ok && W.q().reason === 'mehrere-videos' && (o.paused = true, W.q().ok));
    W.v.mediaKeys = {}; ok('… DRM am Element: gesperrt', W.q().reason === 'drm' && !W.q().ok); W.v.mediaKeys = null;
    const d = W.v.duration; W.v.duration = D + 0.6; ok('… Länge 0,6 s daneben: gesperrt', W.q().reason === 'laenge' && !W.q().ok); W.v.duration = d;
    W.info.set('n', Object.assign(info(), { dashFp: Object.assign({}, info().dashFp, { fp: 'F2' }) })); ok('… zweites Manifest mit gleicher Länge und gleichem Raster: gesperrt', W.q().reason === 'konkurrenz' && !W.q().ok); W.info.delete('n');
    W.info.set('n', info()); ok('… dasselbe Manifest zweimal geladen: das jüngere zählt, kein Streit', W.P.dashPicCands(W.v, true).length === 1 && !W.q().ok && W.q().reason === 'laenge'); W.info.delete('n');
    W.edges([24.9, 25.8, 26.7]); ok('… Pufferkanten neben dem Raster: gesperrt', W.q().reason === 'puffer' && !W.q().ok, W.q());
    W.ep = { gen: 2, safe: true, at: 5, by: 'loadstart', from: 5 }; ok('… neues Medium im selben Element: alles vergessen', !W.q().ok && !(W.P.dashPicRec.get(W.v) || { notes: [] }).notes.length);
    W.ep = { gen: 2, safe: false }; ok('… unsichere Epoche: nichts gilt', !W.q().ok && W.q().reason === 'unbekannt'); }
  W = mk('a', 'b'); W.edges(E); W.play(0, 22); r = await W.P.dashPicRun(W.v, 1500); ok('Manifest eines anderen Videos mit gleicher Länge und gleichem Raster: gesperrt', r && !r.ok && r.reason === 'bild-anders', r);
  { const n = W.log.length; r = await W.P.dashPicRun(W.v, 1500); ok('… bleibt dabei, ohne erneut zu lesen', W.log.length === n && !r.ok && r.reason === 'bild-anders'); }
  W = mk('s1', 's2'); W.edges(E); W.play(0, 22); r = await W.P.dashPicRun(W.v, 1500); ok('gleiches Studio, andere Folge: gesperrt', r && !r.ok, r);
  W = mk('a', 'a'); W.edges(E.slice(0, 2)); W.play(0, 22); r = await W.P.dashPicRun(W.v, 1500); ok('Bilder passen, aber nur zwei Pufferkanten: gesperrt', r && !r.ok && r.reason === 'zu-wenig', r);
  W = mk('a', 'a'); W.edges(E); W.play(0, 22); W.allow = (u) => !/v-0000/.test(u); r = await W.P.dashPicRun(W.v, 1500); ok('Adresse nicht zulässig: kein Abruf, gesperrt', r && !r.ok && r.reason === 'server' && W.log.every((x) => x === 'GESPERRT'), [r, W.log]);
  W = mk('a', 'a'); W.edges(E); W.play(0, 22); W.fail = 'access'; r = await W.P.dashPicRun(W.v, 1500); const n1 = W.log.length; await W.P.dashPicRun(W.v, 1500); ok('Server lehnt ab: gesperrt, ein Versuch, nicht gleich noch einer', r && r.reason === 'server' && !r.ok && n1 === 1 && W.log.length === 1, [r, n1, W.log.length]);
  W = mk('a', 'a'); W.edges(E); W.play(0, 22); W.decode = false; r = await W.P.dashPicRun(W.v, 1500); ok('nicht dekodierbar: gesperrt', r && r.reason === 'dekoder' && !r.ok, r);
  W = mk('a', 'a'); W.edges(E); W.play(0, 8); r = await W.P.dashPicRun(W.v, 300); ok('nach 8 s: noch zu wenig', r && !r.ok && r.reason === 'bild-wenig', r);
  W = mk('a', 'a'); W.edges(E); W.v.mediaKeys = {}; W.play(0, 22); ok('DRM: keine Bilder gemerkt, kein Lesen', !(W.P.dashPicRec.get(W.v) || { notes: [] }).notes.length && await W.P.dashPicRun(W.v, 300) === null && !W.log.length);
  W = mk('a', 'a'); W.inf.dash.type = 'dynamic'; W.play(0, 22); ok('Live: nichts gemerkt', !(W.P.dashPicRec.get(W.v) || { notes: [] }).notes.length);
  W = mk('a', 'a'); W.inf.dashFp.gate.ok = false; W.play(0, 22); ok('Vorprüfung nicht bestanden (Schutz, Format): nichts gemerkt, nichts gelesen', !(W.P.dashPicRec.get(W.v) || { notes: [] }).notes.length && await W.P.dashPicRun(W.v, 300) === null);
  W = mk('a', 'a'); W.v.currentSrc = 'https://x/a.mp4'; W.play(0, 22); ok('gewöhnliche Datei: nichts gemerkt', !(W.P.dashPicRec.get(W.v) || { notes: [] }).notes.length);
  W = mk('a', 'a'); W.edges(E); W.play(0, 40); ok('gemerkte Bilder begrenzt, erst dichter, dann weiter', (() => { const L = W.P.dashPicRec.get(W.v).notes; return L.length <= 48 && L.length >= 22 && L.length <= 27; })(), W.P.dashPicRec.get(W.v).notes.length);
  // ---------- Erneutes Tippen: weitermachen statt von vorn ----------
  W = mk('a', 'a'); W.edges(E); W.play(0, 8); r = await W.P.dashPicRun(W.v, 250); { const n = W.log.length; W.play(8, 22); const q = await W.P.dashPicRun(W.v, 1500);
    ok('erneut getippt: der Vergleich geht weiter, kein Stück zweimal gelesen, passt', !r.ok && n >= 1 && q.ok && new Set(W.log).size === W.log.length, [r, n, q, W.log.length]); }
  // ---------- Mehrere Server im Manifest ----------
  const at = (s) => (u) => u.indexOf('https://' + s + '/') === 0, rx = (h) => new RegExp('^https:\\/\\/' + h + '\\/v-(\\d{1,20})\\.webm$');
  const two = (film, stream, o) => { const w = mk(film, stream), of = (h, alt) => idx({ alt: alt, prefix: 'https://' + h + '/v-', suffix: '.webm', re: rx(h), init: 'https://' + h + '/v-init.webm' }), g = w.inf.dashFp.gate;
    w.inf.dashFp.multi = true; w.inf.dashSrc = {}; w.inf.gates = { 'm:0': g, 'm:1': g }; w.inf.dashIdx = Object.assign({ reps: [of('eins', 'm:0'), of('zwei', 'm:1')], combos: ['0', '1'].map((i) => ({ pick: new Map([['m', i]]), reps: new Set([0, 1]) })) }, o); w.edges(E); w.play(0, 22); return w; };
  W = two('a', 'a'); r = await W.P.dashPicRun(W.v, 1500); ok('zwei Server: der erste wird verglichen, nur er gelesen, das Ergebnis nennt ihn', r && r.ok && r.alt === 'm:0' && W.q().alt === 'm:0' && W.log.length >= 2 && W.log.every(at('eins')), [r, W.log]);
  { const f = W.P.dashPicSource(W.inf, () => true, true, [], 'm:1'), f0 = W.P.dashPicSource(W.inf, () => true, true, []); ok('… Leser nur mit genannter Auswahl, dann nur von dort', f && f.L.every((x) => at('zwei')(x.url) && at('zwei')(x.initSegment.url)) && f0 === null, [f && f.L[0], !!f0]); }
  W = two('a', 'a'); W.fail = at('eins'); r = await W.P.dashPicRun(W.v, 1500); ok('der erste gibt nichts heraus: ein Versuch, dann alles vom zweiten, auch das abgelehnte Stück', W.log.slice(1).some((u) => u.split('/v-')[1] === W.log[0].split('/v-')[1]) && r && r.ok && r.alt === 'm:1' && W.log.filter(at('eins')).length === 1 && W.log.slice(1).every(at('zwei')), [r, W.log]);
  W = two('a', 'a'); W.fail = () => true; r = await W.P.dashPicRun(W.v, 1500); { const n = W.log.length; await W.P.dashPicRun(W.v, 1500); ok('keiner gibt etwas heraus: gesperrt nach je einem Versuch', r && !r.ok && r.reason === 'server' && n === 2 && W.log.length === 2, [r, n, W.log]); }
  { W = two('a', 'a'); let k = 0; W.fail = (u) => at('eins')(u) && ++k > 1; r = await W.P.dashPicRun(W.v, 1500); ok('der erste bricht mittendrin ab: Belege nie mit dem zweiten gemischt', r && !r.ok && r.reason === 'server' && !W.log.some(at('zwei')), [r, W.log]);
    const w0 = W.P.dashPicRec.get(W.v).work.get(W.inf); ok('… das Gelesene bleibt für den nächsten Versuch', w0 && w0.at === 0 && w0.list.length > 0, w0 && w0.list.length); }
  W = two('a', 'b'); r = await W.P.dashPicRun(W.v, 1500); ok('anderes Video auf dem ersten Server: gesperrt, der zweite wird nicht mehr probiert', r && !r.ok && r.reason === 'bild-anders' && W.log.every(at('eins')), [r, W.log]);
  W = two('a', 'a', { combos: [{ pick: new Map([['m', '1']]), reps: new Set([0, 1]) }] }); r = await W.P.dashPicRun(W.v, 1500); ok('nur der zweite ist für den Helfer zulässig: nur er', r && r.ok && r.alt === 'm:1' && W.log.every(at('zwei')), [r, W.log]);
  W = two('a', 'a', { combos: [] }); ok('keine zulässige Auswahl: nichts gemerkt, nichts gelesen, Grund genannt', !(W.P.dashPicRec.get(W.v) || { notes: [] }).notes.length && await W.P.dashPicRun(W.v, 300) === null && W.q().reason === 'server-auswahl', W.q());
  W = two('a', 'a'); W.inf.gates = { 'm:0': { ok: false, video: [] }, 'm:1': { ok: false, video: [] } }; r = await W.P.dashPicRun(W.v, 600); ok('Vorprüfung der Auswahl nicht bestanden: kein Abruf, gesperrt', r && !r.ok && !W.log.length, [r, W.log]);
  W = mk('a', 'a'); W.inf.dashFp.error = 'limits'; ok('Manifest ohne Abdruck: Grund genannt', W.q().reason === 'abdruck' && !W.q().ok, W.q());
  return out;
}
const MUT = [
  ['gleiches Studio zählt mit', 'if (ea < DASH_PIC.MOVE && eb < DASH_PIC.MOVE) { calm++; return; }', 'if (ea < DASH_PIC.MOVE && eb < DASH_PIC.MOVE) { good.push(x); return; }'],
  ['Unterschied zum Durchschnitt nicht verglichen', 'if (dashPicDot(ra, rb) / (ea * eb || 1) >= DASH_PIC.REST) good.push(x); else bad++;', 'good.push(x);'],
  ['Vorspann zählt', 'core >= DASH_PIC.CORE &&', ''],
  ['ein Stück genügt', 'new Set(good.map((x) => x.seg)).size >= DASH_PIC.SEGS && Math.max(...ts) - Math.min(...ts) >= Math.min(DASH_PIC.SPAN, dur / 3)', 'true'],
  ['Ausreißer unbegrenzt', 'if (bad > Math.floor(hits / 6))', 'if (bad > hits)'],
  ['schwarzes Bild', 'a.look < DASH_PIC.LOOK || ', ''],
  ['Pufferkanten', 'if (!e.ok) return no(e.reason, e.n, e.off);', ''],
  ['zweites Manifest', "if (C.some((p) => p !== info && dashProofEdges(v, p).ok)) return no('konkurrenz', e.n, e.off);", ''],
  ['zweites Video', "if (dashProofOthers(v)) return no('mehrere-videos', e.n, e.off);", ''],
  ['DRM', "if (!v || v.mediaKeys) return no('drm');", ''],
  ['Länge', "if (!C.includes(info)) return no('laenge');", ''],
  ['neue Medienepoche', 'if (!r || r.gen !== ep.gen) {', 'if (!r) {'],
  ['Zulässigkeit', '!!ctx && mediaRegistry.playbackAllowed(ctx, u)', '!!ctx'],
  ['Rückprobe der Adresse', 'if (!m || m.idx !== r.first + j || m.init) return null;', ''],
  ['Vorprüfung', "if (!F.multi) return F.gate && F.gate.ok ? [''] : [];", "if (!F.multi) return [''];"],
  ['Vorprüfung der Auswahl', 'if (!g || !g.ok) return null;', 'if (!g) return null; g.video = info.dashFp.gate.video;'],
  ['Server gemischt', '!w.list.length && w.at + 1 < w.alts.length', 'w.at + 1 < w.alts.length'],
  ['Belege beim Wechsel behalten', 'w.at = at; w.skip = skip; w.list = []; w.done = new Set();', 'w.at = at; w.skip = skip;'],
  ['nächster Server nie', 'w.at + 1 < w.alts.length && take(w.at + 1, [])', 'false'],
  ['Auswahl der Adressen', "x.alt.split(';').every((k) => of.includes(k))", 'true'],
  ['Ergebnis ohne Server', "alt: w.alts[w.at] || '' }, more", "alt: '' }, more"],
  ['jeder Lauf von vorn', 'let w = r.work.get(info), src = null;', 'let w = null, src = null;'],
];
(async () => {
  let bad = 0;
  await films();
  const L = await run(S129);
  L.forEach(([n, v, i]) => { console.log((v ? 'ok   ' : 'ROT  ') + n + (v || i === undefined ? '' : ' → ' + JSON.stringify(i).slice(0, 500))); if (!v) bad++; });
  if (!bad && process.env.MUT !== '0') for (const [n, a, b] of MUT) {
    if (S129.split(a).length !== 2) { console.log('ROT  Rückbau „' + n + '“: Stelle nicht (genau einmal) gefunden'); bad++; continue; }
    let hit = ''; try { hit = ((await run(S129.replace(a, () => b))).find((x) => !x[1]) || [''])[0]; } catch (e) { hit = 'Abbruch ' + String(e.message).slice(0, 60); }
    console.log((hit ? 'ok   ' : 'ROT  ') + 'Rückbau „' + n + '“ fällt auf' + (hit ? ' (' + hit.slice(0, 80) + ')' : '')); if (!hit) bad++;
  }
  fs.rmSync(T, { recursive: true, force: true });
  console.log(bad ? bad + ' ROT' : 'ALLE GRÜN (' + L.length + ' Prüfungen, ' + MUT.length + ' Rückbauten)');
  process.exit(bad ? 1 : 0);
})();
