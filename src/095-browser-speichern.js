
  // ---------- Speichern im Browser, immer ohne Anmeldung ----------
  // Manche Server weisen die Helfer-App ab (HTTP 403) und geben dem Browser dieselbe Datei ohne Cookies. Dann lädt Kadri sie selbst:
  // über den Hintergrundleser (chrome/background.js, Zweck media-range) – anonym, in Stücken bis 2 MiB, ohne eigenes Netz.
  // Nur nach einem Tipp: selbst gewählt oder als Fortsetzung eines gewählten Helfer-Downloads. Nie mit Cookies, auch nicht als Ausweg.
  // Fertig ist die Datei nur, wenn jedes Byte genau einmal da ist: Größe, Kennung (ETag) und Endadresse bleiben bei jedem Stück gleich.
  // Der Verweis auf die fertige Datei kommt nie in das Dokument der Seite – sie kann sie so wenig lesen wie vorher.
  const BSTORE = { min: 128 << 10, first: 512 << 10, max: 2 << 20, par: 3, tries: 5, limit: 2 ** 31, aim: 3000, idle: 600000 };
  let bsJob = null;
  const bsRefused = new Set();   // Origins, die hier die Helfer-App abwiesen und dem Browser die Datei gaben (nur dieses Dokument)
  const bsCan = (u) => !!bgMediaHook() && mediaUrlOk(u);
  const bsNo = (why, code) => Object.assign(new Error(why), { bs: why, code: code || '' });
  const bsProgress = (j) => (j.total ? Math.floor(j.got / j.total * 100) + ' % · ' + Math.max(1, Math.round(j.total / 1e6)) + ' MB' : '…');
  // Video, das der Inhalt selbst ausweist (nie Endung oder Typangabe): ganze MP4 oder WebM. Teilstücke und Listen nicht.
  function bsKind(b) {
    if (b.length > 12 && String.fromCharCode(b[4], b[5], b[6], b[7]) === 'ftyp') return { ext: 'mp4', mime: 'video/mp4' };
    if (b[0] === 0x1a && b[1] === 0x45 && b[2] === 0xdf && b[3] === 0xa3) return { ext: 'webm', mime: 'video/webm' };
    return null;
  }
  // Vollständige MP4: Index (moov) und Bilddaten (mdat) als oberste Teile vorhanden – ein bloßer Kopf oder Rest ist kein Video
  async function bsComplete(blob) {
    let at = 0, moov = false, data = false;
    for (let n = 0; n < 4096 && at + 8 <= blob.size && !(moov && data); n++) {
      const v = new DataView(await blob.slice(at, at + 16).arrayBuffer()), type = String.fromCharCode(v.getUint8(4), v.getUint8(5), v.getUint8(6), v.getUint8(7));
      let size = v.getUint32(0);
      if (size === 1 && v.byteLength >= 16) size = v.getUint32(8) * 2 ** 32 + v.getUint32(12); else if (size === 0) size = blob.size - at;
      if (size < 8 || at + size > blob.size) return false;
      if (type === 'moov') moov = true; else if (type === 'mdat') data = true;
      at += size;
    }
    return moov && data;
  }
  function bsWait(ms, signal) {
    return new Promise((res) => { const f = () => { clearTimeout(t); signal.removeEventListener('abort', f); res(); }, t = setTimeout(f, ms); signal.addEventListener('abort', f); });
  }
  // Seite im Hintergrund oder offline: zählt nicht als Fehlversuch, solange in den letzten 10 min noch etwas ankam
  const bsAway = () => document.hidden || navigator.onLine === false;
  // Ein Bereich [a, b]: { bytes } der tatsächlich gelieferten Bytes ab a, oder { whole } wenn der Server keine Teilbereiche kennt
  async function bsPiece(j, a, b) {
    const signal = j.ac.signal;
    for (let k = 0; ; k++) {
      if (signal.aborted) throw bsNo('abgebrochen', 'abort');
      const pinned = j.pin, t0 = performance.now();
      let r = null, code = '';
      try { r = await bgMedia(pinned ? j.at : j.url, { a: a, b: b, pin: pinned, noref: j.noref }, signal); } catch (e) { code = (e && e.code) || 'network'; }
      if (signal.aborted) throw bsNo('abgebrochen', 'abort');
      if (r && r.status === 200 && a === 0 && !j.total) return { whole: true };
      if (r && r.status === 206) {
        const cr = /^bytes (\d+)-(\d+)\/(\d+)$/.exec((r.headers.get('content-range') || '').trim()), enc = r.headers.get('content-encoding');
        if (!cr || +cr[1] !== a || +cr[2] > b || +cr[2] - a + 1 !== r.bytes.length || !r.bytes.length || enc && enc !== 'identity') throw bsNo('Server liefert falsche Teile', 'range');
        const total = +cr[3], tag = r.headers.get('etag') || r.headers.get('last-modified') || '';
        if (!j.total) {
          if (total > BSTORE.limit) throw bsNo('Datei zu groß', 'limit');
          if (!mediaUrlOk(r.url)) throw bsNo('Adresse nicht zulässig', 'guard');
          j.total = total; j.tag = tag;
        } else if (total !== j.total || tag !== j.tag) throw bsNo('Datei hat sich geändert', 'changed');
        if (!pinned) { j.at = r.url; j.pin = true; }   // ab hier genau diese Endadresse, ohne weitere Umleitung
        const ms = performance.now() - t0; j.last = Date.now();
        if (r.bytes.length >= BSTORE.min) j.size = Math.max(BSTORE.min, Math.min(BSTORE.max, Math.round(r.bytes.length * BSTORE.aim / Math.max(50, ms) / 65536) * 65536));
        return { bytes: r.bytes };
      }
      if (r) {
        code = 'HTTP ' + r.status;
        // Die festgelegte Endadresse ist abgelaufen: noch einmal über die Startadresse (dieselbe Datei wird oben geprüft)
        if (pinned && j.at !== j.url && [401, 403, 404, 410].indexOf(r.status) >= 0 && j.renew++ < 3) { j.pin = false; continue; }
        // Manche Server geben die Datei nur ohne Referer: genau einmal ganz ohne (nie mit einem anderen)
        if (!j.total && !j.noref && (r.status === 401 || r.status === 403)) { j.noref = true; continue; }
        if (r.status < 500 && r.status !== 429 && r.status !== 408) throw bsNo(code, 'http');
      } else if (code === 'guard' || code === 'limit') throw bsNo('nicht zulässig', code);
      else if (pinned && k === 2 && j.renew++ < 3) j.pin = false;   // (leitet die Endadresse inzwischen selbst weiter?)
      if (bsAway()) k = Math.min(k, 3);
      if (bsAway() ? Date.now() - j.last > BSTORE.idle : k >= BSTORE.tries) throw bsNo(code === 'timeout' ? 'Zeitüberschreitung' : /^HTTP/.test(code) ? code : 'Netzfehler', 'network');
      if (code === 'timeout') { j.size = BSTORE.min; b = Math.min(b, a + BSTORE.min - 1); }   // langsame Leitung: kleinere Stücke
      await bsWait(Math.min(8000, 400 * 2 ** k), signal);
    }
  }
  // Server ohne Teilbereiche: ganze Datei über dieselbe Brücke wie „Hier speichern“, ausdrücklich anonym
  function bsWhole(j) {
    return new Promise((resolve, reject) => {
      const x = gmXhr(); let q = null;
      if (!x) { reject(bsNo('nicht möglich')); return; }
      const stop = (e) => { try { if (q) q.abort(); } catch (x) {} reject(e); };
      j.ac.signal.addEventListener('abort', () => stop(bsNo('abgebrochen', 'abort')));
      const bad = (r) => reject(bsNo(hdlDiagErr(r) || 'Netzfehler', 'network'));
      try {
        q = x({ method: 'GET', url: j.url, responseType: 'blob', headers: { Referer: mediaReferrer(j.url) }, timeout: 0, anonymous: true, kadriPurpose: 'browser-download',
          onprogress: (e) => { if (e && e.total > 0) { j.total = e.total; j.got = e.loaded; j.note(); } if (e && (e.total > BSTORE.limit || e.loaded > BSTORE.limit)) stop(bsNo('Datei zu groß', 'limit')); },
          onload: (r) => {
            const b = r && r.response, n = Number((/^content-length:\s*(\d+)\s*$/im.exec(String((r && r.responseHeaders) || '')) || [0, 0])[1]);
            if (!r || r.status !== 200 || !b) reject(bsNo('HTTP ' + ((r && r.status) || '?'), 'http'));
            else if (n && n !== b.size && !/^content-encoding:/im.test(r.responseHeaders)) reject(bsNo('unvollständig', 'network'));
            else resolve(b);
          }, onerror: bad, ontimeout: bad, onabort: bad });
      } catch (e) { bad(null); }
    });
  }
  async function bsRun(j) {
    const parts = new Map(), first = await bsPiece(j, 0, BSTORE.first - 1);
    let kind = null, blob = null;
    if (first.whole) {
      blob = await bsWhole(j);
      kind = bsKind(new Uint8Array(await blob.slice(0, 64).arrayBuffer()));
      if (!kind) throw bsNo('keine Videodatei', 'format');
    } else {
      kind = bsKind(first.bytes);
      if (!kind) throw bsNo('keine Videodatei', 'format');
      let next = first.bytes.length, stop = null;
      const put = (a, bytes) => { parts.set(a, new Blob([bytes])); j.got += bytes.length; j.note(); };   // (Blob: große Dateien lagert der Browser aus)
      put(0, first.bytes);
      const work = async () => {
        while (next < j.total && !stop) {
          let a = next; const end = next = Math.min(j.total, a + j.size);
          while (a < end && !stop) { const p = await bsPiece(j, a, end - 1); if (p.whole) throw bsNo('Server liefert falsche Teile', 'range'); put(a, p.bytes); a += p.bytes.length; }
        }
      };
      await Promise.all(Array.from({ length: BSTORE.par }, () => work().catch((e) => { stop = stop || e; })));
      if (stop) throw stop;
      blob = new Blob(Array.from(parts.keys()).sort((x, y) => x - y).map((k) => parts.get(k)));
      if (blob.size !== j.total) throw bsNo('unvollständig', 'network');
    }
    if (kind.ext === 'mp4' && !(await bsComplete(blob))) throw bsNo('keine vollständige Videodatei', 'format');
    return { blob: blob.slice(0, blob.size, kind.mime), kind: kind };
  }
  // Der Klick geschieht an einem Element, das nie im Dokument steht (die Seite sieht weder Verweis noch Blob-Adresse)
  function bsHand(blob, name) {
    const bu = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = bu; a.download = name; a.rel = 'noopener';
    a.click();
    setTimeout(() => URL.revokeObjectURL(bu), 120000);
  }
  // → '' bei Erfolg, sonst der Grund. o.say: Anfangshinweis; o.on(text): Stand für die Diagnose
  async function browserStore(u, o) {
    o = o || {};
    if (!bsCan(u)) return 'nicht möglich';
    if (bsJob) { toast(bsJob.url === u ? 'Wird schon im Browser gespeichert' : 'Es wird schon ein Video im Browser gespeichert'); if (o.on) o.on('nicht gestartet (anderes Speichern läuft)'); return 'läuft schon'; }
    let said = 0;
    const j = bsJob = { url: u, at: '', pin: false, noref: false, renew: 0, total: 0, got: 0, last: Date.now(), size: BSTORE.first, tag: '', ac: new AbortController(),
      note: () => { const p = j.total ? Math.floor(j.got / j.total * 10) : 0; if (o.on) o.on('läuft ' + p * 10 + ' %'); if (p > said && p < 10) { said = p; toast(tr('Wird im Browser gespeichert') + ' … ' + p * 10 + ' %'); } } };
    toast(o.say || 'Wird im Browser gespeichert – diese Seite bitte offen lassen');
    if (o.on) o.on('läuft');
    const title = fileNameFor('x.mp4').replace(/\.mp4$/, '');   // Name vom Zeitpunkt des Tipps
    let why = '';
    try {
      const x = await bsRun(j);
      if (j.ac.signal.aborted) throw bsNo('abgebrochen', 'abort');
      bsHand(x.blob, title + '.' + x.kind.ext);
      toast('Gespeichert in den Downloads des Browsers');
      if (o.on) o.on('fertig (' + Math.round(x.blob.size / 1e5) / 10 + ' MB)');
    } catch (e) {
      why = (e && e.bs) || 'Fehler';
      j.ac.abort();
      if (o.on) o.on(why === 'abgebrochen' ? why : 'fehlgeschlagen (' + why + ')');
      const cut = why === 'abgebrochen';
      toast(cut ? 'Speichern abgebrochen' : tr('Speichern im Browser fehlgeschlagen') + ': ' + tr(why));
    } finally { if (bsJob === j) bsJob = null; }
    return why;
  }
  // Einträge für beide Download-Menüs: laufendes Speichern mit Stand und Abbruch
  function bsItems() {
    const j = bsJob;
    return j ? [{ label: 'Wird im Browser gespeichert', sub: bsProgress(j), info: true, stay: true, fn: () => {} },
      { label: 'Speichern abbrechen', sub: 'die Teile werden verworfen', fn: () => { if (bsJob === j) j.ac.abort(); } }] : [];
  }
  // Helfer-App vom Server abgewiesen, der Browser bekommt die Datei ohne Anmeldung (src/080 hdlDiagProbe): hier weitermachen
  function bsAfterHelper(u, on) {
    if (!bsCan(u)) return false;
    bsRefused.add(originOf(u));
    browserStore(u, { on: on, say: 'Dieser Server lässt die Helfer-App nicht zu – Kadri speichert im Browser weiter, Seite bitte offen lassen' });
    return true;
  }
  // Schon bekannt, dass dieser Server die Helfer-App abweist: gleich im Browser
  function bsInstead(u) {
    if (!bsCan(u) || !bsRefused.has(originOf(u))) return false;
    browserStore(u, { say: 'Dieser Server lässt die Helfer-App nicht zu – Kadri speichert im Browser, Seite bitte offen lassen' });
    return true;
  }
