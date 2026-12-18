// Prototyp (c) – kontrollierte MP4-Wiedergabe über MediaSource. NICHT Teil des Kandidaten (nicht in src/, nicht gebaut).
// Ziel: MP4 im eigenen Player abspielen, ohne dass der Browser selbst eine Netzadresse lädt (kein natives HLS möglich):
//   - Bytes nur über fetch() im Seitenkontext mit Range (dieselbe Netzlage wie Kadris eigene Probe, kein privilegierter Weg),
//     credentials 'same-origin' (Sitzung nur am gleichen Origin; fremde Origins nur mit CORS, ohne Cookies)
//   - Bytekontrolle VOR jeder Übergabe an MediaSource: Boxstruktur, erlaubte Boxtypen, Codec-Allowlist, Tabellenkonsistenz,
//     jede Antwort 206 mit passender Content-Range und gleicher Gesamtgröße, Endadresse nach dem ersten Abruf festgehalten
//   - progressive MP4 (moov vorne oder hinten) → Umpacken in fragmentierte MP4 (Init + moof/mdat je Keyframe-Abschnitt);
//     fragmentierte MP4 → Durchreichen je moof/mdat nach Prüfung des moof
//   - Spulen über Keyframe-Index (progressiv: stss; fragmentiert: tfdt der moofs, bei Bedarf nachgelesen)
//   - begrenzter Puffer (voraus/zurück in Sekunden), Bereichsgrößen gedeckelt, kein Laden ganzer Dateien
//   - Abbruch (AbortController) bei Spulen und Schließen; kein Rückfall auf die Originaladresse, kein video.src = Netzadresse
// Grenzen: siehe ../H2-SICHERE-WIEDERGABE.md (Abschnitt Prototyp).
(function (G) {
  'use strict';
  const ALLOWED_TOP = new Set(['ftyp', 'moov', 'mdat', 'free', 'skip', 'wide', 'uuid', 'moof', 'sidx', 'mfra', 'styp', 'emsg', 'prft', 'meta', 'pdin']);
  const CODECS = new Set(['vp09', 'vp08', 'avc1', 'avc3', 'av01', 'Opus', 'mp4a']);
  const CONTAINERS = new Set(['moov', 'trak', 'mdia', 'minf', 'stbl', 'dinf', 'edts', 'mvex', 'moof', 'traf', 'udta']);
  class Reject extends Error { constructor(m) { super(m); this.reject = true; } }

  // ---------- Bytes und Boxen ----------
  const u32 = (d, o) => ((d[o] << 24) >>> 0) + (d[o + 1] << 16) + (d[o + 2] << 8) + d[o + 3];
  const u64 = (d, o) => u32(d, o) * 4294967296 + u32(d, o + 4);
  const i32 = (d, o) => u32(d, o) | 0;
  const fourcc = (d, o) => String.fromCharCode(d[o], d[o + 1], d[o + 2], d[o + 3]);
  function header(d, o, end) {
    if (o + 8 > end) return null;
    let size = u32(d, o), hs = 8;
    const type = fourcc(d, o + 4);
    if (size === 1) { if (o + 16 > end) return null; size = u64(d, o + 8); hs = 16; }
    else if (size === 0) size = end - o;
    if (size < hs) throw new Reject('Boxgröße ungültig (' + type + ')');
    return { type, start: o, body: o + hs, end: o + size, size };
  }
  function children(d, s, e) {
    const out = [];
    for (let o = s; o < e;) {
      const h = header(d, o, e);
      if (!h || h.end > e) throw new Reject('Box über das Elternende hinaus');
      out.push(h); o = h.end;
    }
    return out;
  }
  const find = (list, t) => list.find((b) => b.type === t);
  const kids = (d, b) => children(d, b.body, b.end);
  function path(d, b, ...types) {
    let cur = b;
    for (const t of types) { cur = find(kids(d, cur), t); if (!cur) return null; }
    return cur;
  }
  // ---------- Boxen bauen ----------
  function box(type, ...parts) {
    let n = 8; for (const p of parts) n += p.length;
    const out = new Uint8Array(n), dv = new DataView(out.buffer);
    dv.setUint32(0, n); for (let i = 0; i < 4; i++) out[4 + i] = type.charCodeAt(i);
    let o = 8; for (const p of parts) { out.set(p, o); o += p.length; }
    return out;
  }
  function full(type, version, flags, ...parts) { return box(type, new Uint8Array([version, flags >> 16 & 255, flags >> 8 & 255, flags & 255]), ...parts); }
  function be(...vals) {   // [bits, value]-Paare
    let n = 0; for (const [b] of vals) n += b / 8;
    const out = new Uint8Array(n), dv = new DataView(out.buffer); let o = 0;
    for (const [b, v] of vals) {
      if (b === 32) dv.setUint32(o, v >>> 0); else if (b === 64) { dv.setUint32(o, Math.floor(v / 4294967296)); dv.setUint32(o + 4, v >>> 0); }
      else if (b === 16) dv.setUint16(o, v); else dv.setUint8(o, v);
      o += b / 8;
    }
    return out;
  }
  const raw = (d, b) => d.subarray(b.start, b.end);

  // ---------- Probe der Spuren (moov) ----------
  function codecString(d, entry) {
    const t = fourcc(d, entry.start + 4);
    const ch = children(d, entry.start + (t === 'Opus' || t === 'mp4a' ? 36 : 86), entry.end);
    if (t === 'vp09') { const c = find(ch, 'vpcC'); if (!c) throw new Reject('vpcC fehlt'); const p = c.body + 4; return 'vp09.' + String(d[p]).padStart(2, '0') + '.' + String(d[p + 1]).padStart(2, '0') + '.' + String(d[p + 2] >> 4).padStart(2, '0'); }
    if (t === 'avc1' || t === 'avc3') { const c = find(ch, 'avcC'); if (!c) throw new Reject('avcC fehlt'); return t + '.' + [1, 2, 3].map((i) => d[c.body + i].toString(16).padStart(2, '0')).join(''); }
    if (t === 'Opus') return 'opus';
    if (t === 'mp4a') return 'mp4a.40.2';
    if (t === 'vp08') return 'vp8';
    if (t === 'av01') return 'av01.0.04M.08';
    throw new Reject('Codec nicht erlaubt: ' + t);
  }
  function parseMoov(d, moov, total) {
    const top = kids(d, moov), tracks = [];
    const mvhd = find(top, 'mvhd');
    if (!mvhd) throw new Reject('mvhd fehlt');
    const mv = d[mvhd.body], movieScale = u32(d, mvhd.body + (mv ? 20 : 12)), movieDur = mv ? u64(d, mvhd.body + 24) : u32(d, mvhd.body + 16);
    const fragmented = !!find(top, 'mvex');
    for (const trak of top.filter((b) => b.type === 'trak')) {
      const tkhd = path(d, trak, 'tkhd'), mdhd = path(d, trak, 'mdia', 'mdhd'), hdlr = path(d, trak, 'mdia', 'hdlr'), stbl = path(d, trak, 'mdia', 'minf', 'stbl');
      if (!tkhd || !mdhd || !hdlr || !stbl) throw new Reject('Spur unvollständig');
      const handler = fourcc(d, hdlr.body + 8);
      if (handler !== 'vide' && handler !== 'soun') continue;
      const tv = d[tkhd.body], id = u32(d, tkhd.body + (tv ? 20 : 12));
      const mv1 = d[mdhd.body], scale = u32(d, mdhd.body + (mv1 ? 20 : 12));
      const st = kids(d, stbl), stsd = find(st, 'stsd');
      if (!stsd || u32(d, stsd.body + 4) !== 1) throw new Reject('genau eine Beschreibung je Spur erwartet');
      const entry = header(d, stsd.body + 8, stsd.end);
      const codecFour = fourcc(d, entry.start + 4);
      if (!CODECS.has(codecFour)) throw new Reject('Codec nicht erlaubt: ' + codecFour);
      const tr = { id, handler, scale, codec: codecString(d, entry), trak, tkhd, mdhd, hdlr, stsd, minf: path(d, trak, 'mdia', 'minf') };
      if (!fragmented) tr.samples = sampleTable(d, st, total);
      tracks.push(tr);
    }
    if (!tracks.length) throw new Reject('keine Bild- oder Tonspur');
    return { tracks, fragmented, duration: movieScale ? movieDur / movieScale : 0, mvhd };
  }
  function sampleTable(d, st, total) {
    const g = (t) => find(st, t);
    const stts = g('stts'), stsc = g('stsc'), stsz = g('stsz'), stco = g('stco') || g('co64'), ctts = g('ctts'), stss = g('stss');
    if (!stts || !stsc || !stsz || !stco) throw new Reject('Probentabellen fehlen');
    const fixed = u32(d, stsz.body + 4), count = u32(d, stsz.body + 8);
    if (count > 2e6) throw new Reject('zu viele Proben');
    const size = new Uint32Array(count);
    for (let i = 0; i < count; i++) size[i] = fixed || u32(d, stsz.body + 12 + 4 * i);
    const dts = new Float64Array(count), dur = new Uint32Array(count);
    let n = 0, t = 0;
    for (let e = 0, ec = u32(d, stts.body + 4); e < ec; e++) {
      const c = u32(d, stts.body + 8 + 8 * e), delta = u32(d, stts.body + 12 + 8 * e);
      for (let k = 0; k < c; k++) { if (n >= count) throw new Reject('stts länger als stsz'); dts[n] = t; dur[n] = delta; t += delta; n++; }
    }
    if (n !== count) throw new Reject('stts und stsz passen nicht');
    const cto = new Int32Array(count);
    if (ctts) {
      const v = d[ctts.body]; let m = 0;
      for (let e = 0, ec = u32(d, ctts.body + 4); e < ec; e++) {
        const c = u32(d, ctts.body + 8 + 8 * e), off = v ? i32(d, ctts.body + 12 + 8 * e) : u32(d, ctts.body + 12 + 8 * e);
        for (let k = 0; k < c && m < count; k++) cto[m++] = off;
      }
    }
    const sync = new Uint8Array(count);
    if (stss) for (let e = 0, ec = u32(d, stss.body + 4); e < ec; e++) { const s = u32(d, stss.body + 8 + 4 * e) - 1; if (s >= 0 && s < count) sync[s] = 1; }
    else sync.fill(1);
    const co64 = stco.type === 'co64', chunks = u32(d, stco.body + 4);
    const chunkOff = (c) => co64 ? u64(d, stco.body + 8 + 8 * c) : u32(d, stco.body + 8 + 4 * c);
    const off = new Float64Array(count);
    const sc = []; for (let e = 0, ec = u32(d, stsc.body + 4); e < ec; e++) sc.push([u32(d, stsc.body + 8 + 12 * e) - 1, u32(d, stsc.body + 12 + 12 * e)]);
    let s = 0;
    for (let e = 0; e < sc.length; e++) {
      const last = e + 1 < sc.length ? sc[e + 1][0] : chunks;
      for (let c = sc[e][0]; c < last && s < count; c++) {
        let o = chunkOff(c);
        for (let k = 0; k < sc[e][1] && s < count; k++) { off[s] = o; o += size[s]; s++; }
      }
    }
    if (s !== count) throw new Reject('stsc/stco decken nicht alle Proben');
    for (let i = 0; i < count; i++) if (off[i] + size[i] > total) throw new Reject('Probe außerhalb der Datei');
    return { count, size, dts, dur, cto, sync, off };
  }
  // ---------- Init und Abschnitte bauen (progressiv → fragmentiert) ----------
  function buildInit(d, info) {
    const ftyp = box('ftyp', new TextEncoder().encode('isom'), be([32, 0x200]), new TextEncoder().encode('isomiso6mp41'));
    const traks = info.tracks.map((tr) => {
      const empty = (t) => full(t, 0, 0, be([32, 0]));
      const stbl = box('stbl', raw(d, tr.stsd), empty('stts'), empty('stsc'), full('stsz', 0, 0, be([32, 0], [32, 0])), empty('stco'));
      const mk = kids(d, tr.minf).filter((b) => b.type === 'vmhd' || b.type === 'smhd' || b.type === 'dinf').map((b) => raw(d, b));
      const minf = box('minf', ...mk, stbl);
      return box('trak', raw(d, tr.tkhd), box('mdia', raw(d, tr.mdhd), raw(d, tr.hdlr), minf));
    });
    const mvex = box('mvex', ...info.tracks.map((tr) => full('trex', 0, 0, be([32, tr.id], [32, 1], [32, 0], [32, 0], [32, 0]))));
    return concat(ftyp, box('moov', raw(d, info.mvhd), ...traks, mvex));
  }
  function concat(...a) { let n = 0; for (const x of a) n += x.length; const o = new Uint8Array(n); let p = 0; for (const x of a) { o.set(x, p); p += x.length; } return o; }
  // Abschnitte: Grenzen an Keyframes der Bildspur (sonst alle ~2 s), Ton nach denselben Zeiten
  function planSegments(info) {
    const v = info.tracks.find((t) => t.handler === 'vide') || info.tracks[0];
    const cuts = [];
    const S = v.samples;
    let lastCut = -1e9;
    for (let i = 0; i < S.count; i++) {
      const t = S.dts[i] / v.scale;
      if ((v.handler !== 'vide' || S.sync[i]) && t - lastCut >= 1.9) { cuts.push(t); lastCut = t; }
    }
    if (!cuts.length || cuts[0] > 0) cuts.unshift(0);
    const segs = cuts.map((t, k) => ({ t0: t, t1: k + 1 < cuts.length ? cuts[k + 1] : Infinity }));
    for (const seg of segs) {
      seg.parts = info.tracks.map((tr) => {
        const S2 = tr.samples, a = [];
        for (let i = 0; i < S2.count; i++) { const t = S2.dts[i] / tr.scale; if (t >= seg.t0 - 1e-9 && t < seg.t1 - 1e-9) a.push(i); }
        return { tr, idx: a };
      });
      let lo = Infinity, hi = 0;
      for (const p of seg.parts) for (const i of p.idx) { lo = Math.min(lo, p.tr.samples.off[i]); hi = Math.max(hi, p.tr.samples.off[i] + p.tr.samples.size[i]); }
      seg.lo = lo; seg.hi = hi;
    }
    return segs.filter((s) => s.hi > s.lo);
  }
  function buildFragment(seq, seg, bytes, base) {
    const trafs = [], payloads = [];
    for (const p of seg.parts) {
      if (!p.idx.length) continue;
      const S = p.tr.samples;
      const n = p.idx.length, entries = [];
      let pay = 0; for (const i of p.idx) pay += S.size[i];
      const data = new Uint8Array(pay); let o = 0;
      for (const i of p.idx) {
        const a = S.off[i] - base; data.set(bytes.subarray(a, a + S.size[i]), o); o += S.size[i];
        entries.push(be([32, S.dur[i]], [32, S.size[i]], [32, S.sync[i] ? 0x02000000 : 0x01010000], [32, S.cto[i] >>> 0]));
      }
      p.trunHead = be([32, n], [32, 0]);   // data_offset später
      trafs.push({ p, entries, tfdt: S.dts[p.idx[0]] });
      payloads.push(data);
    }
    const mk = (offsets) => box('moof', full('mfhd', 0, 0, be([32, seq])), ...trafs.map((t, k) =>
      box('traf', full('tfhd', 0, 0x020000, be([32, t.p.tr.id])), full('tfdt', 1, 0, be([64, t.tfdt])),
        full('trun', 1, 0x000f01, be([32, t.entries.length], [32, offsets[k]]), ...t.entries))));
    const size = mk(trafs.map(() => 0)).length;
    const offsets = []; let o = size + 8;
    for (const pl of payloads) { offsets.push(o); o += pl.length; }
    return concat(mk(offsets), box('mdat', ...payloads));
  }

  // ---------- Steuerung ----------
  class Mp4Ctl {
    constructor(video, url, opt) {
      this.v = video; this.url = url;
      this.o = Object.assign({ ahead: 12, behind: 6, maxRange: 1 << 20, headBytes: 65536, credentials: 'same-origin' }, opt || {});
      this.stats = { requests: 0, bytes: 0, aborted: 0, appended: 0, maxAhead: 0, maxBuffered: 0, path: '', state: 'neu', error: '' };
      this.ac = null; this.closed = false; this.cursor = 0; this.seq = 1; this.final = null; this.total = 0;
    }
    async range(lo, hi) {   // [lo, hi) – geprüft: 206, Content-Range, Gesamtgröße, Länge, Endadresse
      if (this.closed) throw new Reject('geschlossen');
      if (hi - lo > this.o.maxRange) throw new Reject('Bereich zu groß (' + (hi - lo) + ' Byte)');
      this.ac = new AbortController();
      this.stats.requests++;
      const first = !this.final;
      let r;
      try {
        r = await fetch(this.final || this.url, { headers: { Range: 'bytes=' + lo + '-' + (hi - 1) }, credentials: this.o.credentials, cache: 'no-store',
          redirect: first ? 'follow' : 'error', signal: this.ac.signal });
      } catch (e) { if (e && e.name === 'AbortError') { this.stats.aborted++; throw e; } throw new Reject('kein Zugriff (' + (e && e.message || e) + ')'); }
      if (r.status !== 206) throw new Reject('keine Bereichsantwort (HTTP ' + r.status + ')');
      const cr = r.headers.get('Content-Range');
      if (!cr) throw new Reject('Content-Range nicht lesbar (fremdes Origin ohne Access-Control-Expose-Headers?)');
      const m = /^bytes (\d+)-(\d+)\/(\d+)$/.exec(cr);
      if (!m || +m[1] !== lo) throw new Reject('Content-Range passt nicht');
      if (first) { this.final = r.url; this.total = +m[3]; } else if (+m[3] !== this.total) throw new Reject('Quelle geändert (Gesamtgröße)');
      const buf = new Uint8Array(await r.arrayBuffer());
      if (buf.length !== Math.min(hi, this.total) - lo) throw new Reject('Länge passt nicht');
      this.stats.bytes += buf.length;
      return buf;
    }
    async open() {
      try {
        this.stats.state = 'prüft';
        let head = await this.range(0, this.o.headBytes);
        const h0 = header(head, 0, head.length);
        if (!h0 || h0.type !== 'ftyp' || h0.size > 1024 || !/^[\x20-\x7e]{4}$/.test(fourcc(head, 8))) throw new Reject('keine MP4 (Anfang ist kein ftyp)');
        // Boxen der obersten Ebene über Kopfzeilen ablaufen (nur Kopf-Bereiche nachladen)
        const tops = []; let o = 0, moov = null;
        while (o < this.total) {
          let h = o + 16 <= head.length ? header(head, o, this.total) : null;
          if (!h) { const hb = await this.range(o, Math.min(o + 16, this.total)); h = header(hb, 0, hb.length); if (!h) throw new Reject('Box-Kopf abgeschnitten'); h = { type: h.type, start: o, body: o + (h.body - h.start), end: o + h.size, size: h.size }; }
          if (!ALLOWED_TOP.has(h.type)) throw new Reject('unerwartete Box ' + JSON.stringify(h.type));
          if (h.end > this.total) throw new Reject('Box über das Dateiende hinaus');
          tops.push(h);
          if (h.type === 'moov') moov = h;
          if (h.type === 'moof' || (moov && h.type === 'mdat' && tops.some((b) => b.type === 'moov'))) break;   // genug gesehen
          o = h.end;
        }
        if (!moov) throw new Reject('moov fehlt');
        if (moov.size > 8 << 20) throw new Reject('moov zu groß');
        let md = moov.end <= head.length ? head : null, base = 0;
        if (!md) { md = await this.rangeBig(moov.start, moov.end); base = moov.start; }
        const mv = { type: 'moov', start: moov.start - base, body: moov.body - base, end: moov.end - base };
        this.info = parseMoov(md, mv, this.total);
        this.md = md;
        this.type = 'video/mp4; codecs="' + this.info.tracks.map((t) => t.codec).join(', ') + '"';
        if (!G.MediaSource || !MediaSource.isTypeSupported(this.type)) throw new Reject('Codec hier nicht abspielbar: ' + this.type);
        if (this.info.fragmented) {
          this.stats.path = 'fragmentiert (durchgereicht)';
          this.init = concat(head.subarray(0, h0.size), raw(md, mv)); this.frags = []; this.fragScan = moov.end;
          await this.readMfra(moov.end);
          if (!this.info.duration && this.frags.length) { const n = this.frags.length, l = this.frags[n - 1]; this.info.duration = l.t + (n > 1 ? l.t - this.frags[n - 2].t : 2); }
        }
        else { this.stats.path = 'progressiv (umgepackt)'; this.init = buildInit(md, this.info); this.segs = planSegments(this.info); }
        await this.attach();
        this.stats.state = 'spielt';
        this.timer = setInterval(() => this.pump(), 200);
        this.pump();
      } catch (e) { this.fail(e); }
    }
    // fragmentiert: Index aus mfra/tfra (Zeit + moof-Lage je Keyframe), falls vorhanden – sonst schrittweises Lesen
    async readMfra(minOff) {
      if (this.total < 32) return;
      const tail = await this.range(this.total - 16, this.total);
      if (fourcc(tail, 4) !== 'mfro') return;
      const size = u32(tail, 12);
      if (size < 16 || size > (1 << 20) || size > this.total - minOff) throw new Reject('mfra ungültig');
      const mb = await this.range(this.total - size, this.total);
      const mf = header(mb, 0, mb.length);
      if (!mf || mf.type !== 'mfra' || mf.end !== mb.length) throw new Reject('mfra ungültig');
      const tfras = children(mb, mf.body, mf.end).filter((b) => b.type === 'tfra');
      const pick = tfras.find((b) => { const tr = this.info.tracks.find((x) => x.id === u32(mb, b.body + 4)); return tr && tr.handler === 'vide'; }) || tfras[0];
      if (!pick) return;
      const tr = this.info.tracks.find((x) => x.id === u32(mb, pick.body + 4));
      if (!tr) throw new Reject('tfra mit unbekannter Spur');
      const v = mb[pick.body], ls = u32(mb, pick.body + 8), n = u32(mb, pick.body + 12);
      const w = ((ls >> 4) & 3) + ((ls >> 2) & 3) + (ls & 3) + 3;
      const seen = new Map();
      let o = pick.body + 16;
      for (let i = 0; i < n; i++) {
        if (o + (v ? 16 : 8) + w > pick.end) throw new Reject('tfra abgeschnitten');
        const time = v ? u64(mb, o) : u32(mb, o), off = v ? u64(mb, o + 8) : u32(mb, o + 4);
        o += (v ? 16 : 8) + w;
        if (off < minOff || off >= this.total - size) throw new Reject('tfra zeigt außerhalb der Fragmente');
        if (!seen.has(off)) seen.set(off, time / tr.scale);
      }
      const offs = Array.from(seen.keys()).sort((a, b) => a - b);
      this.frags = offs.map((off, i) => ({ off, end: i + 1 < offs.length ? offs[i + 1] : this.total - size, t: seen.get(off), indexed: true }));
      this.fragScan = this.total;
      this.stats.index = 'mfra (' + this.frags.length + ' Fragmente)';
    }
    async rangeBig(lo, hi) { const parts = []; for (let a = lo; a < hi; a += this.o.maxRange) parts.push(await this.range(a, Math.min(hi, a + this.o.maxRange))); return concat(...parts); }
    attach() {
      return new Promise((res, rej) => {
        this.ms = new MediaSource();
        this.v.src = URL.createObjectURL(this.ms);   // einzige Quellzuweisung: blob: der eigenen MediaSource
        this.ms.addEventListener('sourceopen', async () => {
          try {
            this.ms.duration = this.info.duration || 1;
            this.sb = this.ms.addSourceBuffer(this.type);
            await this.append(this.init);
            res();
          } catch (e) { rej(e); }
        }, { once: true });
      });
    }
    append(buf) {
      return new Promise((res, rej) => {
        const done = () => { this.sb.removeEventListener('error', bad); res(); };
        const bad = () => { this.sb.removeEventListener('updateend', done); rej(new Reject('MediaSource lehnt die Daten ab')); };
        this.sb.addEventListener('updateend', done, { once: true });
        this.sb.addEventListener('error', bad, { once: true });
        this.sb.appendBuffer(buf); this.stats.appended += buf.length;
      });
    }
    remove(a, b) { return new Promise((res) => { if (b <= a) return res(); this.sb.addEventListener('updateend', res, { once: true }); this.sb.remove(a, b); }); }
    bufferedAhead() {
      const b = this.v.buffered, t = this.v.currentTime;
      for (let i = 0; i < b.length; i++) if (b.start(i) <= t + 0.3 && b.end(i) > t) return b.end(i) - t;
      return 0;
    }
    bufferedTotal() { const b = this.v.buffered; let s = 0; for (let i = 0; i < b.length; i++) s += b.end(i) - b.start(i); return s; }
    async pump() {
      if (this.busy || this.closed || !this.sb || this.sb.updating) return;
      this.busy = true;
      const myEpoch = this.epoch = (this.epoch || 0) + 1;
      try {
        const t = this.v.currentTime;
        if (t - this.o.behind > 0.5 && this.v.buffered.length && this.v.buffered.start(0) < t - this.o.behind) await this.remove(0, t - this.o.behind);
        const ahead = this.bufferedAhead();
        this.stats.maxAhead = Math.max(this.stats.maxAhead, ahead);
        if (ahead < this.o.ahead) {
          const buf = this.info.fragmented ? await this.nextFragment() : await this.nextSegment();
          if (buf && !this.closed && myEpoch === this.epoch) await this.append(buf);
          else if (!buf && this.ms.readyState === 'open' && !this.sb.updating && this.atEnd) this.ms.endOfStream();
        }
        this.stats.maxBuffered = Math.max(this.stats.maxBuffered, this.bufferedTotal());
      } catch (e) { if (!(e && e.name === 'AbortError')) this.fail(e); }
      finally { this.busy = false; }
    }
    async nextSegment() {
      if (this.cursor >= this.segs.length) { this.atEnd = true; return null; }
      const seg = this.segs[this.cursor];
      if (seg.hi - seg.lo > this.o.maxRange) throw new Reject('Abschnitt zu groß');
      const bytes = await this.range(seg.lo, seg.hi);
      this.cursor++;
      return buildFragment(this.seq++, seg, bytes, seg.lo);
    }
    // fragmentiert: moof prüfen (Kopf + tfdt je traf), dann moof+mdat übergeben; Index wächst beim Lesen
    async scanFragment() {
      if (this.fragScan >= this.total) return null;
      const o = this.fragScan;
      const hb = await this.range(o, Math.min(o + 16, this.total));
      const h = header(hb, 0, hb.length);
      if (!h || !ALLOWED_TOP.has(h.type)) throw new Reject('unerwartete Box im Fragmentteil');
      if (h.type !== 'moof') { this.fragScan = o + h.size; return this.scanFragment(); }
      if (h.size > 1 << 20) throw new Reject('moof zu groß');
      const mb = await this.range(o, o + h.size + 16);
      const moof = header(mb, 0, mb.length), mdat = header(mb, h.size, mb.length);
      if (!mdat || mdat.type !== 'mdat') throw new Reject('mdat folgt nicht auf moof');
      let tf = Infinity;
      for (const traf of children(mb, moof.body, moof.end).filter((b) => b.type === 'traf')) {
        const k = children(mb, traf.body, traf.end), tfhd = find(k, 'tfhd'), tfdt = find(k, 'tfdt');
        const tr = tfhd && this.info.tracks.find((x) => x.id === u32(mb, tfhd.body + 4));
        if (!tr) throw new Reject('Fragment mit unbekannter Spur');
        if (tfdt) tf = Math.min(tf, (mb[tfdt.body] ? u64(mb, tfdt.body + 4) : u32(mb, tfdt.body + 4)) / tr.scale);
      }
      const end = o + h.size + mdat.size;
      if (end > this.total) throw new Reject('Fragment über das Dateiende hinaus');
      const f = { off: o, end, t: tf };
      this.frags.push(f); this.fragScan = end;
      return f;
    }
    async nextFragment() {
      let f = this.frags[this.cursor];
      if (!f) f = await this.scanFragment();
      if (!f) { this.atEnd = true; return null; }
      if (f.end - f.off > this.o.maxRange) throw new Reject('Fragment zu groß');
      const bytes = await this.range(f.off, f.end);
      const mo = header(bytes, 0, bytes.length);
      if (!mo || mo.type !== 'moof') throw new Reject('Fragment geändert');
      const da = header(bytes, mo.end, bytes.length);
      if (!da || da.type !== 'mdat' || da.end !== bytes.length) throw new Reject('Fragment passt nicht zum Index');
      this.cursor++;
      return bytes;
    }
    async seek(t) {
      if (this.closed) return;
      if (this.ac) this.ac.abort();   // laufenden Abruf abbrechen
      this.epoch = (this.epoch || 0) + 1;
      while (this.busy) await new Promise((r) => setTimeout(r, 20));
      this.atEnd = false;
      if (this.info.fragmented) {
        while ((!this.frags.length || this.frags[this.frags.length - 1].t <= t) && this.fragScan < this.total) { if (!(await this.scanFragment())) break; }
        let k = 0; for (let i = 0; i < this.frags.length; i++) if (this.frags[i].t <= t + 1e-6) k = i;
        this.cursor = k;
      } else {
        let k = 0; for (let i = 0; i < this.segs.length; i++) if (this.segs[i].t0 <= t + 1e-6) k = i;
        this.cursor = k;
      }
      if (this.sb.updating) await new Promise((r) => this.sb.addEventListener('updateend', r, { once: true }));
      await this.remove(0, Math.max(this.ms.duration || 0, t + 1));
      if (this.ms.duration < t + 1) this.ms.duration = t + 1;   // (Dauer ohne Index unbekannt: wächst mit den Daten)
      this.v.currentTime = t;
      this.pump();
    }
    fail(e) {
      this.stats.state = 'abgelehnt'; this.stats.error = (e && e.message) || String(e);
      this.close(true);
    }
    close(keepState) {
      if (this.closed) return;
      this.closed = true;
      clearInterval(this.timer);
      if (this.ac) this.ac.abort();
      try { if (this.ms && this.ms.readyState === 'open') this.ms.endOfStream(); } catch (e) {}
      try { this.v.removeAttribute('src'); this.v.load(); } catch (e) {}   // kein Rückfall auf die Originaladresse
      if (!keepState) this.stats.state = 'geschlossen';
    }
  }
  G.Mp4Ctl = Mp4Ctl;
})(typeof window !== 'undefined' ? window : globalThis);
