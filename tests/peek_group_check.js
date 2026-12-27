'use strict';
// Bildgruppen für Lupe und Bildvergleich (src/128 group/pics): echter Produktcode in Node. Jede Quelle (MP4 mit Inhaltsverzeichnis,
// fragmentierte MP4, WebM-Datei, HLS als MPEG-TS und fMP4, DASH-WebM-Stücke) muss genau die Bilder liefern, die auch ffmpeg liest:
// dieselbe Reihenfolge, Zeit, Größe und derselbe Inhalt. Dazu Grenzen, zerstörte Eingaben und Rückbauten, die auffallen müssen.
//   node tests/peek_group_check.js [ROOT]
const fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process'), crypto = require('crypto');
const ROOT = path.resolve(process.argv[2] || path.join(__dirname, '..')), T = fs.mkdtempSync(path.join(os.tmpdir(), 'kadri-group-'));
const ff = (...a) => { const r = cp.spawnSync('ffmpeg', ['-nostdin', '-v', 'error', '-y', ...a], { maxBuffer: 1 << 28 }); if (r.status) throw new Error(String(r.stderr)); return r.stdout; };
const src = (f) => fs.readFileSync(path.join(ROOT, 'src', f), 'utf8') + '\n';
const S127 = src('127-player-mp4.js'), S128 = src('128-vorschaubilder.js');
const md5 = (b) => crypto.createHash('md5').update(b).digest('hex');
// Film: Zähler im Bild, 25 Bilder/s, Schlüsselbild alle 2 s, B-Bilder
const vf = "geq=lum='mod(X*2+Y+N*7,200)+16':cb=128:cr=128";
ff('-f', 'lavfi', '-i', 'color=c=black:s=320x180:r=25:d=12', '-f', 'lavfi', '-i', 'sine=d=12', '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-b:v', '200k', '-bf', '2', '-force_key_frames', 'expr:gte(t,n_forced*2)', '-sc_threshold', '0', '-g', '250', '-c:a', 'aac', T + '/f.mp4');
ff('-i', T + '/f.mp4', '-c', 'copy', '-movflags', '+faststart', T + '/s.mp4');
ff('-i', T + '/f.mp4', '-c', 'copy', '-f', 'hls', '-hls_playlist_type', 'vod', '-hls_time', '4', '-hls_segment_filename', T + '/ts%d.ts', T + '/ts.m3u8');
ff('-i', T + '/f.mp4', '-c', 'copy', '-f', 'hls', '-hls_playlist_type', 'vod', '-hls_time', '4', '-hls_segment_type', 'fmp4', '-hls_fmp4_init_filename', 'm4i.mp4', '-hls_segment_filename', T + '/m4%d.m4s', T + '/m4.m3u8');
ff('-f', 'lavfi', '-i', 'color=c=black:s=320x180:r=25:d=12', '-vf', vf, '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8', '-b:v', '200k', '-g', '50', '-keyint_min', '50', '-f', 'webm', T + '/v.webm');
ff('-i', T + '/v.webm', '-map', '0:v', '-c', 'copy', '-f', 'webm_chunk', '-chunk_start_index', '0', '-header', T + '/w.hdr', '-chunk_duration_ms', '2000', T + '/w%d.chk');
// was ffmpeg liest: [{ t, size, md5 }] der Bildspur in Dekodierreihenfolge
const frames = (f) => String(ff('-copyts', '-i', f, '-map', '0:v', '-c', 'copy', '-f', 'framemd5', '-')).split('\n').filter((l) => /^0,/.test(l)).map((l) => l.split(',').map((x) => x.trim()));
const tb = (f) => { const m = /#tb 0: (\d+)\/(\d+)/.exec(String(ff('-copyts', '-i', f, '-map', '0:v', '-c', 'copy', '-f', 'framemd5', '-'))); return m[1] / m[2]; };
const truth = (f) => { const k = tb(f); return frames(f).map((x) => ({ t: x[2] * k, size: +x[4], md5: x[5] })); };
const F = truth(T + '/s.mp4'), W = truth(T + '/v.webm');

function api(s128, srv) {
  const log = [], own = { open: 0, u: [] };   // (own: was Kadri vor dem Abruf als eigenen Lesezugriff vermerkt, src/040 dashOwnRead)
  const f0 = async (q) => {
    if (!own.open) own.u.push('NICHT VERMERKT');
    const m = /bytes=(\d+)-(\d+)/.exec((q.init.headers || {}).Range || ''), b = srv && srv(q.url) || fs.readFileSync(path.join(T, q.url.split('/').pop()));
    log.push({ url: q.url.split('/').pop(), range: m ? m[0] : '', cred: q.init.credentials, session: q.session });
    const d = m ? b.subarray(+m[1], Math.min(+m[2] + 1, b.length)) : b; let i = 0;
    return { status: m ? 206 : 200, type: 'cors', headers: { get: (k) => (m && /range/i.test(k) ? 'bytes ' + m[1] + '-' + (+m[1] + d.length - 1) + '/' + b.length : /length/i.test(k) ? String(d.length) : null) },
      body: { getReader: () => ({ read: async () => { if (i >= d.length) return { done: true }; const x = new Uint8Array(d.subarray(i, i + 50000)); i += 50000; return { done: false, value: x }; }, cancel: async () => {} }) } };
  };
  const x = new Function('mediaProbeType', 'rawFetch', 'hlsRequest', 'location', 'bgMediaHook', 'peekStub', 'GECKO', 'dashOwnRead', S127 + s128 + '\nreturn { HlsPeek, Mp4Peek, PEEK, peekPack: typeof peekPack === "function" ? peekPack : null, clipFrame: typeof PeekClip === "function" ? PeekClip.frame : null, wmPics, wmDashInit, vp9Key, m4concat, PeekRun, peekConfig, wmPicAt, m4init: typeof m4init === "function" ? m4init : null, m4box, m4moov, m4kids, m4get, m4scale: (h) => { const b = Buffer.from(h), i = b.indexOf("mdhd"); return b.readUInt32BE(i + 4 + (b[i + 4] ? 20 : 12)); } };')(() => '', f0,
    (session, url, init) => ({ url, init, session }), { origin: 'https://seite' }, () => null, null, false, (u) => { own.open++; own.u.push(u.split('/').pop()); return () => { own.open--; }; });
  x.log = log; x.own = own;
  return x;
}
const near = (a, b, e) => Math.abs(a - b) <= (e || 0.0015);

async function run(s128) {
  const out = [], ok = (n, v, i) => out.push([n, !!v, i]);
  const get = async (p, t, cap) => { const g = p.group(t, cap || 4 << 20); if (!g) return { g: null }; try { return { g: g, x: await p.pics(g, p.reader()) }; } catch (e) { return { g: g, err: e.kind || String(e) }; } };
  // Vergleich gegen ffmpeg: alle Bilder in [a, b) der Gruppe, in Dekodierreihenfolge, bytegenau
  const same = (r, ref, off) => { if (!r.x) return 'fehlt: ' + r.err; const L = ref.filter((y) => y.t + (off || 0) >= r.g.a - 0.001 && y.t + (off || 0) < r.g.b - 0.001);
    if (L.length !== r.x.list.length || !L.length) return 'Anzahl ' + r.x.list.length + ' statt ' + L.length;
    for (let i = 0; i < L.length; i++) { const z = r.x.list[i]; if (!near(z.t, L[i].t + (off || 0))) return 'Zeit ' + i + ': ' + z.t + ' statt ' + L[i].t; if (L[i].md5 && (z.d.length !== L[i].size || md5(z.d) !== L[i].md5)) return 'Inhalt ' + i; if (z.key !== (i === 0)) return 'Schlüssel ' + i; }
    return ''; };
  let A = api(s128);
  // Controller-Attrappe über dem echten Bytebereich; Spurdaten aus dem echten Zerlegen in src/127 (Tabelle wie Mp4Ctl)
  const file = (name) => { const b = fs.readFileSync(path.join(T, name)); return { b, async range(lo, hi) { return new Uint8Array(b.subarray(lo, hi)); } }; };
  const ref = JSON.parse(cp.execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'v', '-show_entries', 'packet=pts,dts,duration,size,pos,flags', '-of', 'json', T + '/s.mp4'])).packets;
  const init = cp.execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=time_base', '-of', 'csv=p=0', T + '/s.mp4']).toString().trim().split('/')[1];
  const m4 = (name) => Object.assign(Object.create(file(name)), { dead: false, sb: {}, final: 'x', stats: { read: 0 }, info: { fragmented: false }, segs: [{ t: 0 }], tracks: [], duration: 12, epoch: 0,
    peek: { type: 'video/mp4; codecs="avc1.4d4015"', init: new Uint8Array(1), track: { id: 1, scale: +init, shift: 0, s: { count: ref.length, sync: ref.map((x) => (/K/.test(x.flags) ? 1 : 0)), size: ref.map((x) => +x.size), dts: ref.map((x) => +x.dts), cto: ref.map((x) => x.pts - x.dts), off: ref.map((x) => +x.pos), dur: ref.map((x) => +x.duration) } } } });
  const codec = (s) => s.replace('  function peekConfig(it) {', '  function peekConfig(it) { if (peekStub !== undefined) return peekStub;');
  const mk = (srv, cfg) => { const f = new Function('return 1'); void f; const a = api(codec(s128).replace(/peekStub/g, cfg === null ? 'null' : '({ codec: "x" })'), srv); return a; };
  A = mk();
  let p = new A.Mp4Peek(m4('s.mp4')), r = await get(p, 5), n = await get(p, 11.9), z0 = await get(p, 0);
  ok('MP4: ganze Gruppe um 5 s – dieselben Bilder wie ffmpeg, bytegenau, in Dekodierreihenfolge', r.g && near(r.g.a, 4, 0.05) && near(r.g.b, 6, 0.05) && !same(r, F.map((x) => x)), [r.g, same(r, F), r.err]);
  ok('MP4: letzte und erste Gruppe', !same(n, F) && !same(z0, F) && near(n.g.b, 12, 0.05), [same(n, F), same(z0, F), n.g]);
  { const full = r.g ? r.g.hi - r.g.lo : 0, g = p.group(4.5, Math.round(full * 0.6)), h = p.group(5.9, Math.round(full * 0.6)), k = p.group(r.g ? r.g.a : 0, 100);
    ok('MP4: zu groß für die Leitung – endet früher, deckt die Stelle nicht ab: keine Gruppe', g && g.b < 5.99 && g.hi - g.lo <= full * 0.6 && h === null && k === null, [g, h, k]);
    const c = g && await p.pics(g, p.reader()); ok('… gekürzte Gruppe: vorderer Teil, richtig', c && c.list.length === g.i1 - g.i0 && near(c.list[0].t, F[g.i0].t) && md5(c.list[3].d) === F[g.i0 + 3].md5, g); }
  const TS = [0, 1, 2].map((i) => ({ url: 'https://cdn/ts' + i + '.ts', start: i * 4, duration: 4, byteRange: [], initSegment: null }));
  p = new A.HlsPeek({ frags: TS, rate: 3e5, allowed: () => true, session: 'S' }); r = await get(p, 5);
  { const L = F.filter((x) => x.t >= 3.99 && x.t < 7.99).map((x) => x.t), have = r.x ? r.x.list.map((x) => x.t) : [];
    ok('HLS/TS: alle Bilder des Stücks, Zeiten wie im Film', have.length === L.length && have.every((t, i) => near(t, L[i], 0.05)) && r.x.list[0].key && !r.x.list[1].key, [r.err, have.length, L.length, have.slice(0, 4), L.slice(0, 4)]);
    ok('… jeder Abruf vorher als eigener vermerkt und danach abgemeldet (zählt nie als Abruf der Seite)', A.own.open === 0 && A.own.u.join() === A.log.map((x) => x.url).join(), [A.own, A.log]);
    ok('… ganzes Stück ohne Teilbereich gelesen, einmal', A.log.length === 1 && !A.log[0].range && A.log[0].session === 'S', A.log); }
  { const raw = r.x && Buffer.concat(r.x.list.map((x) => { const o = []; for (let i = 0; i + 4 <= x.d.length;) { const k = x.d[i] * 16777216 + x.d[i + 1] * 65536 + x.d[i + 2] * 256 + x.d[i + 3]; o.push(Buffer.from([0, 0, 0, 1]), Buffer.from(x.d.subarray(i + 4, i + 4 + k))); i += 4 + k; } return Buffer.concat(o); }));
    const sps = cp.spawnSync('ffmpeg', ['-v', 'error', '-i', T + '/ts1.ts', '-map', '0:v', '-c', 'copy', '-bsf:v', 'filter_units=pass_types=7-8', '-frames:v', '1', '-f', 'h264', '-'], { maxBuffer: 1 << 26 }).stdout;
    fs.writeFileSync(T + '/r.h264', Buffer.concat([sps, raw || Buffer.alloc(0)]));
    const dec = (f, ...o) => md5(ff(...o, '-i', f, '-map', '0:v', '-fps_mode', 'passthrough', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'));
    ok('… und dieselben Bilder nach dem Dekodieren', dec(T + '/r.h264') === dec(T + '/ts1.ts')); }
  const im = { url: 'https://cdn/m4i.mp4', byteRange: [] }, M4 = [0, 1, 2].map((i) => ({ url: 'https://cdn/m4' + i + '.m4s', start: i * 4, duration: 4, byteRange: [], initSegment: im }));
  p = new A.HlsPeek({ frags: M4, rate: 3e5, allowed: () => true, session: 'S' }); r = await get(p, 9);
  { const L = F.filter((x) => x.t >= 7.99 && x.t < 11.999); ok('HLS/fMP4: alle Bilder des Stücks, bytegenau', r.x && r.x.list.length === L.length && r.x.list.every((x, i) => near(x.t, L[i].t, 0.05) && md5(x.d) === L[i].md5), [r.err, r.x && r.x.list.length, L.length]); }
  // DASH-WebM: Zeitachse der Datei beginnt bei 100 s, das Manifest nennt die Verschiebung
  const D = (more) => [0, 1, 2, 3, 4, 5].map((i) => Object.assign({ url: 'https://cdn/w' + i + '.chk', start: i * 2, duration: 2, byteRange: [], initSegment: { url: 'https://cdn/w.hdr', byteRange: [] }, webm: true, shift: 0 }, more));
  A = mk(); p = new A.HlsPeek({ frags: D(), rate: 2e5, allowed: () => true, session: null }); r = await get(p, 4.7);
  ok('DASH-WebM: alle Bilder des Stücks, bytegenau', r.g && r.g.i === 2 && !same(r, W), [r.err, r.g, same(r, W)]);
  p = new A.HlsPeek({ frags: D({ shift: -1.5 }), rate: 2e5, allowed: () => true, session: null }); r = await get(p, 4.7);
  ok('… Verschiebung aus dem Manifest wirkt auf die Zeiten', r.x && near(r.x.list[0].t, 4 - 1.5, 0.002), r.x && r.x.list[0].t);
  { const k = p.key(4.7), it = await p.load(k, p.reader()), i0 = W.findIndex((x) => x.t >= 3.99), f = T + '/bild.webm';
    ok('… Einzelbild (Vorschau): Schlüsselbild vom Anfang des Stücks, Stück nur angelesen', k.i === 2 && md5(Buffer.from(it.raw)) === W[i0].md5 && A.log.filter((x) => x.url === 'w2.chk').some((x) => /^bytes=0-/.test(x.range)), [k, A.log]);
    fs.writeFileSync(f, Buffer.concat([it.init, it.pic(3)])); const g = ff('-copyts', '-i', f, '-map', '0:v', '-c', 'copy', '-f', 'framemd5', '-').toString();
    ok('… als eigener Cluster lesbar, an der gewünschten Stelle der Zeitachse', new RegExp(', *6000, .*' + W[i0].md5).test(g), g.split('\n').pop()); }
  // Neu verpackt für das eigene Element (Firefox auf dem Handy, peekPack): ffmpeg liest daraus dieselben Bilder an derselben Filmzeit
  { const dec = (f) => md5(ff('-i', f, '-map', '0:v', '-fps_mode', 'passthrough', '-pix_fmt', 'gray', '-f', 'rawvideo', '-')), mp4 = (type, name) => { const b = fs.readFileSync(path.join(T, name)); return new Uint8Array(b); };
    const cases = [['MP4', new A.Mp4Peek(m4('s.mp4')), 5, 'mp4'], ['HLS/fMP4', new A.HlsPeek({ frags: M4, rate: 3e5, allowed: () => true, session: null }), 9, 'mp4'], ['HLS/TS', new A.HlsPeek({ frags: TS, rate: 3e5, allowed: () => true, session: null }), 5, 'mp4'], ['DASH-WebM', new A.HlsPeek({ frags: D(), rate: 2e5, allowed: () => true, session: null }), 4.7, 'webm']];
    for (const [n, q, t, ext] of cases) {
      const y = await get(q, t); if (!y.x) { ok(n + ' neu verpackt', false, y.err); continue; }
      // (die Attrappe des MP4-Controllers trägt keinen Kopf: den aus der fragmentierten Fassung derselben Spur nehmen)
      const k = A.peekPack(y.x), head = n === 'MP4' ? mp4('', 'm4i.mp4') : y.x.init, f = T + '/pack-' + n.replace(/\W/g, '') + '.' + ext, want = y.x.list.map((z) => z.t).sort((a, b) => a - b);
      if (n === 'MP4') { y.x.pack.scale = A.m4scale(head); Object.assign(k, A.peekPack(y.x)); }
      fs.writeFileSync(f, Buffer.concat([Buffer.from(head), Buffer.from(k.d)]));
      // (ffmpeg schiebt bei negativem Zeitversatz alles um den größten davon nach hinten; Browser rechnen in MSE ohne das)
      const late = ext === 'mp4' ? Math.max(0, ...y.x.list.map((z, i) => want[i] - z.t)) : 0, have = truth(f).map((z) => Object.assign(z, { t: z.t - late })), at = have.map((z) => z.t).sort((a, b) => a - b), one = have.length === want.length && at.every((v, i) => near(v, want[i], 0.0021)) && k.T.length === want.length && k.T.every((v, i) => near(v, want[i], 0.0011));
      ok(n + ' neu verpackt: ffmpeg liest dieselben Bilder an derselben Filmzeit, in derselben Reihenfolge, unverändert', one && y.x.list.every((z, i) => near(have[i].t, z.t, 0.0021) && (n === 'HLS/TS' || md5(z.d) === have[i].md5)), [have.length, want.length, at.slice(0, 4), want.slice(0, 4), k.T.slice(0, 4)]);
      ok('… und fehlerfrei bis zum letzten Bild', dec(f).length === 32 && cp.spawnSync('ffmpeg', ['-v', 'error', '-xerror', '-i', f, '-map', '0:v', '-f', 'null', '-']).status === 0 && String(cp.spawnSync('ffmpeg', ['-v', 'error', '-i', f, '-map', '0:v', '-f', 'null', '-']).stderr) === '');
    }
    { const y = await get(cases[3][1], 4.7), z = Object.assign({}, y.x, { list: y.x.list.map((v, i) => Object.assign({}, v, { t: v.t + i })) }); let e = ''; try { A.peekPack(z); } catch (x) { e = x.kind; } ok('WebM-Gruppe über 32 s: geordnet abgelehnt', e === 'limit', e); }
    const Z = [0, 0.04, 0.08, 0.2], fr = (t) => A.clipFrame(Z, t); ok('Bild einer Stelle: das, das der Film dort zeigt (letztes Bild bis dahin)', fr(0.05).t === 0.04 && fr(0.039).t === 0.04 && fr(0.03).t === 0 && fr(0.19).t === 0.08 && near(fr(0.19).gap, 0.12) && fr(9).t === 0.2 && fr(-1).t === 0 && A.clipFrame([3], 5).t === 3, [fr(0.05), fr(0.19), fr(9)]); }
  // unbekannte Clustergröße (Live-Verpacker) und BlockGroup
  { const h = fs.readFileSync(T + '/w.hdr'), c = fs.readFileSync(T + '/w1.chk'), at = c.indexOf(Buffer.from([0x1f, 0x43, 0xb6, 0x75])), first = c[at + 4], len = Math.clz32(first) - 23, u = Buffer.concat([c.subarray(0, at + 4), Buffer.from([0xff]), c.subarray(at + 4 + len)]);
    const V = A.wmDashInit(new Uint8Array(h)).video, L = [], N = []; A.wmPics(new Uint8Array(c), V, (x) => { L.push(x.t + md5(x.d)); }); const rest = A.wmPics(new Uint8Array(u), V, (x) => { N.push(x.t + md5(x.d)); });
    ok('WebM: Cluster ohne Größenangabe – dieselben Bilder', L.length === 50 && L.join() === N.join() && rest === 0, [L.length, N.length, rest]);
    let need = 0; const cut = A.wmPics(new Uint8Array(c.subarray(0, 40)), V, () => { need++; }); ok('… angeschnitten: nennt, wie viele Bytes fehlen', cut > 40 && need === 0, cut);
    const grp = (d) => { const k = 0xa0; return Buffer.concat([Buffer.from([0x1f, 0x43, 0xb6, 0x75, 0xff, 0xe7, 0x81, 5, k, 0x80 | d.length + 7 - 1 + 2]), Buffer.from([0xa1, 0x80 | d.length + 4, 0x80 | V, 0, 2, 0]), d, Buffer.from([0x9b, 0x81])]).subarray(0); };
    const G = []; A.wmPics(new Uint8Array(grp(Buffer.from([1, 2, 3]))), V, (x) => { G.push([x.t, x.d.join()]); }); ok('… Bild in einer Blockgruppe', G.length === 1 && G[0][0] === 0.007 && G[0][1] === '1,2,3', G);
    const bad = (b) => { try { A.wmDashInit(new Uint8Array(b)); return ''; } catch (e) { return e.kind || 'x'; } }, vp = h.indexOf('V_VP9');
    const h8 = Buffer.from(h); h8.write('V_VP8', vp); ok('… nur VP9: anderer Codec wird abgelehnt', bad(h8) === 'codec' && bad(h) === '', [bad(h8), bad(h)]);
    const enc = Buffer.from(c), sb = enc.indexOf(0xa3, at + 6); enc[sb] = 0xaf; let e1 = ''; try { A.wmPics(new Uint8Array(enc), V, () => {}); } catch (e) { e1 = e.kind; } ok('… verschlüsselter Block: Ablehnung', e1 === 'encrypted', e1);
    const lace = Buffer.from(c), q = lace.indexOf(0xa3, at + 6), l2 = Math.clz32(lace[q + 1]) - 23; lace[q + 1 + l2 + 3] |= 2; let e2 = ''; try { A.wmPics(new Uint8Array(lace), V, () => {}); } catch (e) { e2 = 'x'; } ok('… Lacing: Ablehnung', e2 === 'x', e2);
  }
  { const big = Buffer.alloc((4 << 20) + 100000), X = mk((u) => (/w2/.test(u) ? big : null)), q = new X.HlsPeek({ frags: D(), rate: 2e5, allowed: () => true, session: null }), y = await get(q, 4.7); ok('Stück größer als 4 MB: abgebrochen', y.err === 'limit', y.err);
    const Y = mk(), s = new Y.HlsPeek({ frags: D(), rate: 2e5, allowed: (u) => !/w2/.test(u), session: null }), v = await get(s, 4.7); ok('Adresse nicht zulässig: kein Abruf dieses Stücks', v.err === 'stale' && !Y.log.some((x) => x.url === 'w2.chk'), [v.err, Y.log]);
    ok('Gruppe über der erlaubten Größe: gar nicht erst lesen', new Y.HlsPeek({ frags: D(), rate: 8e6, allowed: () => true, session: null }).group(4.7, 1e6) === null); }
  // zerstörte Eingaben: immer geordnet
  let wild = 0, which = '';
  for (let s = 1; s <= 90; s++) {
    let q = s * 2654435761 >>> 0; const rnd = () => (q = (q * 1664525 + 1013904223) >>> 0) / 4294967296;
    const X = mk((u) => { const b = Buffer.from(fs.readFileSync(path.join(T, u.split('/').pop()))); for (let i = 0; i < 30; i++) b[Math.floor(rnd() * (i % 2 ? b.length : Math.min(300, b.length)))] = Math.floor(rnd() * 256); return b; });
    const L = [TS, M4, D()][s % 3], y = await get(new X.HlsPeek({ frags: L, rate: 2e5, allowed: () => true, session: null }), 4.7);
    if (!y.x && !/^(format|codec|limit|encrypted|external|none|range|transient)$/.test(y.err)) { wild++; which = y.err; }
  }
  ok('90 zerstörte Eingaben: gelesen oder geordnet abgelehnt', !wild, [wild, which]);
  // Der Reihe nach dekodieren
  const G = { mode: 'gut', closed: 0, open: 0, conf: [] };
  global.EncodedVideoChunk = class { constructor(x) { Object.assign(this, x); } };
  global.VideoDecoder = class { constructor(o) { this.o = o; this.state = 'unconfigured'; this.q = []; this.decodeQueueSize = 0; G.open++; } static async isConfigSupported() { return { supported: G.mode !== 'nie' }; }
    configure(c) { this.state = 'configured'; G.conf.push(c.hardwareAcceleration); } close() { this.state = 'closed'; G.open--; }
    decode(x) { this.q.push(x); G.max = Math.max(G.max || 0, this.q.length); this.decodeQueueSize = this.q.length; setTimeout(() => { const y = this.q.shift(); this.decodeQueueSize = this.q.length; if (y && this.state !== 'closed') { if (G.mode === 'fehler') this.o.error(new Error('x')); else this.o.output({ timestamp: y.timestamp, close() { G.closed++; } }); } }, 1); }
    async flush() { if (G.mode === 'stumm') await new Promise(() => {}); while (this.q.length) await new Promise((r) => setTimeout(r, 2)); } };
  const X0 = { cfg: { codec: 'x' }, list: Array.from({ length: 40 }, (_, i) => ({ t: i / 25, key: !i, d: new Uint8Array(100) })) }, R = A.PeekRun;
  let seen = []; ok('Dekodieren: alle Bilder mit ihrer Zeit, jedes wieder freigegeben, Dekodierer zu', await new R().run(X0, (f, t) => { seen.push(t); }) === true && seen.length === 40 && near(seen[39], 39 / 25) && G.closed === 40 && G.open === 0, [seen.length, G]);
  ok('… nie mehr als neun Bilder zugleich in der Schlange', G.max <= 10, G.max);
  seen = []; ok('… „genug“ beendet', await new R().run(X0, (f, t) => { seen.push(t); return seen.length < 3; }) === true && seen.length === 3 && G.open === 0, seen);
  G.mode = 'fehler'; ok('… Fehler: nein', await new R().run(X0, () => {}) === false && G.open === 0); G.mode = 'nie'; ok('… nicht unterstützt: nein', await new R().run(X0, () => {}) === false && G.open === 0);
  G.mode = 'gut'; { const k = new R(), w = k.run(X0, () => {}); setTimeout(() => k.close(), 5); ok('… von außen beendet: nein, nichts bleibt offen', await w === false && G.open === 0, G); }
  delete global.VideoDecoder;
  return out;
}
const MUT = [
  ['Ort der Proben im Fragment', 'at += sz; dts += ds;', 'dts += ds;'],
  ['Zeitversatz der B-Bilder', "if (tf & 0x800) { cto = m4i32(d, p); p += 4; }", "if (tf & 0x800) p += 4;"],
  ['Gruppengröße', 'return hi - lo <= cap && t < b + 0.1 ?', 'return t < b + 0.1 ?'],
  ['Stelle in der Gruppe', 'return hi - lo <= cap && t < b + 0.1 ?', 'return hi - lo <= cap ?'],
  ['Verschiebung aus dem Manifest', 'else for (const y of list) y.t += f.shift;', 'else peekAlign(list, f.start);'],
  ['Obergrenze des Stücks', "&& all) { rd.cancel().catch(() => {}); throw m4no('Stück zu groß', 'limit'); }", '&& all) { }'],
  ['Clustergröße unbekannt', 'if (h.id === 0x1f43b675) { p = h.body; continue; }', 'if (h.id === 0x1f43b675 && h.end > 0) { p = h.body; continue; }'],
  ['Lacing', "if (d[b.body + 3] & 6) throw m4no('WebM: ungültiger Block');", ''],
  ['verschlüsselter Block', "if (h.id === 0xaf) throw m4no('verschlüsselt', 'encrypted');", ''],
  ['Codec im WebM', "|| wmText(d, wmOne(t, 0x86)) !== 'V_VP9'", ''],
  ['Schlange des Dekodierers', 'this.d.decodeQueueSize > 8', 'this.d.decodeQueueSize > 800'],
  ['Bild freigeben', '} finally { f.close(); } }, error', '} finally { } }, error'],
  ['Zeitversatz beim Verpacken', 's.cto.push(pts[i] - s.dts[i]);', 's.cto.push(0);'],
  ['Filmzeit beim Verpacken (WebM)', "sz(len), [0xe7, 0x84], u(t0)", "sz(len), [0xe7, 0x84], u(0)"],
  ['Verpacken über der Grenze', "if (r < 0 || r > 32767) throw m4no('WebM: Gruppe zu lang', 'limit');", ''],
  ['Bild vor der Stelle', 'if (T[m] <= t + 0.002) lo = m; else hi = m - 1;', 'if (T[m] <= t + 0.03) lo = m; else hi = m - 1;'],
  ['eigener Lesezugriff vermerkt', 'over = dashOwnRead(u);', 'over = () => {};'],
  ['… und abgemeldet', 'clearTimeout(tm); over();', 'clearTimeout(tm);'],
  ['Zwischenbilder im TS', 'if (!intra && !all) return false;', 'if (!intra) return false;'],
];
(async () => {
  let bad = 0;
  const L = await run(S128);
  L.forEach(([n, v, i]) => { console.log((v ? 'ok   ' : 'ROT  ') + n + (v || i === undefined ? '' : ' → ' + JSON.stringify(i).slice(0, 500))); if (!v) bad++; });
  if (!bad && process.env.MUT !== '0') for (const [n, a, b] of MUT) {
    if (S128.split(a).length !== 2) { console.log('ROT  Rückbau „' + n + '“: Stelle nicht (genau einmal) gefunden'); bad++; continue; }
    let hit = ''; try { hit = ((await run(S128.replace(a, () => b))).find((x) => !x[1]) || [''])[0]; } catch (e) { hit = 'Abbruch ' + String(e.message).slice(0, 60); }
    console.log((hit ? 'ok   ' : 'ROT  ') + 'Rückbau „' + n + '“ fällt auf' + (hit ? ' (' + hit.slice(0, 70) + ')' : '')); if (!hit) bad++;
  }
  fs.rmSync(T, { recursive: true, force: true });
  console.log(bad ? bad + ' ROT' : 'ALLE GRÜN (' + L.length + ' Prüfungen, ' + MUT.length + ' Rückbauten)');
  process.exit(bad ? 1 : 0);
})();
