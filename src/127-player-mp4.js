  // ---------- H2-C: kontrollierte MP4- und WebM-Wiedergabe über MediaSource (Kadri-Erweiterung, Desktop-Chromium) ----------
  // Warum: Ein eigenes Element mit Netzadresse lädt selbst – und Chromium mit eingebautem HLS spielt eine HLS-Liste auch
  // unter .mp4 und video/mp4 und lädt danach Varianten und Stücke am bewachten Weg vorbei (Berichte H2-NATIVE-MEDIA-THROTTLE,
  // H2-SICHERE-WIEDERGABE). Darum erhält Kadris Element nie eine Netzadresse, sondern nur blob: einer eigenen MediaSource,
  // in die ausschließlich geprüfte Daten gelangen:
  //  - Abruf: fetch im Seitenkontext (rawFetch – dieselbe Netzlage wie die eigene Typprobe), Range, höchstens ein Abruf
  //    gleichzeitig, kein Hintergrund, keine Erweiterungsrechte. Fremde Origins: 'omit' (anonym) und nur mit CORS-Freigabe
  //    einschließlich lesbarer Content-Range. Ein Fehlschlag ändert weder Rechte noch Sitzungsmodus (kein zweiter Weg).
  //  - Sitzungsmodus (R1): Die höchstens zulässige Betriebsart steht mit der Auswahl fest – nur eine von der Seite direkt
  //    gewählte Adresse derselben Origin darf 'same-origin' (derselbe, schon zulässige Sitzungspfad wie die eigene Probe).
  //    Nach der ersten Antwort wird sie endgültig festgelegt (m4credAfter) und gilt für jeden weiteren Teilabruf, jede
  //    Wiederholung und jeden Sprung dieses Controllers; sie kann nur sinken, nie steigen. Eine Weiterleitung, die
  //    festgehaltene Endadresse oder eine Rückkehr zur Seiten-Origin (W → B → W) verleiht keine Sitzung: Eine anonym
  //    begonnene Auswahl bleibt anonym, eine Kette über eine fremde Origin ebenfalls (Antworttyp 'cors' statt 'basic').
  //    Darüber steht die gemeinsame Entscheidung des Öffnungsvorgangs (m4session, R1-Lebenszyklus): Typprobe, jede
  //    Controllerinstanz, Wiederholung, Quellen- und Qualitätswechsel fragen sie unmittelbar vor jedem Abruf; nach dem
  //    ersten anonymen oder unklaren Schritt bleibt der ganze Vorgang anonym. Der eigene Modus sinkt schon mit den
  //    Antwortköpfen des ersten Abrufs bzw. bei dessen Fehler – vor jeder Statusprüfung und vor jeder Wiederholung.
  //    Je Abruf wird zusätzlich die konkrete Zieladresse geprüft (m4credFor). If-Range ist davon getrennt: nur gleiche
  //    Origin (kein Preflight, keine neuen CORS-Anforderungen) und starker ETag – unabhängig vom Sitzungsmodus.
  //  - Jede Antwort: 206, Content-Range genau wie angefragt, gleiche Gesamtgröße, passende Länge, dieselbe Endadresse (nach
  //    dem ersten Abruf festgehalten, danach redirect 'error'), gleicher Typ und gleiche Validatoren (ETag, Last-Modified).
  //    Gleiches Origin mit starkem ETag zusätzlich If-Range (geänderte Datei → 200 → sofort abgebrochen). 200 auf die erste
  //    Anfrage (Range ignoriert) → Körper sofort verworfen, kein weiteres Lesen.
  //    Ohne Validatoren bleibt nur eine Strukturbindung: Endadresse, Gesamtgröße, Typ und die Struktur jeder gelesenen
  //    Stelle (Fragmente: vollständiger moof/mdat-Abgleich; progressiv: Kadri erzeugt Init, moof und mdat-Kopf selbst aus
  //    dem einmal gelesenen Index, aus der Datei stammen nur Probendaten an geprüften Stellen). Das verhindert einen
  //    anderen Container oder eine Liste am Player, ist aber KEINE Versionsidentität: Eine gleich große, gleich aufgebaute
  //    andere Datei an derselben Adresse kann unbemerkt weiterspielen (Audit-Fall „mix“). Strikte Identität gibt es nur
  //    mit starkem Validator; das ist eine eigene Produktentscheidung (Bericht H2C-R1-SESSION-CONTINUITY).
  //  - MP4-Struktur ist nicht vertrauenswürdig: Größen, Offsets, Tabellen, Zeitachsen, Schachtelung, Anzahlen, externe
  //    Datenverweise (dref, esds-URL), Verschlüsselung und Codecs werden geprüft, bevor etwas genutzt wird. HLS-Listen,
  //    MPDs werden erkannt und nie übergeben. WebM erhält einen eigenen begrenzten Struktur- und Sprungmarkenprüfer.
  //  - Vorrat: ohne weitere Angaben MP4C.ahead Sekunden voraus und MP4C.behind zurück. Der Player nennt über room() mehr, je nach Netz,
  //    Bitrate und Speicher (src/170); nimmt der Browser weniger an, sinkt das Ziel. Der
  //    nächste Bereich ist schon unterwegs, während der vorige geprüft und angehängt wird (flowRead) – nur anonym, höchstens MP4C.flow zugleich.
  //  - Netzaussetzer: Nach den schnellen Wiederholungen entscheidet patience() des Players, ob derselbe Bereich später erneut
  //    versucht wird – gleiche Adresse, gleiche Prüfungen, gleicher Sitzungsmodus. Ohne patience() bleibt es bei der Ablehnung.
  //  - Grenzen (MP4C): Bereichsgröße, Kopf-, moov-, Fragment- und Abschnittsgröße, Probenzahl, Boxanzahl, Byte-Läufe,
  //    Puffer (Sekunden voraus/zurück), Zeit je Abruf, Wiederholungen (je Abruf und gesamt), Suchschritte je Durchlauf.
  //  - Abbruch: Schließen, Quellenwechsel, Navigation (der Player schließt), Spulen – veraltete Abrufe und Anhänge verfallen
  //    über eine Epoche, laufende Abrufe werden abgebrochen. Kein Rückfall: Fehler, Abbruch, Zeitüberschreitung, falsches
  //    Format, nicht unterstützter Codec → onFail; die Netzadresse erreicht das Element nie. Die blob:-Adresse wird beim
  //    Öffnen der MediaSource sofort widerrufen (weder Download- noch Identitätsadresse); st.cur bleibt die Netzadresse.
  const MP4C = Object.freeze({
    head: 64 << 10, range: 2 << 20, moov: 16 << 20, samples: 1000000, sample: 4 << 20, frag: 16 << 20, seg: 8 << 20,
    tail: 256 << 10, tops: 12, kids: 4096, boxes: 50000, tracks: 16, runs: 64, gap: 32 << 10, total: 2 ** 40, duration: 864000,
    ahead: 24, ease: 6, behind: 12, timeout: 15000, retries: 2, retryBudget: 8, scanStep: 32, segSec: 2, edit: 60,
    join: 1 << 20, whole: 60000, flow: 3, part: 256 << 10,
  });
  const M4_TOP = ['ftyp', 'moov', 'mdat', 'free', 'skip', 'wide', 'uuid', 'moof', 'sidx', 'mfra', 'styp', 'emsg', 'prft', 'meta', 'pdin'];
  const M4_FRAG_TOP = ['styp', 'sidx', 'emsg', 'prft', 'free', 'skip', 'moof', 'mdat'];
  const M4_VIDEO = ['avc1', 'avc3', 'vp09', 'av01'], M4_AUDIO = ['mp4a', 'Opus'];
  class Mp4Reject extends Error { constructor(why, kind) { super(why); this.why = why; this.kind = kind || 'format'; } }
  const m4no = (why, kind) => new Mp4Reject(why, kind);
  const m4abort = () => new Mp4Reject('abgebrochen', 'abort');
  const m4late = () => Object.assign(m4no('Zeitüberschreitung', 'transient'), { late: true });

  // ---------- Bytes und Boxen (jeder Zugriff vorher gegen die Boxgrenze geprüft: m4need) ----------
  const m4u16 = (d, o) => (d[o] << 8) | d[o + 1];
  const m4u32 = (d, o) => ((d[o] << 24) >>> 0) + (d[o + 1] << 16) + (d[o + 2] << 8) + d[o + 3];
  const m4i32 = (d, o) => m4u32(d, o) | 0;
  function m4u64(d, o) {
    const hi = m4u32(d, o);
    if (hi > 0x1fffff) throw m4no('Zahl außerhalb des Bereichs');
    return hi * 4294967296 + m4u32(d, o + 4);
  }
  function m4i64(d, o) {   // nur -1 als negativer Wert (leerer Schnitt in elst)
    if (m4u32(d, o) === 0xffffffff && m4u32(d, o + 4) === 0xffffffff) return -1;
    return m4u64(d, o);
  }
  const m4cc = (d, o) => String.fromCharCode(d[o], d[o + 1], d[o + 2], d[o + 3]);
  const m4safe = (t) => (/^[\x20-\x7e]{4}$/.test(t) ? t : '?');
  const m4hex = (x) => (x < 16 ? '0' : '') + x.toString(16);
  const m4pad = (x) => (x < 10 ? '0' : '') + x;
  // Box in d ab o, innerhalb von end (Pufferkoordinaten). Größe 0 („bis Dateiende“) nur auf oberster Ebene (m4top).
  function m4box(d, o, end) {
    if (o + 8 > end) throw m4no('Box-Kopf abgeschnitten');
    let size = m4u32(d, o), hs = 8;
    const type = m4cc(d, o + 4);
    if (size === 1) { if (o + 16 > end) throw m4no('Box-Kopf abgeschnitten'); size = m4u64(d, o + 8); hs = 16; }
    else if (size === 0) throw m4no('Box ohne Größenangabe');
    if (type === 'uuid') hs += 16;
    if (size < hs || o + size > end) throw m4no('Boxgröße ungültig (' + m4safe(type) + ')');
    return { type: type, start: o, body: o + hs, end: o + size };
  }
  // Box der obersten Ebene: Kopf in d bei at, d beginnt in der Datei bei base; Ergebnis in Dateikoordinaten
  function m4top(d, at, base, total) {
    if (at + 8 > d.length) throw m4no('Box-Kopf abgeschnitten');
    let size = m4u32(d, at), hs = 8;
    const type = m4cc(d, at + 4), start = base + at;
    if (size === 1) { if (at + 16 > d.length) throw m4no('Box-Kopf abgeschnitten'); size = m4u64(d, at + 8); hs = 16; }
    else if (size === 0) { if (type !== 'mdat') throw m4no('Box ohne Größenangabe'); size = total - start; }
    if (size < hs || start + size > total) throw m4no('Box über das Dateiende hinaus (' + m4safe(type) + ')');
    return { type: type, start: start, body: start + hs, end: start + size };
  }
  function m4kids(d, b, P) {
    const out = [];
    for (let o = b.body; o < b.end;) {
      const h = m4box(d, o, b.end);
      if (out.push(h) > MP4C.kids || ++P.boxes > MP4C.boxes) throw m4no('zu viele Boxen', 'limit');
      o = h.end;
    }
    return out;
  }
  function m4get(list, t, need) {
    let hit = null;
    for (const b of list) if (b.type === t) { if (hit) throw m4no('Box doppelt (' + t + ')'); hit = b; }
    if (need && !hit) throw m4no('Box fehlt (' + t + ')');
    return hit;
  }
  function m4need(b, n) { if (b.body + n > b.end) throw m4no('Box zu kurz (' + m4safe(b.type) + ')'); }
  function m4ver(d, b, max) { m4need(b, 4); const v = d[b.body]; if (v > max) throw m4no('Boxversion nicht unterstützt (' + m4safe(b.type) + ')'); return v; }
  function m4concat(parts) {
    let n = 0;
    for (const p of parts) n += p.length;
    const o = new Uint8Array(n);
    let at = 0;
    for (const p of parts) { o.set(p, at); at += p.length; }
    return o;
  }
  // Kopf eines Abrufs: Liste, Manifest oder WebM statt MP4? (gleiche Erkennung wie die eigene Typprobe, src/040)
  function m4sniff(b) {
    const t = mediaProbeType(b.subarray(0, 4096));
    if (t === 'hls' || t === 'dash') return t;
    if (b[0] === 0x1a && b[1] === 0x45 && b[2] === 0xdf && b[3] === 0xa3) return 'webm';
    return '';
  }

  // ---------- Filmkopf (moov): Spuren, Codecs, Verweise, Schnittlisten, Probentabellen ----------
  function m4dref(d, dinf, P) {
    if (!dinf) return () => true;   // ohne Verweistabelle: Daten in dieser Datei
    const dref = m4get(m4kids(d, dinf, P), 'dref', true);
    m4ver(d, dref, 0); m4need(dref, 8);
    const n = m4u32(d, dref.body + 4);
    if (n < 1 || n > 16) throw m4no('Datenverweise ungültig');
    const self = [];
    let o = dref.body + 8;
    for (let i = 0; i < n; i++) {
      const e = m4box(d, o, dref.end);
      m4need(e, 4);
      o = e.end;
      // nur „Daten in dieser Datei“ (Flag 1, ohne Ortsangabe); urn und url/alis mit Ortsangabe sind externe Verweise
      self.push((e.type === 'url ' || e.type === 'alis') && (d[e.body + 3] & 1) === 1);
    }
    if (o !== dref.end) throw m4no('Datenverweise ungültig');
    return (i) => i >= 1 && i <= self.length && self[i - 1];
  }
  function m4desc(d, o, end) {   // MPEG-4-Deskriptor: Kennung, Länge (1–4 Bytes)
    if (o + 2 > end) throw m4no('esds ungültig');
    const tag = d[o++];
    let len = 0, i = 0, b;
    do {
      if (o >= end || i++ === 4) throw m4no('esds ungültig');
      b = d[o++];
      len = len * 128 + (b & 0x7f);
    } while (b & 0x80);
    if (o + len > end) throw m4no('esds ungültig');
    return { tag: tag, body: o, end: o + len };
  }
  function m4aac(d, o, end) {
    const es = m4desc(d, o, end);
    if (es.tag !== 3 || es.end - es.body < 3) throw m4no('esds ungültig');
    const fl = d[es.body + 2];
    let p = es.body + 3;
    if (fl & 0x80) p += 2;
    if (fl & 0x40) throw m4no('externer Datenverweis (esds)', 'external');
    if (fl & 0x20) p += 2;
    const dc = m4desc(d, p, es.end);
    if (dc.tag !== 4 || dc.end - dc.body < 13) throw m4no('esds ungültig');
    const oti = d[dc.body];
    if (oti === 0x67) return 'mp4a.67';
    if (oti !== 0x40) throw m4no('Tonformat nicht unterstützt', 'codec');
    const si = m4desc(d, dc.body + 13, dc.end);
    if (si.tag !== 5 || si.end - si.body < 2) throw m4no('esds ungültig');
    let aot = d[si.body] >> 3;
    if (aot === 31) aot = 32 + (((d[si.body] & 7) << 3) | (d[si.body + 1] >> 5));
    if (!aot) throw m4no('esds ungültig');
    return 'mp4a.40.' + aot;
  }
  function m4codec(d, e, handler, P) {
    const t = e.type;
    if (t === 'encv' || t === 'enca') throw m4no('verschlüsselt', 'encrypted');
    if ((handler === 'vide' ? M4_VIDEO : M4_AUDIO).indexOf(t) < 0) throw m4no('Codec nicht unterstützt (' + m4safe(t) + ')', 'codec');
    let at;
    if (handler === 'vide') { m4need(e, 78); at = e.body + 78; }
    else {
      m4need(e, 28);
      if (m4u16(d, e.body + 8) !== 0) throw m4no('Tonbeschreibung dieser Version nicht unterstützt', 'codec');
      at = e.body + 28;
    }
    const kids = m4kids(d, { type: t, body: at, end: e.end }, P);
    if (kids.some((k) => k.type === 'sinf')) throw m4no('verschlüsselt', 'encrypted');
    const cfg = (n) => m4get(kids, n, true);
    if (t === 'avc1' || t === 'avc3') {
      const c = cfg('avcC');
      m4need(c, 4);
      if (d[c.body] !== 1) throw m4no('avcC ungültig');
      return t + '.' + m4hex(d[c.body + 1]) + m4hex(d[c.body + 2]) + m4hex(d[c.body + 3]);
    }
    if (t === 'vp09') {
      const c = cfg('vpcC');
      m4need(c, 7);
      if (d[c.body] !== 1) throw m4no('vpcC ungültig');
      const p = c.body + 4;
      return 'vp09.' + m4pad(d[p]) + '.' + m4pad(d[p + 1]) + '.' + m4pad(d[p + 2] >> 4);
    }
    if (t === 'av01') {
      const c = cfg('av1C');
      m4need(c, 3);
      if (d[c.body] !== 0x81) throw m4no('av1C ungültig');
      const b1 = d[c.body + 1], b2 = d[c.body + 2], prof = b1 >> 5, hbd = (b2 >> 6) & 1;
      const bits = prof === 2 && hbd ? ((b2 >> 5) & 1 ? 12 : 10) : hbd ? 10 : 8;
      return 'av01.' + prof + '.' + m4pad(b1 & 31) + (b2 >> 7 ? 'H' : 'M') + '.' + m4pad(bits);
    }
    if (t === 'Opus') { cfg('dOps'); return 'opus'; }
    const c = cfg('esds');
    m4ver(d, c, 0);
    return m4aac(d, c.body + 4, c.end);
  }
  // Schnittliste → Verschiebung der Präsentationszeit in Spur-Zeiteinheiten (A/V-Gleichlauf bei B-Frames, Tonvorlauf).
  // Unterstützt: keine; ein Abschnitt; ein leerer plus ein Abschnitt (jeweils Rate 1). Alles andere ließe sich nur mit
  // Inhaltskürzung richtig darstellen → abgelehnt statt still asynchron.
  function m4edit(d, edts, mscale, scale, P) {
    if (!edts) return 0;
    const elst = m4get(m4kids(d, edts, P), 'elst', true);
    const v = m4ver(d, elst, 1), w = v ? 20 : 12;
    m4need(elst, 8);
    const n = m4u32(d, elst.body + 4);
    if (n > 4) throw m4no('Schnittliste nicht unterstützt');
    m4need(elst, 8 + n * w);
    const es = [];
    for (let i = 0; i < n; i++) {
      const o = elst.body + 8 + i * w;
      es.push({ dur: v ? m4u64(d, o) : m4u32(d, o), mt: v ? m4i64(d, o + 8) : m4i32(d, o + 4),
        rate: m4u16(d, o + (v ? 16 : 8)), frac: m4u16(d, o + (v ? 18 : 10)) });
    }
    let delay = 0, k = 0;
    if (es.length && es[0].mt === -1) { delay = es[0].dur / mscale; k = 1; }
    const rest = es.slice(k);
    if (rest.length > 1 || delay > MP4C.edit) throw m4no('Schnittliste nicht unterstützt');
    if (!rest.length) return Math.round(delay * scale);
    const e = rest[0];
    if (e.mt < 0 || e.rate !== 1 || e.frac !== 0 || e.mt / scale > MP4C.edit) throw m4no('Schnittliste nicht unterstützt');
    return Math.round(delay * scale) - e.mt;
  }
  function m4samples(d, sb, total, moov, scale, P) {
    const g = (t) => m4get(sb, t);
    if (g('stz2')) throw m4no('Probentabelle stz2 nicht unterstützt');
    const stts = g('stts'), stsc = g('stsc'), stsz = g('stsz'), stco = g('stco'), co64 = g('co64'), ctts = g('ctts'), stss = g('stss');
    if (!stts || !stsc || !stsz || !stco === !co64) throw m4no('Probentabellen fehlen');
    const co = stco || co64;
    m4ver(d, stsz, 0); m4need(stsz, 12);
    const fixed = m4u32(d, stsz.body + 4), count = m4u32(d, stsz.body + 8);
    if (!count) throw m4no('Spur ohne Proben');
    if ((P.samples += count) > MP4C.samples) throw m4no('zu viele Proben', 'limit');
    if (!fixed) m4need(stsz, 12 + 4 * count);
    const size = new Uint32Array(count);
    for (let i = 0; i < count; i++) {
      const s = fixed || m4u32(d, stsz.body + 12 + 4 * i);
      if (s > MP4C.sample) throw m4no('Probe zu groß', 'limit');
      size[i] = s;
    }
    m4ver(d, stts, 0); m4need(stts, 8);
    const ne = m4u32(d, stts.body + 4);
    m4need(stts, 8 + 8 * ne);
    const dts = new Float64Array(count), dur = new Uint32Array(count);
    let n = 0, t = 0;
    for (let e = 0; e < ne; e++) {
      const c = m4u32(d, stts.body + 8 + 8 * e), delta = m4u32(d, stts.body + 12 + 8 * e);
      if (c > count - n) throw m4no('Zeittabelle länger als die Probentabelle');
      for (let k = 0; k < c; k++) { dts[n] = t; dur[n] = delta; t += delta; n++; }
    }
    if (n !== count) throw m4no('Zeit- und Probentabelle passen nicht');
    if (!(t > 0) || t / scale > MP4C.duration) throw m4no('Spurdauer ungültig');
    const cto = new Int32Array(count);
    if (ctts) {   // vorzeichenbehaftet gelesen (Version 1; Version 0 wird in der Praxis ebenso geschrieben)
      m4ver(d, ctts, 1); m4need(ctts, 8);
      const ce = m4u32(d, ctts.body + 4);
      m4need(ctts, 8 + 8 * ce);
      let m = 0;
      for (let e = 0; e < ce; e++) {
        const c = m4u32(d, ctts.body + 8 + 8 * e), off = m4i32(d, ctts.body + 12 + 8 * e);
        if (c > count - m || Math.abs(off) / scale > MP4C.edit) throw m4no('Kompositionstabelle ungültig');
        for (let k = 0; k < c; k++) cto[m++] = off;
      }
      if (m !== count) throw m4no('Kompositionstabelle passt nicht');
    }
    const sync = new Uint8Array(count);
    if (stss) {
      m4ver(d, stss, 0); m4need(stss, 8);
      const ns = m4u32(d, stss.body + 4);
      if (ns > count) throw m4no('Schlüsselbildtabelle ungültig');
      m4need(stss, 8 + 4 * ns);
      let last = 0;
      for (let e = 0; e < ns; e++) {
        const s = m4u32(d, stss.body + 8 + 4 * e);
        if (s <= last || s > count) throw m4no('Schlüsselbildtabelle ungültig');
        sync[s - 1] = 1; last = s;
      }
    } else sync.fill(1);
    m4ver(d, co, 0); m4need(co, 8);
    const nc = m4u32(d, co.body + 4), cw = co64 ? 8 : 4;
    m4need(co, 8 + cw * nc);
    m4ver(d, stsc, 0); m4need(stsc, 8);
    const nsc = m4u32(d, stsc.body + 4);
    if (!nsc) throw m4no('Abschnittstabelle leer');
    m4need(stsc, 8 + 12 * nsc);
    const off = new Float64Array(count);
    let s = 0, prev = 0;
    for (let e = 0; e < nsc && s < count; e++) {
      const b = stsc.body + 8 + 12 * e, first = m4u32(d, b), per = m4u32(d, b + 4);
      if (first <= prev || first > nc || !per || m4u32(d, b + 8) !== 1) throw m4no('Abschnittstabelle ungültig');
      prev = first;
      const last = e + 1 < nsc ? Math.min(nc, m4u32(d, b + 12) - 1) : nc;
      for (let c = first - 1; c < last && s < count; c++) {
        let o = co64 ? m4u64(d, co.body + 8 + 8 * c) : m4u32(d, co.body + 8 + 4 * c);
        for (let k = 0; k < per && s < count; k++) {
          // innerhalb der Datei und nie im Filmkopf selbst
          if (o + size[s] > total || (o < moov.end && o + size[s] > moov.start) || o < 8) throw m4no('Probe außerhalb der Mediendaten');
          off[s] = o; o += size[s]; s++;
        }
      }
    }
    if (s !== count) throw m4no('Abschnitte decken nicht alle Proben');
    return { count: count, size: size, dts: dts, dur: dur, cto: cto, sync: sync, off: off };
  }
  function m4trex(d, mvex, P) {
    const out = new Map();
    let fragDur = 0;
    for (const b of m4kids(d, mvex, P)) {
      if (b.type === 'mehd') { const v = m4ver(d, b, 1); m4need(b, v ? 12 : 8); fragDur = v ? m4u64(d, b.body + 4) : m4u32(d, b.body + 4); }
      if (b.type !== 'trex') continue;
      m4ver(d, b, 0); m4need(b, 24);
      const id = m4u32(d, b.body + 4);
      if (out.has(id) || m4u32(d, b.body + 8) !== 1) throw m4no('Fragmentvorgaben ungültig');
      out.set(id, { dur: m4u32(d, b.body + 12), size: m4u32(d, b.body + 16) });
    }
    return { trex: out, fragDur: fragDur };
  }
  // moov in d (ein Puffer genau dieser Box), Lage in der Datei: moovAt {start, end}
  function m4moov(d, mv, P, total, moovAt, pics) {
    const top = m4kids(d, mv, P);
    for (const b of top) {
      if (b.type === 'cmov') throw m4no('komprimierter Filmkopf nicht unterstützt');
      if (b.type === 'pssh') throw m4no('verschlüsselt', 'encrypted');
    }
    const mvhd = m4get(top, 'mvhd', true);
    const mvv = m4ver(d, mvhd, 1);
    m4need(mvhd, mvv ? 32 : 20);
    const mscale = m4u32(d, mvhd.body + (mvv ? 20 : 12)), mdur = mvv ? m4u64(d, mvhd.body + 24) : m4u32(d, mvhd.body + 16);
    if (!mscale) throw m4no('Zeitbasis ungültig');
    const mvex = m4get(top, 'mvex'), fragmented = !!mvex;
    const traks = top.filter((b) => b.type === 'trak');
    if (traks.length > MP4C.tracks) throw m4no('zu viele Spuren', 'limit');
    const tracks = [], ids = new Set();
    let others = 0;
    for (const trak of traks) {
      const tk = m4kids(d, trak, P);
      const tkhd = m4get(tk, 'tkhd', true), mdia = m4get(tk, 'mdia', true), edts = m4get(tk, 'edts');
      const md = m4kids(d, mdia, P);
      const mdhd = m4get(md, 'mdhd', true), hdlr = m4get(md, 'hdlr', true), minf = m4get(md, 'minf', true);
      m4need(hdlr, 12);
      const handler = m4cc(d, hdlr.body + 8);
      // (nur Vorschaubilder: die Tonspur bleibt ungelesen – ihr Format spielt dann keine Rolle)
      if (handler !== 'vide' && (handler !== 'soun' || pics && !fragmented)) { others++; continue; }
      const tv = m4ver(d, tkhd, 1);
      m4need(tkhd, tv ? 24 : 16);
      const id = m4u32(d, tkhd.body + (tv ? 20 : 12));
      if (!id || ids.has(id)) throw m4no('Spurkennung ungültig');
      ids.add(id);
      const hv = m4ver(d, mdhd, 1);
      m4need(mdhd, hv ? 32 : 20);
      const scale = m4u32(d, mdhd.body + (hv ? 20 : 12));
      if (!scale) throw m4no('Zeitbasis ungültig');
      const mi = m4kids(d, minf, P);
      const stbl = m4get(mi, 'stbl', true), selfRef = m4dref(d, m4get(mi, 'dinf'), P);
      const sb = m4kids(d, stbl, P);
      const stsd = m4get(sb, 'stsd', true);
      m4ver(d, stsd, 0); m4need(stsd, 8);
      if (m4u32(d, stsd.body + 4) !== 1) throw m4no('genau eine Probenbeschreibung je Spur erwartet');
      const entry = m4box(d, stsd.body + 8, stsd.end);
      if (entry.end !== stsd.end) throw m4no('Probenbeschreibung ungültig');
      m4need(entry, 8);
      if (!selfRef(m4u16(d, entry.body + 6))) throw m4no('externer Datenverweis', 'external');
      const pic = handler === 'vide' && entry.end - entry.body >= 28;
      tracks.push({ id: id, handler: handler, w: pic ? m4u16(d, entry.body + 24) : 0, h: pic ? m4u16(d, entry.body + 26) : 0, scale: scale, codec: m4codec(d, entry, handler, P), tkhd: tkhd, mdhd: mdhd, hdlr: hdlr,
        mi: mi, stsd: stsd, sb: sb, shift: m4edit(d, edts, mscale, scale, P) });
    }
    const video = tracks.find((t) => t.handler === 'vide'), audio = tracks.find((t) => t.handler === 'soun');
    const sel = [video, audio].filter(Boolean);
    if (!sel.length) throw m4no('keine Bild- oder Tonspur');
    const info = { mvhd: mvhd, mscale: mscale, duration: mdur / mscale, fragmented: fragmented, sel: sel, video: !!video };
    if (fragmented) {
      // Durchreichen: genau eine Bild- und/oder eine Tonspur, sonst bekäme MediaSource fremde Spuren
      if (others || tracks.length !== sel.length) throw m4no('fragmentierte MP4 mit weiteren Spuren nicht unterstützt');
      const x = m4trex(d, mvex, P);
      for (const t of sel) { const r = x.trex.get(t.id); if (!r) throw m4no('Fragmentvorgaben fehlen'); t.trex = r; }
      if (x.fragDur) info.duration = x.fragDur / mscale;
    } else for (const t of sel) t.s = m4samples(d, t.sb, total, moovAt, t.scale, P);
    if (!(info.duration >= 0) || info.duration > MP4C.duration) throw m4no('Dauer ungültig');
    return info;
  }

  // ---------- Progressiv → eigene Fragmente: Init, Abschnittsplan (linear), moof+mdat ----------
  function m4w() {   // kleiner Schreiber für die selbst erzeugten Boxen
    const parts = [];
    const box = (type, ...body) => {
      let n = 8;
      for (const p of body) n += p.length;
      const h = new Uint8Array(8);
      new DataView(h.buffer).setUint32(0, n);
      for (let i = 0; i < 4; i++) h[4 + i] = type.charCodeAt(i);
      return m4concat([h].concat(body));
    };
    const be = (...v) => {   // [Bits, Wert]
      const o = new Uint8Array(v.reduce((a, x) => a + x[0] / 8, 0)), dv = new DataView(o.buffer);
      let at = 0;
      for (const [b, x] of v) {
        if (b === 64) { dv.setUint32(at, Math.floor(x / 4294967296)); dv.setUint32(at + 4, x >>> 0); }
        else if (b === 32) dv.setUint32(at, x >>> 0);
        else if (b === 16) dv.setUint16(at, x);
        else dv.setUint8(at, x);
        at += b / 8;
      }
      return o;
    };
    return { box: box, be: be, parts: parts };
  }
  function m4init(d, info) {
    const W = m4w(), raw = (b) => d.subarray(b.start, b.end);
    const ftyp = W.box('ftyp', new TextEncoder().encode('iso6'), W.be([32, 0]), new TextEncoder().encode('iso6isomdashmp41'));
    const empty = (t) => W.box(t, W.be([32, 0], [32, 0]));
    const traks = info.sel.map((t) => {
      const stbl = W.box('stbl', raw(t.stsd), empty('stts'), empty('stsc'), W.box('stsz', W.be([32, 0], [32, 0], [32, 0])), empty('stco'));
      const keep = t.mi.filter((b) => b.type === 'vmhd' || b.type === 'smhd' || b.type === 'dinf').map(raw);
      return W.box('trak', raw(t.tkhd), W.box('mdia', raw(t.mdhd), raw(t.hdlr), W.box('minf', ...keep, stbl)));
    });
    const mvex = W.box('mvex', ...info.sel.map((t) => W.box('trex', W.be([32, 0], [32, t.id], [32, 1], [32, 0], [32, 0], [32, 0]))));
    return m4concat([ftyp, W.box('moov', raw(info.mvhd), ...traks, mvex)]);
  }
  // Gemeinsamer Ausgleich: negative Verschiebungen (Schnittliste) werden über timestampOffset aufgehoben, damit
  // baseMediaDecodeTime nie negativ wird. Präsentationszeit = (dts + cto + shift) / scale.
  function m4timeline(info) {
    let off = 0;
    for (const t of info.sel) off = Math.max(off, -t.shift / t.scale);
    off = Math.ceil(off * 1000) / 1000;
    let end = 0;
    for (const t of info.sel) {
      // aufrunden: Abgerundet läge das erste Bild Mikrosekunden vor null, und der Browser verwürfe den ganzen Anfang
      // (24, 30 und 60 Bilder/s mit B-Bildern)
      t.dshift = Math.max(0, t.shift + Math.ceil(off * t.scale));
      const n = t.s.count - 1;
      end = Math.max(end, (t.s.dts[n] + t.s.dur[n] + t.shift) / t.scale);
    }
    info.offset = off;
    info.duration = end;
  }
  // Abschnitte: an Schlüsselbildern der Bildspur alle ~2 s (Sprungmarken), zusätzlich bei zu vielen Bytes (Fortsetzung
  // ohne Sprungmarke). Ton nach denselben Dekodierzeiten. Ein Durchlauf je Spur (linear in der Probenzahl).
  function m4plan(info) {
    const tr = info.sel, master = tr.find((t) => t.handler === 'vide') || tr[0], S = master.s;
    const at = (t, i) => (t.s.dts[i] + t.shift) / t.scale;
    const cuts = [];
    let lastKey = -Infinity, bytes = 0;
    for (let i = 0; i < S.count; i++) {
      const key = master.handler !== 'vide' || !!S.sync[i], t = at(master, i);
      if (!i) { cuts.push({ i: 0, key: key }); if (key) lastKey = t; bytes = 0; }
      else if (key && t - lastKey >= MP4C.segSec) { cuts.push({ i: i, key: true }); lastKey = t; bytes = 0; }
      else if (bytes + S.size[i] > MP4C.seg / 2) { cuts.push({ i: i, key: false }); bytes = 0; }
      bytes += S.size[i];
    }
    const ptr = tr.map(() => 0), segs = [];
    for (let k = 0; k < cuts.length; k++) {
      const nextI = k + 1 < cuts.length ? cuts[k + 1].i : S.count, endT = k + 1 < cuts.length ? at(master, nextI) : Infinity;
      const parts = [];
      for (let x = 0; x < tr.length; x++) {
        const t = tr[x], a = ptr[x];
        let b = a;
        if (t === master) b = nextI;
        else while (b < t.s.count && at(t, b) < endT) b++;
        ptr[x] = b;
        if (b > a) parts.push({ t: t, a: a, b: b });
      }
      const i0 = cuts[k].i;
      segs.push({ key: cuts[k].key, t: (S.dts[i0] + S.cto[i0] + master.shift) / master.scale, parts: parts });
    }
    for (let k = 0; k < segs.length; k++) segs[k].t1 = k + 1 < segs.length ? segs[k + 1].t : info.duration;
    return segs;
  }
  // Byte-Läufe eines Abschnitts: Probenstellen sortiert und zusammengefasst (Lücken bis MP4C.gap mitgelesen)
  function m4runs(seg) {
    const iv = [];
    for (const p of seg.parts) for (let i = p.a; i < p.b; i++) if (p.t.s.size[i]) iv.push([p.t.s.off[i], p.t.s.off[i] + p.t.s.size[i]]);
    iv.sort((x, y) => x[0] - y[0]);
    const runs = [];
    let sum = 0;
    for (const [a, b] of iv) {
      const r = runs[runs.length - 1];
      if (r && a <= r.hi + MP4C.gap) r.hi = Math.max(r.hi, b);
      else runs.push({ lo: a, hi: b });
    }
    for (const r of runs) sum += r.hi - r.lo;
    if (runs.length > MP4C.runs || sum > MP4C.seg + MP4C.runs * MP4C.gap) throw m4no('Datei zu stark verteilt', 'limit');
    return runs;
  }
  // letztes Byte der Proben eines Abschnitts (exklusiv)
  function m4end(seg) { let z = 0; for (const p of seg.parts) for (let i = p.a; i < p.b; i++) z = Math.max(z, p.t.s.off[i] + p.t.s.size[i]); return z; }
  function m4frag(seq, seg, runs) {
    const find = (o) => {   // Lauf, der die Stelle enthält (binäre Suche)
      let lo = 0, hi = runs.length - 1;
      while (lo < hi) { const m = (lo + hi + 1) >> 1; if (runs[m].lo <= o) lo = m; else hi = m - 1; }
      return runs[lo];
    };
    const trafs = [];
    let payload = 0;
    for (const p of seg.parts) {
      const S = p.t.s, n = p.b - p.a, ent = new Uint8Array(16 * n), dv = new DataView(ent.buffer);
      const start = payload;
      for (let i = p.a, j = 0; i < p.b; i++, j += 16) {
        dv.setUint32(j, S.dur[i]); dv.setUint32(j + 4, S.size[i]);
        dv.setUint32(j + 8, S.sync[i] ? 0x02000000 : 0x01010000); dv.setInt32(j + 12, S.cto[i]);
        payload += S.size[i];
      }
      trafs.push({ p: p, ent: ent, start: start });
    }
    const moofSize = 8 + 16 + trafs.reduce((a, t) => a + 8 + 16 + 20 + 20 + t.ent.length, 0);
    const out = new Uint8Array(moofSize + 8 + payload), dv = new DataView(out.buffer);
    let o = 0;
    const hdr = (size, type) => { dv.setUint32(o, size); for (let i = 0; i < 4; i++) out[o + 4 + i] = type.charCodeAt(i); o += 8; };
    const u32 = (x) => { dv.setUint32(o, x >>> 0); o += 4; };
    hdr(moofSize, 'moof');
    hdr(16, 'mfhd'); u32(0); u32(seq);
    for (const t of trafs) {
      const tr = t.p.t;
      hdr(8 + 16 + 20 + 20 + t.ent.length, 'traf');
      hdr(16, 'tfhd'); u32(0x020000); u32(tr.id);
      const base = tr.s.dts[t.p.a] + tr.dshift;
      hdr(20, 'tfdt'); u32(0x01000000); u32(Math.floor(base / 4294967296)); u32(base);
      hdr(20 + t.ent.length, 'trun'); u32(0x01000f01); u32(t.p.b - t.p.a); u32(moofSize + 8 + t.start);
      out.set(t.ent, o); o += t.ent.length;
    }
    hdr(8 + payload, 'mdat');
    for (const t of trafs) {
      const S = t.p.t.s;
      for (let i = t.p.a; i < t.p.b; i++) {
        const n = S.size[i];
        if (!n) continue;
        const r = find(S.off[i]), a = S.off[i] - r.lo;
        if (!r.d || a < 0 || a + n > r.d.length) throw m4no('Probe nicht gelesen');
        out.set(r.d.subarray(a, a + n), o); o += n;
      }
    }
    return out;
  }

  // ---------- Fragmentierte MP4: Prüfung je moof+mdat, Index (sidx, mfra) ----------
  // Prüft einen moof gegen den folgenden mdat: bekannte Spuren, keine absolute Datenlage, keine Verschlüsselung, jede
  // Probenfolge vollständig innerhalb von mdat. Liefert die früheste Dekodierzeit (Sekunden; Bildspur, sonst Ton).
  function m4moof(d, moof, mdat, tracks, P) {
    const k = m4kids(d, moof, P);
    m4get(k, 'mfhd', true);
    for (const b of k) {
      if (b.type === 'pssh') throw m4no('verschlüsselt', 'encrypted');
      if (b.type !== 'mfhd' && b.type !== 'traf') throw m4no('unerwartete Box im Fragment');
    }
    const trafs = k.filter((b) => b.type === 'traf');
    if (!trafs.length) throw m4no('Fragment ohne Spurdaten');
    let tv = Infinity, ta = Infinity, n = 0;
    for (const traf of trafs) {
      const tk = m4kids(d, traf, P);
      for (const b of tk) {
        if (b.type === 'senc' || b.type === 'saio' || b.type === 'saiz') throw m4no('verschlüsselt', 'encrypted');
        if (['tfhd', 'tfdt', 'trun', 'sbgp', 'sgpd', 'subs', 'sdtp'].indexOf(b.type) < 0) throw m4no('unerwartete Box im Fragment');
      }
      const tfhd = m4get(tk, 'tfhd', true);
      m4need(tfhd, 8);
      const fl = m4u32(d, tfhd.body) & 0xffffff, T = tracks.get(m4u32(d, tfhd.body + 4));
      if (!T) throw m4no('Fragment mit unbekannter Spur');
      if (fl & 1) throw m4no('Fragment mit absoluter Datenlage');
      if (!(fl & 0x020000) && trafs.length > 1) throw m4no('Fragment ohne eindeutige Datenlage');
      let o = tfhd.body + 8, dsize = T.trex.size;
      const take = () => { if (o + 4 > tfhd.end) throw m4no('tfhd zu kurz'); const x = m4u32(d, o); o += 4; return x; };
      if (fl & 2 && take() !== 1) throw m4no('Probenbeschreibung ungültig');
      if (fl & 8) take();
      if (fl & 0x10) dsize = take();
      if (fl & 0x20) take();
      const tfdt = m4get(tk, 'tfdt', true);
      const v = m4ver(d, tfdt, 1);
      m4need(tfdt, v ? 12 : 8);
      const t = (v ? m4u64(d, tfdt.body + 4) : m4u32(d, tfdt.body + 4)) / T.scale;
      if (T.handler === 'vide') tv = Math.min(tv, t); else ta = Math.min(ta, t);
      for (const trun of tk.filter((b) => b.type === 'trun')) {
        m4ver(d, trun, 1); m4need(trun, 8);
        const tf = m4u32(d, trun.body) & 0xffffff, sc = m4u32(d, trun.body + 4);
        if (!(tf & 1)) throw m4no('Fragment ohne Datenlage');
        if (sc > 100000 || (n += sc) > 200000) throw m4no('zu viele Proben im Fragment', 'limit');
        let p = trun.body + 8;
        const doff = m4i32(d, p); p += 4;
        if (tf & 4) p += 4;
        const w = (tf & 0x100 ? 4 : 0) + (tf & 0x200 ? 4 : 0) + (tf & 0x400 ? 4 : 0) + (tf & 0x800 ? 4 : 0);
        if (p + w * sc > trun.end) throw m4no('Probenfolge abgeschnitten');
        let bytes = 0;
        if (tf & 0x200) { const so = tf & 0x100 ? 4 : 0; for (let i = 0; i < sc; i++) bytes += m4u32(d, p + i * w + so); }
        else bytes = dsize * sc;
        const a = moof.start + doff;
        if (a < mdat.body || a + bytes > mdat.end) throw m4no('Fragmentdaten außerhalb von mdat');
      }
    }
    const t = isFinite(tv) ? tv : ta;
    if (!isFinite(t)) throw m4no('Fragment ohne Zeit');
    return t;
  }
  // Ein gelesener Fragmentbereich: nur geprüfte moof+mdat-Paare werden übergeben (styp, sidx, emsg, prft, free entfallen)
  function m4chunk(d, tracks, P) {
    const out = [];
    let t0 = Infinity;
    for (let o = 0; o < d.length;) {
      const b = m4box(d, o, d.length);
      if (b.type === 'mfra') break;   // Index am Dateiende
      if (M4_FRAG_TOP.indexOf(b.type) < 0) throw m4no('unerwartete Box im Fragmentteil');
      if (b.type === 'mdat') throw m4no('mdat ohne moof');
      if (b.type === 'moof') {
        const m = m4box(d, b.end, d.length);
        if (m.type !== 'mdat') throw m4no('mdat folgt nicht auf moof');
        t0 = Math.min(t0, m4moof(d, b, m, tracks, P));
        out.push(d.subarray(b.start, m.end));
        o = m.end;
      } else o = b.end;
    }
    if (!out.length) throw m4no('kein Fragment gelesen');
    return { bytes: m4concat(out), t: t0 };
  }
  function m4sidx(d, b, start, end, tracks) {   // b: sidx in d; Lage in der Datei ab start
    const v = m4ver(d, b, 1);
    m4need(b, v ? 32 : 24);
    const id = m4u32(d, b.body + 4), scale = m4u32(d, b.body + 8);
    if (!scale || !tracks.get(id)) return null;
    let p = b.body + 12;
    let t = v ? m4u64(d, p) : m4u32(d, p); p += v ? 8 : 4;
    let off = start + (b.end - b.start) + (v ? m4u64(d, p) : m4u32(d, p)); p += v ? 8 : 4;
    const n = m4u16(d, p + 2); p += 4;
    if (n > 65535 || p + 12 * n > b.end) throw m4no('Segmentindex ungültig');
    const frags = [];
    for (let i = 0; i < n; i++, p += 12) {
      const ref = m4u32(d, p), dur = m4u32(d, p + 4), size = ref & 0x7fffffff;
      if (ref >>> 31) return null;   // geschachtelter Index: nicht genutzt (schrittweises Lesen bleibt)
      if (!size || off + size > end) throw m4no('Segmentindex zeigt außerhalb der Datei');
      frags.push({ off: off, end: off + size, t: t / scale });
      off += size; t += dur;
    }
    return frags.length ? frags : null;
  }

  // ---------- Endliche WebM-Dateien (VP9, optional Opus) ----------
  // Kein Vollscan: nur Kopf, abschließende Cues aus dem SeekHead und begrenzte Clustergruppen.
  // EBML-IDs behalten das Längenbit, Größen verlieren es. Nur bekannte, sichere Längen;
  // Segment und erster Cluster dürfen über die Kopfprobe hinausreichen, ihre Kinder nie.
  function wmElement(d, start, end) {
    const limit = Math.min(end, d.length);
    let p = start;
    function vint(id) {
      const n = Math.clz32(d[p]) - 23;
      if (n > (id ? 4 : 8) || p + n > limit) throw m4no('WebM: ungültiger Elementkopf');
      let v = d[p++] - (id ? 0 : 1 << (8 - n));
      for (let i = 1; i < n; i++) v = v * 256 + d[p++];
      if (!Number.isSafeInteger(v) || (!id && v === 2 ** (7 * n) - 1)) throw m4no('WebM: unbestimmte Größe');
      return v;
    }
    const id = vint(true), len = vint(false);
    if (len > end - p) throw m4no('WebM: Element abgeschnitten');
    return { id, start, body: p, end: p + len };
  }
  function wmKids(d, box, max = MP4C.kids) {
    if (box.end > d.length) throw m4no('WebM: Kopf zu groß', 'limit');
    const out = [];
    for (let p = box.body; p < box.end;) {
      if (out.length >= max) throw m4no('WebM: zu viele Elemente', 'limit');
      const el = wmElement(d, p, box.end);
      out.push(el); p = el.end;
    }
    return out;
  }
  function wmOne(list, id, required = true) {
    const matches = list.filter(b => b.id === id);
    if (matches.length > 1 || (required && !matches.length)) throw m4no('WebM: Element fehlt oder doppelt');
    return matches[0];
  }
  function wmUInt(d, b) {
    if (b.end === b.body || b.end - b.body > 8) throw m4no('WebM: Zahlenlänge');
    let n = 0;
    for (let i = b.body; i < b.end; i++) n = n * 256 + d[i];
    if (!Number.isSafeInteger(n)) throw m4no('WebM: Zahlenbereich');
    return n;
  }
  function wmText(d, b) {
    if (b.end - b.body > 16) throw m4no('WebM: Feld zu lang');
    return String.fromCharCode(...d.subarray(b.body, b.end));
  }
  function wmHeader(d, total) {
    if (d.length < 20) throw m4no('WebM: Kopf unvollständig', 'codec');
    const ebml = wmElement(d, 0, d.length), seg = wmElement(d, ebml.end, total);
    if (ebml.id !== 0x1a45dfa3 || wmText(d, wmOne(wmKids(d, ebml), 0x4282)) !== 'webm' ||
        seg.id !== 0x18538067 || seg.end !== total) throw m4no('WebM: kein einzelnes Segment');
    const prefix = [];
    let first = seg.body;
    for (;;) {
      const b = wmElement(d, first, total);
      if (b.id === 0x1f43b675) break;
      if (![0x114d9b74, 0x1549a966, 0x1654ae6b, 0x1254c367, 0xec].includes(b.id) ||
          prefix.length >= MP4C.tops || b.end > d.length) throw m4no('WebM: ungeeigneter Kopf');
      prefix.push(b); first = b.end;
    }
    const meta = wmOne(prefix, 0x1549a966), tracks = wmOne(prefix, 0x1654ae6b);
    const fields = wmKids(d, meta), scale = wmOne(fields, 0x2ad7b1, false), dur = wmOne(fields, 0x4489);
    if ((scale && wmUInt(d, scale) !== 1000000) || fields.some(b => [0x3cb923, 0x3eb923, 0x6924].includes(b.id)))
      throw m4no('WebM: Zeitbasis oder Segmentverknüpfung');
    const view = new DataView(d.buffer, d.byteOffset + dur.body, dur.end - dur.body);
    const duration = (view.byteLength === 8 ? view.getFloat64(0) : view.byteLength === 4 ? view.getFloat32(0) : 0) / 1000;
    if (!(duration > 0 && duration <= MP4C.duration)) throw m4no('WebM: ungültige Dauer');

    let video = 0, audio = 0, pics = null;
    for (const track of wmKids(d, tracks, 2)) {
      if (track.id !== 0xae) throw m4no('WebM: unerwartete Spur');
      const t = wmKids(d, track), num = wmUInt(d, wmOne(t, 0xd7)), type = wmUInt(d, wmOne(t, 0x83));
      const codec = wmText(d, wmOne(t, 0x86));
      if (!num || num >= 127 || t.some(b => [0x6d80, 0x6fab, 0xe2, 0x7446].includes(b.id)))
        throw m4no('WebM: codierte oder verknüpfte Spur');
      if (type === 1 && codec === 'V_VP9' && !video) {
        const pic = wmKids(d, wmOne(t, 0xe0));
        for (const id of [0xb0, 0xba]) {
          const n = wmUInt(d, wmOne(pic, id));
          if (!n || n > 8192) throw m4no('WebM: Bildgröße');
        }
        video = num; pics = d.subarray(track.start, track.end);
      } else if (type === 2 && codec === 'A_OPUS' && !audio) {
        const priv = wmOne(t, 0x63a2);
        if (priv.end - priv.body < 19 || wmText(d, { body: priv.body, end: priv.body + 8 }) !== 'OpusHead')
          throw m4no('WebM: ungültiger Opus-Kopf');
        audio = num;
      } else throw m4no('WebM: nicht unterstützte Spuren', 'codec');
    }
    if (!video || video === audio) throw m4no('WebM: keine eindeutige Videospur');
    let cues = 0;
    for (const seek of wmKids(d, wmOne(prefix, 0x114d9b74), 32)) {
      if (seek.id !== 0x4dbb) continue;
      const s = wmKids(d, seek);
      if (wmUInt(d, wmOne(s, 0x53ab)) !== 0x1c53bb6b) continue;
      if (cues) throw m4no('WebM: doppelter Index');
      cues = seg.body + wmUInt(d, wmOne(s, 0x53ac));
    }
    if (cues <= first || cues >= total || total - cues > MP4C.range) throw m4no('WebM: kein geeigneter Endindex');
    // Eigener MSE-Kopf ohne SeekHead, Tags und Dateilänge. Sprünge lassen Cluster aus.
    const head = [d.subarray(0, ebml.end), new Uint8Array([0x18, 0x53, 0x80, 0x67, 0xff]), d.subarray(meta.start, meta.end)];
    const init = m4concat(head.concat(d.subarray(tracks.start, tracks.end)));
    // (Vorschaubilder: nur die Bildspur – ein Element, das auf Ton wartet, zeigt kein Bild)
    const n = pics.length, picInit = m4concat(head.concat(new Uint8Array([0x16, 0x54, 0xae, 0x6b, 0x10 | n >>> 24 & 15, n >>> 16 & 255, n >>> 8 & 255, n & 255]), pics));
    return { webm: true, sel: [], base: seg.body, video, audio, duration, first, cues, init, picInit };
  }
  function wmPlan(d, info) {
    const root = wmElement(d, 0, d.length), list = [];
    if (root.id !== 0x1c53bb6b || root.end !== d.length) throw m4no('WebM: ungültiger Endindex');
    for (const point of wmKids(d, root)) {
      if (point.id !== 0xbb) throw m4no('WebM: unerwarteter Indexeintrag');
      const p = wmKids(d, point), pos = wmKids(d, wmOne(p, 0xb7));
      const t = wmUInt(d, wmOne(p, 0xb3)) / 1000, lo = info.base + wmUInt(d, wmOne(pos, 0xf1));
      if (wmUInt(d, wmOne(pos, 0xf7)) !== info.video || lo < info.first || lo >= info.cues)
        throw m4no('WebM: ungültige Sprungmarke');
      list.push({ t, lo, key: true });
    }
    if (!list.length || list[0].lo !== info.first || list[0].t > 0.1) throw m4no('WebM: erste Sprungmarke fehlt');
    for (let i = 0; i < list.length; i++) {
      const s = list[i], next = list[i + 1];
      s.hi = next ? next.lo : info.cues;
      s.t1 = next ? next.t : info.duration;
      if (s.hi <= s.lo || s.hi - s.lo > MP4C.seg || s.t1 <= s.t || s.t1 - s.t > 16)
        throw m4no('WebM: ungültige oder zu große Clustergruppe');
    }
    return list;
  }
  // Chromium verlangt innerhalb eines Clusters zeitlich sortierte Blöcke.
  // ffmpeg verschachtelt Opus und VP9 teils mit kleinen Rücksprüngen (CodecDelay).
  // Nur die Reihenfolge zwischen Spuren ändern, nie Zeitstempel oder Nutzdaten.
  function wmClusters(d, seg, info) {
    const out = new Uint8Array(d.length), last = new Map();
    let key = false, previous = -1;
    for (const cluster of wmKids(d, { body: 0, end: d.length }, 64)) {
      if (cluster.id !== 0x1f43b675) throw m4no('WebM: Cluster erwartet');
      const blocks = wmKids(d, cluster), stamp = wmUInt(d, wmOne(blocks, 0xe7));
      if (stamp < previous) throw m4no('WebM: Zeitfolge');
      previous = stamp;
      if (blocks[0].id !== 0xe7) throw m4no('WebM: Zeitstempel nicht am Anfang');
      const ordered = [];
      for (const raw of blocks.slice(1)) {
        let b = raw;
        if (b.id === 0xa0) { // BlockGroup, z.B. Opus-Ende mit DiscardPadding
          const group = wmKids(d, b, 4);
          if (group.some(x => ![0xa1, 0x75a2, 0x9b].includes(x.id))) throw m4no('WebM: Blockgruppe');
          b = wmOne(group, 0xa1);
        } else if (b.id !== 0xa3) throw m4no('WebM: unbekannter Block');
        const p = b.body, track = d[p] - 128;
        if (b.end - p < 5 || b.end - p > MP4C.sample || !track || (track !== info.video && track !== info.audio) ||
            (d[p + 3] & 6)) throw m4no('WebM: ungültiger Block');
        const dt = m4u16(d, p + 1), time = (stamp + (dt >= 32768 ? dt - 65536 : dt)) / 1000;
        if (time < seg.t - 1 || time > seg.t1 + 1) throw m4no('WebM: Blockzeit außerhalb der Gruppe');
        if (last.has(track) && time < last.get(track)) throw m4no('WebM: rückläufige Spur');
        last.set(track, time);
        ordered.push({ time, raw });
        if (track === info.video && b.id === 0xa3 && (d[p + 3] & 128)) {
          if (b.end - p < 8 || (d[p + 4] & 0xcc) !== 0x80 || d[p + 5] !== 0x49 || d[p + 6] !== 0x83 || d[p + 7] !== 0x42)
            throw m4no('WebM: VP9-Schlüsselbild fehlt');
          if (!cluster.start && Math.abs(time - seg.t) < 0.01) key = true;
        }
      }
      let at = blocks[0].end;
      out.set(d.subarray(cluster.start, at), cluster.start);
      for (const { raw } of ordered.sort((a, b) => a.time - b.time)) {
        out.set(d.subarray(raw.start, raw.end), at);
        at += raw.end - raw.start;
      }
    }
    if (!key) throw m4no('WebM: Sprungmarke ohne Schlüsselbild');
    return out;
  }

  // ---------- Steuerung ----------
  function mp4cSupported() {
    return IS_KADRI && (!GECKO || GECKO_OWN) && typeof MediaSource === 'function' && typeof MediaSource.isTypeSupported === 'function' &&
      typeof AbortController === 'function' && typeof URL.createObjectURL === 'function';
  }
  function m4sameOrigin(u) { try { return new URL(u).origin === location.origin; } catch (e) { return false; } }
  // R1: Sitzungsmodus. Obergrenze aus der Auswahl (sess), danach nur sinkend. Origin, nicht Site: anderer Port = fremd.
  function m4credFor(cred, target) { return cred === 'same-origin' && m4sameOrigin(target) ? 'same-origin' : 'omit'; }
  // Nach der ersten (ggf. weitergeleiteten) Antwort: Sitzung nur, wenn sie erlaubt war, die Endadresse dieselbe Origin hat
  // und die ganze Kette in ihr blieb – über eine fremde Origin hinweg liefert fetch den Typ 'cors' und hat die Sitzung auf
  // dem letzten Schritt schon nicht mehr gesendet. Unbekannter Typ nach Weiterleitung: anonym (die sichere Seite).
  function m4credAfter(cred, fin, r) {
    if (cred !== 'same-origin' || !m4sameOrigin(fin)) return 'omit';
    return r.type === 'basic' || (!r.redirected && r.type === undefined) ? 'same-origin' : 'omit';
  }
  // R1-Lebenszyklus: EINE Sitzungsentscheidung je Öffnungsvorgang (st.sess, src/130/170), gemeinsam für eigene Typprobe
  // (src/040) und jeden Controller (auch neue Instanzen, andere Kandidaten, Wiederholungen, Qualitätswahl). Sie kann nur
  // sinken. Ablauf je Abruf, synchron unmittelbar vor dem Versand (take) und unmittelbar nach den Antwortköpfen (settle):
  //  - Jeder anonyme Versand (fremde Origin, oder der Aufrufer will keine Sitzung) senkt sie sofort – ab da läuft die Folge
  //    anonym, auch wenn das Ziel unbekannt bleibt (CORS-Fehler, ausstehende Antwort).
  //  - Ein angemeldeter Abruf, der Weiterleitungen folgt, kann die Origin verlassen: er ist bis zu seiner Antwort „offen“.
  //    Solange einer offen ist, erhält kein weiterer Abruf die Sitzung (gleichzeitig = unklar → Absenken).
  //  - settle: Nur eine Antwort mit Endadresse derselben Origin und Kette in ihr (m4credAfter) lässt die Sitzung bestehen.
  //    Fehler, Abbruch, Zeitüberschreitung oder Schließen ohne Antwort (fin leer) gelten als unklar → Absenken.
  //  - Ein Ticket wirkt genau einmal; ein verspätetes settle (alte Instanz, abgebrochener Abruf) findet es geschlossen
  //    und kann nichts mehr ändern. Keine Stelle setzt die Entscheidung zurück: Rechte kommen nur mit einem neuen
  //    Öffnungsvorgang (neue ausdrückliche Auswahl), nie durch Reihenfolge, Callback oder Antwort.
  // Unabhängig von der Ereignisreihenfolge gilt: Nach dem ersten anonymen oder unklaren Schritt trägt kein take mehr
  // 'same-origin', denn take prüft den Zustand synchron vor dem Versand und nur absenkende Übergänge existieren.
  function m4session() {
    const g = { cred: 'same-origin', open: 0, why: '' };
    g.lower = (why) => { if (g.cred !== 'omit') { g.cred = 'omit'; g.why = why || 'anonym'; } };
    // want: Der Aufrufer selbst würde die Sitzung senden (eigene Obergrenze, z. B. Controllermodus); follow: Weiterleitungen
    g.take = (target, want, follow) => {
      if (!m4sameOrigin(target)) { g.lower('Abruf an fremde Origin'); return { cred: 'omit', open: false }; }
      if (!want) { g.lower('anonymer Abruf'); return { cred: 'omit', open: false }; }
      if (g.cred !== 'same-origin') return { cred: 'omit', open: false };
      if (g.open > 0) { g.lower('gleichzeitiger Abruf bei offenem Verlauf'); return { cred: 'omit', open: false }; }
      if (follow) g.open++;
      return { cred: 'same-origin', open: !!follow };
    };
    g.settle = (t, fin, r) => {
      if (!t || !t.open) return;
      t.open = false; g.open--;
      if (!fin || !r) g.lower('Verlauf unklar (Fehler, Abbruch oder Zeitüberschreitung)');
      else if (m4credAfter('same-origin', fin, r) !== 'same-origin') g.lower('Weiterleitung über eine fremde Origin');
    };
    return g;
  }
  // hooks: allowed(url) – gilt dieser Ladeschritt und ist die Adresse zulässig; onReady(); onFail(why, kind);
  // anonOnly – nur anonym (R1); onMode(endadresse, credentials) – festgelegter Modus nach der ersten Antwort;
  // bg – gleich über den Hintergrund lesen (Dokument darf nicht, src/040 bgMedia); noteBg() – erst hier festgestellt;
  // firstRead(url, b) – schon gelesene Antwort auf den ersten Bereich 0–b oder null (src/040 mediaProbeFirst);
  // before(ctl) – Datei ausgewertet, noch nichts angehängt: true = der Aufrufer übernimmt (und schließt);
  // startAt(stats) – Anfangsstelle in Sekunden (0: Anfang): spart das Laden des Filmanfangs, das sofort verworfen würde;
  // room() – Pufferziel { ahead, behind } in Sekunden; patience(seit, grund) – ms bis zum nächsten Versuch nach einem
  // Netzaussetzer mitten im Film, 0: aufgeben; noteType('hls'|'dash') – restriktiver Typbeleg; onStats(stats). Anlegen und Starten (open) sind getrennt: Der Aufrufer
  // registriert den Controller zuerst als gültigen Ladeschritt – allowed() ist schon beim ersten Abruf maßgeblich.
  class Mp4Ctl {
    constructor(v, url, hooks) {
      this.v = v; this.url = url; this.h = hooks || {};
      this.stats = { state: 'prüft', path: '', why: '', kind: '', requests: 0, read: 0, appended: 0, retries: 0, seeks: 0,
        maxInflight: 0, maxAhead: 0, maxBuffered: 0, firstMs: 0, codecs: '', cred: '', via: '', gaps: 0, gapMs: 0 };
      this.dead = false; this.epoch = 0; this.ac = null; this.inflight = 0; this.final = ''; this.total = 0; this.val = null;
      // R1: höchstens zulässige Betriebsart aus der Auswahl – unveränderlich für diesen Controller. anonOnly: der Aufrufer
      // kennt diese Adresse in diesem Öffnungsvorgang schon als anonym erreichte Endadresse (kein Rechtegewinn durch Wiederverwendung)
      // Zusätzlich die gemeinsame Entscheidung des Öffnungsvorgangs (session, m4session): ist sie schon anonym, gilt das von
      // Anfang an; vor jedem Abruf wird sie erneut gefragt (take).
      const g = this.h.session;
      // Leseweg: fetch im Dokument, oder – ohne CORS-Freigabe – der anonyme Hintergrundleser. Der Wechsel geschieht höchstens
      // einmal, nur beim ersten Abruf (vor jeder festgelegten Endadresse), und nimmt nie eine Sitzung mit.
      this.bg = !!this.h.bg && !!bgMediaHook();
      this.sess = !this.bg && m4sameOrigin(url) && !this.h.anonOnly && !(g && g.cred !== 'same-origin');
      this.cred = this.sess ? 'same-origin' : 'omit';
      this.retryLeft = MP4C.retryBudget; this.cursor = 0; this.seq = 1; this.seekTo = null; this.busy = false; this.again = false;
      this.behind = MP4C.behind; this.t0 = performance.now(); this.tick = 0; this.blob = ''; this.P = { boxes: 0, samples: 0 };
      this.startedAt = 0; this.ownSeek = null; this.stuck = 0; this.hold = false; this.soft = false; this.listed = false;
      this.most = 1e9; this.full = false; this.near = null; this.speed = 0; this.wake = null; this.began = false;
      this.flow = []; this.wide = MP4C.flow; this.wideAt = 0; this.need = 0; this.dataEnd = 0;
      this.onSeeking = () => this.seeking();
    }
    live(ep) { return !this.dead && ep === this.epoch; }
    // Ein Bereich [lo, hi) – mit begrenzten Wiederholungen nur bei vorübergehenden Fehlern
    async range(lo, hi, ep) {
      if (!(hi > lo) || hi - lo > MP4C.range) throw m4no('Bereich ungültig', 'limit');
      let lost = 0;   // Beginn eines Aussetzers, den der Player aussitzt
      const back = () => { if (lost) { this.stats.gapMs = Math.max(this.stats.gapMs, Math.round(performance.now() - lost)); lost = 0; } };
      for (let k = 0; ; k++) {
        try { const d = await this.range1(lo, hi, ep); back(); return d; } catch (e) {
          // Dokument darf die Antwort nicht lesen (keine CORS-Freigabe, Content-Range nicht freigegeben, Ablehnung der
          // Anfrage mit Origin-Kopfzeile): denselben Bereich über den Hintergrund lesen
          if (e instanceof Mp4Reject && e.bgMay && !this.bg && bgMediaHook() && this.live(ep)) {
            this.bg = true; this.final = ''; this.total = 0; this.val = null; this.sess = false; this.cred = 'omit';
            if (this.h.session) this.h.session.lower('anonymer Abruf');
            if (this.h.noteBg) this.h.noteBg(e.bgMay);
            k--; continue;
          }
          if (!(e instanceof Mp4Reject) || e.kind !== 'transient' || !this.live(ep)) { back(); throw e; }
          // Zu viel für diese Leitung in der erlaubten Zeit: denselben Bereich in zwei Hälften (sonst liefe jede Wiederholung in dieselbe Grenze)
          if (e.late && hi - lo > MP4C.part) { this.stats.retries++; const d = await this.halves(lo, hi, ep); back(); return d; }
          let ms = 400 * (k + 1) * (k + 1);
          if (k >= MP4C.retries || this.retryLeft <= 0) {
            // Der Film läuft aus dem Vorrat weiter: später erneut versuchen, solange der Player das will (nie vor dem ersten Stück Film
            // und nie für Vorschaubilder)
            ms = this.began && this.stats.appended && this.h.patience ? this.h.patience(lost ? performance.now() - lost : 0, e.why) : 0;
            if (!(ms > 0)) { back(); throw e; }
            if (!lost) { lost = performance.now(); this.stats.gaps++; }
          } else this.retryLeft--;
          this.stats.retries++;
          await this.rest(ms);
          if (!this.live(ep)) throw m4abort();
        }
      }
    }
    async halves(lo, hi, ep) {
      this.speed = Math.min(this.speed || 1e9, (hi - lo) / MP4C.timeout * 500);
      const m = lo + ((hi - lo) >> 1), one = await this.range(lo, m, ep);
      return m4concat([one, await this.range(m, hi, ep)]);
    }
    // Pause bis zum nächsten Versuch – endet sofort, wenn das Netz wieder da ist, gespult oder geschlossen wird
    rest(ms) {
      return new Promise((r) => {
        const w = () => { if (this.wake !== w) return; this.wake = null; clearTimeout(tm); r(); };
        const tm = setTimeout(w, ms);
        this.wake = w;
      });
    }
    // part: ein vorausliegendes Stück (flowNext) – eigener Abbruch, sonst dieselben Prüfungen
    async range1(lo, hi, ep, part) {
      const f = rawFetch || (typeof fetch === 'function' ? fetch : null), first = !this.final, target = this.final || this.url;
      if (!f) throw m4no('kein Abruf möglich', 'access');
      if (!this.live(ep)) throw m4abort();
      if (!this.h.allowed(target)) throw m4no('Quelle nicht mehr zulässig', 'stale');
      const headers = { Range: 'bytes=' + lo + '-' + (hi - 1) };
      // R1: festgelegter Modus, zusätzlich gegen das konkrete Ziel geprüft – und unmittelbar vor dem Versand die gemeinsame
      // Entscheidung des Öffnungsvorgangs (Ticket; offen, solange ein angemeldeter Abruf Weiterleitungen folgen kann)
      let cred = m4credFor(this.cred, target);
      const g = this.h.session, tk = g ? g.take(target, cred === 'same-origin', first) : null;
      if (tk) cred = tk.cred;
      const settle = (fin, res) => { if (tk) g.settle(tk, fin, res); };
      const bgMay = (e, why) => { if (first && !this.bg) e.bgMay = why; return e; };
      // If-Range getrennt von den Anmeldedaten: nur gleiche Origin (kein Preflight) und starker ETag
      if (!first && m4sameOrigin(target) && this.val && this.val.strong) headers['If-Range'] = this.val.etag;
      const ac = new AbortController();
      let timedOut = false, r = null;
      // Zeitgrenze: so lange ohne ein einziges neues Byte; ein langsamer, aber laufender Abruf darf insgesamt MP4C.whole dauern
      const late = () => { timedOut = true; try { ac.abort(); } catch (e) {} }, began = performance.now();
      let tm = setTimeout(late, MP4C.timeout);
      if (part) part.ac = ac; else this.ac = ac;
      this.inflight++; this.stats.requests++;
      this.stats.maxInflight = Math.max(this.stats.maxInflight, this.inflight);
      const drop = () => { try { if (r && r.body && !r.bodyUsed) r.body.cancel(); } catch (e) {} };
      try {
        try {
          // (Typprobe über den Hintergrund: ihre Antwort ist schon dieser erste Bereich – dieselben Prüfungen folgen)
          const had = this.bg && first && lo === 0 && this.h.firstRead ? this.h.firstRead(target, hi - 1) : null;
          r = had ? had : this.bg ? await bgMedia(target, { a: lo, b: hi - 1, pin: !first }, ac.signal) :
            await f(target, { method: 'GET', headers: headers, credentials: cred, cache: 'no-store',
              redirect: first ? 'follow' : 'error', mode: 'cors', signal: ac.signal });
        } catch (e) {
          // ohne Antwort (CORS-Fehler, Netzfehler, Abbruch, Zeitüberschreitung): Verlauf unklar – nie wieder Sitzung
          settle('', null);
          if (first) this.cred = 'omit';
          if (timedOut) throw m4late();
          if (ac.signal.aborted || !this.live(ep)) throw m4abort();
          if (e && e.code === 'timeout') throw m4late();
          if (e && e.code === 'network' && !first) throw m4no('Netzfehler', 'transient');
          throw first ? bgMay(m4no('kein lesbarer Zugriff (fremde Quelle ohne CORS-Freigabe?)', 'access'), 'kein CORS') : m4no('Netzfehler', 'transient');
        }
        // R1: erreichte Endadresse und ihr Modus – vor jeder Statusprüfung festhalten: gemeinsame Entscheidung (settle),
        // eigener Modus (gilt sofort auch für eine Wiederholung nach 503 an der Startadresse) und Meldung an den
        // Öffnungsvorgang (auch eine abgelehnte anonyme Antwort, z. B. 401, macht die Adresse zur anonymen Adresse)
        if (first) {
          const reached = r.url || target, after = m4credAfter(cred, reached, r);
          settle(reached, r);
          if (after === 'omit') this.cred = 'omit';
          if (this.h.onMode) this.h.onMode(reached, after);
        }
        if (r.status !== 206) {
          drop();
          if (r.status === 200) throw first ? m4no('Server liefert keine Teilbereiche (Range ignoriert)', 'range') : m4no('Quelle geändert (vollständige Antwort statt Teilbereich)', 'changed');
          if (r.status >= 500 || r.status === 408 || r.status === 429) throw m4no('Serverfehler (HTTP ' + r.status + ')', 'transient');
          const no = m4no('Zugriff abgelehnt (HTTP ' + r.status + ')', 'access');
          throw (r.status === 401 || r.status === 403) && !m4sameOrigin(r.url || target) ? bgMay(no, 'HTTP ' + r.status) : no;
        }
        if (first) {
          const fin = r.url || target;
          if (!mediaUrlOk(fin) || !this.h.allowed(fin)) { drop(); throw m4no('Weiterleitung zu einer nicht zulässigen Adresse', 'access'); }
          this.final = fin;   // ab jetzt nur diese Adresse, ohne Weiterleitung
          this.cred = m4credAfter(cred, fin, r);   // R1: endgültig; kann nur sinken (nie mehr als beim ersten Abruf)
          this.stats.cred = this.cred === 'same-origin' ? 'sitzung' : 'anonym';
          this.stats.via = this.bg ? 'hintergrund' : 'seite';
        } else if (r.url && r.url !== target) { drop(); throw m4no('Antwort von einer anderen Adresse', 'changed'); }
        const typ = (r.headers.get('Content-Type') || '').toLowerCase().split(';')[0].trim();
        if (/mpegurl/.test(typ)) { drop(); throw m4no('HLS-Liste statt MP4', 'hls'); }
        if (/dash\+xml/.test(typ)) { drop(); throw m4no('DASH-Manifest statt MP4', 'dash'); }
        const cr = r.headers.get('Content-Range');
        if (!cr) { drop(); throw m4sameOrigin(r.url || target) ? m4no('Teilbereichsangabe fehlt (Content-Range)', 'range') :
            this.bg ? m4no('Teilbereichsangabe fehlt (Content-Range)', 'range') : bgMay(m4no('Teilbereichsangabe nicht lesbar (Content-Range ohne CORS-Freigabe)', 'access'), 'Content-Range nicht freigegeben'); }
        const m = /^bytes (\d{1,15})-(\d{1,15})\/(\d{1,15})$/.exec(cr.trim());
        if (!m) { drop(); throw m4no('Content-Range ungültig', 'range'); }
        const a = +m[1], b = +m[2], tot = +m[3];
        if (first) {
          if (!(tot > 0 && tot <= MP4C.total)) { drop(); throw m4no('Gesamtgröße ungültig', 'range'); }
          this.total = tot;
        } else if (tot !== this.total) { drop(); throw m4no('Quelle geändert (Gesamtgröße)', 'changed'); }
        const want = Math.min(hi, this.total);
        if (lo >= this.total || a !== lo || b !== want - 1) { drop(); throw m4no('Content-Range passt nicht zur Anfrage', 'range'); }
        const cl = r.headers.get('Content-Length');
        if (cl !== null && cl !== '' && +cl !== want - lo) { drop(); throw m4no('Content-Length passt nicht', 'range'); }
        const val = { etag: r.headers.get('ETag') || '', lm: r.headers.get('Last-Modified') || '', typ: typ };
        if (first) this.val = Object.assign(val, { strong: !!val.etag && !/^W\//.test(val.etag) });
        else if (val.etag !== this.val.etag || val.lm !== this.val.lm || val.typ !== this.val.typ) { drop(); throw m4no('Quelle geändert (Validator)', 'changed'); }
        if (!r.body || !r.body.getReader) throw m4no('Antwort nicht lesbar', 'access');
        const n = want - lo, out = new Uint8Array(n), rd = r.body.getReader();
        let got = 0;
        for (;;) {
          let x;
          // Abbruch mitten im Körper (Verbindung weg): vorübergehend – begrenzt wiederholt, nie als Dateifehler gewertet
          try { x = await rd.read(); } catch (e) {
            if (timedOut) throw m4late();
            if (ac.signal.aborted || !this.live(ep)) throw m4abort();
            throw m4no('Verbindung abgebrochen', 'transient');
          }
          if (x.done) break;
          this.stats.read += x.value.length;
          if (got + x.value.length > n) { try { rd.cancel(); } catch (e) {} throw m4no('Antwort länger als angegeben', 'range'); }
          out.set(x.value, got); got += x.value.length;
          clearTimeout(tm); tm = setTimeout(late, Math.max(0, Math.min(MP4C.timeout, MP4C.whole - (performance.now() - began))));
          if (!this.live(ep)) { try { rd.cancel(); } catch (e) {} throw m4abort(); }
        }
        if (got !== n) throw m4no('Antwort unvollständig', 'transient');
        if (n >= 65536) { const v = n * this.inflight / Math.max(1, performance.now() - began) * 1000; this.speed = this.speed ? this.speed * 0.6 + v * 0.4 : v; }   // Bytes je Sekunde
        return out;
      } catch (e) {
        if (e && e.name === 'AbortError') throw timedOut ? m4late() : m4abort();
        throw e;
      } finally {
        settle('', null);   // falls noch offen (unerwarteter Ausgang): unklar → Absenken; sonst ohne Wirkung
        clearTimeout(tm);
        this.inflight--;
        if (this.ac === ac) this.ac = null;
      }
    }
    async big(lo, hi, ep, cap) {
      if (hi - lo > cap) throw m4no('Bereich zu groß', 'limit');
      const parts = [];
      for (let a = lo; a < hi; a += MP4C.range) parts.push(await this.range(a, Math.min(hi, a + MP4C.range), ep));
      return parts.length === 1 ? parts[0] : m4concat(parts);
    }
    // Filmdaten [lo, hi): aus dem schon Mitgelesenen, sonst abrufen – bei gutem Vorrat gleich etwas weiter (alone: nur wenn der
    // Abschnitt am Stück liegt; bei weit auseinander liegendem Bild und Ton würde sonst doppelt gelesen)
    held(lo, hi) { const n = this.near; return n && lo >= n.lo && hi <= n.hi ? n.d.slice(lo - n.lo, hi - n.lo) : null; }
    async media(lo, hi, ep, cap, alone, until) {
      if (hi - lo > cap) throw m4no('Bereich zu groß', 'limit');
      if (alone && this.flowOn()) return this.flowRead(lo, hi, ep, until);
      const got = this.held(lo, hi), n = this.near;
      if (got) return got;
      const part = n && lo >= n.lo && lo < n.hi ? n.d.subarray(lo - n.lo) : null, from = part ? n.hi : lo;
      const far = Math.min(this.total, from + Math.min(MP4C.join, Math.round(this.speed * 2)));
      const more = !!this.h.room && alone && far - hi > 32768 && this.ahead(this.v.currentTime) >= MP4C.ahead / 2;
      const d = more ? await this.range(from, far, ep) : await this.big(from, hi, ep, cap), all = part ? m4concat([part, d]) : d;
      if (!more) return all;
      this.near = { lo: lo, hi: far, d: all };
      return all.slice(0, hi - lo);
    }
    // ----- Leitung füllen: der nächste Bereich ist schon unterwegs -----
    // Einer nach dem anderen heißt: Nach jedem Stück steht die Leitung eine Netzlaufzeit lang still, dazu kommen Prüfen und Anhängen. Bei
    // einem kleinen Film fällt das nicht auf, bei 1440p oder 4K über Mobilfunk oder VPN reicht es dann nicht. Darum liest der Player
    // die Datei als Folge aneinander liegender Teile. Was für das nächste Bild fehlt, kommt gleich nebeneinander (höchstens MP4C.flow Abrufe).
    // Voraus gelesen wird unter 4 s Vorrat nur das nächste Stück, sobald das laufende da ist, danach mit zwei und ab 12 s mit drei Abrufen – jeder
    // höchstens etwa zwei Sekunden Leitung und nie über das Pufferziel hinaus.
    //  - Nur anonym an der schon festgelegten Endadresse; mit Sitzung bleibt es bei einem Abruf nach dem anderen.
    //  - Jeder Teil durchläuft dieselben Prüfungen (range1). Ein vorausliegender Teil wird nie selbst wiederholt: Schlägt er fehl, liest ihn der
    //    gewöhnliche Weg (range) mit seinen Regeln noch einmal, sobald er an der Reihe ist. Mag der Server keine Abrufe nebeneinander, bleibt es
    //    ab da bei weniger bzw. einem.
    flowOn() { return !!this.h.room && !!this.final && this.cred === 'omit' && !(this.h.session && this.h.session.cred !== 'omit'); }
    flowCut(all) {
      const F = this.flow;
      let n = all ? 0 : F.findIndex((p) => !p.d);
      if (n < 0) n = F.length;
      for (const p of F.splice(n)) { p.off = true; try { if (p.ac) p.ac.abort(); } catch (e) {} if (p.end) p.end(); }
    }
    flowNext(ep) {
      if (this.wideAt && performance.now() > this.wideAt) { this.wide = MP4C.flow; this.wideAt = 0; }   // (Netzfehler: nach einer halben Minute wieder)
      const a = this.ahead(this.v.currentTime), spare = Math.min(this.wide, a < 4 ? 1 : a < MP4C.ahead / 2 ? 2 : MP4C.flow);
      // (ein abgelehnter Teil kommt als Nächstes noch einmal dran: Bei nur einem Abruf zugleich gehört ihm der Platz schon jetzt)
      let run = this.flow.reduce((n, p) => n + (p.run || p.done && !p.d && this.wide === 1 ? 1 : 0), this.ac ? 1 : 0);
      for (const p of this.flow) {
        if (p.run || p.done || !this.live(ep)) continue;
        if (run >= (p.lo < this.need ? this.wide : spare)) return;
        p.run = true; run++;
        this.range1(p.lo, p.hi, ep, p).then((d) => { p.d = d; }, (e) => {
          if (e && e.kind === 'abort' || p.off) return;
          if (e && e.late) p.late = p.hi - p.lo > MP4C.part;
          const no = !!e && (e.kind === 'access' || /HTTP/.test(e.why));   // der Server lehnt ab: für diesen Film bei einem bleiben
          this.wideAt = no || this.wide === 1 && !this.wideAt ? 0 : performance.now() + 30000; this.wide = 1;
        }).then(() => { p.run = false; p.done = true; p.end(); if (!p.off && this.live(ep)) this.flowNext(ep); });
      }
    }
    flowPut(lo, hi, ep) {
      const F = this.flow;
      for (let a = lo; a < hi; a += MP4C.range) {
        const p = { lo: a, hi: Math.min(hi, a + MP4C.range), d: null, ac: null, run: false, done: false, off: false, late: false, end: null };
        p.wait = new Promise((r) => { p.end = r; });
        F.push(p);
      }
    }
    // Ende der Filmdaten (ein Verzeichnis dahinter wird nicht mitgelesen)
    lastByte() {
      if (this.info.fragmented) return this.fragEnd;
      if (!this.dataEnd) { const s = this.segs[this.segs.length - 1]; this.dataEnd = Math.min(this.total, this.info.webm ? s.hi : m4end(s)); }
      return this.dataEnd;
    }
    async flowRead(lo, hi, ep, until) {
      const F = this.flow;
      while (F.length && F[0].hi <= lo && F[0].done) F.shift();
      if (F.length && (lo < F[0].lo || lo > F[F.length - 1].hi)) this.flowCut(true);
      const tail = () => (F.length ? F[F.length - 1].hi : lo);
      if (tail() < hi) this.flowPut(tail(), hi, ep);
      // was danach kommt
      const a = this.ahead(this.v.currentTime), bps = this.duration > 0 ? this.total / this.duration : 0, z = this.goal();
      if (a < 4) { if (until > tail() && until - tail() <= MP4C.seg) this.flowPut(tail(), until, ep); }
      else if (bps && !this.soft) {
        const size = Math.max(MP4C.part, Math.min(MP4C.range, Math.round(this.speed * 2)));
        const end = Math.min(this.lastByte(), hi + Math.min(MP4C.flow * size, Math.max(0, Math.round((z.ahead - a) * bps))));
        while (end - tail() >= MP4C.part || end === this.lastByte() && tail() < end) this.flowPut(tail(), Math.min(end, tail() + size), ep);
      }
      this.need = hi;
      this.flowNext(ep);
      const out = [];
      for (const p of F.slice()) {
        if (p.hi <= lo) continue;
        if (p.lo >= hi) break;
        await p.wait;
        let d = p.d;
        if (!this.live(ep)) throw m4abort();
        if (!d) { d = p.d = await (p.late ? this.halves(p.lo, p.hi, ep) : this.range(p.lo, p.hi, ep)); this.flowNext(ep); }
        out.push(p.lo >= lo && p.hi <= hi ? d : d.subarray(Math.max(0, lo - p.lo), Math.min(d.length, hi - p.lo)));
      }
      const all = out.length === 1 ? out[0].slice() : m4concat(out);
      if (all.length !== hi - lo) throw m4no('Antwort unvollständig', 'range');
      return all;
    }
    // schon gelesene oder gerade unterwegs befindliche Bytes [lo, hi) – sonst null, ohne Abruf
    async flowHeld(lo, hi, ep) {
      const F = this.flow;
      return F.length && lo >= F[0].lo && hi <= F[F.length - 1].hi ? this.flowRead(lo, hi, ep) : null;
    }
    async open() {
      const ep = this.epoch;
      try {
        const head = await this.range(0, MP4C.head, ep);
        const sn = m4sniff(head);
        if (sn === 'hls' || sn === 'dash') throw m4no(sn === 'hls' ? 'HLS-Liste statt MP4' : 'DASH-Manifest statt MP4', sn);
        if (sn === 'webm') await this.prepareWebm(head, ep);
        else await this.prepareMp4(head, ep);
        if (!this.live(ep)) return;
        if (this.h.before && this.h.before(this)) return;   // (die Datei ist geprüft, geladen ist noch nichts: jemand anderes zeigt sie)
        this.v.addEventListener('seeking', this.onSeeking);   // vor dem Anhängen: auch der erste Sprung des Players zählt
        // Anfangsstelle vor dem ersten Medienabruf festlegen (eine schon gewählte Stelle des Nutzers geht vor)
        const at = this.h.startAt ? this.h.startAt(this.stats) : 0;
        if (at > 1 && this.duration > at) this.startedAt = at;
        await this.attach(ep);
        if (!this.live(ep)) return;
        if (this.startedAt && this.seekTo === null) {
          this.seekTo = this.ownSeek = this.startedAt;
          try { this.v.currentTime = this.startedAt; } catch (e) {}
        }
        this.stats.state = 'spielt';
        this.tick = setInterval(() => this.step(), 250);
        if (this.h.onReady) this.h.onReady();
        this.pump();
      } catch (e) { if (!(e && e.kind === 'abort')) this.fail(e); }
    }
    // Nur das Inhaltsverzeichnis lesen – für Vorschaubilder neben einem Video, das die Seite selbst abspielt (src/230).
    // Dieselben Prüfungen wie open(); kein Element, keine MediaSource, kein Ton, kein Film.
    async openList() {
      const ep = this.epoch;
      try {
        const head = await this.range(0, MP4C.head, ep), sn = m4sniff(head);
        if (sn === 'hls' || sn === 'dash') throw m4no('keine Datei', sn);
        if (sn === 'webm') await this.prepareWebm(head, ep); else await this.prepareMp4(head, ep);
        if (!this.live(ep)) return false;
        return this.listed = true;
      } catch (e) {
        this.dead = true; this.epoch++; this.stats.why = e instanceof Mp4Reject ? e.why : 'Datei nicht auswertbar';
        return false;
      }
    }
    async prepareWebm(head, ep) {
      const info = this.info = wmHeader(head, this.total);
      this.stats.codecs = info.audio ? 'vp9,opus' : 'vp9';
      this.type = 'video/webm; codecs="' + this.stats.codecs + '"';
      if (!MediaSource.isTypeSupported(this.type)) throw m4no('WebM: Codec hier nicht abspielbar', 'codec');
      const index = info.cues < head.length && this.total === head.length ? head.subarray(info.cues) :
        await this.range(info.cues, this.total, ep);
      if (!this.live(ep)) throw m4abort();
      this.segs = wmPlan(index, info);
      this.stats.path = 'WebM'; this.stats.index = 'Cues';
      this.init = info.init; this.duration = info.duration;
      this.peek = { type: 'video/webm; codecs="vp9"', init: info.picInit };
    }
    async prepareMp4(head, ep) {
      // oberste Ebene: nur Köpfe. Außerhalb des Anfangs wird in einem Fenster nachgelesen, das den nächsten Schritt möglichst
      // schon enthält (jede Anfrage kostet eine Netzlaufzeit): direkt hinter dem Filmkopf zusammen mit ihm, hinter den
      // Mediendaten das Dateiende (dort steht der Filmkopf), sonst 4 KiB. Geprüft wird jede Box wie bisher.
      const tops = [];
      let o = 0, moov = null, moof = null, sidx = null, win = head, winAt = 0;
      const seen = (a, b) => a >= winAt && b <= winAt + win.length;
      while (o < this.total) {
        if (tops.length >= MP4C.tops) throw m4no('zu viele Boxen auf oberster Ebene', 'limit');
        if (!seen(o, Math.min(o + 16, this.total))) {
          const withMoov = moov && moov.end === o && moov.end > head.length && moov.end - moov.start <= MP4C.range - 4096;
          const from = withMoov ? moov.start : o, size = !moov && tops.length && tops[tops.length - 1].type === 'mdat' ? MP4C.tail : 4096;
          win = await this.range(from, Math.min(o + size, this.total), ep); winAt = from;
        }
        const h = m4top(win, o - winAt, winAt, this.total);
        if (!tops.length && (h.type !== 'ftyp' || h.end > 1024)) throw m4no('keine MP4 (Anfang ist kein ftyp)');
        if (M4_TOP.indexOf(h.type) < 0) throw m4no('unerwartete Box ' + m4safe(h.type));
        tops.push(h);
        if (h.type === 'moov') { if (moov) throw m4no('Filmkopf doppelt'); moov = h; }
        if (h.type === 'sidx' && !sidx) sidx = h;
        if (h.type === 'moof') { moof = h; break; }
        if (moov && h.type === 'mdat') break;
        o = h.end;
      }
      if (!moov) throw m4no('Filmkopf (moov) fehlt');
      const md = moov.end <= head.length ? head.slice(moov.start, moov.end) :
        seen(moov.start, moov.end) ? win.slice(moov.start - winAt, moov.end - winAt) :
        moov.end - moov.start <= MP4C.moov && this.flowOn() ? await this.flowRead(moov.start, moov.end, ep, 0) : await this.big(moov.start, moov.end, ep, MP4C.moov);
      const mv = m4box(md, 0, md.length);
      if (mv.type !== 'moov' || mv.end !== md.length) throw m4no('Filmkopf geändert', 'changed');
      const info = this.info = m4moov(md, mv, this.P, this.total, moov, this.h.picsOnly === true);
      const vt = info.sel.find((t) => t.handler === 'vide');
      if (vt) this.peek = { track: vt, type: 'video/mp4; codecs="' + vt.codec + '"', init: m4init(md, Object.assign({}, info, { sel: [vt] })) };   // (Vorschaubilder: nur die Bildspur)
      this.stats.codecs = info.sel.map((t) => t.codec).join(', ');
      this.type = (info.video ? 'video/mp4' : 'audio/mp4') + '; codecs="' + this.stats.codecs + '"';
      if (!MediaSource.isTypeSupported(this.h.picsOnly && this.peek ? this.peek.type : this.type)) throw m4no('Codec hier nicht abspielbar (' + this.stats.codecs + ')', 'codec');
      if (info.fragmented) {
        this.stats.path = 'fragmentiert';
        this.tracks = new Map(info.sel.map((t) => [t.id, t]));
        this.init = m4concat([head.subarray(0, tops[0].end), md]);
        this.frags = []; this.scanAt = moof ? moof.start : moov.end; this.fragEnd = this.total;
        if (sidx && sidx.end - sidx.start <= MP4C.range) {
          const sb = sidx.end <= head.length ? head.subarray(sidx.start, sidx.end) : await this.big(sidx.start, sidx.end, ep, MP4C.range);
          const fr = m4sidx(sb, m4box(sb, 0, sb.length), sidx.start, this.total, this.tracks);
          if (fr) { this.frags = fr; this.scanAt = this.fragEnd = fr[fr.length - 1].end; this.stats.index = 'sidx'; }
        }
        if (!this.frags.length) await this.mfra(ep, moof ? moof.start : moov.end);
        if (!info.duration && this.frags.length > 1) {
          const n = this.frags.length;
          info.duration = this.frags[n - 1].t + (this.frags[n - 1].t - this.frags[n - 2].t);
        }
        this.duration = info.duration;
      } else {
        this.stats.path = 'progressiv';
        m4timeline(info);
        this.init = m4init(md, info);
        this.segs = m4plan(info);
        this.offset = info.offset; this.duration = info.duration;
      }
    }
    // Fragmentindex am Dateiende (mfro → mfra/tfra), sonst schrittweises Lesen
    async mfra(ep, minOff) {
      if (this.total - minOff < 16) return;
      const tail = await this.range(this.total - 16, this.total, ep);
      if (m4cc(tail, 12) !== 'mfro' && m4cc(tail, 4) !== 'mfro') return;
      const size = m4u32(tail, 12);
      if (size < 16 || size > MP4C.range || size > this.total - minOff) throw m4no('Fragmentindex ungültig');
      const mb = await this.range(this.total - size, this.total, ep);
      const mf = m4box(mb, 0, mb.length);
      if (mf.type !== 'mfra' || mf.end !== mb.length) throw m4no('Fragmentindex ungültig');
      const fragEnd = this.total - size;
      const seen = new Map();
      for (const b of m4kids(mb, mf, this.P)) {
        if (b.type !== 'tfra') continue;
        const v = m4ver(mb, b, 1);
        m4need(b, 16);
        const T = this.tracks.get(m4u32(mb, b.body + 4));
        if (!T) throw m4no('Fragmentindex mit unbekannter Spur');
        if (this.info.video && T.handler !== 'vide') continue;
        const ls = m4u32(mb, b.body + 8), n = m4u32(mb, b.body + 12);
        const w = (v ? 16 : 8) + ((ls >> 4) & 3) + ((ls >> 2) & 3) + (ls & 3) + 3;
        if (n > 100000 || b.body + 16 + n * w > b.end) throw m4no('Fragmentindex ungültig');
        for (let i = 0, p = b.body + 16; i < n; i++, p += w) {
          const t = v ? m4u64(mb, p) : m4u32(mb, p), off = v ? m4u64(mb, p + 8) : m4u32(mb, p + 4);
          if (off < minOff || off >= fragEnd) throw m4no('Fragmentindex zeigt außerhalb der Fragmente');
          if (!seen.has(off)) seen.set(off, t / T.scale);
        }
      }
      const offs = Array.from(seen.keys()).sort((a, b) => a - b);
      if (!offs.length) return;
      this.frags = offs.map((off, i) => ({ off: off, end: i + 1 < offs.length ? offs[i + 1] : fragEnd, t: seen.get(off) }));
      this.scanAt = this.fragEnd = fragEnd;
      this.stats.index = 'mfra';
    }
    // nächstes Fragment ohne Index: Kopf (und meist der ganze moof) mit einem Abruf
    async scan(ep) {
      for (let k = 0; k < 8 && this.scanAt < this.fragEnd; k++) {
        const o = this.scanAt, z = Math.min(o + 8192, this.fragEnd), d = this.held(o, z) || await this.flowHeld(o, z, ep) || await this.range(o, z, ep);
        const h = m4top(d, 0, o, this.fragEnd);
        if (h.type === 'mfra') { this.fragEnd = this.scanAt = o; return null; }
        if (M4_FRAG_TOP.indexOf(h.type) < 0 || h.type === 'mdat') throw m4no('unerwartete Box im Fragmentteil');
        if (h.type !== 'moof') { this.scanAt = h.end; continue; }
        if (h.end - h.start > MP4C.range - 16) throw m4no('Fragmentkopf zu groß', 'limit');
        const mb = h.end + 16 <= o + d.length ? d : this.held(o, Math.min(h.end + 16, this.fragEnd)) || await this.flowHeld(o, Math.min(h.end + 16, this.fragEnd), ep) || await this.range(o, Math.min(h.end + 16, this.fragEnd), ep);
        const moof = m4box(mb, 0, mb.length), mdat = m4top(mb, moof.end, o, this.fragEnd);
        if (mdat.type !== 'mdat') throw m4no('mdat folgt nicht auf moof');
        if (mdat.end - h.start > MP4C.frag) throw m4no('Fragment zu groß', 'limit');
        // Zeit aus dem moof (vollständige Prüfung erst beim Lesen des ganzen Fragments)
        const t = m4moof(mb, moof, { body: mdat.body - o, end: mdat.end - o }, this.tracks, this.P);
        const f = { off: o, end: mdat.end, t: t };
        this.frags.push(f); this.scanAt = mdat.end;
        if (this.duration && t > this.duration) this.duration = t;
        return f;
      }
      return null;
    }
    attach(ep) {
      return new Promise((res, rej) => {
        const ms = this.ms = new MediaSource();
        const url = this.blob = URL.createObjectURL(ms);
        ms.addEventListener('sourceopen', () => {
          try { URL.revokeObjectURL(url); } catch (e) {}   // blob: nur für genau diese Zuweisung
          if (!this.live(ep)) { rej(m4abort()); return; }
          try {
            this.sb = ms.addSourceBuffer(this.type);
            this.sb.mode = 'segments';
            if (this.offset) this.sb.timestampOffset = -this.offset;
            if (this.duration > 0) ms.duration = this.duration;
          } catch (e) { rej(m4no('MediaSource lehnt das Format ab', 'mse')); return; }
          this.append(this.init, ep).then(res, rej);
        }, { once: true });
        this.v.src = url;   // einzige Quellzuweisung: blob: der eigenen MediaSource
      });
    }
    append(buf, ep) {
      return new Promise((res, rej) => {
        const sb = this.sb;
        if (!sb || !this.live(ep)) { rej(m4abort()); return; }
        const fin = (e) => { sb.removeEventListener('updateend', end); sb.removeEventListener('error', bad); if (e) rej(e); else res(); };
        const end = () => fin(null), bad = () => fin(m4no('MediaSource lehnt die Daten ab', 'mse'));
        sb.addEventListener('updateend', end); sb.addEventListener('error', bad);
        try {
          sb.appendBuffer(buf);
          this.stats.appended += buf.length;
          if (!this.stats.firstMs && buf !== this.init) this.stats.firstMs = Math.round(performance.now() - this.t0);
        } catch (e) { fin(e && e.name === 'QuotaExceededError' ? m4no('Puffer voll', 'quota') : m4no('MediaSource lehnt die Daten ab', 'mse')); }
      });
    }
    remove(a, b, ep) {
      return new Promise((res, rej) => {
        const sb = this.sb;
        if (!sb || !this.live(ep)) { rej(m4abort()); return; }
        if (!(b > a)) { res(); return; }
        sb.addEventListener('updateend', () => res(), { once: true });
        try { sb.remove(a, b); } catch (e) { rej(m4no('MediaSource lehnt das Entfernen ab', 'mse')); }
      });
    }
    ahead(t) {
      const b = this.v.buffered;
      for (let i = 0; i < b.length; i++) if (b.start(i) <= t + 0.1 && b.end(i) > t) return b.end(i) - t;
      return 0;
    }
    covered(a, z) {
      const b = this.v.buffered;
      for (let i = 0; i < b.length; i++) if (b.start(i) <= a + 0.05 && b.end(i) >= z - 0.05) return true;
      return false;
    }
    // Pufferziel in Sekunden: vom Player (room), mindestens die Grundwerte; nach „Puffer voll“ entsprechend weniger
    goal() {
      const w = this.h.room ? this.h.room() : null;
      return { ahead: Math.max(MP4C.ahead, Math.min(this.most, w && w.ahead || 0)), behind: this.behind < MP4C.behind ? this.behind : Math.max(MP4C.behind, w && w.behind || 0) };
    }
    // Puffer begrenzen: hinter der Position höchstens behind, vor ihr höchstens ahead + behind (nach dem Zurückspringen liegt
    // dort noch der bisherige Vorrat), wenigstens 2 × Grundwert. Mit Vorgabe des Players bleibt schon Geladenes an anderer Stelle liegen,
    // solange alles zusammen in dieselbe Grenze passt – hin und zurück zu springen lädt dann nichts neu.
    async trim(ep, z) {
      if (this.h.room && this.bufferedTotal() <= z.ahead + z.behind) return;
      const t = this.v.currentTime, b = this.v.buffered, cut = [], most = Math.max(2 * MP4C.ahead, z.ahead + z.behind);
      for (let i = 0; i < b.length; i++) {
        const s = b.start(i), e = b.end(i);
        if (s < t - z.behind - 1) cut.push([s, Math.min(e, t - z.behind)]);
        if (e > t + most + 2) cut.push([Math.max(s, t + most), e]);
      }
      for (const [a, z] of cut) await this.remove(a, z, ep);
    }
    // Wohin nach dem Spulen: letzter Abschnitt mit Sprungmarke bis t (fragmentiert: ggf. weiterlesen, schrittweise)
    async locate(t, ep) {
      if (!this.info.fragmented) return this.keyIndex(t);
      for (let k = 0; k < MP4C.scanStep && (!this.frags.length || this.frags[this.frags.length - 1].t <= t) && this.scanAt < this.fragEnd; k++) {
        if (!(await this.scan(ep))) break;
      }
      if (this.frags.length && this.frags[this.frags.length - 1].t <= t && this.scanAt < this.fragEnd) return -1;   // weiter suchen
      return this.keyIndex(t);
    }
    // Index des Abschnitts/Fragments mit Sprungmarke bis t (ohne Nachlesen)
    keyIndex(t) {
      const L = this.info.fragmented ? this.frags : this.segs;
      if (!L.length) return 0;
      let lo = 0, hi = L.length - 1;
      while (lo < hi) { const m = (lo + hi + 1) >> 1; if (L[m].t <= t + 0.001) lo = m; else hi = m - 1; }
      if (!this.info.fragmented) while (lo > 0 && !L[lo].key) lo--;
      return lo;
    }
    // Liest der Zeiger an der richtigen Stelle weiter? p = erste ungepufferte Stelle ab der Wiedergabeposition
    misplaced(p) {
      const L = this.info.fragmented ? this.frags : this.segs, cur = L[this.cursor];
      return !!cur && (this.keyIndex(p) > this.cursor || cur.t > p + 1);
    }
    async next(ep) {
      const k0 = this.cursor;
      if (!this.info.fragmented) {
        let k = k0;
        while (k < this.segs.length && this.covered(this.segs[k].t, this.segs[k].t1)) k++;
        if (k >= this.segs.length) { this.cursor = k; return null; }
        const seg = this.segs[k];
        if (this.info.webm) {
          const sn = this.segs[k + 1], d = await this.media(seg.lo, seg.hi, ep, MP4C.seg, true, sn ? sn.hi : 0);
          if (!this.live(ep)) throw m4abort();
          const clusters = wmClusters(d, seg, this.info);
          this.cursor = k + 1;
          return clusters;
        }
        const runs = m4runs(seg), sn = this.segs[k + 1];
        for (const r of runs) r.d = await this.media(r.lo, r.hi, ep, MP4C.seg + MP4C.gap, runs.length === 1, sn && runs.length === 1 ? m4end(sn) : 0);
        if (!this.live(ep)) throw m4abort();
        const out = m4frag(this.seq++, seg, runs);
        this.cursor = k + 1;
        return out;
      }
      let f = this.frags[k0];
      if (!f) { f = await this.scan(ep); if (!f || !this.live(ep)) return null; }
      const nx = this.frags[k0 + 1];
      if (nx && this.covered(f.t, nx.t)) { this.cursor = k0 + 1; return this.next(ep); }
      const d = await this.media(f.off, f.end, ep, MP4C.frag, true, nx ? nx.end : 0);
      if (!this.live(ep)) throw m4abort();
      const c = m4chunk(d, this.tracks, this.P);
      if (Math.abs(c.t - f.t) > 0.5) throw m4no('Fragment passt nicht zum Index', 'changed');
      this.cursor = k0 + 1;
      return c.bytes;
    }
    // Finger auf der Leiste und der Film liegt weit genug voraus: Die Leitung gehört den Vorschaubildern (src/230). Ein
    // laufender Filmabruf wird abgebrochen und danach an derselben Stelle neu begonnen; angehängt ist davon noch nichts.
    pause(on) {
      if (this.dead || !this.sb || on === this.hold) return;
      this.hold = on;
      if (on) { this.epoch++; this.flowCut(); try { if (this.ac) this.ac.abort(); } catch (e) {} if (this.wake) this.wake(); } else this.pump();
    }
    // Reicht die Leitung nur knapp für diesen Film (weniger als das Dreifache seiner Bitrate)?
    tight() { return this.duration > 0 && this.speed > 0 && this.speed < 3 * this.total / this.duration; }
    // Erster Vorrat an Vorschaubildern (src/230): kurz nicht so weit vorausladen. Nichts wird abgebrochen, und unter MP4C.ease
    // Sekunden Vorrat lädt der Film immer weiter.
    ease(on) { if (this.dead || this.soft === !!on) return; this.soft = !!on; if (!on) this.pump(); }
    async pump() {
      if (this.busy || this.dead || !this.sb || this.hold) return;
      this.busy = true;
      const ep = this.epoch;
      try {
        for (let n = 0; n < 64 && this.live(ep); n++) {
          if (this.seekTo !== null) {
            const t = this.seekTo, k = await this.locate(t, ep);
            if (!this.live(ep)) break;
            if (k < 0) continue;   // Index wächst noch
            this.seekTo = null; this.cursor = k;
            continue;
          }
          const z = this.goal();
          await this.trim(ep, z);
          const t = this.v.currentTime, ahead = this.ahead(t), bt = this.bufferedTotal();
          this.stats.maxAhead = Math.max(this.stats.maxAhead, Math.round(ahead * 10) / 10);
          this.stats.maxBuffered = Math.max(this.stats.maxBuffered, Math.round(bt * 10) / 10);
          // Großer Vorrat: voll laden, dann Ruhe, bis ein Viertel verbraucht ist (statt alle zwei Sekunden ein kleiner Abruf)
          if (ahead >= (this.soft ? MP4C.ease : this.full && z.ahead > MP4C.ahead ? Math.max(MP4C.ahead, z.ahead * 0.75) : z.ahead)) { if (!this.soft && ahead >= z.ahead) this.full = true; break; }
          this.full = false;
          const p = ahead ? t + ahead : t;
          if (this.misplaced(p)) { this.seekTo = p; continue; }
          const buf = await this.next(ep);
          if (!this.live(ep)) break;
          if (!buf) { this.finish(); break; }
          await this.append(buf, ep);
          this.began = true;
          // Angehängt, aber an der Wiedergabestelle ist weiter nichts: Beginnt das Bild etwas später, dorthin springen. Sonst
          // nimmt der Browser dieses Stück nicht an – nicht endlos neu laden, sondern den nächsten Weg gehen.
          if (this.ahead(t) || !this.live(ep) || this.v.currentTime !== t) this.stuck = 0;
          else if (this.nudge()) this.stuck = 0;
          else if (++this.stuck >= 5) throw m4no('MediaSource lehnt die Daten ab', 'mse');
        }
      } catch (e) {
        // Puffer voll: erst weniger voraus als bisher (nie unter den Grundwert), dann auch dahinter weniger
        const had = e && e.kind === 'quota' ? this.ahead(this.v.currentTime) : 0;
        if (had > MP4C.ahead + 4 && this.most > MP4C.ahead) { this.most = Math.max(MP4C.ahead, had * 0.8); this.again = true; }
        else if (e && e.kind === 'quota' && this.behind > 2) { this.behind = 2; this.again = true; }
        else if (!(e && e.kind === 'abort') && this.live(ep)) this.fail(e);
      } finally {
        this.busy = false;
        if (this.h.onStats) this.h.onStats(this.stats);
        if (!this.dead && (this.again || ep !== this.epoch)) { this.again = false; setTimeout(() => this.pump(), 0); }
      }
    }
    bufferedTotal() { const b = this.v.buffered; let s = 0; for (let i = 0; i < b.length; i++) s += b.end(i) - b.start(i); return s; }
    finish() {
      try { if (this.ms && this.ms.readyState === 'open' && !this.sb.updating) this.ms.endOfStream(); } catch (e) {}
    }
    // Spulen an eine nicht gepufferte Stelle: laufenden Abruf abbrechen, alte Epoche verfällt, Abschnitt neu bestimmen
    seeking() {
      if (this.dead) return;
      const t = this.v.currentTime, own = this.ownSeek;
      this.ownSeek = null;
      if (own !== null && Math.abs(t - own) < 0.01) return;   // Sprung an die Anfangsstelle: wird schon geladen
      if (!this.sb) { this.seekTo = t; return; }   // noch beim Öffnen: gilt ab dem ersten Pumpen
      if (this.ahead(t) > 0.5) return;
      this.epoch++; this.stats.seeks++; this.full = false; this.flowCut();
      try { if (this.ac) this.ac.abort(); } catch (e) {}
      if (this.wake) this.wake();
      this.seekTo = t;
      this.pump();
    }
    // kleine Lücke am Anfang oder nach dem Spulen (Schnittliste, Tonvorlauf): überspringen; Puffer nachfüllen
    step() {
      if (this.dead || !this.sb) return;
      const v = this.v, t = v.currentTime;
      if (!v.seeking && v.readyState < 3 && this.ahead(t) === 0) this.nudge();
      this.pump();
    }
    nudge() {
      const v = this.v, t = v.currentTime, b = v.buffered;
      for (let i = 0; i < b.length; i++) if (b.start(i) > t && b.start(i) - t < 0.6) { try { v.currentTime = b.start(i) + 0.01; } catch (e) {} return true; }
      return false;
    }
    fail(e) {
      if (this.dead) return;
      const why = e instanceof Mp4Reject ? e.why : 'Datei nicht auswertbar', kind = e instanceof Mp4Reject ? e.kind : 'error';
      if ((kind === 'hls' || kind === 'dash') && this.h.noteType) { try { this.h.noteType(kind); } catch (x) {} }
      this.close();
      this.stats.state = 'abgelehnt'; this.stats.why = why; this.stats.kind = kind;
      if (this.h.onStats) this.h.onStats(this.stats);
      if (this.h.onFail) this.h.onFail(why, kind);
    }
    // Alles beenden: Abrufe, Takt, Ereignisse; Element nur zurücksetzen, wenn es noch diese MediaSource trägt
    close() {
      if (this.dead) return;
      this.dead = true; this.epoch++; this.flowCut(true);
      clearInterval(this.tick);
      try { if (this.ac) this.ac.abort(); } catch (e) {}
      if (this.wake) this.wake();
      this.near = null;
      this.v.removeEventListener('seeking', this.onSeeking);
      try { if (this.blob && this.v.getAttribute('src') === this.blob) { this.v.removeAttribute('src'); this.v.load(); } } catch (e) {}
      try { URL.revokeObjectURL(this.blob); } catch (e) {}
      this.sb = null; this.ms = null; this.segs = null; this.frags = null; this.init = null;
      if (this.info) for (const t of this.info.sel) t.s = null;
      this.stats.state = 'geschlossen';
    }
  }
