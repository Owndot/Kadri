  // ---------- Vorschaubilder beim Spulen: je Stelle genau ein Schlüsselbild ----------
  // Statt ganzer Filmstücke werden nur die Bytes eines einzelnen Schlüsselbilds gelesen (wenige KB) und in einem eigenen stummen
  // Element gezeigt (MediaSource, blob:). Zwei Quellen mit derselben Schnittstelle – key(t): nächstgelegenes Schlüsselbild ohne
  // Abruf, reader(): ein Abrufplatz (abbrechbar), load(k, r): Bild lesen:
  //  - Mp4Peek: über dem geprüften Leser des laufenden Controllers (dieselbe festgelegte Endadresse, Betriebsart und Prüfung jeder
  //    Antwort) – MP4 und WebM
  //  - HlsPeek: über denselben geprüften Versand wie hls.js (src/125 hlsRequest, Zulässigkeit je Adresse) – vom Stück nur der
  //    Anfang; MPEG-TS mit H.264 und fragmentierte MP4. Alles andere (verschlüsselte Stücke, andere Codecs, Live) bleibt bei der
  //    hls.js-Vorschau: hier wird kein Schlüssel beschafft.
  // Gezeigt wird ein Bild direkt über den Dekodierer des Browsers (PeekCode); kann der es nicht, über das Element (PeekView).
  // Die Bilder liegen im Element hintereinander auf einer eigenen Zeitachse (alle 2 s eins), nie überlappend.
  // Für die Lupe (und den Bildvergleich, src/063) dazu group(t, cap)/pics(g, r): alle Bilder von einem Schlüsselbild bis zum nächsten,
  // der Reihe nach dekodiert (PeekRun) – so gibt es auch zwischen zwei Schlüsselbildern Bilder.
  const PEEK = Object.freeze({ head: 64 << 10, headMin: 24 << 10, headMax: 512 << 10, mid: 160 << 10, sample: 2 << 20, group: 4 << 20, wait: 5000, far: 12, timeout: 15000, step: 4 });
  const peekIn = (x, a, b) => Math.min(b, Math.max(a, x));
  // erstes Bild der Spur in einem schon geprüften moof: Lage und Größe in der Datei (base = Dateistelle von d)
  function m4firstSample(d, moof, track, base, P) {
    for (const traf of m4kids(d, moof, P)) {
      if (traf.type !== 'traf') continue;
      const tk = m4kids(d, traf, P), tfhd = m4get(tk, 'tfhd', true), fl = m4u32(d, tfhd.body) & 0xffffff;
      if (m4u32(d, tfhd.body + 4) !== track.id) continue;
      let o = tfhd.body + 8 + (fl & 2 ? 4 : 0) + (fl & 8 ? 4 : 0), size = track.trex.size;
      if (fl & 0x10) { if (o + 4 > tfhd.end) throw m4no('tfhd zu kurz'); size = m4u32(d, o); }
      const run = tk.find((b) => b.type === 'trun' && m4u32(d, b.body + 4) > 0);
      if (!run) return null;
      const tf = m4u32(d, run.body) & 0xffffff;
      o = run.body + 12 + (tf & 4 ? 4 : 0) + (tf & 0x100 ? 4 : 0);
      if (tf & 0x200) { if (o + 4 > run.end) throw m4no('Probenfolge abgeschnitten'); size = m4u32(d, o); }
      return { off: base + moof.start + m4i32(d, run.body + 8), size: size };
    }
    return null;
  }
  // Wie viel vom Anfang lesen? Lernt aus den bisherigen Bildern dieser Quelle (so weit reichten sie, etwas Luft dazu) – auf einer
  // langsamen Leitung zählt jedes Kilobyte.
  class PeekHead {
    constructor(n) { this.n = n || PEEK.head; this.max = 0; }
    saw(end) { this.max = Math.max(this.max * 0.9, end); this.n = Math.ceil(peekIn(this.max * 1.4, PEEK.headMin, PEEK.headMax) / 4096) * 4096; }
  }
  // Erstes Bild der Spur ab f.off (fragmentierte Datei oder HLS-Stück). read(lo, hi): Bytes, am Ende auch weniger.
  async function peekFragment(read, f, tracks, track, head) {
    const P = { boxes: 0, samples: 0 };
    let d = await read(f.off, Math.min(f.off + head.n, f.end)), d0 = f.off, at = f.off;
    const need = async (lo, hi) => {
      if (lo >= d0 && hi <= d0 + d.length) return;
      if (hi - lo > MP4C.range) throw m4no('Fragmentkopf zu groß', 'limit');
      d = await read(lo, Math.min(Math.max(hi, lo + 16384), f.end)); d0 = lo;
      if (hi > d0 + d.length) throw m4no('Fragment abgeschnitten');
    };
    for (let i = 0; i < 16; i++) {
      await need(at, at + 16);
      const h = m4top(d, at - d0, d0, f.end);
      if (M4_FRAG_TOP.indexOf(h.type) < 0 || h.type === 'mdat') throw m4no('unerwartete Box im Fragmentteil');
      if (h.type !== 'moof') { at = h.end; continue; }
      await need(h.start, h.end + 16);
      const moof = m4box(d, h.start - d0, d.length), mdat = m4top(d, moof.end, d0, f.end);
      if (mdat.type !== 'mdat') throw m4no('mdat folgt nicht auf moof');
      m4moof(d, moof, { body: mdat.body - d0, end: mdat.end - d0 }, tracks, P);
      const s = m4firstSample(d, moof, track, d0, P);
      if (!s) { at = mdat.end; continue; }   // nur Ton in diesem Fragment
      if (s.off < mdat.body || s.off + s.size > mdat.end) throw m4no('Bild außerhalb von mdat');
      if (!(s.size > 0 && s.size <= PEEK.sample)) throw m4no('Bild zu groß', 'limit');
      const pic = s.off >= d0 && s.off + s.size <= d0 + d.length ? d.subarray(s.off - d0, s.off - d0 + s.size) : await read(s.off, s.off + s.size);
      if (pic.length !== s.size) throw m4no('Bild abgeschnitten');
      head.saw(s.off + s.size - f.off);
      return pic;
    }
    throw m4no('Fragmentkopf fehlt');
  }
  // Alle Bilder der Spur in einem schon geprüften moof (m4moof), in Dekodierreihenfolge: Lage in d, Größe, Anzeigezeit in s
  function m4fragSamples(d, moof, track, P, out) {
    for (const traf of m4kids(d, moof, P)) {
      if (traf.type !== 'traf') continue;
      const tk = m4kids(d, traf, P), tfhd = m4get(tk, 'tfhd', true), fl = m4u32(d, tfhd.body) & 0xffffff;
      if (m4u32(d, tfhd.body + 4) !== track.id) continue;
      let o = tfhd.body + 8 + (fl & 2 ? 4 : 0), dur = track.trex.dur, size = track.trex.size;
      const take = () => { if (o + 4 > tfhd.end) throw m4no('tfhd zu kurz'); o += 4; return m4u32(d, o - 4); };
      if (fl & 8) dur = take();
      if (fl & 0x10) size = take();
      const tfdt = m4get(tk, 'tfdt', true);
      let dts = m4ver(d, tfdt, 1) ? m4u64(d, tfdt.body + 4) : m4u32(d, tfdt.body + 4);
      for (const run of tk) {
        if (run.type !== 'trun') continue;
        const tf = m4u32(d, run.body) & 0xffffff, n = m4u32(d, run.body + 4);
        let at = moof.start + m4i32(d, run.body + 8), p = run.body + 12 + (tf & 4 ? 4 : 0);
        for (let i = 0; i < n; i++) {
          let ds = dur, sz = size, cto = 0;
          if (tf & 0x100) { ds = m4u32(d, p); p += 4; }
          if (tf & 0x200) { sz = m4u32(d, p); p += 4; }
          if (tf & 0x400) p += 4;
          if (tf & 0x800) { cto = m4i32(d, p); p += 4; }
          out.push({ off: at, size: sz, t: (dts + cto) / track.scale });
          at += sz; dts += ds;
        }
      }
    }
    return out;
  }
  // Ganze Fragmente (moof + mdat) → [{ t, key, d }] der Bildspur; jedes Fragment vorher geprüft wie beim Abspielen
  function m4groupPics(d, tracks, track) {
    const P = { boxes: 0, samples: 0 }, list = [];
    for (let o = 0; o + 8 <= d.length;) {
      const b = m4box(d, o, d.length);
      if (M4_FRAG_TOP.indexOf(b.type) < 0 || b.type === 'mdat') { if (b.type === 'mfra' && list.length) break; throw m4no('unerwartete Box im Fragmentteil'); }
      if (b.type !== 'moof') { o = b.end; continue; }
      const m = m4box(d, b.end, d.length);
      if (m.type !== 'mdat') throw m4no('mdat folgt nicht auf moof');
      m4moof(d, b, m, tracks, P);
      m4fragSamples(d, b, track, P, []).forEach((x) => { if (x.size) list.push({ t: x.t, key: !list.length, d: d.subarray(x.off, x.off + x.size) }); });
      o = m.end;
    }
    return list;
  }
  // Zeiten so verschieben, dass das früheste Bild bei a liegt (Beginn der Gruppe laut Verzeichnis)
  function peekAlign(list, a) {
    let min = Infinity;
    for (const x of list) min = Math.min(min, x.t);
    for (const x of list) x.t += a - min;
    return list;
  }
  // ---------- WebM-Stücke (DASH): Blöcke der Bildspur ----------
  // Kopf eines Elements: { id, body, end } – end −1: unbekannte Größe; null: hier fehlen noch Bytes
  function wmHead(d, p) {
    const n = p < d.length ? Math.clz32(d[p]) - 23 : 0;
    if (!n) return null;
    if (n > 4) throw m4no('WebM: ungültiger Elementkopf');
    const q = p + n, m = q < d.length ? Math.clz32(d[q]) - 23 : 0;
    if (!m || q + m > d.length) return null;
    if (m > 8) throw m4no('WebM: ungültiger Elementkopf');
    let id = 0, v = d[q] - (1 << (8 - m)), ones = v === (1 << (8 - m)) - 1;
    for (let i = p; i < q; i++) id = id * 256 + d[i];
    for (let i = q + 1; i < q + m; i++) { v = v * 256 + d[i]; ones = ones && d[i] === 255; }
    if (!ones && !Number.isSafeInteger(v)) throw m4no('WebM: Zahlenbereich');
    return { id: id, body: q + m, end: ones ? -1 : q + m + v };
  }
  const vp9Key = (x) => x.length > 4 && (x[0] & 0xcc) === 0x80 && x[1] === 0x49 && x[2] === 0x83 && x[3] === 0x42;
  // Bilder der Spur video, der Reihe nach: each({ t (s), d, raw, rel, end }) – false beendet. Ergebnis: 0 = fertig, sonst so viele Bytes
  // braucht das nächste Element von d. Verschlüsselte Blöcke und Lacing gibt es hier nicht (Ablehnung).
  function wmPics(d, video, each) {
    let stamp = 0;
    for (let p = 0, n = 0; p < d.length;) {
      const h = wmHead(d, p);
      if (!h) return d.length + 16;
      if (++n > 100000) throw m4no('WebM: zu viele Elemente', 'limit');
      if (h.id === 0x1f43b675) { p = h.body; continue; }   // Cluster: seine Kinder folgen direkt
      if (h.end < 0) throw m4no('WebM: unbestimmte Größe');
      if (h.id === 0xaf) throw m4no('verschlüsselt', 'encrypted');
      if (h.id === 0xe7 || h.id === 0xa3 || h.id === 0xa0) {
        if (h.end > d.length) return h.end;
        let b = h;
        if (h.id === 0xe7) stamp = wmUInt(d, h);
        else {
          if (h.id === 0xa0) { b = null; for (let q = h.body; q < h.end && !b;) { const c = wmHead(d, q); if (!c || c.end < 0 || c.end > h.end) throw m4no('WebM: Blockgruppe'); if (c.id === 0xa1) b = c; q = c.end; } }
          if (b && b.end - b.body > 4 && d[b.body] === 128 + video) {
            if (d[b.body + 3] & 6) throw m4no('WebM: ungültiger Block');
            const dt = m4u16(d, b.body + 1);
            if (each({ t: (stamp + (dt >= 32768 ? dt - 65536 : dt)) / 1000, d: d.subarray(b.body + 4, b.end), end: h.end }) === false) return 0;
          }
        }
      }
      p = h.end;
    }
    return 0;
  }
  // Ein VP9-Bild als eigener Cluster an der Stelle 2·n (für das Anzeige-Element). Firefox zeigt ein einzelnes Bild nur mit Angabe
  // seiner Dauer: dort als Blockgruppe mit 1 s Dauer
  const wmPicAt = (video, pic) => (n) => {
    const u = (x) => [x >>> 24 & 255, x >>> 16 & 255, x >>> 8 & 255, x & 255], sz = (x) => [0x10 | x >>> 24 & 15].concat(u(x).slice(1)), k = 4 + pic.length;
    const cluster = (len) => [0x1f, 0x43, 0xb6, 0x75].concat(sz(len), [0xe7, 0x84], u(2000 * n));
    if (GECKO) return m4concat([new Uint8Array(cluster(6 + 5 + 5 + k + 4).concat([0xa0], sz(5 + k + 4), [0xa1], sz(k), [128 + video, 0, 0, 0])), pic, new Uint8Array([0x9b, 0x82, 0x03, 0xe8])]);
    return m4concat([new Uint8Array(cluster(6 + 5 + k).concat([0xa3], sz(k), [128 + video, 0, 0, 0x80])), pic]);
  };
  // Init-Stück eines DASH-WebM: genau eine VP9-Bildspur, ohne Verschlüsselung oder Kompression → { video, init }
  function wmDashInit(d) {
    const e = wmHead(d, 0);
    if (!e || e.id !== 0x1a45dfa3 || e.end < 0 || e.end > d.length) throw m4no('WebM: Kopf unvollständig', 'codec');
    const s = wmHead(d, e.end);
    if (!s || s.id !== 0x18538067) throw m4no('WebM: kein Segment', 'codec');
    let info = null, tracks = null;
    for (let p = s.body; p < d.length;) {
      const h = wmHead(d, p);
      if (!h || h.end < 0 || h.end > d.length || h.id === 0x1f43b675) break;
      if (h.id === 0x1549a966) info = { start: p, body: h.body, end: h.end };
      if (h.id === 0x1654ae6b) { if (tracks) throw m4no('WebM: doppelte Spurliste'); tracks = { start: p, body: h.body, end: h.end }; }
      p = h.end;
    }
    if (!info || !tracks) throw m4no('WebM: Kopf unvollständig', 'codec');
    const scale = wmOne(wmKids(d, info), 0x2ad7b1, false), T = wmKids(d, tracks, 4);
    if (scale && wmUInt(d, scale) !== 1000000) throw m4no('WebM: Zeitbasis');
    if (T.length !== 1 || T[0].id !== 0xae) throw m4no('WebM: genau eine Spur erwartet');
    const t = wmKids(d, T[0]), num = wmUInt(d, wmOne(t, 0xd7));
    if (t.some((b) => b.id === 0x6d80)) throw m4no('verschlüsselt', 'encrypted');
    if (!num || num >= 127 || wmUInt(d, wmOne(t, 0x83)) !== 1 || wmText(d, wmOne(t, 0x86)) !== 'V_VP9') throw m4no('WebM: keine VP9-Bildspur', 'codec');
    return { video: num, type: 'video/webm; codecs="vp9"', init: m4concat([d.subarray(0, e.end), new Uint8Array([0x18, 0x53, 0x80, 0x67, 0xff]), d.subarray(info.start, info.end), d.subarray(tracks.start, tracks.end)]) };
  }
  // → Medienfragment mit genau diesem Bild an der Stelle 2·n
  const peekPic = (id, scale, pic) => (n) => m4frag(n + 1, { parts: [{ t: { id: id, dshift: 0, s: { dur: [scale], size: [pic.length], sync: [1], cto: [0], dts: [2 * n * scale], off: [0] } }, a: 0, b: 1 }] },
    [{ lo: 0, hi: pic.length, d: pic }]);

  class Mp4Peek {
    constructor(ctl) { this.c = ctl; this.keys = null; this.head = new PeekHead(); }
    static can(ctl) { return !!(ctl && !ctl.dead && (ctl.sb || ctl.listed) && ctl.final && ctl.peek); }
    get dead() { return this.c.dead; }
    // Nächstgelegenes Schlüsselbild ohne Abruf: { id, t, … } oder null (Index reicht nicht bis dorthin)
    key(t) {
      const c = this.c, L = c.dead ? null : c.info.fragmented ? c.frags : c.segs;
      if (!L || !L.length) return null;
      if (c.info.fragmented || c.info.webm) {
        let i = c.keyIndex(t);
        if (i + 1 < L.length && Math.abs(L[i + 1].t - t) < Math.abs(L[i].t - t)) i++;
        return Math.abs(L[i].t - t) <= PEEK.far ? { id: 'f' + (L[i].off || L[i].lo), t: L[i].t, seg: L[i] } : null;
      }
      const T = c.peek.track, S = T.s;
      if (!S) return null;
      const K = this.keyList(), at = (i) => (S.dts[K[i]] + S.cto[K[i]] + T.shift) / T.scale;
      if (!K.length) return null;
      let lo = this.keyBefore(t);
      if (lo + 1 < K.length && Math.abs(at(lo + 1) - t) < Math.abs(at(lo) - t)) lo++;
      return Math.abs(at(lo) - t) <= PEEK.far ? { id: 'k' + K[lo], t: Math.max(0, at(lo)), off: S.off[K[lo]], size: S.size[K[lo]] } : null;
    }
    keyList() {
      const S = this.c.peek.track.s;
      if (!this.keys) { this.keys = []; for (let i = 0; i < S.count; i++) if (S.sync[i] && S.size[i]) this.keys.push(i); }
      return this.keys;
    }
    keyBefore(t) {   // Platz des letzten Schlüsselbilds bis t (progressive MP4)
      const T = this.c.peek.track, S = T.s, K = this.keyList();
      let lo = 0, hi = K.length - 1;
      while (lo < hi) { const m = (lo + hi + 1) >> 1; if ((S.dts[K[m]] + S.cto[K[m]] + T.shift) / T.scale <= t) lo = m; else hi = m - 1; }
      return lo;
    }
    // Bildgruppe um t: vom Schlüsselbild davor bis zum nächsten – höchstens cap Bytes; passt sie nicht hinein, endet sie früher (b),
    // reicht das nicht bis t: null. Ohne Abruf.
    group(t, cap) {
      const c = this.c, L = c.dead ? null : c.info.fragmented ? c.frags : c.segs;
      if (!L || !L.length) return null;
      if (c.info.fragmented || c.info.webm) {
        const i = c.keyIndex(t), s = L[i], n = L[i + 1], lo = c.info.webm ? s.lo : s.off, hi = c.info.webm ? s.hi : s.end;
        return hi - lo <= cap && t >= s.t - 0.1 && t - s.t < 30 ? { id: 'g' + lo, a: s.t, b: n ? n.t : c.duration, lo: lo, hi: hi } : null;
      }
      const T = c.peek.track, S = T.s, K = S ? this.keyList() : [];
      if (!K.length) return null;
      const k = this.keyBefore(t), i0 = K[k], i1 = k + 1 < K.length ? K[k + 1] : S.count, at = (i) => (S.dts[i] + S.cto[i] + T.shift) / T.scale;
      let lo = S.off[i0], hi = lo + S.size[i0], e = i0 + 1;
      for (; e < i1; e++) { const a = Math.min(lo, S.off[e]), z = Math.max(hi, S.off[e] + S.size[e]); if (z - a > cap) break; lo = a; hi = z; }
      const b = e < i1 ? (S.dts[e] + T.shift) / T.scale : k + 1 < K.length ? at(i1) : c.duration;
      return hi - lo <= cap && t < b + 0.1 ? { id: 'g' + i0 + '-' + e, a: Math.max(0, at(i0)), b: b, lo: lo, hi: hi, i0: i0, i1: e } : null;
    }
    // Bytes der Gruppe lesen → { cfg, list: [{ t, key, d }] in Dekodierreihenfolge }
    async pics(g, r) {
      const c = this.c, ep = r.epoch, T = c.peek.track, cfg = peekConfig({ type: c.peek.type, init: c.peek.init }), parts = [];
      const as = (list) => ({ cfg: cfg, list: list, type: c.peek.type, init: c.peek.init, pack: c.info.webm ? { video: c.info.video } : { id: T.id, scale: T.scale } });
      if (!cfg) throw m4no('Codec nicht direkt dekodierbar', 'codec');
      for (let o = g.lo; o < g.hi; o += MP4C.range) parts.push(await r.range(o, Math.min(g.hi, o + MP4C.range), ep));
      const d = parts.length === 1 ? parts[0] : m4concat(parts);
      if (d.length !== g.hi - g.lo) throw m4no('Gruppe abgeschnitten');
      if (c.info.webm) { const list = []; wmPics(d, c.info.video, (x) => { list.push({ t: x.t, key: !list.length, d: x.d }); }); if (!list.length || !vp9Key(list[0].d)) throw m4no('WebM: VP9-Schlüsselbild fehlt'); return as(list); }
      if (g.i0 === undefined) return as(peekAlign(m4groupPics(d, c.tracks, T), g.a));
      const S = T.s, list = [];
      for (let i = g.i0; i < g.i1; i++) if (S.size[i]) list.push({ t: (S.dts[i] + S.cto[i] + T.shift) / T.scale, key: i === g.i0, d: d.subarray(S.off[i] - g.lo, S.off[i] - g.lo + S.size[i]) });
      return as(list);
    }
    // Eigener Abrufzustand über demselben Controller: Endadresse, Prüfwerte und Betriebsart stehen fest und werden nur gelesen
    reader() {
      const r = Object.create(this.c);
      Object.assign(r, { ac: null, inflight: 0, epoch: 0, retryLeft: 2, wake: null, stats: { requests: 0, read: 0, retries: 0, maxInflight: 0 } });
      r.halt = () => { r.epoch++; try { if (r.ac) r.ac.abort(); } catch (e) {} };
      return r;
    }
    async load(k, r) {
      const c = this.c, ep = r.epoch, T = c.peek.track, read = (lo, hi) => r.range(lo, hi, ep);
      if (c.info.webm) { const w = await this.webm(k.seg, read); return { type: c.peek.type, init: c.peek.init, pic: w.pic, raw: w.raw, size: r.stats.read }; }
      if (!k.seg && !(k.size > 0 && k.size <= PEEK.sample)) throw m4no('Bild zu groß', 'limit');
      const pic = k.seg ? await peekFragment(read, k.seg, c.tracks, T, this.head) : await read(k.off, k.off + k.size);
      return { type: c.peek.type, init: c.peek.init, pic: peekPic(T.id, T.scale, pic), raw: pic, size: r.stats.read };
    }
    async webm(seg, read) {   // erster Block der Clustergruppe: VP9-Schlüsselbild
      const info = this.c.info, full = seg.hi - seg.lo;
      let d = await read(seg.lo, Math.min(seg.lo + this.head.n, seg.hi));
      const cl = wmElement(d, 0, full);
      if (cl.id !== 0x1f43b675) throw m4no('WebM: Cluster erwartet');
      for (let p = cl.body, i = 0; p + 12 < d.length && i < 64; i++) {
        const b = wmElement(d, p, cl.end);
        if (b.id === 0xa3 && d[b.body] - 128 === info.video) {
          if (b.end > PEEK.sample) throw m4no('Bild zu groß', 'limit');
          if (b.end > d.length) d = await read(seg.lo, seg.lo + b.end);
          const x = b.body;
          this.head.saw(b.end);
          if (b.end - x < 8 || !(d[x + 3] & 128) || d[x + 3] & 6 || (d[x + 4] & 0xcc) !== 0x80 || d[x + 5] !== 0x49 || d[x + 6] !== 0x83 || d[x + 7] !== 0x42) throw m4no('WebM: VP9-Schlüsselbild fehlt');
          const raw = d.slice(b.start, b.end), rel = x - b.start, len = 6 + raw.length;
          raw[rel + 1] = 0; raw[rel + 2] = 0;   // Zeit steht im Cluster
          if (GECKO) { const one = d.slice(x + 4, b.end); return { raw: one, pic: wmPicAt(info.video, one) }; }
          return { raw: d.slice(x + 4, b.end), pic: (n) => { const ms = 2000 * n; return m4concat([new Uint8Array([0x1f, 0x43, 0xb6, 0x75, 0x10 | len >>> 24 & 15, len >>> 16 & 255, len >>> 8 & 255, len & 255,
            0xe7, 0x84, ms >>> 24 & 255, ms >>> 16 & 255, ms >>> 8 & 255, ms & 255]), raw]); } };
        }
        p = b.end;
      }
      throw m4no('WebM: kein Bild am Anfang der Gruppe');
    }
  }

  // ---------- MPEG-TS: ein Schlüsselbild (H.264) aus dem Anfang oder der Mitte eines Stücks ----------
  function tsSync(d) {   // Anfang des Paketrasters (188 Bytes) oder -1
    const n = Math.min(d.length - 376, 2048);
    for (let i = 0; i <= n; i++) if (d[i] === 0x47 && d[i + 188] === 0x47 && d[i + 376] === 0x47) return i;
    return -1;
  }
  // Bitleser für SPS/Slice-Kopf (ohne die Füllbytes 00 00 03)
  function h264Bits(n, from) {
    const b = [];
    for (let i = from, z = 0; i < n.length && b.length < 1024; i++) { if (z >= 2 && n[i] === 3) { z = 0; continue; } b.push(n[i]); z = n[i] ? 0 : z + 1; }
    let p = 0;
    const bit = () => { if (p >= b.length * 8) throw m4no('H.264-Kopf abgeschnitten'); const v = b[p >> 3] >> (7 - (p & 7)) & 1; p++; return v; };
    const u = (k) => { let v = 0; while (k--) v = v * 2 + bit(); return v; };
    const ue = () => { let z = 0; while (!bit()) if (++z > 31) throw m4no('H.264-Kopf ungültig'); return 2 ** z - 1 + u(z); };
    return { u: u, ue: ue, se: () => { const v = ue(); return v & 1 ? (v + 1) / 2 : -v / 2; } };
  }
  function h264Size(sps) {   // Bildgröße aus dem SPS (ITU-T H.264, 7.3.2.1.1)
    const r = h264Bits(sps, 1), prof = r.u(8);
    r.u(16); r.ue();
    let chroma = 1, sep = 0;
    if ([100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134].indexOf(prof) >= 0) {
      chroma = r.ue(); if (chroma === 3) sep = r.u(1);
      r.ue(); r.ue(); r.u(1);
      if (r.u(1)) for (let i = 0; i < (chroma !== 3 ? 8 : 12); i++) if (r.u(1)) {
        for (let j = 0, last = 8, next = 8; j < (i < 6 ? 16 : 64); j++) { if (next) next = (last + r.se() + 256) % 256; last = next || last; }
      }
    }
    r.ue();
    const poc = r.ue();
    if (poc === 0) r.ue();
    else if (poc === 1) { r.u(1); r.se(); r.se(); const n = r.ue(); if (n > 255) throw m4no('SPS ungültig'); for (let i = 0; i < n; i++) r.se(); }
    r.ue(); r.u(1);
    const w = r.ue() + 1, h = r.ue() + 1, frame = r.u(1);
    if (!frame) r.u(1);
    r.u(1);
    let cw = 0, ch = 0;
    if (r.u(1)) { const a = r.ue(), b = r.ue(), c = r.ue(), e = r.ue(); cw = (a + b) * (chroma === 0 || chroma === 3 || sep ? 1 : 2); ch = (c + e) * (chroma === 1 && !sep ? 2 : 1) * (2 - frame); }
    const W = w * 16 - cw, H = h * 16 * (2 - frame) - ch;
    if (!(W > 0 && W <= 8192 && H > 0 && H <= 8192)) throw m4no('Bildgröße ungültig');
    return [W, H];
  }
  // Ein Bild (PES-Paket) → { pts, nals } wenn es ein Schlüsselbild ist (all: jedes Bild, key sagt es dazu); SPS/PPS werden in S gemerkt
  function tsPicture(parts, S, all) {
    const d = parts.length === 1 ? parts[0] : m4concat(parts);
    if (d.length < 14 || d[0] || d[1] || d[2] !== 1 || (d[3] & 0xf0) !== 0xe0) return null;
    const pts = d[7] & 0x80 ? (d[9] & 14) * 536870912 + d[10] * 4194304 + (d[11] & 254) * 16384 + d[12] * 128 + (d[13] & 254) / 2 : -1;
    if (S.first === undefined && pts >= 0) S.first = pts;
    const nals = [], sps = [], pps = [];
    let key = 0, a = -1;
    const take = (z) => {
      if (a < 0 || z <= a) return true;
      while (z > a && !d[z - 1]) z--;   // Nullbytes vor dem nächsten Startcode
      const n = d.subarray(a, z), t = n[0] & 31;
      if (t === 7) sps.push(n.slice()); else if (t === 8) pps.push(n.slice());
      else if (t === 5) { key = 1; nals.push(n); }
      else if (t === 1) {   // Bild ohne IDR-Kennung: nur, wenn es ganz aus I-Abschnitten besteht
        let intra = false;
        try { const r = h264Bits(n.subarray(0, 24), 1); r.ue(); const s = r.ue() % 5; intra = s === 2 || s === 4; } catch (e) {}
        if (!intra && !all) return false;
        key = intra && (key || !nals.length) ? 1 : 0; nals.push(n);
      }
      return true;
    };
    for (let i = 9 + d[8]; i + 3 < d.length; i++) if (d[i + 2] === 1 && !d[i] && !d[i + 1]) { if (!take(i)) return null; a = i + 3; i += 2; }
    if (!take(d.length)) return null;
    if (sps.length) S.sps = sps; if (pps.length) S.pps = pps;
    return (key || all && nals.length) && S.sps && S.pps ? { pts: pts, nals: nals, key: !!key } : null;
  }
  // S: { pmt, pid, sps, pps, first } – über mehrere Lesevorgänge desselben Stücks. whole: d reicht bis zum Ende des Stücks
  // each: statt des ersten Schlüsselbilds jedes Bild der Reihe nach (für die Lupe)
  function tsKeyPicture(d, S, whole, each) {
    let o = tsSync(d), cur = null;
    if (o < 0) throw m4no('kein MPEG-TS', 'codec');
    for (; o + 188 <= d.length; o += 188) {
      if (d[o] !== 0x47) { const x = tsSync(d.subarray(o)); if (x < 0) break; o += x; cur = null; }
      const pid = (d[o + 1] & 31) << 8 | d[o + 2], start = !!(d[o + 1] & 0x40), end = o + 188;
      let b = o + 4;
      if (d[o + 3] & 0x20) b += 1 + d[b];
      if (!(d[o + 3] & 0x10) || b >= end) continue;
      if (pid === 0 && start && S.pid === undefined) { const s = b + d[b] + 1; if (s + 12 <= end) S.pmt = (d[s + 10] & 31) << 8 | d[s + 11]; }
      else if (pid === S.pmt && start && S.pid === undefined) {
        const s = b + d[b] + 1, z = Math.min(end, s + 3 + ((d[s + 1] & 15) << 8 | d[s + 2]) - 4);
        for (let p = s + 12 + ((d[s + 10] & 15) << 8 | d[s + 11]); p + 5 <= z; p += 5 + ((d[p + 3] & 15) << 8 | d[p + 4])) if (d[p] === 0x1b) { S.pid = (d[p + 1] & 31) << 8 | d[p + 2]; break; }
        if (S.pid === undefined) throw m4no('kein H.264 im Stück', 'codec');
      } else if (pid === S.pid) {
        if (d[o + 3] & 0xc0) throw m4no('verschlüsselt', 'encrypted');
        if (start) { const k = cur && tsPicture(cur, S, !!each); if (k && each) each(k); else if (k) return Object.assign(k, { end: o }); cur = []; }
        if (cur) cur.push(d.subarray(b, end));
      }
    }
    const k = whole && cur ? tsPicture(cur, S, !!each) : null;
    if (each) { if (k) each(k); return null; }
    return k && Object.assign(k, { end: d.length });
  }
  // Initialisierung für ein einzelnes H.264-Bild (Annex B → avcC, eine Bildspur, Zeitbasis 1000)
  function h264Init(S) {
    const W = m4w(), be = W.be, sp = S.sps[0], wh = h264Size(sp), z = (n) => new Uint8Array(n);
    const sets = (L) => m4concat(L.map((x) => m4concat([be([16, x.length]), x])));
    const avcC = W.box('avcC', be([8, 1], [8, sp[1]], [8, sp[2]], [8, sp[3]], [8, 255], [8, 0xe0 | S.sps.length]), sets(S.sps), be([8, S.pps.length]), sets(S.pps));
    const avc1 = W.box('avc1', z(6), be([16, 1]), z(16), be([16, wh[0]], [16, wh[1]], [32, 0x480000], [32, 0x480000], [32, 0], [16, 1]), z(32), be([16, 24], [16, 65535]), avcC);
    const mat = be([32, 65536], [32, 0], [32, 0], [32, 0], [32, 65536], [32, 0], [32, 0], [32, 0], [32, 0x40000000]), txt = (s) => new TextEncoder().encode(s), empty = (t) => W.box(t, be([32, 0], [32, 0]));
    const stbl = W.box('stbl', W.box('stsd', be([32, 0], [32, 1]), avc1), empty('stts'), empty('stsc'), W.box('stsz', z(12)), empty('stco'));
    const minf = W.box('minf', W.box('vmhd', be([32, 1], [32, 0], [32, 0])), W.box('dinf', W.box('dref', be([32, 0], [32, 1]), W.box('url ', be([32, 1])))), stbl);
    const mdia = W.box('mdia', W.box('mdhd', be([32, 0], [32, 0], [32, 0], [32, 1000], [32, 0], [16, 0x55c4], [16, 0])), W.box('hdlr', be([32, 0], [32, 0]), txt('vide'), z(13)), minf);
    const trak = W.box('trak', W.box('tkhd', be([32, 7], [32, 0], [32, 0], [32, 1], [32, 0], [32, 0]), z(16), mat, be([32, wh[0] * 65536], [32, wh[1] * 65536])), mdia);
    const mvhd = W.box('mvhd', be([32, 0], [32, 0], [32, 0], [32, 1000], [32, 0], [32, 65536], [16, 256]), z(10), mat, z(24), be([32, 2]));
    return { type: 'video/mp4; codecs="avc1.' + m4hex(sp[1]) + m4hex(sp[2]) + m4hex(sp[3]) + '"',
      init: m4concat([W.box('ftyp', txt('iso6'), be([32, 0]), txt('iso6isomavc1')), W.box('moov', mvhd, trak, W.box('mvex', W.box('trex', be([32, 0], [32, 1], [32, 1], [32, 0], [32, 0], [32, 0]))))]) };
  }

  // NAL-Einheiten eines Bildes als MP4-Probe (Länge + NAL)
  const h264Sample = (nals) => m4concat(nals.map((n) => { const x = new Uint8Array(4 + n.length), l = n.length; x[0] = l >>> 24; x[1] = l >>> 16; x[2] = l >>> 8; x[3] = l; x.set(n, 4); return x; }));

  class HlsPeek {
    // o: { frags (hls.js-Stückliste einer abgeschlossenen Liste), rate (Bit/s, 0 = unbekannt), allowed(url), session }
    constructor(o) { this.L = o.frags; this.o = o; this.dead = false; this.inits = new Map(); this.info = new Map(); this.head = new PeekHead(o.rate && Math.ceil(peekIn(o.rate / 9, 32768, 2 * PEEK.head) / 4096) * 4096); this.good = 0; this.last = null; this.whole = false; }
    static can(d) {
      const L = d && !d.live && d.fragments;
      return !!(L && L.length && !L.some((f) => f.encrypted) && !L.every((f) => f.gap));
    }
    key(t) {
      const L = this.L;
      if (this.dead || !L.length) return null;
      let i = 0, hi = L.length - 1;
      while (i < hi) { const m = (i + hi + 1) >> 1; if (L[m].start <= t + 0.001) i = m; else hi = m - 1; }
      // Lange Stücke: ist eines gelesen (Größe bekannt), auch Bilder aus seiner Mitte
      const f = L[i], x = this.info.get(i), n = x && x.total ? Math.round(f.duration / PEEK.step) : 1;
      if (f.duration > 1.5 * PEEK.step) {
        const j = peekIn(Math.round((t - f.start) / f.duration * n), 0, n - 1);
        if (x && x.total || !x) { const at = x && x.at && x.at.get(j); return { id: 's' + i + '.' + j, t: at !== undefined ? at : f.start + j * f.duration / n, i: i, j: j, n: n }; }
      }
      if (i + 1 < L.length && L[i + 1].start - t < t - f.start) i++;
      return Math.abs(L[i].start - t) <= Math.max(PEEK.far, L[i].duration) ? { id: 's' + i + '.0', t: L[i].start, i: i, j: 0, n: 1 } : null;
    }
    reader() {
      const r = { dead: false, ac: null, read: 0, halt: () => { r.dead = true; try { if (r.ac) r.ac.abort(); } catch (e) {} } };
      return r;
    }
    // Bereich [lo, hi) einer Adresse; am Ende des Stücks auch weniger. total: Gesamtgröße, soweit der Server sie nennt
    async read(u, lo, hi, r) {
      const f = rawFetch || (typeof fetch === 'function' ? fetch : null);
      for (let k = 0; ; k++) {
        if (r.dead || this.dead) throw m4abort();
        if (!f || !this.o.allowed(u)) throw m4no('Quelle nicht mehr zulässig', 'stale');
        const ac = r.ac = new AbortController();
        let late = false;
        const tm = setTimeout(() => { late = true; ac.abort(); }, PEEK.timeout), over = dashOwnRead(u);   // (zählt nie als Abruf der Seite)
        try {
          const all = lo === 0 && hi >= 2 ** 40;   // das ganze Stück: wie der Player der Seite, ohne Teilbereich
          const init = { method: 'GET', mode: 'cors', signal: ac.signal, headers: this.whole || all ? {} : { Range: 'bytes=' + lo + '-' + (hi - 1) } };
          const q = hlsRequest(this.o.session, u, init, false, true), res = await (typeof q.then === 'function' ? q.then(f) : f(q));
          if (res.status === 416) return { d: new Uint8Array(0), total: lo };
          if (res.status !== 206 && res.status !== 200) throw m4no('HTTP ' + res.status, res.status >= 500 || res.status === 408 || res.status === 429 ? 'transient' : 'access');
          // Server ohne Teilbereiche hinter dem Hintergrundleser: der gibt dann nur den Kopf weiter – ganzes Stück lesen
          if (res.status === 200 && res.type === 'default' && !this.whole && !all) { this.whole = true; k--; continue; }
          const cr = /^bytes (\d+)-(\d+)\/(\d+|\*)$/.exec((res.headers.get('Content-Range') || '').trim()), skip = res.status === 200 ? lo : 0;
          if (res.status === 206 && cr && +cr[1] !== lo) throw m4no('Content-Range passt nicht zur Anfrage', 'range');
          if (skip > PEEK.sample) throw m4no('Server liefert keine Teilbereiche', 'range');
          if (res.status === 200 && !all) this.plain = true;   // ohne Teilbereiche kostet ein Bild aus der Mitte das halbe Stück: nicht im Hintergrund
          const total = cr && cr[3] !== '*' ? +cr[3] : res.status === 200 && +(res.headers.get('Content-Length') || 0) || 0;
          const rd = res.body.getReader(), parts = [];
          let n = 0;
          while (n < skip + hi - lo) { const x = await rd.read(); if (x.done) break; parts.push(x.value); n += x.value.length; r.read += x.value.length; if (n > skip + (all ? PEEK.group : hi - lo) && all) { rd.cancel().catch(() => {}); throw m4no('Stück zu groß', 'limit'); } }
          rd.cancel().catch(() => {});
          if (r.dead || this.dead) throw m4abort();
          return { d: m4concat(parts).subarray(skip, skip + hi - lo), total: total };
        } catch (e) {
          if (r.dead || this.dead) throw m4abort();
          if (e instanceof Mp4Reject && e.kind !== 'transient' || k >= 1) throw e instanceof Mp4Reject ? e : m4no(late ? 'Zeitüberschreitung' : 'Netzfehler', 'transient');
          await new Promise((x) => setTimeout(x, 300));
        } finally { clearTimeout(tm); over(); if (r.ac === ac) r.ac = null; }
      }
    }
    span(f) { const b = f.byteRange || []; return b.length === 2 ? [f.byteRangeStartOffset, f.byteRangeEndOffset] : [0, 2 ** 40]; }
    async load(k, r) {
      const f = this.L[k.i], b = this.span(f);
      const out = f.webm ? await this.webm(f, b, r) : f.initSegment ? await this.fmp4(f, b, r) : k.j ? await this.middle(k, f, b, r) : await this.start(k, f, b, r);
      out.size = r.read; this.good++;
      return out;
    }
    async initOf(f, r) {   // Initialisierung eines Stücks (einmal je Adresse gelesen)
      const s = f.initSegment, sb = this.span(s), id = s.url + '|' + sb[0];
      let I = this.inits.get(id);
      if (!I) {
        const x = await this.read(s.url, sb[0], Math.min(sb[1], sb[0] + (1 << 20)), r), d = x.d, P = { boxes: 0, samples: 0 };
        if (f.webm) { this.inits.set(id, I = wmDashInit(d)); return I; }
        let mv = null;
        for (let o = 0; o + 8 <= d.length && !mv; ) { const h = m4top(d, o, 0, d.length); if (h.type === 'moov') mv = h; o = h.end; }
        if (!mv) throw m4no('Filmkopf (moov) fehlt');
        const md = d.slice(mv.start, mv.end), info = m4moov(md, m4box(md, 0, md.length), P, md.length, mv), T = info.sel.find((t) => t.handler === 'vide');
        if (!T || !info.fragmented) throw m4no('keine Bildspur', 'codec');
        I = { T: T, tracks: new Map(info.sel.map((t) => [t.id, t])), type: 'video/mp4; codecs="' + T.codec + '"', init: m4init(md, Object.assign({}, info, { sel: [T] })) };
        this.inits.set(id, I);
      }
      return I;
    }
    async webm(f, b, r) {   // Anfang des Stücks: der erste Block ist ein VP9-Schlüsselbild
      const I = await this.initOf(f, r);
      let d = new Uint8Array(0);
      for (let hi = this.head.n; ;) {
        const x = await this.read(f.url, b[0] + d.length, Math.min(b[1], b[0] + hi), r);
        d = d.length ? m4concat([d, x.d]) : x.d;
        let hit = null;
        const need = wmPics(d, I.video, (y) => { hit = y; return false; });
        if (hit) {
          if (!vp9Key(hit.d)) throw m4no('WebM: VP9-Schlüsselbild fehlt');
          this.head.saw(hit.end);
          const raw = hit.d.slice();
          return { type: I.type, init: I.init, pic: wmPicAt(I.video, raw), raw: raw, t: f.start };
        }
        if (need <= d.length || need > PEEK.sample || !x.d.length) throw m4no('WebM: kein Bild am Anfang des Stücks');
        hi = need;
      }
    }
    group(t, cap) {
      const L = this.L;
      if (this.dead || !L.length) return null;
      let i = 0, hi = L.length - 1;
      while (i < hi) { const m = (i + hi + 1) >> 1; if (L[m].start <= t + 0.001) i = m; else hi = m - 1; }
      const f = L[i], b = this.span(f), x = this.info.get(i), n = b[1] < 2 ** 40 ? b[1] - b[0] : x && x.total || f.size || (this.o.rate || 1e6) * f.duration / 8;
      return n <= cap && t <= f.start + f.duration + 0.1 ? { id: 'g' + i, a: f.start, b: f.start + f.duration, i: i } : null;
    }
    async pics(g, r) {   // das ganze Stück → alle Bilder (Dekodierreihenfolge)
      const f = this.L[g.i], b = this.span(f), I = f.initSegment ? await this.initOf(f, r) : null, x = await this.read(f.url, b[0], b[1], r), list = [];
      f.size = x.d.length;
      if (I && f.webm) { wmPics(x.d, I.video, (y) => { if (list.length || vp9Key(y.d)) list.push({ t: y.t, key: !list.length, d: y.d }); }); }
      else if (I) list.push(...m4groupPics(x.d, I.tracks, I.T));
      else {
        const S = {};
        tsKeyPicture(x.d, S, true, (p) => { if (!list.length && !p.key) return; list.push({ t: p.pts >= 0 && S.first >= 0 ? (p.pts - S.first) / 90000 : list.length ? list[list.length - 1].t + 0.001 : 0, key: !list.length, d: h264Sample(p.nals) }); });
        if (!list.length) throw m4no('kein Schlüsselbild im Stück', 'codec');
        for (const y of list) y.t += f.start;
        const it = h264Init(S), cfg = peekConfig(it);
        if (!cfg) throw m4no('Codec nicht direkt dekodierbar', 'codec');
        return { cfg: cfg, list: list, type: it.type, init: it.init, pack: { id: 1, scale: 1000 } };
      }
      const cfg = peekConfig({ type: I.type, init: I.init });
      if (!cfg || !list.length) throw m4no('Codec nicht direkt dekodierbar', 'codec');
      if (f.shift === undefined) peekAlign(list, f.start); else for (const y of list) y.t += f.shift;   // (DASH: genaue Zeitachse aus dem Manifest)
      return { cfg: cfg, list: list, type: I.type, init: I.init, pack: f.webm ? { video: I.video } : { id: I.T.id, scale: I.T.scale } };
    }
    async fmp4(f, b, r) {
      const I = await this.initOf(f, r);
      const pic = await peekFragment(async (lo, hi) => (await this.read(f.url, lo, hi, r)).d, { off: b[0], end: b[1] }, I.tracks, I.T, this.head);
      return { type: I.type, init: I.init, pic: peekPic(I.T.id, I.T.scale, pic), raw: pic, t: f.start };
    }
    item(S, k, t) {   // S: SPS/PPS; ein Bild als MP4-Probe (Länge + NAL)
      const pic = h264Sample(k.nals);
      const sig = S.sps.concat(S.pps).map((x) => x.join()).join('|');
      if (!this.last || this.last.sig !== sig) this.last = Object.assign({ sig: sig }, h264Init(S));   // (gleiche Kennwerte: dieselbe Initialisierung)
      return { type: this.last.type, init: this.last.init, pic: peekPic(1, 1000, pic), raw: pic, t: t };
    }
    async start(k, f, b, r) {   // vom Anfang des Stücks so viel, bis sein erstes Schlüsselbild ganz da ist
      const S = {};
      let d = new Uint8Array(0), total = 0;
      for (let step = this.head.n; ; step = Math.min(2 * step, PEEK.headMax)) {
        const hi = Math.min(b[1], b[0] + d.length + step), x = await this.read(f.url, b[0] + d.length, hi, r), whole = b[0] + d.length + x.d.length < hi || hi === b[1];
        d = d.length ? m4concat([d, x.d]) : x.d; total = x.total || total;
        const p = tsKeyPicture(d, S, whole);
        if (p) {
          this.head.saw(p.end);
          this.info.set(k.i, { total: b[1] < 2 ** 40 ? b[1] - b[0] : total, S: S, sync: tsSync(d), first: S.first, at: new Map() });
          return this.item(S, p, f.start + (p.pts >= 0 && S.first >= 0 ? Math.max(0, (p.pts - S.first) / 90000) : 0));
        }
        if (whole || d.length >= PEEK.sample) throw m4no('kein Schlüsselbild im Stück', 'codec');
      }
    }
    // Mitte eines langen Stücks: Fenster an der anteiligen Stelle; die genaue Zeit steht im Bild (PTS)
    async middle(k, f, b, r) {
      const x = this.info.get(k.i), S = Object.assign({}, x.S), lo = x.sync + 188 * Math.floor(x.total * k.j / k.n / 188);
      let d = new Uint8Array(0);
      for (let step = Math.max(this.head.n, PEEK.mid); ; step = 2 * PEEK.mid) {
        const from = b[0] + lo + d.length, hi = Math.min(b[1], from + step), y = await this.read(f.url, from, hi, r), whole = y.d.length < hi - from || hi === b[1];
        d = d.length ? m4concat([d, y.d]) : y.d;
        const p = d.length > 564 ? tsKeyPicture(d, S, whole) : null, t = p && p.pts >= 0 && x.first >= 0 ? f.start + (p.pts - x.first) / 90000 : -1;
        if (p) { if (t < f.start || t > f.start + f.duration + 1) throw m4no('Zeit des Bildes unklar'); x.at.set(k.j, t); return this.item(S, p, t); }
        if (whole || d.length >= PEEK.sample) { x.total = 0; throw m4no('nur ein Schlüsselbild im Stück', 'none'); }   // dann genügt das Bild vom Anfang
      }
    }
  }

  // ---------- Anzeige, schneller Weg: ein Bild direkt durch den Dekodierer (WebCodecs) ----------
  // Kein Anhängen, Springen und Warten auf die Bildausgabe eines Elements – auf Handys der langsamste Teil. Nur H.264 und VP9 und nur,
  // wenn das Bild so gezeigt wird, wie es gespeichert ist (keine Drehung, quadratische Bildpunkte): alles andere macht das Element.
  const peekCfgs = new WeakMap();
  function peekConfig(it) {
    if (peekCfgs.has(it.init)) return peekCfgs.get(it.init);
    let c = null;
    try {
      if (/^video\/webm/.test(it.type)) c = { codec: 'vp09.00.10.08' };   // (gelesen werden nur VP9-Schlüsselbilder mit Profil 0)
      else {
        const d = it.init, P = { boxes: 0, samples: 0 }, codec = (/codecs="([^",]+)"/.exec(it.type) || [])[1] || '';
        const top = m4kids(d, { type: '', body: 0, end: d.length }, P), mv = m4kids(d, m4get(top, 'moov', true), P), tk = m4kids(d, m4get(mv, 'trak', true), P);
        const plain = (b, v0) => { const o = b.body + v0 + (d[b.body] === 1 ? 12 : 0); return o + 36 <= b.end && [65536, 0, 0, 0, 65536].every((x, i) => m4u32(d, o + 4 * i) === x); };   // Einheitsmatrix
        const down = (b, L) => L.reduce((a, n) => m4get(m4kids(d, a, P), n, true), b), sd = down(m4get(tk, 'mdia', true), ['minf', 'stbl', 'stsd']);
        const e = m4kids(d, { type: 'stsd', body: sd.body + 8, end: sd.end }, P)[0], K = m4kids(d, { type: e.type, body: e.body + 78, end: e.end }, P);
        if (plain(m4get(mv, 'mvhd', true), 36) && plain(m4get(tk, 'tkhd', true), 40) && !K.some((k) => k.type === 'clap' || k.type === 'pasp' && m4u32(d, k.body) !== m4u32(d, k.body + 4))) {
          if (/^avc[13]\./.test(codec)) { const a = m4get(K, 'avcC', true); c = { codec: codec, description: d.slice(a.body, a.end) }; } else if (/^vp09\./.test(codec)) c = { codec: codec };
        }
      }
    } catch (e) { c = null; }
    peekCfgs.set(it.init, c);
    return c;
  }
  class PeekCode {
    constructor() { this.d = null; this.c = null; this.n = 0; this.end = null; this.dead = false; }
    static can(it) { return typeof VideoDecoder === 'function' && typeof EncodedVideoChunk === 'function' && !!it.raw && !!peekConfig(it); }
    async open(c) {
      if (this.d && this.c === c && this.d.state === 'configured') return;
      // Zuerst ohne Dekodier-Baustein: Den braucht der Film, und Handys haben wenige davon
      let q = null;
      for (const h of ['prefer-software', 'no-preference']) {
        const x = Object.assign({ hardwareAcceleration: h, optimizeForLatency: true }, c);
        if ((await VideoDecoder.isConfigSupported(x)).supported) { q = x; break; }
      }
      if (!q || this.dead) throw m4no('Dekodierer nicht verfügbar', 'codec');
      if (!this.d || this.d.state === 'closed') {
        this.d = new VideoDecoder({ output: (f) => { const e = this.end; if (e && f.timestamp === e.at) { this.end = null; e.res(f); } else f.close(); }, error: () => this.fail() });
      }
      this.d.configure(q); this.c = c;
    }
    fail(at) { const e = this.end; if (!e || at && e.at !== at) return; this.end = null; e.res(null); }
    // Ein Bild → VideoFrame (der Aufrufer schließt es) oder null; dann übernimmt das Element. Nie gleichzeitig aufrufen.
    async show(it) {
      let tm = 0;
      try {
        await this.open(peekConfig(it));
        const at = ++this.n * 1e6;   // an der eigenen Zeitmarke erkannt: nie ein anderes Bild
        const got = new Promise((res) => { this.end = { at: at, res: res }; tm = setTimeout(() => this.fail(at), 1500); });
        this.d.decode(new EncodedVideoChunk({ type: 'key', timestamp: at, data: it.raw }));
        const over = () => this.fail(at);
        this.d.flush().then(over, over);   // (ausgegeben, bevor flush fertig ist – sonst kam kein Bild)
        const f = await got;
        if (!f || this.dead) { if (f) f.close(); this.close(); return null; }
        return f;
      } catch (e) { this.close(); return null; } finally { clearTimeout(tm); }
    }
    close() { this.dead = true; this.fail(); try { if (this.d && this.d.state !== 'closed') this.d.close(); } catch (e) {} this.d = null; }
  }

  // ---------- Eine Bildgruppe der Reihe nach dekodieren (Lupe, Bildvergleich) ----------
  class PeekRun {
    constructor() { this.d = null; this.dead = false; }
    static can() { return typeof VideoDecoder === 'function' && typeof EncodedVideoChunk === 'function'; }
    // x: { cfg, list } aus pics() · see(bild, zeit) sieht jedes Bild in Anzeigereihenfolge (das Bild gilt nur während des Aufrufs);
    // false: genug. → true, wenn die Gruppe ohne Fehler durchlief
    async run(x, see) {
      let bad = false, stop = false, tm = 0;
      const n = x.list.length;
      if (!n || this.dead) return false;
      try {
        // Kleine Bilder ohne Dekodier-Baustein (den braucht der Film), große zuerst mit
        const soft = x.list.reduce((a, y) => a + y.d.length, 0) / n < 15000, L = soft ? ['prefer-software', 'no-preference'] : ['no-preference', 'prefer-software'];
        let q = null;
        for (const h of L) { const y = Object.assign({ hardwareAcceleration: h }, x.cfg); if ((await VideoDecoder.isConfigSupported(y)).supported) { q = y; break; } }
        if (!q || this.dead) return false;
        const lost = new Promise((res) => { this.quit = res; });
        this.d = new VideoDecoder({ output: (f) => { try { if (!stop && !this.dead && see(f, f.timestamp / 1e6) === false) stop = true; } catch (e) { bad = true; } finally { f.close(); } }, error: () => { bad = true; this.quit(); } });
        this.d.configure(q);
        const end = performance.now() + 12000;
        for (const y of x.list) {
          while (this.d && !this.dead && !bad && !stop && this.d.decodeQueueSize > 8) { if (performance.now() > end) { bad = true; break; } await new Promise((r) => setTimeout(r, 4)); }
          if (stop || bad || this.dead) break;
          this.d.decode(new EncodedVideoChunk({ type: y.key ? 'key' : 'delta', timestamp: Math.round(y.t * 1e6), data: y.d }));
        }
        if (!stop && !bad && !this.dead) await Promise.race([this.d.flush().catch(() => { bad = !stop; }), lost, new Promise((r) => { tm = setTimeout(() => { bad = true; r(); }, 6000); })]);
        return !bad && !this.dead;
      } catch (e) { return false; } finally { clearTimeout(tm); this.close(true); }
    }
    close(done) { if (!done) this.dead = true; const d = this.d; this.d = null; try { if (d && d.state !== 'closed') d.close(); } catch (e) {} if (this.quit) this.quit(); }
  }

  // ---------- Anzeige: ein stummes Element, ein Bild nach dem anderen ----------
  class PeekView {
    constructor(v) { this.v = v; this.n = 0; this.dead = false; this.sb = null; this.ms = null; this.blob = ''; this.fails = 0; this.type = ''; this.init = null; }
    static can() { return typeof MediaSource === 'function' && !!HTMLVideoElement.prototype.requestVideoFrameCallback; }
    wait(el, ev, go) {
      return new Promise((res, rej) => {
        const fin = (ok) => { clearTimeout(tm); el.removeEventListener(ev, end); this.v.removeEventListener('error', bad); if (ok) res(); else rej(m4no('Vorschaubild nicht darstellbar', 'mse')); };
        const end = () => fin(true), bad = () => fin(false), tm = setTimeout(bad, PEEK.wait);
        el.addEventListener(ev, end); this.v.addEventListener('error', bad);
        try { go(); } catch (e) { bad(); }
      });
    }
    frameAt(at) {
      return new Promise((res) => {
        const tm = setTimeout(() => res(false), PEEK.wait);
        const cb = (now, m) => {
          if (Math.abs(m.mediaTime - at) < 0.5) { clearTimeout(tm); res(true); } else if (!this.dead) this.v.requestVideoFrameCallback(cb);
        };
        this.v.requestVideoFrameCallback(cb);
      });
    }
    async attach(it) {
      const ms = this.ms = new MediaSource();
      this.blob = URL.createObjectURL(ms);
      await this.wait(ms, 'sourceopen', () => { this.v.src = this.blob; });   // einzige Quellzuweisung: blob: der eigenen MediaSource
      URL.revokeObjectURL(this.blob);
      if (this.dead) throw m4abort();
      this.sb = ms.addSourceBuffer(it.type); this.type = it.type;
    }
    // it: { type, init, pic(n) } im Element zeigen → true (dann steht es in this.v). Nie gleichzeitig aufrufen.
    async show(it) {
      if (this.dead) return false;
      try {
        if (!this.sb) await this.attach(it);
        if (this.init !== it.init) {
          if (this.type !== it.type) { this.sb.changeType(it.type); this.type = it.type; }
          await this.wait(this.sb, 'updateend', () => this.sb.appendBuffer(it.init)); this.init = it.init;
        }
        if (this.n > 20 && this.n % 20 === 0) await this.wait(this.sb, 'updateend', () => this.sb.remove(0, 2 * this.n - 10));
        await this.wait(this.sb, 'updateend', () => this.sb.appendBuffer(it.pic(this.n)));
        if (this.dead) return false;
        this.ms.endOfStream();   // (sonst wartet der Decoder auf weitere Bilder)
        const at = 2 * this.n++;
        // „seeked“ allein genügt nicht: das Element kann dann noch das vorige Bild halten. Maßgeblich ist die Bildmeldung mit
        // genau dieser Stelle; ohne sie gibt es kein Bild (nie ein falsches)
        const shown = this.frameAt(at);
        await this.wait(this.v, 'seeked', () => { this.v.currentTime = at + 0.01; });
        if (!(await shown)) { this.fails++; return false; }
        this.fails = 0;
        return !this.dead && this.v.readyState >= 2 && this.v.videoWidth > 0;
      } catch (e) {
        if (++this.fails >= 3 || e && e.kind === 'mse') this.close();
        return false;
      }
    }
    close() {
      if (this.dead) return;
      this.dead = true;
      try { if (this.blob) { URL.revokeObjectURL(this.blob); this.v.removeAttribute('src'); this.v.load(); } } catch (e) {}
      this.sb = null; this.ms = null; this.init = null;
    }
  }

  // ---------- Eine ganze Bildgruppe im Element (Firefox auf dem Handy: dort gibt es keinen direkten Dekodierer) ----------
  // Die Gruppe aus pics() kommt, neu verpackt und an ihrer Filmzeit, in ein eigenes stummes Element. Ein Sprung dorthin zeigt genau das
  // Bild der gesuchten Stelle – ohne es zu kopieren.
  function peekPack(x) {   // → { d: Medienfragment, T: Zeiten der Bilder, aufsteigend }
    const L = x.list, n = L.length;
    if (x.pack.video) {   // WebM: ein Cluster, das letzte Bild mit eigener Dauer
      const u = (v) => [v >>> 24 & 255, v >>> 16 & 255, v >>> 8 & 255, v & 255], sz = (v) => [0x10 | v >>> 24 & 15].concat(u(v).slice(1)), at = L.map((y) => Math.max(0, Math.round(y.t * 1000))), t0 = at[0], parts = [];
      L.forEach((y, i) => {
        const r = at[i] - t0, k = 4 + y.d.length;
        if (r < 0 || r > 32767) throw m4no('WebM: Gruppe zu lang', 'limit');
        const head = [128 + x.pack.video, r >> 8 & 255, r & 255];
        if (i < n - 1) { parts.push(new Uint8Array([0xa3].concat(sz(k), head, [y.key ? 0x80 : 0])), y.d); return; }
        const tail = [0x9b, 0x82, 0, 40].concat(y.key ? [] : [0xfb, 0x81, 0xff]);
        parts.push(new Uint8Array([0xa0].concat(sz(5 + k + tail.length), [0xa1], sz(k), head, [0])), y.d, new Uint8Array(tail));
      });
      const len = 6 + parts.reduce((a, p) => a + p.length, 0);
      return { d: m4concat([new Uint8Array([0x1f, 0x43, 0xb6, 0x75].concat(sz(len), [0xe7, 0x84], u(t0)))].concat(parts)), T: at.map((v) => v / 1000) };
    }
    const scale = x.pack.scale, pts = L.map((y) => Math.max(0, Math.round(y.t * scale))), s = { dur: [], size: [], sync: [], cto: [], dts: [], off: [] };
    pts.slice().sort((a, b) => a - b).forEach((v, i) => { s.dts.push(i ? Math.max(v, s.dts[i - 1] + 1) : v); });
    let off = 0;
    L.forEach((y, i) => {
      s.dur.push(i + 1 < n ? s.dts[i + 1] - s.dts[i] : i ? s.dur[i - 1] : Math.max(1, Math.round(scale / 25)));
      s.size.push(y.d.length); s.sync.push(y.key ? 1 : 0); s.cto.push(pts[i] - s.dts[i]); s.off.push(off); off += y.d.length;
    });
    return { d: m4frag(1, { parts: [{ t: { id: x.pack.id, dshift: 0, s: s }, a: 0, b: n }] }, [{ lo: 0, hi: off, d: m4concat(L.map((y) => y.d)) }]), T: pts.map((v) => v / scale).sort((a, b) => a - b) };
  }
  class PeekClip extends PeekView {
    constructor(v) { super(v); this.G = []; this.at = -1; this.q = Promise.resolve(true); }   // G: [{ id, a, b, n, T }] – was im Element liegt
    has(t) { return !this.dead && this.G.find((g) => t >= g.a - 0.05 && t < g.b) || null; }
    // Nächstes Bild bis t (das, das der Film dort zeigt) mit seinem Abstand zum folgenden
    static frame(T, t) {
      let lo = 0, hi = T.length - 1;
      while (lo < hi) { const m = (lo + hi + 1) >> 1; if (T[m] <= t + 0.002) lo = m; else hi = m - 1; }
      return { t: T[lo], gap: lo + 1 < T.length ? T[lo + 1] - T[lo] : lo ? T[lo] - T[lo - 1] : 0.04 };
    }
    // Gruppe g mit dem Inhalt x (pics()) einlegen; mehr als most Bytes: die von t am weitesten entfernten zuerst heraus (gone(id)).
    // Der Reihe nach, auch wenn mehrere warten. → true
    add(g, x, t, most, gone) { return this.q = this.q.then(() => this.lay(g, x, t, most, gone)); }
    async lay(g, x, t, most, gone) {
      if (this.dead) return false;
      if (this.G.some((y) => y.id === g.id)) return true;
      try {
        const p = peekPack(x);
        if (!this.sb) await this.attach(x);
        while (this.G.length && this.G.reduce((a, y) => a + y.n, p.d.length) > most) {
          const far = this.G.reduce((a, y) => (Math.abs(y.a - t) > Math.abs(a.a - t) ? y : a));
          this.G.splice(this.G.indexOf(far), 1);
          await this.wait(this.sb, 'updateend', () => this.sb.remove(far.a, far.b));
          gone(far.id);
        }
        if (this.init !== x.init) {
          if (this.type !== x.type) { this.sb.changeType(x.type); this.type = x.type; }
          await this.wait(this.sb, 'updateend', () => this.sb.appendBuffer(x.init)); this.init = x.init;
        }
        await this.wait(this.sb, 'updateend', () => this.sb.appendBuffer(p.d));
        if (this.dead) return false;
        this.ms.endOfStream();   // (sonst wartet der Dekodierer auf weitere Bilder)
        this.G.push({ id: g.id, a: g.a, b: g.b, n: p.d.length, T: p.T });
        return true;
      } catch (e) { this.close(); return false; }
    }
    // Bild der Stelle t zeigen → seine Zeit oder -1. see(Element, Zeit): solange genau dieses Bild da ist. Nie zwei zugleich
    async go(t, see) {
      const g = this.has(t);
      if (!g) return -1;
      const f = PeekClip.frame(g.T, t), tol = Math.min(0.02, f.gap / 2);
      if (this.at === f.t && !see) return f.t;
      this.at = -1;
      let over = false;
      const shown = new Promise((res) => {
        const tm = setTimeout(() => { over = true; res(false); }, 2500);
        const cb = (now, m) => {
          if (over || this.dead) return;
          if (Math.abs(m.mediaTime - f.t) > tol) { this.v.requestVideoFrameCallback(cb); return; }   // (noch das vorige Bild)
          clearTimeout(tm); over = true;
          if (see) { try { see(this.v, m.mediaTime); } catch (e) {} }
          res(true);
        };
        this.v.requestVideoFrameCallback(cb);
      });
      try { await this.wait(this.v, 'seeked', () => { this.v.currentTime = f.t + Math.min(0.004, f.gap / 4); }); } catch (e) { over = true; return -1; }
      if (!(await shown) || this.dead) return -1;
      this.at = f.t;
      return f.t;
    }
  }
