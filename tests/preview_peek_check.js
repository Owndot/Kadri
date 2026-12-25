// Vorschaubilder (src/128): echter Produktcode in Node – Einzelbild aus MPEG-TS und fragmentierter MP4, Zulässigkeit, Grenzen, Abbruch.
// Das erzeugte MP4-Bild wird mit ffmpeg dekodiert und mit dem Original verglichen. Rückbauten am Ende müssen auffallen.
const fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');
const ROOT = path.join(__dirname, '..'), T = fs.mkdtempSync(path.join(os.tmpdir(), 'kadri-peek-'));
const ff = (...a) => { const r = cp.spawnSync('ffmpeg', ['-nostdin', '-v', 'error', '-y', ...a], { maxBuffer: 1 << 28 }); if (r.status) throw new Error(String(r.stderr)); return r.stdout; };
const SRC = fs.readFileSync(path.join(ROOT, 'src/127-player-mp4.js'), 'utf8') + '\n', P128 = fs.readFileSync(path.join(ROOT, 'src/128-vorschaubilder.js'), 'utf8');
// Bilder: die Helligkeit nennt die Sekunde
const vf = (d) => ['-f', 'lavfi', '-i', 'color=c=black:s=320x180:r=25:d=' + d, '-f', 'lavfi', '-i', 'sine=d=' + d, '-vf', "geq=lum='16+10*floor(T)+8*mod(X+Y,2)':cb=128:cr=128"];
const film = (n, k) => ff(...vf(12), '-c:v', 'libx264', '-preset', 'veryfast', '-b:v', '300k', '-bf', '2', '-force_key_frames', 'expr:gte(t,n_forced*' + k + ')', '-g', '250', '-c:a', 'aac', T + '/' + n);
film('f.mp4', 2); film('f3.mp4', 3);   // Schlüsselbilder alle 2 s bzw. alle 3 s
const hls = (n, ...o) => ff('-i', T + (n === 'lang' ? '/f3.mp4' : '/f.mp4'), '-c', 'copy', '-f', 'hls', '-hls_playlist_type', 'vod', ...o, T + '/' + n + '.m3u8');
hls('ts', '-hls_time', '4', '-hls_segment_filename', T + '/ts%d.ts');
hls('lang', '-hls_time', '12', '-hls_segment_filename', T + '/lang%d.ts');
hls('m4', '-hls_time', '4', '-hls_segment_type', 'fmp4', '-hls_fmp4_init_filename', 'm4i.mp4', '-hls_segment_filename', T + '/m4%d.m4s');
hls('ein', '-hls_time', '4', '-hls_flags', 'single_file', '-hls_segment_filename', T + '/ein.ts');
ff('-i', T + '/f.mp4', '-vn', '-c', 'copy', T + '/ton.ts');
ff('-i', T + '/ts0.ts', '-map', '0:v', '-c:v', 'libx265', '-x265-params', 'log-level=error', '-f', 'mpegts', T + '/hevc.ts');

function make(code, srv) {
  const log = [], done = [];
  const resp = (st, b, h, type) => { let i = 0; return { status: st, type: type || 'cors', headers: { get: (k) => h[k.toLowerCase()] || null }, body: { getReader: () => ({ read: async () => { if (i >= b.length) return { done: true }; const v = new Uint8Array(b.subarray(i, i + 7000)); i += 7000; return { done: false, value: v }; }, cancel: async () => { done.push('abgebrochen'); } }) } }; };
  const fetch0 = async (q) => {
    const m = /bytes=(\d+)-(\d+)/.exec(q.init.headers.Range || ''), b = fs.readFileSync(path.join(T, q.url.split('/').pop()));
    log.push({ url: q.url.split('/').pop(), range: q.init.headers.Range || '', cred: q.init.credentials, session: q.session });
    if (q.init.signal.aborted) throw new Error('abort');
    if (srv) { const r = await srv(q, b, m, resp, log.length); if (r) return r; }
    if (!m) return resp(200, b, { 'content-length': String(b.length) });
    const a = +m[1], z = Math.min(+m[2], b.length - 1);
    return a >= b.length ? resp(416, b.subarray(0, 0), {}) : resp(206, b.subarray(a, z + 1), { 'content-range': 'bytes ' + a + '-' + z + '/' + b.length });
  };
  const api = new Function('mediaProbeType', 'rawFetch', 'hlsRequest', 'location', 'bgMediaHook', SRC + code + '\nreturn { HlsPeek, Mp4Peek, PEEK, h264Size };')(() => '', fetch0,
    (session, url, init, follow, bgOk) => { if (follow !== false || bgOk !== true) throw new Error('falscher Versand'); return { url, init, session }; }, { origin: 'https://seite' }, () => null);
  return { api, log, done };
}
const frag = (name, start, duration, more) => Object.assign({ url: 'https://cdn/' + name, start, duration, byteRange: [], initSegment: null, encrypted: false }, more);
const TS = [0, 1, 2].map((i) => frag('ts' + i + '.ts', i * 4, 4));
const luma = (it) => { const f = T + '/bild.mp4'; fs.writeFileSync(f, Buffer.concat([it.init, it.pic(0)])); return ff('-i', f, '-frames:v', '1', '-pix_fmt', 'gray', '-f', 'rawvideo', '-').reduce((a, x) => a + x, 0) / (320 * 180); };
const orig = (t) => ff('-ss', String(t), '-i', T + '/f.mp4', '-frames:v', '1', '-pix_fmt', 'gray', '-f', 'rawvideo', '-').reduce((a, x) => a + x, 0) / (320 * 180);
const O = {}; for (const t of [0, 2, 3, 4, 6, 8, 9, 10]) O[t] = orig(t);
const same = (it, t) => Math.abs(luma(it) - O[t]) < 3;

async function run(code) {
  const res = []; const ok = (n, v, d) => res.push([n, !!v, d]);
  const peek = (L, srv, o) => { const m = make(code, srv); m.p = new m.api.HlsPeek(Object.assign({ frags: L, allowed: () => true, session: 'S', rate: 300000 }, o)); return m; };
  const get = async (m, t, r) => { const k = m.p.key(t); try { return { k, it: await m.p.load(k, r || m.p.reader()) }; } catch (e) { return { k, err: e.kind || String(e) }; } };
  let m = peek(TS), a = await get(m, 5), b = await get(m, 11);
  ok('TS: Bild vom Anfang des richtigen Stücks', a.it && a.it.t === 4 && same(a.it, 4) && b.it && b.it.t === 8 && same(b.it, 8), [a.err, b.err, a.k, b.k]);
  ok('TS: nur der Anfang gelesen, anonyme Entscheidung liegt beim gemeinsamen Versand', m.log.every((x) => /^bytes=0-\d+$/.test(x.range) && +x.range.slice(8) < 131072 && x.session === 'S'), m.log);
  ok('Größe und Kennwerte aus dem SPS', a.it && /avc1\.[0-9a-f]{6}/.test(a.it.type) && cp.execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', T + '/bild.mp4']).toString().trim() === '320,180');
  const im = { url: 'https://cdn/m4i.mp4', byteRange: [] };
  m = peek([0, 1, 2].map((i) => frag('m4' + i + '.m4s', i * 4, 4, { initSegment: im }))); a = await get(m, 5); b = await get(m, 8.4);
  ok('fragmentierte MP4: richtiges Bild, Filmkopf nur einmal gelesen', a.it && same(a.it, 4) && b.it && same(b.it, 8) && m.log.filter((x) => x.url === 'm4i.mp4').length === 1, [a.err, b.err]);
  const E = fs.readFileSync(T + '/ein.m3u8', 'utf8').match(/BYTERANGE:(\d+)@(\d+)/g).map((x) => x.match(/\d+/g).map(Number));
  m = peek(E.map((x, i) => frag('ein.ts', i * 4, 4, { byteRange: [x[1], x[1] + x[0]], byteRangeStartOffset: x[1], byteRangeEndOffset: x[1] + x[0] }))); a = await get(m, 5);
  ok('Teilbereiche einer Datei: richtiges Bild, nie außerhalb des Stücks gelesen', a.it && same(a.it, 4) && m.log.every((x) => { const r = x.range.match(/\d+/g).map(Number); return r[0] >= E[1][1] && r[1] < E[1][1] + E[1][0]; }), [a.err, m.log]);
  m = peek([frag('ein.ts', 4, 4, { byteRange: [E[1][1], E[1][1] + 18800], byteRangeStartOffset: E[1][1], byteRangeEndOffset: E[1][1] + 18800 })]); a = await get(m, 5);
  ok('… auch ein sehr kurzer Teilbereich wird nie überschritten', a.it && same(a.it, 4) && m.log.every((x) => +x.range.match(/\d+/g)[1] < E[1][1] + 18800), [a.err, m.log]);
  m = peek([frag('lang0.ts', 0, 12)]); a = await get(m, 7.6); const k2 = m.p.key(7.6); b = await get(m, 7.6);
  ok('langes Stück: erst sein Anfang, dann das Bild aus der Mitte mit genauer Zeit', a.it && a.it.t === 0 || a.it && a.k.j > 0, [a.k, a.err]);
  ok('… Bild aus der Mitte stimmt mit seiner Zeit überein', b.it && b.it.t > 0 && [3, 6, 9].some((t) => Math.abs(b.it.t - t) < 0.1 && same(b.it, t)), [k2, b.err, b.it && b.it.t]);
  m = peek(TS, (q, d, r, resp) => resp(200, d, { 'content-length': String(d.length) })); a = await get(m, 5);
  ok('Server ohne Teilbereiche: richtiges Bild, Übertragung danach beendet', a.it && same(a.it, 4) && m.done.length >= 1, [a.err, m.done]);
  m = peek(TS, (q, d, r, resp) => (r ? resp(200, d.subarray(0, 4096), {}, 'default') : resp(200, d, {}, 'default'))); a = await get(m, 5);
  ok('… auch über den Hintergrundleser (dort zweiter Versuch: ganzes Stück)', a.it && same(a.it, 4) && m.log.length === 2 && !m.log[1].range, [a.err, m.log]);
  m = peek(TS, (q, d, r, resp) => resp(206, d.subarray(100, 60000), { 'content-range': 'bytes 100-59999/' + d.length })); a = await get(m, 5);
  ok('falscher Bereich in der Antwort → kein Bild', !a.it && a.err === 'range', a.err);
  m = peek(TS, null, { allowed: () => false }); a = await get(m, 5); ok('Adresse nicht zulässig → kein Abruf', !a.it && a.err === 'stale' && !m.log.length, [a.err, m.log.length]);
  m = peek(TS, (q, d, r, resp) => resp(403, d.subarray(0, 0), {})); a = await get(m, 5); ok('abgelehnt → kein Bild, kein zweiter Versuch', !a.it && a.err === 'access' && m.log.length === 1, [a.err, m.log.length]);
  m = peek(TS, (q, d, r, resp, n) => (n === 1 ? resp(503, d.subarray(0, 0), {}) : null)); a = await get(m, 5); ok('Serverfehler: genau ein neuer Versuch', a.it && same(a.it, 4) && m.log.length === 2, [a.err, m.log.length]);
  m = peek(TS, () => new Promise((r) => setTimeout(() => r(null), 30))); { const r = m.p.reader(), g = get(m, 5, r); r.halt(); a = await g; ok('Abbruch: kein Bild, kein weiterer Abruf', !a.it && a.err === 'abort' && m.log.length === 1, [a.err, m.log.length]); }
  m = peek([frag('ton.ts', 0, 12)]); a = await get(m, 5); ok('nur Ton → kein Bild', !a.it && a.err === 'codec', a.err);
  m = peek([frag('hevc.ts', 0, 4)]); a = await get(m, 1); ok('anderer Codec → Ersatzweg (kein Bild von hier)', !a.it && a.err === 'codec', a.err);
  m = peek(TS, (q, d, r, resp) => { const x = Buffer.from(d); for (let o = 0; o + 188 <= x.length; o += 188) x[o + 3] |= 0x80; return resp(206, x.subarray(0, +r[2] + 1), {}); }); a = await get(m, 5);
  ok('verschlüsselte Pakete → kein Bild', !a.it && a.err === 'encrypted', a.err);
  const can = make(code).api.HlsPeek.can;
  ok('verschlüsselte Liste, Live-Liste, leere Liste: nicht hier', can({ live: false, fragments: TS }) && !can({ live: false, fragments: TS.concat([frag('x.ts', 12, 4, { encrypted: true })]) }) && !can({ live: true, fragments: TS }) && !can({ live: false, fragments: [] }) && !can(null));
  // zerstörte Daten: nie ein Absturz außerhalb der geordneten Ablehnung
  let wild = 0;
  for (let s = 1; s <= 60; s++) {
    let z = s * 2654435761 >>> 0; const rnd = () => (z = (z * 1664525 + 1013904223) >>> 0) / 4294967296;
    m = peek(s % 2 ? TS : [0, 1, 2].map((i) => frag('m4' + i + '.m4s', i * 4, 4, { initSegment: im })), (q, d, r, resp) => { const x = Buffer.from(d); for (let i = 0; i < 40; i++) x[Math.floor(rnd() * Math.min(x.length, 6000))] = Math.floor(rnd() * 256); const lo = +r[1]; return lo >= x.length ? resp(416, x.subarray(0, 0), {}) : resp(206, x.subarray(lo, +r[2] + 1), {}); });
    a = await get(m, 5); if (!a.it && !/^(format|codec|limit|encrypted|external|none|range|transient)$/.test(a.err)) { wild++; res.wild = a.err; }
  }
  ok('60 zerstörte Eingaben: immer geordnet abgelehnt oder gelesen', !wild, res.wild);
  // MP4: Schlüsselbild über den Controller
  const C = { dead: false, sb: {}, final: 'x', info: { fragmented: false }, segs: [{ t: 0 }], peek: { type: 't', init: new Uint8Array(1), track: { id: 1, scale: 10, shift: 0, s: { count: 40, sync: Array.from({ length: 40 }, (_, i) => (i % 10 ? 0 : 1)), size: Array(40).fill(5), dts: Array.from({ length: 40 }, (_, i) => i), cto: Array(40).fill(0), off: Array.from({ length: 40 }, (_, i) => i * 5) } } },
    async range(lo, hi, ep) { if (ep !== this.epoch) throw Object.assign(new Error('x'), { kind: 'abort' }); this.stats.read += hi - lo; return new Uint8Array(hi - lo); } };
  const M = make(code).api.Mp4Peek, mp = new M(C), k = mp.key(1.2), rd = mp.reader();
  ok('MP4: nächstes Schlüsselbild, genau seine Bytes', k && k.t === 1 && k.off === 50 && (await mp.load(k, rd)).size === 5, k);
  ok('MP4: eigener Abrufplatz je Bild (Abbruch trifft nur diesen)', (() => { const x = mp.reader(), y = mp.reader(); x.halt(); return x.epoch === 1 && y.epoch === 0 && C.epoch === undefined; })());
  ok('MP4: nach dem Ende des Controllers nichts mehr', (() => { C.dead = true; const v = mp.key(1) === null && mp.dead && !M.can(C); C.dead = false; return v; })());
  return res;
}
const MUT = [
  ['Zulässigkeit je Adresse', "if (!f || !this.o.allowed(u)) throw m4no('Quelle nicht mehr zulässig', 'stale');", "if (!f) throw m4no('Quelle nicht mehr zulässig', 'stale');"],
  ['verschlüsselte Pakete', "if (d[o + 3] & 0xc0) throw m4no('verschlüsselt', 'encrypted');", ''],
  ['verschlüsselte Liste', 'L.length && !L.some((f) => f.encrypted)', 'L.length'],
  ['Bereich der Antwort', "if (res.status === 206 && cr && +cr[1] !== lo) throw m4no('Content-Range passt nicht zur Anfrage', 'range');", ''],
  ['Ende des Teilbereichs', 'const hi = Math.min(b[1], b[0] + d.length + step)', 'const hi = b[0] + d.length + step'],
  ['Zeit aus dem Bild', 'f.start + (p.pts - x.first) / 90000 : -1;', 'f.start + k.j * f.duration / k.n : -1;'],
  ['Abbruch', 'halt: () => { r.dead = true;', 'halt: () => {'],
  ['Abbruch kurz vor dem Ende', 'if (r.dead || this.dead) throw m4abort();\n          return', 'return'],
  ['Live-Liste', 'const L = d && !d.live && d.fragments;', 'const L = d && d.fragments;'],
];
(async () => {
  let bad = 0;
  const r = await run(P128);
  for (const [n, v, d] of r) { console.log((v ? 'OK   ' : 'FAIL ') + n + (v ? '' : '  – ' + JSON.stringify(d))); if (!v) bad++; }
  let red = 0;
  if (bad) MUT.length = 0;   // (mit roter Ausgangslage sagt ein Rückbau nichts aus)
  for (const [n, a, b] of MUT) {
    if (P128.split(a).length !== 2) { console.log('FAIL Rückbau nicht anwendbar: ' + n); bad++; continue; }
    let hit = []; try { hit = (await run(P128.replace(a, b))).filter((x) => !x[1]).map((x) => x[0]); } catch (e) { hit = ['Absturz ' + e.message]; }
    if (hit.length) red++; else { bad++; console.log('FAIL Rückbau fällt nicht auf: ' + n); }
  }
  console.log('ERGEBNIS: ' + r.filter((x) => x[1]).length + ' von ' + r.length + ', Rückbauten erkannt ' + red + ' von ' + MUT.length);
  fs.rmSync(T, { recursive: true, force: true });
  process.exit(bad ? 1 : 0);
})();
