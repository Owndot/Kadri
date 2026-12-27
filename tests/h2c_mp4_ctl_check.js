// H2-C – Modellprüfer der kontrollierten MP4-Wiedergabe (src/127-player-mp4.js), ohne Browser.
// Lädt das Modul unverändert in eine VM mit Attrappen (fetch, MediaSource/SourceBuffer, Videoelement) und prüft:
//   P  Parser: gültige Dateien (VP9/Opus und H.264/AAC; moov vorn/hinten; fragmentiert) und gezielt beschädigte Strukturen
//      (Größen, Offsets, Tabellen, externe Verweise, Verschlüsselung, Schnittlisten, Listen/Manifeste statt MP4, Grenzen)
//   R  Umpacken: Init + alle Fragmente → Datei → ffprobe: jede Probe (pts/dts je Spur) gleich dem Original samt
//      Schnittliste (B-Frames, AAC-Vorlauf), ffmpeg dekodiert fehlerfrei (nur wenn ffprobe/ffmpeg vorhanden; sonst INVALID)
//   N  Netz: 206-Pflicht und frühes Ende bei ignorierter Range, Content-Range/Länge/Gesamtgröße/Validatoren/Endadresse,
//      If-Range nur gleiches Origin, anonym bei fremdem Origin, fehlende CORS-Freigabe, Liste statt MP4, Zeitüberschreitung,
//      begrenzte Wiederholungen, höchstens ein Abruf gleichzeitig, Abbruch beim Schließen, Spulen an ungepufferte Stellen
//      (nur der Zielabschnitt, nicht die ganze Datei), Element erhält nur blob:.
//   S  Sitzungsmodus (R1): Obergrenze aus der Auswahl, nach der ersten Antwort festgelegt, nur sinkend – anonym begonnene
//      Auswahl bleibt nach Rückleitung zur Seiten-Origin, Wiederholung und Sprung anonym; W → B → W anonym; W → W und
//      direkte Auswahl mit Sitzung; anderer Port = fremde Origin; If-Range davon getrennt.
//   S10–S14 Lebenszyklus: erste Antwort 503 nach Weiterleitung über fremde Origin → Wiederholung anonym; gemeinsame
//      Entscheidung des Öffnungsvorgangs (m4session) über neue Controllerinstanzen, Fehler ohne Antwort, Abbruch mit
//      verspäteter Antwort; direkte Sitzung bleibt erhalten (vollständige Ereignisfolgen: h2c_session_gate_check.js).
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm'), os = require('os'), cp = require('child_process');
const ROOT = path.join(__dirname, '..');
let pass = 0, fail = 0, inv = 0;
const check = (name, ok, info) => { if (ok) pass++; else fail++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (info !== undefined && !ok ? ' — ' + JSON.stringify(info) : '')); };
const invalid = (name, why) => { inv++; console.log('INVALID ' + name + ' — ' + why); };
const src = (f) => fs.readFileSync(path.join(ROOT, 'src', f), 'utf8');
const media = (f) => new Uint8Array(fs.readFileSync(path.join(ROOT, 'tests', 'web', f)));

// ---------- Modul laden ----------
function slice(text, from, to) { const a = text.indexOf(from), b = text.indexOf(to, a + 1); if (a < 0 || b < 0) throw Error('nicht gefunden: ' + from); return text.slice(a, b); }
const s040 = src('040-quellen-netzwerk.js'), s045 = src('045-media-source.js');
const helpers = slice(s045, '  const MEDIA_LIMITS = ', '  const MEDIA_KINDS') + slice(s045, '  function mediaUrlOk(', '  // Typ aus Pfad') +
  'const DASH_ROOT_RE = ' + /const DASH_ROOT_RE = (\/.*\/);/.exec(s040)[1] + ';\n' + slice(s040, '  function mediaProbeType(', '  // H2 P2-1');
const MOD = src('127-player-mp4.js');
const EXPORTS = ['MP4C', 'Mp4Ctl', 'm4session', 'mp4cSupported', 'm4moov', 'm4box', 'm4top', 'm4timeline', 'm4plan', 'm4runs', 'm4frag', 'm4init', 'm4chunk', 'm4moof', 'm4sniff', 'Mp4Reject', 'wmHeader', 'wmPlan', 'wmClusters'];

class FakeURL extends URL {
  static createObjectURL(ms) { const u = 'blob:https://site.test/' + (++FakeURL.n); FakeURL.map.set(u, ms); return u; }
  static revokeObjectURL(u) { FakeURL.revoked.add(u); }
}
FakeURL.n = 0; FakeURL.map = new Map(); FakeURL.revoked = new Set();

function load(env, join) {   // join: Prüfdateien sind klein – kürzere Stücke, damit sie mitten in Abschnitten enden
  const ctx = Object.assign({ IS_KADRI: true, GECKO: false, rawFetch: null, bgMediaHook: () => null, location: { origin: 'https://site.test', href: 'https://site.test/p' },
    URL: FakeURL, TextEncoder, AbortController, performance, setTimeout, clearTimeout, setInterval, clearInterval, console, Uint8Array, DataView,
    Promise, Map, Set, Math, JSON, Error, Object, Array, String, Number, isFinite }, env || {});
  vm.createContext(ctx);
  vm.runInContext(helpers + (typeof join === 'object' ? join.reduce((m, [a, b]) => { if (!m.includes(a)) throw Error('fehlt: ' + a); return m.replace(a, b); }, MOD) : join ? MOD.replace('join: 1 << 20', 'join: ' + join) : MOD) + '\nthis.__x = {' + EXPORTS.join(',') + '};', ctx);
  return Object.assign(ctx.__x, { ctx });
}

// ---------- unabhängige Zeitachse der übergebenen Daten (für die SourceBuffer-Attrappe und Prüfungen) ----------
const u32 = (d, o) => ((d[o] << 24) >>> 0) + (d[o + 1] << 16) + (d[o + 2] << 8) + d[o + 3];
const cc = (d, o) => String.fromCharCode(d[o], d[o + 1], d[o + 2], d[o + 3]);
function boxes(d, s, e) { const out = []; for (let o = s; o + 8 <= e;) { let n = u32(d, o); const t = cc(d, o + 4); let h = 8; if (n === 1) { n = u32(d, o + 8) * 4294967296 + u32(d, o + 12); h = 16; } if (n < 8 || o + n > e) throw Error('Box'); out.push({ t, s: o, b: o + h, e: o + n }); o += n; } return out; }
const kid = (d, b, t) => boxes(d, b.b, b.e).find((x) => x.t === t);
function initScales(d) {   // Spur → {scale, dur(trex)}
  const moov = boxes(d, 0, d.length).find((b) => b.t === 'moov'), out = {};
  for (const tr of boxes(d, moov.b, moov.e).filter((b) => b.t === 'trak')) {
    const tk = kid(d, tr, 'tkhd'), md = kid(d, kid(d, tr, 'mdia'), 'mdhd'), v = d[tk.b], mv = d[md.b];
    out[u32(d, tk.b + (v ? 20 : 12))] = { scale: u32(d, md.b + (mv ? 20 : 12)), dur: 0 };
  }
  const mvex = kid(d, moov, 'mvex');
  if (mvex) for (const t of boxes(d, mvex.b, mvex.e).filter((b) => b.t === 'trex')) { const id = u32(d, t.b + 4); if (out[id]) out[id].dur = u32(d, t.b + 12); }
  return out;
}
function fragTimes(d, sc) {   // je moof: Spur → [Anfang, Ende] in Sekunden (Dekodierzeit + Dauer)
  const out = [];
  for (const m of boxes(d, 0, d.length).filter((b) => b.t === 'moof')) {
    const r = {};
    for (const tf of boxes(d, m.b, m.e).filter((b) => b.t === 'traf')) {
      const th = kid(d, tf, 'tfhd'), fl = u32(d, th.b) & 0xffffff, id = u32(d, th.b + 4), T = sc[id];
      let o = th.b + 8, dd = T.dur;
      if (fl & 1) o += 8; if (fl & 2) o += 4; if (fl & 8) { dd = u32(d, o); o += 4; }
      const td = kid(d, tf, 'tfdt'), base = d[td.b] ? u32(d, td.b + 4) * 4294967296 + u32(d, td.b + 8) : u32(d, td.b + 4);
      let sum = 0;
      for (const tr of boxes(d, tf.b, tf.e).filter((b) => b.t === 'trun')) {
        const f = u32(d, tr.b) & 0xffffff, n = u32(d, tr.b + 4);
        let p = tr.b + 8 + (f & 1 ? 4 : 0) + (f & 4 ? 4 : 0);
        const w = (f & 0x100 ? 4 : 0) + (f & 0x200 ? 4 : 0) + (f & 0x400 ? 4 : 0) + (f & 0x800 ? 4 : 0);
        for (let i = 0; i < n; i++, p += w) sum += f & 0x100 ? u32(d, p) : dd;
      }
      r[id] = [base / T.scale, (base + sum) / T.scale];
    }
    out.push(r);
  }
  return out;
}

// ---------- Attrappen: MediaSource, SourceBuffer, Videoelement ----------
class Ev { constructor() { this.l = {}; } addEventListener(t, f, o) { (this.l[t] = this.l[t] || []).push({ f, once: o && o.once }); } removeEventListener(t, f) { this.l[t] = (this.l[t] || []).filter((x) => x.f !== f); } emit(t) { for (const x of (this.l[t] || []).slice()) { if (x.once) this.removeEventListener(t, x.f); x.f({ type: t }); } } }
function ranges(list) { return { length: list.length, start: (i) => list[i][0], end: (i) => list[i][1] }; }
function merge(list) { list.sort((a, b) => a[0] - b[0]); const o = []; for (const r of list) { const l = o[o.length - 1]; if (l && r[0] <= l[1] + 0.2) l[1] = Math.max(l[1], r[1]); else o.push(r.slice()); } return o; }
class FakeSB extends Ev {
  constructor(ms, type) { super(); this.ms = ms; this.type = type; this.updating = false; this.tr = {}; this.timestampOffset = 0; this.mode = 'segments'; this.appends = []; this.sc = null; }
  appendBuffer(b) {
    if (this.updating) throw Error('InvalidStateError');
    if (this.ms.quota && this.ms.quota()) { const e = Error('quota'); e.name = 'QuotaExceededError'; throw e; }
    this.updating = true; this.appends.push(b.slice());
    if (this.ms.readyState === 'ended') this.ms.readyState = 'open';
    setTimeout(() => {
      try {
        if (!this.sc) this.sc = initScales(b);
        else for (const f of fragTimes(b, this.sc)) for (const id in f) (this.tr[id] = this.tr[id] || []).push([f[id][0] + this.timestampOffset, f[id][1] + this.timestampOffset]);
        for (const id in this.tr) this.tr[id] = merge(this.tr[id]);
        this.updating = false; this.emit('updateend');
      } catch (e) { this.updating = false; this.emit('error'); this.emit('updateend'); }
    }, 0);
  }
  remove(a, b) {
    this.updating = true;
    if (this.ms.readyState === 'ended') this.ms.readyState = 'open';
    for (const id in this.tr) { const o = []; for (const [s, e] of this.tr[id]) { if (e <= a || s >= b) o.push([s, e]); else { if (s < a) o.push([s, a]); if (e > b) o.push([b, e]); } } this.tr[id] = o; }
    setTimeout(() => { this.updating = false; this.emit('updateend'); }, 0);
  }
  buffered() {   // Schnitt über alle Spuren
    const ids = Object.keys(this.tr);
    if (!ids.length) return [];
    let cur = this.tr[ids[0]];
    for (const id of ids.slice(1)) { const o = []; for (const [a, b] of cur) for (const [c, d] of this.tr[id]) { const s = Math.max(a, c), e = Math.min(b, d); if (e > s) o.push([s, e]); } cur = o; }
    return cur;
  }
}
class FakeMS extends Ev {
  constructor() { super(); this.readyState = 'closed'; this.duration = NaN; this.sb = null; }
  static isTypeSupported(t) { return FakeMS.supported(t); }
  addSourceBuffer(t) { this.sb = new FakeSB(this, t); return this.sb; }
  endOfStream() { this.readyState = 'ended'; this.eos = (this.eos || 0) + 1; }
}
FakeMS.supported = () => true;
class FakeVideo extends Ev {
  constructor() { super(); this.attr = {}; this.srcLog = []; this.currentTime = 0; this.seeking = false; this.ms = null; }
  set src(u) { this.srcLog.push(u); this.attr.src = u; const ms = FakeURL.map.get(u); if (ms) { this.ms = ms; setTimeout(() => { ms.readyState = 'open'; ms.emit('sourceopen'); }, 0); } }
  get src() { return this.attr.src || ''; }
  getAttribute(n) { return this.attr[n] === undefined ? null : this.attr[n]; }
  removeAttribute(n) { delete this.attr[n]; if (n === 'src') this.ms = null; }
  load() { this.loads = (this.loads || 0) + 1; }
  get buffered() { return ranges(this.ms && this.ms.sb ? this.ms.sb.buffered() : []); }
  get readyState() { const b = this.buffered; for (let i = 0; i < b.length; i++) if (b.start(i) <= this.currentTime + 0.05 && b.end(i) > this.currentTime + 0.5) return 4; return this.ms && this.ms.sb && this.ms.sb.sc ? 1 : 0; }
  seek(t) { this.currentTime = t; this.seeking = true; setTimeout(() => { this.emit('seeking'); this.seeking = false; }, 0); }
}

// ---------- Attrappe Server/fetch ----------
// opt: { data, url, final (Weiterleitungsziel beim ersten Abruf), cors (Content-Range lesbar), etag, lm, type, mutate(req) }
function server(opt) {
  const S = { log: [], inflight: 0, maxInflight: 0, sent: 0, read: 0 };
  S.fetch = async (url, init) => {
    const h = init.headers || {}, req = { url, range: h.Range || '', ifRange: h['If-Range'] || '', cred: init.credentials, redirect: init.redirect, cache: init.cache, n: S.log.length };
    S.log.push(req);
    S.inflight++; S.maxInflight = Math.max(S.maxInflight, S.inflight);
    try {
      if (opt.delay) await new Promise((r, j) => { const t = setTimeout(r, opt.delay(req)); if (init.signal) init.signal.addEventListener('abort', () => { clearTimeout(t); const e = Error('aborted'); e.name = 'AbortError'; j(e); }); });
      if (init.signal && init.signal.aborted) { const e = Error('aborted'); e.name = 'AbortError'; throw e; }
      let r = { status: 206, data: opt.data, url: req.n === 0 && opt.final ? opt.final : url, hd: {} };
      const m = /^bytes=(\d+)-(\d+)$/.exec(req.range);
      const total = r.data.length;
      if (m) { const a = +m[1], b = Math.min(+m[2], total - 1); r.body = r.data.subarray(a, b + 1); r.hd['Content-Range'] = 'bytes ' + a + '-' + b + '/' + total; }
      else { r.status = 200; r.body = r.data; }
      if (opt.etag) r.hd.ETag = opt.etag;
      if (opt.lm) r.hd['Last-Modified'] = opt.lm;
      r.hd['Content-Type'] = opt.type || 'video/mp4';
      r.hd['Content-Length'] = String(r.body.length);
      if (opt.mutate) r = opt.mutate(req, r) || r;
      if (r.throw) throw new TypeError('Failed to fetch');
      if (opt.cors === false) delete r.hd['Content-Range'];
      const body = r.body;
      let pos = 0;
      const stream = new ReadableStream({
        async pull(c) { if (r.drip && pos) { await Promise.race([r.drip(pos), new Promise((z) => init.signal && init.signal.addEventListener('abort', z))]); if (init.signal && init.signal.aborted) { const e = Error('aborted'); e.name = 'AbortError'; c.error(e); return; } } if (r.errAfter !== undefined && pos >= r.errAfter) { c.error(new TypeError('network error')); return; } if (pos >= body.length) { c.close(); return; } const n = Math.min(16384, body.length - pos); c.enqueue(body.slice(pos, pos + n)); pos += n; S.sent += n; },
        cancel() { S.cancelled = (S.cancelled || 0) + 1; },
      }, { highWaterMark: 0 });
      const hd = new Map(Object.entries(r.hd).map(([k, v]) => [k.toLowerCase(), v]));
      // Antworttyp wie fetch: 'basic' nur, wenn die ganze Kette in der Seiten-Origin blieb (opt.rtype überschreibt, z. B.
      // W → B → W = 'cors'; null = unbekannt); redirected nur beim ersten Abruf mit Weiterleitung
      const redirected = req.n === 0 && !!opt.final;
      const rtype = 'rtype' in opt && req.n === 0 ? opt.rtype : new URL(r.url).origin === 'https://site.test' && new URL(url).origin === 'https://site.test' ? 'basic' : 'cors';
      return { status: r.status, url: r.url, redirected, type: rtype === null ? undefined : rtype, headers: { get: (k) => (hd.has(k.toLowerCase()) ? hd.get(k.toLowerCase()) : null) }, body: stream, bodyUsed: false };
    } finally { S.inflight--; }
  };
  return S;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(fn, ms) { const t = Date.now() + (ms || 4000); while (Date.now() < t) { if (fn()) return true; await sleep(10); } return !!fn(); }

// ---------- Ablauf ----------
async function openWith(file, opt) {
  const S = server(Object.assign({ data: file }, opt || {}));
  const M = load({ rawFetch: S.fetch, MediaSource: FakeMS }, opt && opt.join);
  const v = new FakeVideo(), ev = { ready: 0, fail: null, types: [], modes: [] };
  const url = (opt && opt.url) || 'https://site.test/v.mp4';
  let ok = true;
  const c = new M.Mp4Ctl(v, url, { allowed: (x) => ok && /^https:\/\//.test(x), onReady: () => ev.ready++, onFail: (why, kind) => { ev.fail = { why, kind }; }, noteType: (k) => ev.types.push(k),
    room: opt && opt.room, patience: opt && opt.patience, anonOnly: !!(opt && opt.anonOnly), onMode: (fin, cred) => ev.modes.push([fin, cred]), session: (opt && opt.session) || undefined });
  c.open();
  return { S, M, v, ev, c, deny: () => { ok = false; } };
}

async function main() {
  const files = { vp_fs: media('h2b/prog_fs.mp4'), vp_tail: media('h2b/prog_tail.mp4'), vp_frag: media('h2b/frag.mp4'),
    avc_fs: media('h2c/avc_fs.mp4'), avc_tail: media('h2c/avc_tail.mp4'), avc_frag: media('h2c/avc_frag.mp4') };

  // ---------- P: gültige Dateien ----------
  for (const [k, f] of Object.entries(files)) {
    const t = await openWith(f);
    const ok = await until(() => t.ev.ready || t.ev.fail);
    await until(() => t.v.buffered.length && t.v.buffered.end(0) > 10, 3000);
    check('P ' + k + ': geöffnet, Init + Fragmente angehängt, Puffer ≥ 10 s ab 0, Element nur blob:',
      ok && t.ev.ready === 1 && !t.ev.fail && t.v.buffered.length > 0 && t.v.buffered.start(0) < 0.2 && t.v.buffered.end(0) > 10 &&
      t.v.srcLog.length === 1 && /^blob:/.test(t.v.srcLog[0]) && FakeURL.revoked.has(t.v.srcLog[0]),
      { ready: t.ev.ready, fail: t.ev.fail, buf: t.v.buffered.length ? [t.v.buffered.start(0), t.v.buffered.end(0)] : null, src: t.v.srcLog, stats: t.c.stats });
    check('P ' + k + ': Pufferziel begrenzt (≤ ' + (24 + 4) + ' s voraus, nicht die ganze Datei gelesen)',
      t.v.buffered.end(0) <= 24 + 4 && t.S.sent < f.length, { end: t.v.buffered.end(0), sent: t.S.sent, total: f.length });
    check('P ' + k + ': höchstens ein Abruf gleichzeitig', t.S.maxInflight === 1 && t.c.stats.maxInflight === 1, t.S.maxInflight);
    t.c.close();
  }
  const codecs = {};
  for (const k of ['vp_fs', 'avc_fs', 'avc_frag']) {
    const t = await openWith(files[k]); await until(() => t.ev.ready || t.ev.fail); codecs[k] = t.c.stats.codecs; t.c.close();
  }
  // Erwartung unabhängig aus den Bytes: vpcC (Profil, Stufe, Bittiefe), avcC (Profil, Kompatibilität, Stufe), esds (AOT)
  const at = (d, tag) => { for (let i = 4; i + 4 < d.length; i++) if (d[i] === tag.charCodeAt(0) && cc(d, i) === tag) return i + 4; return -1; };
  const pad = (x) => (x < 10 ? '0' : '') + x, hx = (x) => (x < 16 ? '0' : '') + x.toString(16);
  const vp = files.vp_fs, vo = at(vp, 'vpcC') + 4, av = files.avc_fs, ao = at(av, 'avcC');
  const wantVp = 'vp09.' + pad(vp[vo]) + '.' + pad(vp[vo + 1]) + '.' + pad(vp[vo + 2] >> 4) + ', opus';
  const wantAvc = 'avc1.' + hx(av[ao + 1]) + hx(av[ao + 2]) + hx(av[ao + 3]) + ', mp4a.40.2';
  check('P Codec-Zeichenketten aus vpcC/avcC/esds (unabhängig aus den Bytes gelesen: ' + wantVp + ' | ' + wantAvc + ')',
    codecs.vp_fs === wantVp && codecs.avc_fs === wantAvc && codecs.avc_frag === wantAvc, codecs);

  // ---------- Zeitlage: erstes Bild nie vor null, für jede übliche Bildrate und Zeitskala (B-Bilder: 1–2 Bilder Vorlauf) ----------
  {
    const T = load({}), bad = [];
    let n = 0;
    for (const [scale, dur] of [[12288, 512], [24000, 1001], [12800, 512], [15360, 512], [30000, 1001], [25600, 512], [60000, 1001], [90000, 3000], [90000, 3003], [600, 20], [1000, 33], [48000, 1024], [44100, 1024]]) for (const lead of [0, 1, 2, 3]) {
      const c = 40, s = { count: c, dts: [], dur: [], cto: [], sync: [], size: [] };
      for (let i = 0; i < c; i++) { s.dts.push(i * dur); s.dur.push(dur); s.cto.push(lead * dur); s.sync.push(i ? 0 : 1); s.size.push(10); }
      const t = { scale, shift: -lead * dur, handler: 'vide', s }, info = { sel: [t] };
      T.m4timeline(info); n++;
      const us = Math.floor((s.cto[0] + t.dshift) * 1e6 / scale) - Math.round(info.offset * 1e6);
      if (us < 0 || us > 1e6 / scale + 1) bad.push([scale, lead, us]);
    }
    check('Zeitlage: erstes Bild liegt nach dem Ausgleich nie vor null (' + n + ' Kombinationen, Mikrosekunden)', !bad.length, bad);
  }

  // ---------- P: beschädigte Strukturen (Parser direkt, auf dem echten moov) ----------
  const M = load({});
  // Unabhängig vom Browserprofil: jede Indexgruppe der echten Testdatei
  // einschließlich des letzten Opus-Blocks sowie gezielte Strukturfehler.
  const wm = media('clip.webm');
  const readWM = (d) => M.wmHeader(d.subarray(0, M.MP4C.head), d.length);
  const infoWM = readWM(wm), cues = wm.subarray(infoWM.cues), planWM = M.wmPlan(cues, infoWM);
  check('W VP9 und Opus, lückenlose Clustergruppen und vollständiges Ende', infoWM.video && infoWM.audio &&
    planWM.length > 1 && planWM.at(-1).hi === infoWM.cues &&
    planWM.every(g => M.wmClusters(wm.subarray(g.lo, g.hi), g, infoWM).length === g.hi - g.lo));
  function rejectWM(name, fn) {
    let rejected = false;
    try { fn(); } catch (e) { rejected = e instanceof M.Mp4Reject; }
    check('W Ablehnung: ' + name, rejected);
  }
  const header = wm.slice(0, M.MP4C.head);
  function altered(tag, replacement) {
    const pos = Buffer.from(header).indexOf(Buffer.from(tag));
    if (pos < 0) throw Error('WebM-Testfeld fehlt');
    const changed = header.slice();
    changed.set(replacement, pos);
    return M.wmHeader(changed, wm.length);
  }
  rejectWM('fremder Dokumenttyp', () => altered('webm', [0]));
  rejectWM('unbekannter Videocodec', () => altered('V_VP9', [0]));
  rejectWM('defekter Opus-Kopf', () => altered('OpusHead', [0]));
  rejectWM('ContentEncodings statt CodecPrivate', () => altered([0x63, 0xa2], [0x6d, 0x80]));
  rejectWM('abweichende Segmentlänge', () => M.wmHeader(header, wm.length + 1));
  rejectWM('unvollständige Cues', () => M.wmPlan(cues.subarray(0, cues.length - 1), infoWM));
  rejectWM('fremde Spur im Index', () => M.wmPlan(cues, { ...infoWM, video: infoWM.audio }));
  const g = planWM[0], cluster = wm.slice(g.lo, g.hi);
  rejectWM('anderes Sprungziel', () => M.wmClusters(cluster, { ...g, t: g.t + 0.1 }, infoWM));
  rejectWM('abgeschnittenes Cluster', () => M.wmClusters(cluster.subarray(0, cluster.length - 1), g, infoWM));
  const topOf = (d, t) => boxes(d, 0, d.length).find((b) => b.t === t);
  const parse = (d) => {   // wie open(): moov als eigener Puffer
    const mv = topOf(d, 'moov'), md = d.slice(mv.s, mv.e);
    return M.m4moov(md, M.m4box(md, 0, md.length), { boxes: 0, samples: 0 }, d.length, { start: mv.s, end: mv.e });
  };
  const rejects = (name, d, kind) => {
    let e = null;
    try { parse(d); } catch (x) { e = x; }
    check('P Ablehnung: ' + name + (kind ? ' (' + kind + ')' : ''), !!e && e instanceof M.Mp4Reject && (!kind || e.kind === kind), e ? { why: e.why || e.message, kind: e.kind } : 'angenommen');
  };
  const pathTo = (d, ...ts) => { let b = topOf(d, ts[0]); for (const t of ts.slice(1)) { b = boxes(d, b.b, b.e).find((x) => x.t === t); if (!b) return null; } return b; };
  const w32 = (d, o, x) => { d[o] = x >>> 24; d[o + 1] = (x >> 16) & 255; d[o + 2] = (x >> 8) & 255; d[o + 3] = x & 255; };
  const mut = (base, fn) => { const d = base.slice(); fn(d); return d; };
  const A = files.avc_fs;
  const vtrak = (d) => boxes(d, topOf(d, 'moov').b, topOf(d, 'moov').e).filter((b) => b.t === 'trak')[0];
  const stblOf = (d, tr) => { let b = tr; for (const t of ['mdia', 'minf', 'stbl']) b = kid(d, b, t); return b; };
  check('P gültig: H.264/AAC-moov wird angenommen', (() => { try { return parse(A).sel.length === 2; } catch (e) { return e.message; } })());
  rejects('Box über das Elternende hinaus (stsz größer als stbl)', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stsz'); w32(d, s.s, s.e - s.s + 4096); }));
  rejects('Probenanzahl größer als die Tabelle', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stsz'); w32(d, s.b + 8, u32(d, s.b + 8) + 1000); }));
  rejects('Probenanzahl über der Grenze (feste Größe)', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stsz'); w32(d, s.b + 4, 100); w32(d, s.b + 8, 2000000); }), 'limit');
  rejects('Abschnittsadresse außerhalb der Datei (stco)', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stco'); w32(d, s.b + 8 + 4 * 3, 0x7ffffff0); }));
  rejects('Abschnittsadresse zeigt in den Filmkopf', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stco'); w32(d, s.b + 8, topOf(d, 'moov').s + 16); }));
  rejects('Abschnittstabelle: Beschreibungsindex ≠ 1', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stsc'); w32(d, s.b + 16, 2); }));
  rejects('Zeittabelle kürzer als Probentabelle', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stts'); w32(d, s.b + 8, u32(d, s.b + 8) - 5); }));
  rejects('Kompositionstabelle passt nicht', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'ctts'); w32(d, s.b + 8, u32(d, s.b + 8) + 7); }));
  rejects('Schlüsselbildtabelle nicht aufsteigend', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stss'); w32(d, s.b + 12, 1); }));
  rejects('externer Datenverweis (dref url ohne Flag 1)', mut(A, (d) => { const di = kid(d, kid(d, kid(d, vtrak(d), 'mdia'), 'minf'), 'dinf'), dr = kid(d, di, 'dref'), e = boxes(d, dr.b + 8, dr.e)[0]; d[e.b + 3] = 0; }), 'external');
  rejects('verschlüsselte Probenbeschreibung (encv)', mut(A, (d) => { const sd = kid(d, stblOf(d, vtrak(d)), 'stsd'); d.set([0x65, 0x6e, 0x63, 0x76], sd.b + 8 + 4); }), 'encrypted');
  rejects('nicht erlaubter Codec (hvc1)', mut(A, (d) => { const sd = kid(d, stblOf(d, vtrak(d)), 'stsd'); d.set([0x68, 0x76, 0x63, 0x31], sd.b + 8 + 4); }), 'codec');
  rejects('Schnittliste mit zwei Inhaltsabschnitten', mut(A, (d) => { const el = kid(d, kid(d, vtrak(d), 'edts'), 'elst'); w32(d, el.b + 4, 2); }));
  rejects('Schnittliste mit Rate ≠ 1', mut(A, (d) => { const el = kid(d, kid(d, vtrak(d), 'edts'), 'elst'); d[el.b + 8 + 8] = 2; }));
  rejects('Zeitbasis 0 (mdhd)', mut(A, (d) => { const md = kid(d, kid(d, vtrak(d), 'mdia'), 'mdhd'); w32(d, md.b + (d[md.b] ? 20 : 12), 0); }));
  rejects('Box ohne Größenangabe (Größe 0) in der Tiefe', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stss'); w32(d, s.s, 0); }));
  rejects('64-Bit-Größe jenseits des Bereichs', mut(A, (d) => { const s = kid(d, stblOf(d, vtrak(d)), 'stss'); w32(d, s.s, 1); }));
  rejects('Spurkennung doppelt', mut(A, (d) => { const t = boxes(d, topOf(d, 'moov').b, topOf(d, 'moov').e).filter((b) => b.t === 'trak'); const a = kid(d, t[0], 'tkhd'), b = kid(d, t[1], 'tkhd'); w32(d, b.b + (d[b.b] ? 20 : 12), u32(d, a.b + (d[a.b] ? 20 : 12))); }));
  // Sniffing und oberste Ebene (über open(): eigener Server liefert präparierte Bytes)
  const hls = new TextEncoder().encode('#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:4,\nseg0.ts\n');
  const mpd = new TextEncoder().encode('<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static"></MPD>');
  const webm = new Uint8Array([0x1a, 0x45, 0xdf, 0xa3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
  for (const [name, data, kind, typ] of [['HLS-Liste unter .mp4', hls, 'hls'], ['DASH-MPD unter .mp4', mpd, 'dash'], ['WebM', webm, 'codec'],
    ['HLS per Content-Type (Körper MP4)', A, 'hls', 'application/vnd.apple.mpegurl'],
    ['kein ftyp am Anfang', mut(A, (d) => d.set([0x66, 0x72, 0x65, 0x65], 4)), 'format'],
    ['unbekannte Box auf oberster Ebene', mut(A, (d) => { const fr = topOf(d, 'free'); d.set([0x78, 0x78, 0x78, 0x78], fr.s + 4); }), 'format'],
    ['Filmkopf über das Dateiende', mut(A, (d) => { const mv = topOf(d, 'moov'); w32(d, mv.s, d.length); }), 'format']]) {
    const t = await openWith(data, typ ? { type: typ } : {});
    await until(() => t.ev.fail || t.ev.ready);
    check('P Ablehnung über open(): ' + name + ' → ' + kind + ', kein Anhängen, kein Element-src', !!t.ev.fail && t.ev.fail.kind === kind && !t.ev.ready && t.v.srcLog.length === 0 &&
      (kind === 'hls' || kind === 'dash' ? t.ev.types[0] === kind : true), { fail: t.ev.fail, types: t.ev.types, src: t.v.srcLog });
  }
  // fragmentiert: moof-Prüfung
  const F = files.avc_frag;
  const fragRejects = (name, fn, kind) => {
    const d = mut(F, fn);
    return (async () => {
      const t = await openWith(d);
      await until(() => t.ev.fail || (t.v.buffered.length && t.v.buffered.end(0) > 10), 3000);
      check('P Ablehnung Fragment: ' + name, !!t.ev.fail && (!kind || t.ev.fail.kind === kind), { fail: t.ev.fail, stats: t.c.stats });
      t.c.close();
    })();
  };
  const moofs = (d) => boxes(d, 0, d.length).filter((b) => b.t === 'moof');
  const traf0 = (d) => kid(d, moofs(d)[0], 'traf');
  await fragRejects('Datenlage außerhalb von mdat', (d) => { const tr = kid(d, traf0(d), 'trun'); w32(d, tr.b + 8, 0x7fff0000); });
  await fragRejects('absolute Datenlage (base-data-offset)', (d) => { const th = kid(d, traf0(d), 'tfhd'); d[th.b + 3] |= 1; });
  await fragRejects('Verschlüsselungsdaten (senc)', (d) => { const th = kid(d, traf0(d), 'tfhd'); d.set([0x73, 0x65, 0x6e, 0x63], th.s + 4); }, 'encrypted');
  await fragRejects('unbekannte Spur im Fragment', (d) => { const th = kid(d, traf0(d), 'tfhd'); w32(d, th.b + 4, 77); });
  await fragRejects('Fragmentindex (tfra) zeigt außerhalb', (d) => { const mf = boxes(d, 0, d.length).find((b) => b.t === 'mfra'), tf = kid(d, mf, 'tfra'); const v = d[tf.b]; w32(d, tf.b + 16 + (v ? 12 : 4), 5); });

  // ---------- R: Umpacken gegen das Original (ffprobe) ----------
  const probe = (() => { try { cp.execFileSync('ffprobe', ['-version'], { stdio: 'ignore' }); return true; } catch (e) { return false; } })();
  for (const k of ['avc_fs', 'avc_tail', 'vp_fs']) {
    if (!probe) { invalid('R ' + k, 'ffprobe fehlt'); continue; }
    const d = files[k], mv = topOf(d, 'moov'), md = d.slice(mv.s, mv.e);
    const info = M.m4moov(md, M.m4box(md, 0, md.length), { boxes: 0, samples: 0 }, d.length, { start: mv.s, end: mv.e });
    M.m4timeline(info);
    const segs = M.m4plan(info), parts = [M.m4init(md, info)];
    let seq = 1, maxSeg = 0;
    for (const s of segs) {
      const runs = M.m4runs(s);
      for (const r of runs) r.d = d.subarray(r.lo, r.hi);
      const fr = M.m4frag(seq++, s, runs);
      maxSeg = Math.max(maxSeg, fr.length);
      parts.push(fr);
    }
    const tmp = path.join(os.tmpdir(), 'h2c-remux-' + process.pid + '-' + k + '.mp4');
    fs.writeFileSync(tmp, Buffer.concat(parts.map((x) => Buffer.from(x))));
    const orig = path.join(ROOT, 'tests', 'web', k.startsWith('vp') ? 'h2b' : 'h2c', k.replace('vp_', 'prog_').replace('avc_', 'avc_') + '.mp4');
    const pk = (f) => {
      const j = JSON.parse(cp.execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'packet=stream_index,pts_time,dts_time,flags', '-of', 'json', f]).toString());
      const by = {};
      for (const p of j.packets) (by[p.stream_index] = by[p.stream_index] || []).push([+p.pts_time, +p.dts_time, p.flags]);
      return by;
    };
    const a = pk(orig), b = pk(tmp), off = info.offset;
    let worst = 0, n = 0, keys = 0;
    for (const si of Object.keys(a)) {
      const pa = a[si].map((x) => x[0]).sort((x, y) => x - y), pb = (b[si] || []).map((x) => x[0] - off).sort((x, y) => x - y);
      if (pa.length !== pb.length) { worst = Infinity; break; }
      for (let i = 0; i < pa.length; i++) { worst = Math.max(worst, Math.abs(pa[i] - pb[i])); n++; }
      keys += (b[si] || []).filter((x) => x[2].includes('K')).length;
    }
    check('R ' + k + ': jede Probe (' + n + ') mit derselben Präsentationszeit wie im Original (Schnittliste angewandt, Ausgleich ' + off + ' s), Abweichung < 1 ms',
      worst < 0.001, { worst, offset: off, segs: segs.length });
    // Chrome verwirft ein Bild vor null samt allen abhängigen: Nach dem Ausgleich darf keins, das im Original ab null liegt, davor liegen
    const before = info.sel.filter((t) => t.handler === 'vide').map((t) => { let m = Infinity; for (let i = 0; i < t.s.count; i++) if (t.s.dts[i] + t.s.cto[i] + t.shift >= 0) m = Math.min(m, (t.s.dts[i] + t.s.cto[i] + t.dshift) / t.scale); return Math.round(m * 1e6) - Math.round(off * 1e6); });
    check('R ' + k + ': erstes Bild nicht vor null (µs)', before.every((x) => x >= 0), before);
    let dec = '';
    try { dec = cp.execFileSync('ffmpeg', ['-v', 'error', '-i', tmp, '-f', 'null', '-'], { stdio: ['ignore', 'pipe', 'pipe'] }).toString(); } catch (e) { dec = 'Fehler ' + (e.stderr || e.message); }
    check('R ' + k + ': ffmpeg dekodiert das Umgepackte fehlerfrei, Abschnitte ≤ Grenze, Sprungmarken an Schlüsselbildern', dec === '' && maxSeg <= M.MP4C.seg + 4096 &&
      segs.filter((s) => s.key).length >= 10, { dec: dec.slice(0, 200), maxSeg, keySegs: segs.filter((s) => s.key).length });
    fs.unlinkSync(tmp);
  }

  // ---------- N: Netz und Ablauf ----------
  const V = files.avc_fs;
  {
    const t = await openWith(V, { mutate: (req, r) => (req.n === 0 ? Object.assign(r, { status: 200, body: r.data }) : r) });
    await until(() => t.ev.fail);
    await sleep(50);
    check('N1 Range ignoriert (200 auf den ersten Abruf): sofort abgebrochen, gelesen 0 Bytes, kein weiterer Abruf, kein Anhängen',
      t.ev.fail && t.ev.fail.kind === 'range' && t.c.stats.read === 0 && t.S.log.length === 1 && t.S.sent <= 16384 && !t.v.srcLog.length,
      { fail: t.ev.fail, read: t.c.stats.read, sent: t.S.sent, req: t.S.log.length });
  }
  {
    const t = await openWith(V, { cors: false, url: 'https://cdn.other.test/v.mp4' });
    await until(() => t.ev.fail);
    check('N2 fremdes Origin ohne lesbare Content-Range (CORS): abgelehnt (access), anonym (credentials omit), kein Wiederholungsversuch',
      t.ev.fail && t.ev.fail.kind === 'access' && t.S.log.length === 1 && t.S.log[0].cred === 'omit', { fail: t.ev.fail, log: t.S.log });
  }
  {
    const t = await openWith(V, { mutate: (req, r) => { if (req.n === 0) { const e = new TypeError('x'); throw e; } return r; } });
    await until(() => t.ev.fail);
    check('N3 erster Abruf scheitert (CORS/Netz, nicht unterscheidbar): abgelehnt ohne Wiederholung', t.ev.fail && t.ev.fail.kind === 'access' && t.S.log.length === 1, { fail: t.ev.fail, n: t.S.log.length });
  }
  for (const [name, mutate, kind] of [
    ['Gesamtgröße wechselt', (req, r) => { if (req.n >= 2) r.hd['Content-Range'] = r.hd['Content-Range'].replace(/\/\d+$/, '/' + (r.data.length + 10)); }, 'changed'],
    ['ETag wechselt', (req, r) => { r.hd.ETag = req.n >= 2 ? '"v2"' : '"v1"'; }, 'changed'],
    ['Last-Modified wechselt', (req, r) => { r.hd['Last-Modified'] = req.n >= 2 ? 'Tue, 02 Jan 2024 00:00:00 GMT' : 'Mon, 01 Jan 2024 00:00:00 GMT'; }, 'changed'],
    ['Content-Range-Anfang passt nicht', (req, r) => { if (req.n >= 2) r.hd['Content-Range'] = r.hd['Content-Range'].replace(/bytes (\d+)/, (m, a) => 'bytes ' + (+a + 1)); }, 'range'],
    ['Körper länger als angegeben', (req, r) => { if (req.n >= 2) { const b = new Uint8Array(r.body.length + 100); b.set(r.body); r.body = b; r.hd['Content-Length'] = String(r.body.length - 100); } }, 'range'],
    ['Content-Length passt nicht', (req, r) => { if (req.n >= 2) r.hd['Content-Length'] = '7'; }, 'range'],
    ['Antwort von anderer Adresse', (req, r) => { if (req.n >= 2) r.url = 'https://site.test/other.mp4'; }, 'changed'],
    ['vollständige Antwort (200) mitten in der Wiedergabe', (req, r) => { if (req.n >= 2) { r.status = 200; r.body = r.data; } }, 'changed'],
    ['HLS-Typ mitten in der Wiedergabe', (req, r) => { if (req.n >= 2) r.hd['Content-Type'] = 'application/vnd.apple.mpegurl'; }, 'hls'],
    ['Zugriff abgelehnt (403) mitten in der Wiedergabe', (req, r) => { if (req.n >= 2) { r.status = 403; delete r.hd['Content-Range']; } }, 'access'],
  ]) {
    const t = await openWith(V, { etag: '"v1"', mutate });
    await until(() => t.ev.fail, 4000);
    check('N4 ' + name + ' → Abbruch (' + kind + '), nichts aus der abweichenden Antwort angehängt, Element zurückgesetzt',
      t.ev.fail && t.ev.fail.kind === kind && t.c.dead && t.v.getAttribute('src') === null, { fail: t.ev.fail, dead: t.c.dead, src: t.v.getAttribute('src') });
  }
  {
    const t = await openWith(V, { etag: '"abc"' });
    await until(() => t.S.log.length >= 4);
    const t2 = await openWith(V, { etag: '"abc"', url: 'https://cdn.other.test/v.mp4' });
    await until(() => t2.S.log.length >= 4);
    const t3 = await openWith(V, { etag: 'W/"abc"' });
    await until(() => t3.S.log.length >= 4);
    check('N5 If-Range nur bei gleichem Origin und starkem ETag; Folgeabrufe ohne Weiterleitung, ohne Cache; fremd anonym',
      t.S.log[0].ifRange === '' && t.S.log.slice(1).every((r) => r.ifRange === '"abc"' && r.redirect === 'error') && t.S.log.every((r) => r.cred === 'same-origin' && r.cache === 'no-store') &&
      t2.S.log.every((r) => r.ifRange === '' && r.cred === 'omit') && t3.S.log.every((r) => r.ifRange === ''),
      { same: t.S.log.slice(0, 3), other: t2.S.log.slice(0, 2), weak: t3.S.log.slice(0, 2) });
    [t, t2, t3].forEach((x) => x.c.close());
  }
  {
    const t = await openWith(V, { final: 'https://cdn2.site.test/real.mp4' });
    await until(() => t.S.log.length >= 3);
    check('N6 Weiterleitung nur beim ersten Abruf; danach genau die Endadresse (geprüft über allowed)', t.S.log.slice(1).every((r) => r.url === 'https://cdn2.site.test/real.mp4'), t.S.log.slice(0, 3));
    t.c.close();
    const t2 = await openWith(V, { final: 'http://insecure.test/real.mp4' });
    await until(() => t2.ev.fail);
    check('N6b Weiterleitung zu einer nicht zulässigen Adresse → abgelehnt (access), kein zweiter Abruf', t2.ev.fail && t2.ev.fail.kind === 'access' && t2.S.log.length === 1, { fail: t2.ev.fail, n: t2.S.log.length });
  }
  {
    let n503 = 0;
    const t = await openWith(V, { mutate: (req, r) => { if (req.n === 2 && n503++ < 1) { r.status = 503; delete r.hd['Content-Range']; } } });
    await until(() => t.v.buffered.length && t.v.buffered.end(0) > 10, 5000);
    check('N7 vorübergehender Serverfehler (503): eine Wiederholung, danach weiter', !t.ev.fail && t.c.stats.retries === 1, { fail: t.ev.fail, retries: t.c.stats.retries });
    t.c.close();
    const t2 = await openWith(V, { mutate: (req, r) => { if (req.n >= 2) { r.status = 503; delete r.hd['Content-Range']; } } });
    await until(() => t2.ev.fail, 15000);
    check('N7b dauerhafter Serverfehler: höchstens ' + (1 + 2) + ' Versuche je Bereich, dann Abbruch (transient)', t2.ev.fail && t2.ev.fail.kind === 'transient' && t2.S.log.length <= 2 + 3, { fail: t2.ev.fail, n: t2.S.log.length });
  }
  {
    const M2 = load({});
    const T = M2.MP4C.timeout;
    check('N8 Zeitgrenze je Abruf gesetzt (15 s), Wiederholungen je Abruf 2, gesamt 8', T === 15000 && M2.MP4C.retries === 2 && M2.MP4C.retryBudget === 8);
    // Zeitüberschreitung: dieselbe Mechanik (AbortController nach MP4C.timeout), nur die Frist in der VM verkürzt
    const S0 = server({ data: V, delay: (req) => (req.n === 1 ? 60000 : 0) });
    const fast = (f, ms, ...x) => setTimeout(f, ms === T ? 80 : ms, ...x);
    const Mt = load({ rawFetch: S0.fetch, MediaSource: FakeMS, setTimeout: fast });
    const vt = new FakeVideo(); let ft = null;
    const ct = new Mt.Mp4Ctl(vt, 'https://site.test/v.mp4', { allowed: () => true, onFail: (w, k) => { ft = { w, k }; } });
    ct.open();
    await until(() => S0.log.length >= 4 || ft, 4000);
    check('N8b Zeitüberschreitung eines Abrufs: abgebrochen und genau einmal wiederholt (vorübergehend), danach weiter',
      ct.stats.retries === 1 && S0.log.length >= 3 && S0.log[1].range === S0.log[2].range && !ft, { retries: ct.stats.retries, ft, log: S0.log.slice(0, 3).map((r) => r.range) });
    ct.close();
    const S = server({ data: V, delay: (req) => (req.n === 0 ? 60000 : 0) });
    const Mx = load({ rawFetch: S.fetch, MediaSource: FakeMS });
    const v = new FakeVideo(); let fl = null;
    const c = new Mx.Mp4Ctl(v, 'https://site.test/v.mp4', { allowed: () => true, onFail: (w, k) => { fl = { w, k }; } });
    const t0 = Date.now();
    c.open();
    await sleep(100);
    c.close();
    await sleep(100);
    check('N9 Schließen während eines hängenden Abrufs: Abruf abgebrochen, kein Fehlerbericht, keine weiteren Abrufe, kein Element-src',
      fl === null && S.log.length === 1 && v.srcLog.length === 0 && c.dead && Date.now() - t0 < 2000, { fl, n: S.log.length });
  }
  {
    // Spulen an eine nicht gepufferte Stelle: nur der Zielabschnitt wird gelesen
    const t = await openWith(V);
    await until(() => t.v.buffered.length && t.v.buffered.end(0) > 20, 4000);
    const before = t.S.log.length, sentBefore = t.S.sent;
    t.v.seek(33.3);
    const ok = await until(() => { const b = t.v.buffered; for (let i = 0; i < b.length; i++) if (b.start(i) <= 33.3 && b.end(i) > 35) return true; return false; }, 4000);
    const ranges2 = t.S.log.slice(before).map((r) => r.range);
    const segAt = t.c.segs.findIndex((s) => s.t1 > 33.3);
    const lo = Math.min(...ranges2.map((r) => +/=(\d+)/.exec(r)[1]));
    check('N10 Spulen auf 33,3 s (ungepuffert): Ziel gepuffert, erster neuer Abruf beim Zielabschnitt (nicht dazwischen), Zwischenbereich nicht gelesen, ≤ 1 Abbruch',
      ok && t.c.stats.seeks === 1 && lo >= t.c.segs[Math.max(0, segAt - 1)].parts[0].t.s.off[t.c.segs[Math.max(0, segAt - 1)].parts[0].a] - 65536 && t.S.sent - sentBefore < V.length / 2,
      { ok, seeks: t.c.stats.seeks, ranges: ranges2.slice(0, 4), sentDelta: t.S.sent - sentBefore });
    // zurück an den Anfang (Puffer dort schon verworfen?) und Pufferfenster
    t.v.seek(1);
    const ok2 = await until(() => { const b = t.v.buffered; for (let i = 0; i < b.length; i++) if (b.start(i) <= 1 && b.end(i) > 3) return true; return false; }, 4000);
    await sleep(200);
    const b = t.v.buffered, tot = [...Array(b.length).keys()].reduce((a, i) => a + b.end(i) - b.start(i), 0);
    check('N11 zurückspulen auf 1 s: wieder gepuffert, Puffer gesamt begrenzt (≤ hinten 12 + vorn 2×24 + Abschnitt)', ok2 && tot <= 12 + 48 + 6, { ok2, tot });
    t.c.close();
  }
  {
    // Schnelles Spulen: viele Sprünge hintereinander – höchstens ein Abruf gleichzeitig, kein Fehler, Ziel erreicht
    const t = await openWith(V, { delay: () => 15 });
    await until(() => t.ev.ready);
    for (const x of [5, 30, 12, 38, 20, 8, 26]) { t.v.seek(x); await sleep(5); }
    const ok = await until(() => { const b = t.v.buffered; for (let i = 0; i < b.length; i++) if (b.start(i) <= 26 && b.end(i) > 28) return true; return false; }, 6000);
    check('N12 schnelles Spulen (7 Sprünge): veraltete Abrufe abgebrochen, nie mehr als ein Abruf gleichzeitig, letztes Ziel gepuffert, kein Fehler',
      ok && !t.ev.fail && t.S.maxInflight === 1 && t.c.stats.seeks >= 5, { ok, fail: t.ev.fail, maxInflight: t.S.maxInflight, seeks: t.c.stats.seeks });
    t.c.close();
  }
  {
    // nicht mehr zulässig (Quelle gewechselt / Player zu): keine weiteren Abrufe
    const t = await openWith(V);
    await until(() => t.ev.ready);
    t.deny();
    const n0 = t.S.log.length;
    t.v.seek(30);
    await sleep(300);
    check('N13 Ladeschritt nicht mehr gültig (allowed → false): keine weiteren Abrufe', t.S.log.length === n0, { before: n0, after: t.S.log.length, fail: t.ev.fail });
    t.c.close();
  }
  {
    // Ende: endOfStream; Codec nicht unterstützt
    const t = await openWith(files.vp_fs);
    await until(() => t.ev.ready);
    t.v.seek(30);
    await until(() => t.v.ms && t.v.ms.eos, 5000);
    check('N14 Dateiende erreicht: endOfStream genau einmal je Durchlauf', !!(t.v.ms && t.v.ms.eos), { eos: t.v.ms && t.v.ms.eos });
    t.c.close();
    FakeMS.supported = (x) => !/avc1/.test(x);
    const t2 = await openWith(V);
    await until(() => t2.ev.fail);
    FakeMS.supported = () => true;
    check('N15 Codec im Browser nicht abspielbar: abgelehnt (codec) vor jeder Zuweisung ans Element', t2.ev.fail && t2.ev.fail.kind === 'codec' && !t2.v.srcLog.length, { fail: t2.ev.fail, src: t2.v.srcLog });
  }
  {
    // Speichergrenze: QuotaExceeded → Puffer hinten verkleinert, kein Abbruch
    let q = 0;
    const S = server({ data: V });
    class QMS extends FakeMS {}
    QMS.isTypeSupported = () => true;
    const Mq = load({ rawFetch: S.fetch, MediaSource: QMS });
    const v = new FakeVideo(); let fl = null;
    const c = new Mq.Mp4Ctl(v, 'https://site.test/v.mp4', { allowed: () => true, onFail: (w, k) => { fl = { w, k }; } });
    c.open();
    await until(() => v.ms && v.ms.sb && v.ms.sb.sc);
    v.ms.quota = () => q++ === 2;
    await until(() => v.buffered.length && v.buffered.end(0) > 15, 4000);
    check('N16 Puffer voll (QuotaExceeded): kein Abbruch, Pufferfenster hinten auf 2 s verkleinert', fl === null && c.behind === 2, { fl, behind: c.behind });
    c.close();
  }
  {
    // N17 Verbindung bricht mitten im Körper ab (read() wirft): vorübergehend – einmalig → wiederholt und weiter;
    // dauerhaft → nach 1 + 2 Versuchen desselben Bereichs abgelehnt (transient), nie als Dateifehler, nie mehr Versuche
    const once = await openWith(files.vp_fs, { mutate: (q, r) => { if (q.n === 2) r.errAfter = 16384; return r; } });
    await until(() => once.v.buffered.length && once.v.buffered.end(0) > 10, 4000);
    check('N17a einmaliger Abbruch im Körper: genau eine Wiederholung desselben Bereichs, Wiedergabe läuft weiter',
      !once.ev.fail && once.c.stats.retries === 1 && once.S.log[3] && once.S.log[3].range === once.S.log[2].range, { fail: once.ev.fail, retries: once.c.stats.retries, r: once.S.log.slice(2, 4).map((x) => x.range) });
    once.c.close();
    const per = await openWith(files.vp_fs, { mutate: (q, r) => { if (q.n >= 2) r.errAfter = 16384; return r; } });
    await until(() => per.ev.fail, 8000);
    const rg = per.S.log.slice(2).map((x) => x.range);
    check('N17b dauerhafter Abbruch im Körper: abgelehnt (transient, „Verbindung abgebrochen“) nach genau 3 Versuchen desselben Bereichs',
      per.ev.fail && per.ev.fail.kind === 'transient' && /Verbindung abgebrochen/.test(per.ev.fail.why) && rg.length === 3 && rg.every((x) => x === rg[0]), { fail: per.ev.fail, rg });
  }
  // ---------- V: Vorrat und Netzaussetzer ----------
  {
    const span = (r) => /=(\d+)-(\d+)/.exec(r).slice(1).map(Number), end = (t) => { const b = t.v.buffered; return b.length ? b.end(b.length - 1) : 0; };
    for (const [k, f] of Object.entries(files)) {
      // V1 großer Vorrat: Ziel des Players gilt, nichts doppelt gelesen, weiter ein Abruf nach dem anderen
      const t = await openWith(f, { join: 150000, room: () => ({ ahead: 38, behind: 30 }) });
      await until(() => end(t) >= 38 || t.ev.fail, 5000);
      await sleep(60);
      const R = t.S.log.map((r) => span(r.range)), got = R.reduce((a, r) => a + r[1] - r[0] + 1, 0);
      check('V1 ' + k + ': Vorrat nach Vorgabe des Players (≥ 38 s, ≤ 38 + 4), höchstens ein Abruf gleichzeitig, kein Bereich über 2 MiB',
        !t.ev.fail && end(t) >= 38 && end(t) <= 42 && t.S.maxInflight === 1 && R.every((r) => r[1] - r[0] < 2 << 20), { end: end(t), fail: t.ev.fail, max: t.S.maxInflight });
      check('V1 ' + k + ': größere Stücke lesen nichts doppelt (gelesen ≤ Datei + Kopfsuche)', got <= f.length + 65536 * 2 + 8192 * 4, { got, file: f.length, R });
      t.c.close();
      // dieselben Bytes am SourceBuffer wie ohne Vorgabe: größere Abrufe ändern nichts am Inhalt
      const a = await openWith(f, { join: 150000, room: () => ({ ahead: 38, behind: 30 }) }), b = await openWith(f);
      await until(() => end(a) >= 38 && end(b) >= 22, 5000);
      const A = a.v.ms.sb.appends, B = b.v.ms.sb.appends;
      check('V2 ' + k + ': angehängte Daten bytegleich mit dem Weg ohne Vorgabe', B.length > 5 && B.every((x, i) => A[i] && Buffer.compare(Buffer.from(x), Buffer.from(A[i])) === 0), { a: A.length, b: B.length });
      a.c.close(); b.c.close();
    }
    // V3 weit auseinander liegende Teile (Bild und Ton getrennt): kein Weiterlesen auf Verdacht
    const far = await openWith(V, { room: () => ({ ahead: 38, behind: 30 }) });
    await until(() => far.v.buffered.length && end(far) >= 20, 4000); far.c.pause(true); await sleep(60); far.c.pause(false);
    far.c.epoch++; far.c.hold = true; await sleep(60);
    far.c.near = null; far.c.speed = 1e7; const n3 = far.S.log.length;
    const d3 = await far.c.media(1000, 60000, far.c.epoch, 1 << 20, false);
    check('V3 Abschnitt aus mehreren Teilen: genau der Bereich, nichts darüber hinaus', d3.length === 59000 && far.S.log.length === n3 + 1 && far.S.log[n3].range === 'bytes=1000-59999' && !far.c.near, far.S.log.slice(n3));
    far.c.close();
  }
  {
    // V4 Aussetzer mitten im Film: solange der Player warten will, derselbe Bereich mit denselben Vorgaben; danach geht es weiter
    let down = false; const asked = [];
    const t = await openWith(V, { etag: '"abc"', url: 'https://cdn.other.test/v.mp4', room: () => ({ ahead: 38, behind: 30 }), patience: (ms, why) => { asked.push([ms, why]); return 15; }, mutate: (q, r) => { if (q.n === 5) down = true; if (down) r.throw = true; } });
    await until(() => asked.length >= 6 || t.ev.fail, 12000);
    const L = t.S.log.slice(5); down = false;
    await until(() => t.v.buffered.end(0) >= 38 || t.ev.fail, 6000);
    check('V4 Netz weg mitten im Film: gleiche Adresse, gleicher Bereich, gleicher (anonymer) Modus, einer nach dem anderen; danach weiter ohne Quellenwechsel',
      !t.ev.fail && L.length >= 8 && t.v.buffered.end(0) >= 38 && L.every((r) => r.range === L[0].range && r.url === 'https://cdn.other.test/v.mp4' && r.cred === 'omit' && r.redirect === 'error') && t.S.maxInflight === 1 && t.c.stats.gaps === 1 && asked[0][0] === 0 && asked[5][0] > 0,
      { fail: t.ev.fail, L, gaps: t.c.stats.gaps, asked: asked.slice(0, 3) });
    t.c.close();
    // V5 der Player will nicht (mehr) warten → abgelehnt wie bisher
    down = false; let n5 = 0;
    const g = await openWith(V, { patience: () => (++n5 > 3 ? 0 : 10), mutate: (q, r) => { if (q.n >= 3) r.throw = true; } });
    await until(() => g.ev.fail, 6000);
    check('V5 Geduld zu Ende: abgelehnt (transient), kein weiterer Abruf', g.ev.fail && g.ev.fail.kind === 'transient' && n5 === 4 && g.S.log.length === 3 + 3 + 3, { fail: g.ev.fail, n5, n: g.S.log.length });
    // V6 klare Absage des Servers und geänderte Datei: nie Geduld
    for (const [name, mut, kind] of [['403', (q, r) => { if (q.n >= 3) { r.status = 403; delete r.hd['Content-Range']; } }, 'access'], ['404', (q, r) => { if (q.n >= 3) { r.status = 404; delete r.hd['Content-Range']; } }, null],
      ['andere Gesamtgröße', (q, r) => { if (q.n >= 3) r.hd['Content-Range'] = r.hd['Content-Range'].replace(/\d+$/, (x) => String(+x + 1)); }, null], ['Weiterleitung', (q, r) => { if (q.n >= 3) r.url = 'https://evil.test/x.mp4'; }, null]]) {
      let ask = 0;
      const x = await openWith(V, { patience: () => { ask++; return 10; }, mutate: mut });
      await until(() => x.ev.fail, 4000); await sleep(40);
      check('V6 ' + name + ' mitten im Film: sofort abgelehnt, keine Wiederholung', x.ev.fail && x.ev.fail.kind !== 'transient' && (!kind || x.ev.fail.kind === kind) && ask === 0 && x.S.log.length === 4, { fail: x.ev.fail, ask, n: x.S.log.length });
      x.c.close();
    }
    // V7 noch beim Öffnen: ohne Geduld (die nächste Quelle ist dann schneller)
    let a7 = 0;
    const o = await openWith(V, { patience: () => { a7++; return 10; }, mutate: (q, r) => { if (q.n >= 1) r.throw = true; } });
    await until(() => o.ev.fail, 6000);
    check('V7 Netzfehler beim Öffnen: wie bisher nach 3 Versuchen abgelehnt', o.ev.fail && a7 === 0 && o.S.log.length <= 1 + 3 + 3, { fail: o.ev.fail, a7, n: o.S.log.length });
    // V8 Spulen und Schließen während der Wartezeit: sofort, der alte Bereich wird nicht noch einmal geholt
    let d8 = false;
    const s = await openWith(V, { patience: () => 60000, mutate: (q, r) => { if (d8) r.throw = true; } });
    await until(() => s.v.buffered.length && s.v.buffered.end(0) > 10, 4000);
    s.v.currentTime = s.v.buffered.end(0) - 3; d8 = true; s.c.pump();
    await until(() => s.c.stats.gaps === 1, 6000); d8 = false;
    const n8 = s.S.log.length, old = s.S.log[n8 - 1].range; s.v.seek(33.3);
    const ok8 = await until(() => { const b = s.v.buffered; for (let i = 0; i < b.length; i++) if (b.start(i) <= 33.3 && b.end(i) > 35) return true; return false; }, 3000);
    check('V8 Spulen während der Wartezeit: sofort an der neuen Stelle geladen', ok8 && !s.ev.fail && s.S.log[n8].range !== old, { ok8, fail: s.ev.fail, old, neu: s.S.log.slice(n8, n8 + 2).map((r) => r.range) });
    // Schließen, während auf den nächsten Versuch gewartet wird
    let d9 = false;
    const z = await openWith(V, { patience: () => 40, mutate: (q, r) => { if (q.n >= 4) d9 = r.throw = true; } });
    await until(() => z.c.stats.gaps === 1, 6000); await sleep(5);
    const n9 = z.S.log.length; z.c.close(); s.c.close(); await sleep(150);
    check('V8b Schließen während der Wartezeit: kein Abruf mehr', d9 && z.S.log.length === n9 && !z.ev.fail, { n9, n: z.S.log.length });
  }
  {
    // V9 Speicher voll bei großem Vorrat: Ziel sinkt (nie unter 24 s), hinten bleibt der Vorrat, kein Abbruch
    const t = await openWith(V, { room: () => ({ ahead: 38, behind: 30 }) });
    await until(() => t.v.ms && t.v.ms.sb && t.v.ms.sb.sc);
    let hits = 0;
    t.v.ms.quota = () => { const b = t.v.buffered, x = b.length && b.end(b.length - 1) > 32; if (x) hits++; return x; };
    await until(() => t.c.most < 1e9 || t.ev.fail, 5000); await sleep(150);
    const n = t.S.log.length; hits = 0; await sleep(700);
    check('V9 Puffer voll: Ziel sinkt auf 24–32 s, hinten unverändert, kein Abbruch, danach Ruhe (keine Abrufe im Kreis)',
      !t.ev.fail && t.c.most >= 24 && t.c.most < 32 && t.c.behind === 12 && t.S.log.length === n && hits === 0, { hits, fail: t.ev.fail, most: t.c.most, behind: t.c.behind, dn: t.S.log.length - n });
    t.c.close();
    // V11 hin und zurück springen: solange alles in die Grenze passt, bleibt Geladenes liegen (kein neuer Abruf), sonst wie bisher begrenzt
    for (const [name, room, keep] of [['Platz vorhanden', { ahead: 24, behind: 20 }, true], ['zu wenig Platz', { ahead: 24, behind: 0 }, false]]) {
      const x = await openWith(V, { room: () => room });
      if (!keep) x.c.behind = 2;   // (wie nach „Puffer voll“: die Grenze ist dann 26 s)
      const at = (a, b) => { const r = x.v.buffered; for (let i = 0; i < r.length; i++) if (r.start(i) <= a && r.end(i) >= b) return true; return false; };
      await until(() => at(0, 24), 4000); await sleep(40);
      x.v.seek(33.3); await until(() => at(33.3, 39.5), 4000); await sleep(40);
      const n = x.S.log.length, b = x.v.buffered, tot = [...Array(b.length).keys()].reduce((a, i) => a + b.end(i) - b.start(i), 0);
      const kept = at(5, 15); x.v.seek(5); await until(() => at(5, 15), 4000);
      const back = x.S.log.slice(n).some((r) => span2(r.range) && +/=(\d+)/.exec(r.range)[1] < V.length / 3);
      check('V11 Sprung und zurück, ' + name + ': ' + (keep ? 'nichts neu geladen' : 'hinten begrenzt') + ', gesamt in der Grenze', !x.ev.fail && kept === keep && (keep ? !back : back) && tot <= Math.max(48, room.ahead + room.behind) + 6, { kept, back, tot, fail: x.ev.fail });
      x.c.close();
    }
    // V10 langsame, aber laufende Übertragung ist kein Fehler; steht sie, wird sie nach der Zeitgrenze abgebrochen
    for (const [name, drip, ok] of [['langsam, aber stetig (länger als die Zeitgrenze)', () => sleep(30), true], ['bleibt mitten im Körper stehen', (pos) => sleep(pos > 40000 ? 100000 : 0), false]]) {
      const T = 15000, S0 = server({ data: V, mutate: (q, r) => { if (q.n === 2) r.drip = drip; } });
      const M = load({ rawFetch: S0.fetch, MediaSource: FakeMS, setTimeout: (f, ms, ...x) => setTimeout(f, ms > 14000 && ms <= T ? 90 : ms, ...x) });
      const v = new FakeVideo(); let fl = null; const c = new M.Mp4Ctl(v, 'https://site.test/v.mp4', { allowed: () => true, onFail: (w, k) => { fl = { w, k }; } });
      c.open(); await until(() => S0.log.length >= 5 || fl, 5000);
      const size = span2(S0.log[2].range);
      check('V10 ' + name + ': ' + (ok ? 'kein Abbruch, keine Wiederholung' : 'nach der Zeitgrenze abgebrochen und wiederholt'), !fl && size > 49152 && (ok ? c.stats.retries === 0 : c.stats.retries === 1 && S0.log[3].range === S0.log[2].range), { fl, size, retries: c.stats.retries });
      c.close();
    }
    function span2(r) { const m = /=(\d+)-(\d+)/.exec(r); return m[2] - m[1] + 1; }
  }
  // ---------- F: Leitung füllen (Abrufe nebeneinander, nur anonym) ----------
  {
    const span = (r) => /=(\d+)-(\d+)/.exec(r).slice(1).map(Number), end = (t) => { const b = t.v.buffered; return b.length ? b.end(b.length - 1) : 0; };
    const CDN = 'https://cdn.other.test/v.mp4', room = () => ({ ahead: 38, behind: 30 }), small = [['part: 256 << 10', 'part: 40000']];
    const twice = (R) => { const S = R.map((r) => span(r.range)).sort((a, b) => a[0] - b[0]); let n = 0, z = 0; for (const [a, b] of S) { n += Math.max(0, Math.min(z, b + 1) - a); z = Math.max(z, b + 1); } return n; };
    for (const [k, f] of Object.entries(files)) {
      const t = await openWith(f, { url: CDN, room, join: small, delay: () => 25 }), ref = await openWith(f);
      await until(() => (end(t) >= 38 && end(ref) >= 22) || t.ev.fail, 8000);
      const A = t.v.ms.sb.appends, B = ref.v.ms.sb.appends;
      check('F1 ' + k + ': zwei bis drei Abrufe nebeneinander, alle anonym an derselben Endadresse ohne Weiterleitung, keiner über 2 MiB', !t.ev.fail && end(t) >= 38 && t.S.maxInflight >= 2 && t.S.maxInflight <= 3 &&
        t.S.log.every((r, i) => r.cred === 'omit' && r.url === CDN && r.redirect === (i ? 'error' : 'follow') && span(r.range)[1] - span(r.range)[0] < 2 << 20), { end: end(t), fail: t.ev.fail, max: t.S.maxInflight });
      check('F1 ' + k + ': angehängte Daten bytegleich mit dem Weg eines nach dem anderen, höchstens der Kopf doppelt gelesen', B.length > 5 && B.every((x, i) => A[i] && Buffer.compare(Buffer.from(x), Buffer.from(A[i])) === 0) && twice(t.S.log) <= 65536 + 8192 * 4, { a: A.length, b: B.length, twice: twice(t.S.log) });
      t.c.close(); ref.c.close();
      const s = await openWith(f, { room, join: small, delay: () => 5 });
      await until(() => end(s) >= 38 || s.ev.fail, 8000);
      check('F2 ' + k + ': mit Sitzung weiter ein Abruf nach dem anderen', !s.ev.fail && end(s) >= 38 && s.S.maxInflight === 1 && s.S.log.every((r) => r.cred === 'same-origin'), { end: end(s), max: s.S.maxInflight });
      s.c.close();
    }
    {   // viele kleine Teile: genau drei zugleich, nie mehr
      const t = await openWith(V, { url: CDN, room, join: [['part: 256 << 10', 'part: 30000'], ['range: 2 << 20', 'range: 70000']], delay: () => 25 });
      await until(() => end(t) >= 38 || t.ev.fail, 8000);
      check('F2 viele Teile stehen an: drei zugleich, nie mehr, nichts doppelt', !t.ev.fail && end(t) >= 38 && t.S.maxInflight === 3 && twice(t.S.log) <= 65536 + 8192 * 4, { end: end(t), max: t.S.maxInflight, twice: twice(t.S.log) }); t.c.close();
    }
    for (const code of [429, 403, 503]) {   // F3 Server duldet nur einen Abruf zugleich
      let live = 0, no = 0, after = 0;
      const t = await openWith(V, { url: CDN, room, join: small, delay: () => 20, mutate: (q, r) => { if (t0.S && t0.S.inflight > 1) { no++; r.status = code; delete r.hd['Content-Range']; live = performance.now(); } else if (live && t0.S && t0.S.inflight > 1) after++; } }, null);
      var t0 = t;   // (die Attrappe zählt mit)
      await until(() => end(t) >= 38 || t.ev.fail, 9000);
      check('F3 Server lehnt gleichzeitige Abrufe ab (' + code + '): Film läuft weiter, danach einzeln', !t.ev.fail && end(t) >= 38 && no >= 1 && no <= 3 && t.c.wide === 1, { fail: t.ev.fail, end: end(t), no, wide: t.c.wide });
      t.c.close(); t0 = {};
    }
    {   // F10 Platz beim Server zwischendurch anders belegt (Vorschaubild): Der abgelehnte Teil kommt noch einmal, ohne dass zugleich schon der nächste startet
      let no = 0, most = 0; const t = await openWith(V, { url: CDN, room, join: [['part: 256 << 10', 'part: 30000'], ['range: 2 << 20', 'range: 70000']], delay: () => 12, mutate: (q, r) => {
        if (no > 1) most = Math.max(most, t1.S ? t1.S.inflight : 0);
        if (q.n >= 5 && q.n % 4 === 1) { no++; r.status = 429; delete r.hd['Content-Range']; } } });
      var t1 = t;
      await until(() => end(t) >= 38 || t.ev.fail, 9000);
      check('F10 einzeln und zwischendurch abgelehnt: nie zwei Filmabrufe zugleich, Film läuft', !t.ev.fail && end(t) >= 38 && no >= 3 && most <= 1, { fail: t.ev.fail, end: end(t), no, most }); t.c.close(); t1 = {};
    }
    {   // F4 vorausliegender Teil aus einer inzwischen anderen Datei: abgelehnt, nichts davon angehängt
      let bad = 0; const t = await openWith(V, { url: CDN, room, join: small, etag: '"a"', delay: () => 20, mutate: (q, r) => { if (q.n >= 5) { bad++; r.hd.ETag = '"b"'; } } });
      await until(() => bad, 6000); const n = t.v.ms.sb.appends.length;
      await until(() => t.ev.fail, 6000);
      check('F4 Datei ändert sich, während voraus gelesen wird: abgelehnt (geändert), kein Ersatzweg', t.ev.fail && t.ev.fail.kind === 'changed' && t.c.flow.length === 0 && bad === 2 && t.v.ms === null, { fail: t.ev.fail, bad, n, log: t.S.log.length });
    }
    {   // F5 Sprung, während voraus gelesen wird: alles Alte abgebrochen, Ziel geladen; F6 Schließen: alles abgebrochen, nichts Neues
      const t = await openWith(V, { url: CDN, room, join: small, delay: () => 40 });
      await until(() => t.S.inflight >= 2, 6000); const old = t.c.flow.slice(); t.v.seek(33); await sleep(5);
      const cut = old.filter((p) => p.ac && !p.d).every((p) => p.ac.signal.aborted) && old.length > 1;
      const ok = await until(() => { const b = t.v.buffered; for (let i = 0; i < b.length; i++) if (b.start(i) <= 33 && b.end(i) > 36) return true; return false; }, 6000);
      check('F5 Sprung während des Vorauslesens: alte Abrufe abgebrochen, Ziel geladen, nie mehr als drei zugleich', cut && ok && !t.ev.fail && t.S.maxInflight <= 3, { cut, ok, fail: t.ev.fail, max: t.S.maxInflight });
      t.v.seek(12); await until(() => t.S.inflight >= 1, 3000); const run = t.c.flow.filter((p) => p.ac && !p.d), one = t.c.ac; t.c.close(); await sleep(5); const n = t.S.log.length; await sleep(150);
      check('F6 Schließen: laufende Abrufe abgebrochen, kein weiterer', run.every((p) => p.ac.signal.aborted) && (!one || one.signal.aborted) && t.S.log.length === n && t.c.flow.length === 0 && !t.ev.fail, { run: run.length });
    }
    {   // F7 Finger auf der Leiste (pause) und los: fertige Teile werden weiter benutzt
      const t = await openWith(V, { url: CDN, room, join: small, delay: () => 25 });
      await until(() => t.c.flow.filter((p) => p.d).length >= 1 && t.c.flow.length >= 2, 6000); t.c.pause(true); await sleep(60); const n = t.S.log.length; await sleep(120);
      check('F7 Pause fürs Vorschaubild: kein weiterer Filmabruf', t.S.log.length === n && t.S.inflight === 0, t.S.log.length - n);
      t.c.pause(false); await until(() => end(t) >= 38 || t.ev.fail, 6000);
      check('F7 danach weiter bis zum Ziel', !t.ev.fail && end(t) >= 38, { end: end(t), fail: t.ev.fail }); t.c.close();
    }
    {   // F8 nie weiter voraus als das Pufferziel (plus höchstens der gerade laufende Abschnitt)
      const t = await openWith(V, { url: CDN, room: () => ({ ahead: 0, behind: 0 }), join: small, delay: () => 10 });
      await until(() => end(t) >= 24, 6000); await sleep(150);
      const z = Math.max(...t.S.log.map((r) => span(r.range)[1])), most = V.length * (24 + 5) / t.c.duration + 65536 * 2;
      check('F8 Vorauslesen endet am Pufferziel', !t.ev.fail && end(t) < 28 && z <= most, { end: end(t), z, most }); t.c.close();
    }
    {   // F9 Bereich schafft die Leitung nicht in der Zeitgrenze: in Hälften, nie derselbe große noch einmal
      const T = 15000, S0 = server({ data: V, mutate: (q, r) => { const [a, b] = span(q.range); if (S0.log.length > 2 && b - a > 60000) r.drip = () => sleep(100000); } });
      const M = load({ rawFetch: S0.fetch, MediaSource: FakeMS, setTimeout: (f, ms, ...x) => setTimeout(f, ms > 14000 && ms <= T ? 60 : ms, ...x) }, small);
      const v = new FakeVideo(); let fl = null; const c = new M.Mp4Ctl(v, CDN, { allowed: () => true, room, onFail: (w, k) => { fl = { w, k }; } });
      c.open(); await until(() => (v.buffered.length && v.buffered.end(0) > 14) || fl, 9000);
      const R = S0.log.map((r) => r.range); check('F9 zu großer Bereich für die Leitung: halbiert statt wiederholt, Film läuft', !fl && v.buffered.length && v.buffered.end(0) > 14 && new Set(R).size === R.length, { fl, n: R.length, twice: R.filter((x, i) => R.indexOf(x) !== i), end: v.buffered.length && v.buffered.end(0) }); c.close();
    }
  }
  // ---------- S: Sitzungsmodus (R1) ----------
  {
    const creds = (t, from) => t.S.log.slice(from || 0).map((r) => r.cred);
    const seekRetry = async (t) => {   // Sprung an eine ungepufferte Stelle + eine erzwungene Wiederholung danach
      await until(() => t.v.buffered.length && t.v.buffered.end(0) > 10, 4000);
      const n0 = t.S.log.length;
      t.v.seek(33.3);
      await until(() => { const b = t.v.buffered; for (let i = 0; i < b.length; i++) if (b.start(i) <= 33.3 && b.end(i) > 35) return true; return false; }, 4000);
      return n0;
    };
    let hit = 0;
    const once503 = (req, r) => { if (req.n === 3 && hit++ < 1) { r.status = 503; delete r.hd['Content-Range']; } };
    // S1 Auditfall: fremd gewählte Quelle B leitet beim ersten Abruf zur Seiten-Origin W um (Antwort 'cors')
    const a = await openWith(V, { url: 'https://cdn.other.test/v.mp4', final: 'https://site.test/end.mp4', etag: '"abc"', mutate: once503 });
    const n0 = await seekRetry(a);
    check('S1 anonym gewählt, Rückleitung zu W: jeder Teilabruf (erster, Folge, Wiederholung, Sprung) ohne Anmeldedaten, Modus anonym',
      a.S.log.length > n0 + 1 && creds(a).every((c) => c === 'omit') && a.c.stats.retries === 1 && a.c.stats.seeks === 1 && a.c.stats.cred === 'anonym' && !a.ev.fail,
      { creds: creds(a), retries: a.c.stats.retries, seeks: a.c.stats.seeks, cred: a.c.stats.cred, fail: a.ev.fail });
    check('S1b If-Range getrennt: Endadresse gleicher Origin mit starkem ETag → If-Range trotz anonymem Modus',
      a.S.log.slice(1).every((r) => r.ifRange === '"abc"' && r.url === 'https://site.test/end.mp4' && r.redirect === 'error'), a.S.log.slice(0, 3));
    a.c.close();
    // S2 Kette W → B → W: erster Abruf mit Sitzungsobergrenze, Antwort 'cors' → danach anonym
    const w = await openWith(V, { url: 'https://site.test/a.mp4', final: 'https://site.test/end.mp4', rtype: 'cors' });
    const w0 = await seekRetry(w);
    check('S2 W → B → W: nur der erste (weitergeleitete) Abruf mit same-origin, alle folgenden einschließlich Sprung anonym',
      w.S.log[0].cred === 'same-origin' && w.S.log.length > w0 + 1 && creds(w, 1).every((c) => c === 'omit') && w.c.stats.cred === 'anonym', { creds: creds(w), cred: w.c.stats.cred });
    w.c.close();
    // S3 Weiterleitung innerhalb von W (Antwort 'basic'): Sitzung bleibt – bisher erlaubter Pfad
    const ww = await openWith(V, { url: 'https://site.test/a.mp4', final: 'https://site.test/end.mp4', rtype: 'basic' });
    const ww0 = await seekRetry(ww);
    check('S3 W → W (direkt gewählt, Kette in W): alle Abrufe mit same-origin, Modus Sitzung',
      ww.S.log.length > ww0 + 1 && creds(ww).every((c) => c === 'same-origin') && ww.c.stats.cred === 'sitzung', { creds: creds(ww), cred: ww.c.stats.cred });
    ww.c.close();
    // S4 direkte Auswahl in W ohne Weiterleitung, mit Wiederholung: Sitzung bleibt
    hit = 0;
    const d = await openWith(V, { url: 'https://site.test/v.mp4', mutate: once503 });
    const d0 = await seekRetry(d);
    check('S4 direkt gewählte Quelle in W: Sitzung auch bei Wiederholung und Sprung', d.S.log.length > d0 + 1 && creds(d).every((c) => c === 'same-origin') && d.c.stats.retries === 1,
      { creds: creds(d), retries: d.c.stats.retries });
    d.c.close();
    // S5 anderer Port derselben Site = fremde Origin: anonym, auch nach Rückleitung in die Seiten-Origin
    const pt = await openWith(V, { url: 'https://site.test:8443/v.mp4' });
    await until(() => pt.S.log.length >= 3);
    const pr = await openWith(V, { url: 'https://site.test:8443/v.mp4', final: 'https://site.test/end.mp4' });
    await until(() => pr.S.log.length >= 3);
    check('S5 anderer Port (Origin ≠ Site): anonym; Rückleitung von dort nach W bleibt anonym', creds(pt).every((c) => c === 'omit') && creds(pr).every((c) => c === 'omit'),
      { port: creds(pt), back: creds(pr) });
    pt.c.close(); pr.c.close();
    // S6 W → B: am fremden Ziel anonym (wie bisher)
    const wb = await openWith(V, { url: 'https://site.test/a.mp4', final: 'https://cdn.other.test/end.mp4' });
    await until(() => wb.S.log.length >= 3);
    check('S6 W → B: erster Abruf same-origin (fetch sendet am fremden Ziel nichts), alle Folgeabrufe zu B anonym', wb.S.log[0].cred === 'same-origin' && creds(wb, 1).every((c) => c === 'omit'), creds(wb));
    wb.c.close();
    // S7 Antworttyp unbekannt nach Weiterleitung: sichere Seite (anonym)
    const un = await openWith(V, { url: 'https://site.test/a.mp4', final: 'https://site.test/end.mp4', rtype: null });
    await until(() => un.S.log.length >= 3);
    check('S7 Weiterleitung mit unbekanntem Antworttyp: danach anonym', creds(un, 1).every((c) => c === 'omit'), creds(un));
    un.c.close();
    // S8 Ablehnung vor dem ersten angemeldeten Abruf: W verweigert den anonymen Zugriff (403) → abgelehnt, kein zweiter
    // Versuch, schon gar nicht mit Sitzung
    const den = await openWith(V, { url: 'https://cdn.other.test/v.mp4', final: 'https://site.test/end.mp4',
      mutate: (req, r) => { if (req.cred !== 'same-origin' && req.n >= 1) { r.status = 403; delete r.hd['Content-Range']; } } });
    await until(() => den.ev.fail);
    await sleep(50);
    check('S8 anonyme Folge an W abgelehnt (403): Abbruch (access), kein Abruf mit Sitzung, kein weiterer Versuch',
      den.ev.fail && den.ev.fail.kind === 'access' && creds(den).every((c) => c === 'omit') && den.S.log.length === 2, { fail: den.ev.fail, creds: creds(den) });
  }
  {
    // S9 Wiederverwendung: Der Aufrufer kennt die Adresse aus diesem Öffnungsvorgang als anonym erreichte Endadresse
    // (anonOnly) – auch als direkt gewählte Quelle der Seiten-Origin kein Abruf mit Sitzung; onMode meldet den Modus
    const a = await openWith(V, { url: 'https://cdn.other.test/v.mp4', final: 'https://site.test/end.mp4' });
    await until(() => a.S.log.length >= 2);
    const r = await openWith(V, { url: 'https://site.test/end.mp4', anonOnly: true });
    await until(() => r.S.log.length >= 3);
    check('S9 onMode meldet die anonym erreichte Endadresse; dieselbe Adresse danach mit anonOnly: jeder Abruf ohne Anmeldedaten',
      JSON.stringify(a.ev.modes) === JSON.stringify([['https://site.test/end.mp4', 'omit']]) && r.S.log.every((x) => x.cred === 'omit') && r.ev.modes[0][1] === 'omit',
      { modes: a.ev.modes, creds: r.S.log.map((x) => x.cred) });
    a.c.close(); r.c.close();
  }
  {
    const creds = (t, from) => t.S.log.slice(from || 0).map((r) => r.cred);
    // S10 erste Antwort 503 nach W → B → W (Antworttyp 'cors'), noch vor jeder 206: die Wiederholung an der Startadresse W
    // ist anonym (Modus sinkt mit den Antwortköpfen, vor der Statusprüfung) – auch ohne gemeinsame Entscheidung
    const a = await openWith(V, { url: 'https://site.test/a.mp4', final: 'https://site.test/end.mp4', rtype: 'cors',
      mutate: (req, r) => { if (req.n === 0) { r.status = 503; delete r.hd['Content-Range']; } } });
    await until(() => a.S.log.length >= 3);
    check('S10 erste Antwort 503 nach Kette über fremde Origin: Wiederholung an W/a und alles danach ohne Anmeldedaten',
      a.S.log[0].cred === 'same-origin' && a.S.log[1].url === 'https://site.test/a.mp4' && creds(a, 1).every((c) => c === 'omit') && a.c.stats.retries >= 1,
      { log: a.S.log.slice(0, 3).map((r) => [r.url, r.cred]), retries: a.c.stats.retries });
    a.c.close();
    // S11 gemeinsame Entscheidung über Controllerinstanzen: Controller 1 an fremder Quelle B (anonymer Versand senkt sie),
    // Controller 2 an W (andere Kandidatenadresse, neue Instanz, direkt W) – jeder Abruf anonym
    const g = a.M.m4session();
    const b1 = await openWith(V, { url: 'https://cdn.other.test/v.mp4', session: g });
    await until(() => b1.S.log.length >= 1); b1.c.close();
    const b2 = await openWith(V, { url: 'https://site.test/end.mp4', session: g });
    await until(() => b2.S.log.length >= 3);
    check('S11 anonymer Versand senkt den Öffnungsvorgang: neue Instanz an W danach nur anonym', g.cred === 'omit' && creds(b2).every((c) => c === 'omit'),
      { gate: g.cred, creds: creds(b2) });
    b2.c.close();
    // S12 Fehler ohne Antwort (CORS-Sperre nach Weiterleitung): Verlauf unklar → Öffnungsvorgang anonym, neue Instanz an W anonym
    const g2 = a.M.m4session();
    const c1 = await openWith(V, { url: 'https://site.test/a.mp4', session: g2, mutate: (req, r) => { if (req.n === 0) r.throw = true; return r; } });
    await until(() => c1.ev.fail);
    const c2 = await openWith(V, { url: 'https://site.test/end.mp4', session: g2 });
    await until(() => c2.S.log.length >= 3);
    check('S12 erster Abruf ohne Antwort (CORS-Sperre): Öffnungsvorgang anonym, kein zweiter Versuch mit Sitzung, neue Instanz anonym',
      c1.S.log.length === 1 && c1.S.log[0].cred === 'same-origin' && g2.cred === 'omit' && g2.open === 0 && creds(c2).every((c) => c === 'omit'),
      { first: creds(c1), gate: [g2.cred, g2.open], second: creds(c2) });
    c2.c.close();
    // S13 verspätete Antwort: erster angemeldeter Abruf hängt (offen), Schließen (Abbruch) – die neue Instanz startet, solange
    // der alte Verlauf offen bzw. unklar ist, nur anonym; eine danach eintreffende alte Antwort gibt keine Rechte zurück
    const g3 = a.M.m4session();
    const d1 = await openWith(V, { url: 'https://site.test/a.mp4', session: g3, delay: (req) => (req.n === 0 ? 300 : 0) });
    await until(() => d1.S.log.length >= 1);
    const openBefore = g3.open;
    const d2 = await openWith(V, { url: 'https://site.test/end.mp4', session: g3 });   // gleichzeitig: alter Verlauf noch offen
    d1.c.close();
    await until(() => d2.S.log.length >= 3); await sleep(400);
    check('S13 offener angemeldeter Verlauf + gleichzeitiger Start + Abbruch: neue Instanz nur anonym, Entscheidung bleibt anonym',
      openBefore === 1 && g3.cred === 'omit' && g3.open === 0 && creds(d2).every((c) => c === 'omit'), { openBefore, gate: [g3.cred, g3.open], creds: creds(d2) });
    d2.c.close();
    // S14 Gegenprobe: direkte Auswahl in W mit gemeinsamer Entscheidung (Kette in W, Antwort 'basic') – Sitzung bleibt,
    // kein offener Verlauf übrig
    const g4 = a.M.m4session();
    const e1 = await openWith(V, { url: 'https://site.test/a.mp4', final: 'https://site.test/end.mp4', rtype: 'basic', session: g4 });
    await until(() => e1.S.log.length >= 3);
    check('S14 direkte Auswahl W (Kette in W): alle Abrufe mit Sitzung, Entscheidung bleibt same-origin, nichts offen',
      creds(e1).every((c) => c === 'same-origin') && g4.cred === 'same-origin' && g4.open === 0, { creds: creds(e1), gate: [g4.cred, g4.open] });
    e1.c.close();
  }
  console.log('RESULT h2c_mp4_ctl ' + (fail ? 'FAIL' : 'PASS') + ' ' + pass + '/' + (pass + fail) + (inv ? ' INVALID ' + inv : ''));
  process.exit(fail ? 1 : 0);
}
main().catch((e) => { console.log('FAIL Ausnahme ' + (e && e.stack)); process.exit(1); });
