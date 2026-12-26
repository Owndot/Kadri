
  // ---------- Speichern im Browser, immer ohne Anmeldung ----------
  // Manche Server weisen Kadri Helper ab (HTTP 403) und geben dem Browser dieselbe Datei ohne Cookies. Dann lädt Kadri sie selbst:
  // über den Hintergrundleser (chrome/background.js, Zweck media-range) – anonym, in Stücken bis 2 MiB, ohne eigenes Netz.
  // Nur nach einem Tipp: selbst gewählt oder als Fortsetzung eines gewählten Helfer-Downloads. Nie mit Cookies, auch nicht als Ausweg.
  // Fertig ist die Datei nur, wenn jedes Byte genau einmal da ist: Größe, Kennung (ETag) und Endadresse bleiben bei jedem Stück gleich.
  // Der Verweis auf die fertige Datei kommt nie in das Dokument der Seite – sie kann sie so wenig lesen wie vorher.
  const BSTORE = { min: 128 << 10, first: 512 << 10, max: 2 << 20, par: 4, tries: 5, limit: 2 ** 31, aim: 3000, idle: 600000 };
  let bsJob = null, bsLast = null, bsCard = null, bsTimer = 0;
  // Server, die Kadri Helper abwiesen und dem Browser die Datei ohne Anmeldung gaben: beim nächsten Mal gleich im Browser, ohne
  // vergeblichen Versuch und ohne Fehlermeldung der App. Gemerkt wird nur eine gesalzene Prüfsumme der Site, 14 Tage, höchstens 40,
  // im Speicher der Erweiterung; im privaten Fenster nur für dieses Dokument. Schlägt das Speichern hier fehl, wird sie vergessen.
  // Neuere Kadri Helpers versuchen es nach einer Abweisung selbst auf weiteren Wegen (Fähigkeit „forms“ 0, 1, 2). Was eine ältere App
  // nicht bekam, dürfen sie deshalb noch einmal versuchen; erst eine Abweisung ihrer Stufe (oder höher) zählt für sie.
  // Zweites Merkmal („Endadresse“): Der Server wies die App nur an der Startadresse ab, an der Endadresse nach der Weiterleitung nicht.
  // Dann bekommt sie beim nächsten Mal gleich diese.
  const bsRefused = new Set(), BSKNOW = { key: 'saveSites', days: 14, max: 40 };
  const bsPrivate = () => !!(typeof KADRI_HOOKS !== 'undefined' && KADRI_HOOKS && KADRI_HOOKS.privateTab);
  const bsSite = (u) => { try { return baseDomain(new URL(u).hostname); } catch (e) { return ''; } };
  function bsBook() {
    let o = null;
    try { o = GM_getValue(BSKNOW.key, null); } catch (e) {}
    const now = Date.now(), m = {};
    if (!o || typeof o.s !== 'string' || !/^[0-9a-f]{32}$/.test(o.s) || !o.m || typeof o.m !== 'object') return { s: '', m: m };
    for (const k in o.m) if (/^[0-9a-f]{24}$/.test(k) && o.m[k] <= now && now - o.m[k] < BSKNOW.days * 864e5) m[k] = o.m[k];
    return { s: o.s, m: m };
  }
  const BSLEVELS = 3, bsLevel = () => Math.max(0, Math.min(BSLEVELS - 1, Number((typeof hdlCapsSeen !== 'undefined' && hdlCapsSeen && hdlCapsSeen.forms) || 0)));
  const bsKeys = (site, from) => Array.from({ length: BSLEVELS - from }, (x, i) => site + '|a' + (from + i)), bsEndKey = (site) => site + '|e';
  const bsMark = (salt, key) => sha256hex(salt + '|' + key).slice(0, 24);
  function bsNoted(keys) {
    if (keys.some((k) => bsRefused.has(k))) return true;
    const b = bsBook();
    return !!b.s && keys.some((k) => !!b.m[bsMark(b.s, k)]);
  }
  function bsNote(keys, yes) {
    keys.forEach((k) => { if (yes) bsRefused.add(k); else bsRefused.delete(k); });
    if (bsPrivate() || typeof GM_setValue !== 'function') return;
    try {
      const b = bsBook();
      if (!b.s) { if (!yes) return; b.s = Array.from(crypto.getRandomValues(new Uint8Array(16)), (x) => x.toString(16).padStart(2, '0')).join(''); }
      let n = 0;
      keys.forEach((x) => { const k = bsMark(b.s, x); if (yes) { b.m[k] = Date.now(); n++; } else if (b.m[k]) { delete b.m[k]; n++; } });
      if (!n) return;
      const keep = Object.keys(b.m).sort((x, y) => b.m[y] - b.m[x]).slice(0, BSKNOW.max), m = {};
      keep.forEach((x) => { m[x] = b.m[x]; });
      GM_setValue(BSKNOW.key, { s: b.s, m: m });
    } catch (e) {}
  }
  function bsKnown(u) { const site = bsCan(u) ? bsSite(u) : ''; return !!site && bsNoted(bsKeys(site, bsLevel())); }
  function bsRemember(u, yes) { const site = bsSite(u); if (site) bsNote(yes ? [site + '|a' + bsLevel()] : bsKeys(site, 0), yes); }
  function bsEndKnown(u) { const site = bsCan(u) ? bsSite(u) : ''; return !!site && bsNoted([bsEndKey(site)]); }
  function bsEndRemember(u, yes) { const site = bsSite(u); if (site && (yes || bsNoted([bsEndKey(site)]))) bsNote([bsEndKey(site)], yes); }
  const bsCan = (u) => !!bgMediaHook() && mediaUrlOk(u);
  const bsNo = (why, code) => Object.assign(new Error(why), { bs: why, code: code || '' });
  const bsMb = (n) => (n < 1e7 ? (n / 1e6).toFixed(1).replace('.', UI_EN() ? '.' : ',') : String(Math.round(n / 1e6)));
  const bsProgress = (j) => (j.total ? Math.floor(j.got / j.total * 100) + ' % · ' + bsMb(j.got) + ' / ' + bsMb(j.total) + ' MB' : '…');
  // Restzeit erst, wenn das Tempo ein paar Sekunden lang gemessen ist
  function bsLeft(j) {
    const s = (Date.now() - j.t0) / 1000;
    if (!j.total || s < 3 || j.got < 1 << 20) return '';
    const n = Math.ceil((j.total - j.got) / (j.got / s));
    return n >= 90 ? tr('noch etwa') + ' ' + Math.round(n / 60) + ' min' : tr('noch etwa') + ' ' + Math.max(1, n) + ' s';
  }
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
      const pinned = j.pin, t0 = performance.now(); j.asks++;
      let r = null, code = '';
      try { r = await bgMedia(pinned ? j.at : j.url, { a: a, b: b, pin: pinned, noref: j.noref }, signal); } catch (e) { code = (e && e.code) || 'network'; }
      if (signal.aborted) throw bsNo('abgebrochen', 'abort');
      if (r && r.status === 200 && a === 0 && !j.total) { j.way = 'ganze Datei'; return { whole: true }; }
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
      j.again++; j.err = code;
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
  // Karte unten auf der Seite: bleibt stehen, solange gespeichert wird, mit Stand und Abbruch, danach das Ergebnis. Die Hinweise allein
  // verschwinden nach gut zwei Sekunden – daneben meldet Kadri Helper ihren Fehlschlag, und alles sah gescheitert aus.
  // Im Player und in eingebetteten Fenstern (abgeschnitten) bleibt es bei den Hinweisen; nach dem Schließen des Players erscheint sie.
  const bsCardable = () => !IN_FRAME && !!root;
  function bsPaint() {
    const j = bsLast;
    if (!j || !bsCardable()) return;
    if (!bsCard) {
      const c = { box: h('div', { class: 'bsc', role: 'status', 'aria-live': 'polite' }), head: h('b'), line: h('span', { class: 'bsl' }), sub: h('small'), bar: h('i'),
        go: h('button', { type: 'button', class: 'bsb' }), file: h('button', { type: 'button', class: 'bsb' }), x: h('button', { type: 'button', class: 'bsx', 'aria-label': tr('Schließen') }, '✕') };
      c.box.append(h('div', { class: 'bst' }, c.head, c.x), c.line, h('div', { class: 'bsp' }, c.bar), c.sub, h('div', { class: 'bsr' }, c.go, c.file));
      c.file.addEventListener('click', () => { const k = bsLast; if (k) browserFile(k.url); });
      c.go.addEventListener('click', () => { const k = bsLast; if (!k) return; if (k.state === 'run') k.ac.abort(); else if (k.state === 'fail') { if (k.back) { k.hide = true; bsPaint(); k.back(); } else browserStore(k.url, k.o); } });
      c.x.addEventListener('click', () => { if (bsLast) bsLast.hide = true; bsPaint(); });
      bsCard = c;
    }
    const c = bsCard, run = j.state === 'run', done = j.state === 'done', set = (n, t) => { if (n.textContent !== t) n.textContent = t; };
    if (!c.box.isConnected) root.append(c.box);
    if (done && !vp && !document.hidden) { if (!j.seen) j.seen = Date.now(); if (Date.now() - j.seen > 15000) j.hide = true; }
    const on = !vp && !j.hide && j.state !== 'cut';
    c.box.classList.toggle('on', on); c.box.dataset.state = j.state; hostEl.classList.toggle('saving', on);
    set(c.head, tr(run ? 'Video wird im Browser gespeichert' : done ? 'Video gespeichert' : 'Speichern im Browser fehlgeschlagen'));
    set(c.line, run ? bsProgress(j) + (bsLeft(j) ? ' · ' + bsLeft(j) : '') : done ? j.name + ' · ' + bsMb(j.total || j.got) + ' MB' : tr(j.why));
    set(c.sub, tr(run ? (j.o.after ? 'Der Server lässt Kadri Helper nicht zu. Die Fehlermeldung der App kannst du ignorieren. Seite bitte offen lassen.' : 'Seite bitte offen lassen, bis es fertig ist.')
      : done ? 'Zu finden in den Downloads des Browsers (Ordner „Download“).' : 'Es wurde keine Datei gespeichert.'));
    c.bar.style.width = (done ? 100 : j.total ? Math.max(2, j.got / j.total * 100) : 2) + '%';
    c.go.style.display = done ? 'none' : ''; set(c.go, tr(run ? 'Abbrechen' : j.back ? 'Mit Kadri Helper herunterladen' : 'Erneut versuchen'));
    c.file.style.display = done || !bfCan(j.url) ? 'none' : ''; set(c.file, tr('Vom Browser laden lassen'));
    c.x.style.display = run ? 'none' : '';
    if (!run && !on && (j.hide || j.state === 'cut')) { clearInterval(bsTimer); bsTimer = 0; }
  }
  // Seite verlassen, während gespeichert wird: der Browser fragt nach (sonst wäre alles bisher Geladene verloren)
  const bsLeave = (e) => { e.preventDefault(); e.returnValue = ''; };
  // Stand für Diagnose und Erweiterungsmenü – ohne Adresse und ohne Titel
  function bsDiagText() {
    const j = bsLast;
    if (!j) return '-';
    return ({ run: 'läuft', done: 'fertig', fail: 'fehlgeschlagen (' + j.why + ')', cut: 'abgebrochen' })[j.state] + ' · ' + bsProgress(j) + ' · seit Start ' + Math.round(((j.t1 || Date.now()) - j.t0) / 1000) + ' s' +
      ' · Weg ' + j.way + ' · Abrufe ' + j.asks + ' · Wiederholungen ' + j.again + (j.err ? ' (zuletzt ' + j.err + ')' : '') + (j.noref ? ' · ohne Referer' : '') +
      ' · Auslöser ' + (j.o.after ? 'Kadri Helper abgewiesen' : j.o.known ? 'Server bekannt' : 'gewählt');
  }
  // Wo liegt die Datei wirklich? Anonym die ersten Bytes lesen: Es muss eine Videodatei sein. Die Endadresse nach Weiterleitungen wird
  // einmal unmittelbar geprüft – nur wenn sie auch allein und ohne Anmeldung gilt, bekommt sie der Download-Manager oder Kadri Helper.
  // → { at Endadresse, kind, noref ohne Referer }, sonst Fehler mit .bs
  async function bsLocate(u) {
    const ask = async (url, pin) => {
      let r = null;
      for (const noref of [false, true]) {
        try { r = await bgMedia(url, { a: 0, b: 4095, pin: pin, noref: noref }); } catch (e) { throw bsNo(e && e.code === 'timeout' ? 'Zeitüberschreitung' : 'Netzfehler'); }
        if (r.status !== 401 && r.status !== 403) return { r: r, noref: noref };
      }
      return { r: r, noref: true };
    };
    let x = await ask(u, false), at = x.r.url.split('#')[0];
    if (at !== u.split('#')[0] && (x.r.status === 200 || x.r.status === 206)) x = await ask(at, true);
    if (x.r.status !== 200 && x.r.status !== 206) throw bsNo('HTTP ' + x.r.status);
    const kind = bsKind(x.r.bytes);
    if (!kind) throw bsNo('keine Videodatei');
    if (!mediaUrlOk(at) || x.r.url.split('#')[0] !== at) throw bsNo('Adresse nicht zulässig');
    return { at: at, kind: kind, noref: x.noref || pageNoReferrer() };
  }
  // ---------- Vom Browser als Datei laden lassen ----------
  // Statt das Video zu öffnen (wo man es noch einmal selbst herunterladen müsste): Der Browser lädt die Datei gleich mit seinem
  // Download-Manager, die Seite darf danach zu sein. Der Hintergrund setzt dafür kurz „Anhang“ und entfernt die Anmeldung
  // (chrome/background.js fileLoad). Ob der Download bis zum Ende gelingt, sieht nur der Browser – Kadri behauptet nie „gespeichert“.
  let bfLast = null, bfBusy = false;
  const bfHook = () => (typeof KADRI_HOOKS !== 'undefined' && KADRI_HOOKS && typeof KADRI_HOOKS.asFile === 'function' ? KADRI_HOOKS.asFile : null);
  const bfCan = (u) => !!bfHook() && bsCan(u);
  const bfDiagText = () => (bfLast ? bfLast.text + ' · vor ' + Math.round((Date.now() - bfLast.at) / 1000) + ' s' : '-');
  // allowed(): gilt der Tipp noch (Quelle, Ablauf)?  say: Hinweise zeigen   → true, wenn der Browser den Download übernommen hat
  // quiet: den Grund nicht zeigen, es geht auf dem anderen Weg weiter (browserGet)
  async function browserFile(u, allowed, say, quiet) {
    const show = say || toast, note = (t) => { bfLast = { text: t, at: Date.now() }; };
    if (!bfCan(u) || bfBusy) return false;
    bfBusy = true;
    const mark = [bsSite(u) + '|f'];   // gilt, bis der Browser übernommen hat: Lehnt der Server ab, lädt die Seite neu (chrome/background.js fileBack)
    show('Browser-Download wird vorbereitet …');
    const run = bsJob && bsJob.url === u ? bsJob : null;   // läuft das Speichern in der Seite schon: der Browser übernimmt
    try {
      const x = await bsLocate(u);
      if (allowed && !allowed()) throw bsNo('Quelle hat sich geändert');
      if (run) removeEventListener('beforeunload', bsLeave);
      bsNote(mark, true);
      const r = await bfHook()({ url: x.at, name: fileNameFor('x.mp4').replace(/mp4$/, x.kind.ext), noref: x.noref });
      if (!r.ok) throw bsNo('nicht möglich');
      if (!r.taken) throw bsNo('der Browser hat ihn nicht übernommen');
      bsNote(mark, false);
      if (run && bsJob === run) { run.moved = true; run.ac.abort(); bsSettle(run.o.job); }
      note('an den Browser übergeben' + (x.at !== u ? ' (Endadresse)' : '') + (x.noref ? ' · ohne Referer' : ''));
      show('Der Browser lädt die Datei – Stand in seinen Downloads, diese Seite darf zu');
      return true;
    } catch (e) {
      if (run && bsJob === run && !IN_FRAME) addEventListener('beforeunload', bsLeave);
      const why = (e && e.bs) || 'Fehler';
      note('nicht möglich (' + why + ')');
      if (!quiet || (allowed && !allowed())) show(tr('Browser-Download nicht möglich') + ': ' + tr(why));
      return false;
    } finally { bfBusy = false; }
  }
  // Ein Eintrag „Im Browser“, Kadri nimmt den Weg, der klappt: erst der Download-Manager (die Seite darf danach zu sein), sonst lädt Kadri
  // die Datei selbst. Beides ohne Anmeldung und nur nach dem Tipp. Hat der Server den Download-Manager zuletzt abgelehnt: gleich hier.
  const bfRefused = (u) => bsNoted([bsSite(u) + '|f']);
  async function browserGet(u, allowed, o) {
    if (bfBusy) return;
    if (bfCan(u) && !bfRefused(u) && await browserFile(u, allowed, null, bsCan(u))) return;
    if (bsCan(u) && (!allowed || allowed())) browserStore(u, o);
  }
  // Der Server gab dem Download-Manager eine Fehlerseite, der Browser ist zurück auf dieser Seite. u: die Adresse, nur für das
  // Hauptfenster, das sie selbst abgegeben hat – dann geht es hier weiter
  const bfNo = (u) => {
    if (u && bsCan(u)) { browserStore(u, { say: 'Der Browser bekam die Datei nicht – Kadri speichert sie hier, Seite bitte offen lassen' }); return; }
    toast(tr('Browser-Download nicht möglich') + ': ' + tr('Server lehnt ab') + ' – ' + tr('bitte noch einmal „Im Browser“ wählen'));
  };
  if (typeof KADRI_HOOKS !== 'undefined' && KADRI_HOOKS && !IN_FRAME) KADRI_HOOKS.fileNo = bfNo;
  // d: die Datei, die das Video v gerade abspielt. other(): Weg ohne die Kadri-Wege (Userscript), sonst null
  const dlWebItem = (d, v, allowed, other) => {
    if (bsJob && bsJob.url === d) return null;   // läuft schon im Browser: Stand und Abbruch stehen oben (bsItems), die Übernahme in der Karte
    const go = bfCan(d) || bsCan(d) ? () => browserGet(d, allowed) : other;
    return go ? { slot: 'web', label: 'Im Browser herunterladen', sub: 'über den Browser', q: dlSeen(v), allowed: allowed, fn: () => { if (allowed()) go(); } } : null;
  };
  // Kennung des abgewiesenen Helfer-Auftrags, dessen Datei hier ankam: das Erweiterungsmenü führt ihn dann nicht mehr als Fehler
  function bsSettle(id) {
    if (!id || !id.length || bsPrivate() || typeof GM_setValue !== 'function') return;
    const ids = [].concat(id);
    try { const l = GM_getValue('saveJobs', []); GM_setValue('saveJobs', (Array.isArray(l) ? l : []).filter((x) => typeof x === 'string' && ids.indexOf(x) < 0).slice(-20 + ids.length).concat(ids)); } catch (e) {}
  }
  // → '' bei Erfolg, sonst der Grund. o: { say Anfangshinweis, on(text) Stand für den Helfer-Eintrag der Diagnose, after nach Abweisung, known Server bekannt }
  async function browserStore(u, o) {
    o = o || {};
    if (!bsCan(u)) return 'nicht möglich';
    if (bsJob) { toast(bsJob.url === u ? 'Wird schon im Browser gespeichert' : 'Es wird schon ein Video im Browser gespeichert'); if (o.on) o.on('nicht gestartet (anderes Speichern läuft)'); return 'läuft schon'; }
    let said = 0;
    const j = bsJob = bsLast = { url: u, o: o, state: 'run', why: '', name: '', way: 'Stücke', asks: 0, again: 0, err: '', t0: Date.now(), t1: 0, seen: 0, hide: false, back: null,
      at: '', pin: false, noref: false, renew: 0, total: 0, got: 0, last: Date.now(), size: BSTORE.first, tag: '', ac: new AbortController(),
      note: () => {
        const p = j.total ? Math.floor(j.got / j.total * 10) : 0;
        if (o.on) o.on('läuft ' + (j.total ? Math.floor(j.got / j.total * 100) : 0) + ' %');
        if (p > said && p < 10) { said = p; if (vp || !bsCardable()) toast(tr('Wird im Browser gespeichert') + ' … ' + p * 10 + ' %'); }
      } };
    ui();
    if (vp || !bsCardable()) toast(o.say || 'Wird im Browser gespeichert – diese Seite bitte offen lassen');
    else if (toastEl) toastEl.classList.remove('on');   // („Kadri Helper lädt …“ gilt nicht mehr)
    if (o.on) o.on('läuft');
    clearInterval(bsTimer); bsTimer = setInterval(bsPaint, 400); bsPaint();
    if (!IN_FRAME) addEventListener('beforeunload', bsLeave);
    const title = fileNameFor('x.mp4').replace(/\.mp4$/, '');   // Name vom Zeitpunkt des Tipps
    try {
      const x = await bsRun(j);
      if (j.ac.signal.aborted) throw bsNo('abgebrochen', 'abort');
      j.name = title + '.' + x.kind.ext; j.got = j.total = x.blob.size; j.state = 'done';
      bsHand(x.blob, j.name);
      bsSettle(o.job);
      if (o.on) o.on('fertig (' + Math.round(x.blob.size / 1e5) / 10 + ' MB)');
    } catch (e) {
      j.why = (e && e.bs) || 'Fehler'; j.state = j.why === 'abgebrochen' ? 'cut' : 'fail';
      j.ac.abort();
      if (e && (e.code === 'http' || e.code === 'format')) { bsRemember(u, false); j.back = o.back || null; }   // auch hier nicht zu haben: wieder Kadri Helper (Knopf der Karte)
      if (o.on) o.on(j.moved ? 'an den Browser-Download übergeben' : j.state === 'cut' ? j.why : 'fehlgeschlagen (' + j.why + ')');
    } finally { j.t1 = Date.now(); if (bsJob === j) bsJob = null; removeEventListener('beforeunload', bsLeave); }
    if (!j.moved && (vp || !bsCardable() || j.state === 'cut')) toast(j.state === 'done' ? 'Gespeichert in den Downloads des Browsers' : j.state === 'cut' ? 'Speichern abgebrochen' : tr('Speichern im Browser fehlgeschlagen') + ': ' + tr(j.why));
    bsPaint();
    return j.why;
  }
  // Einträge für beide Download-Menüs: laufendes Speichern mit Stand und Abbruch
  function bsItems() {
    const j = bsJob;
    return j ? [{ label: 'Wird im Browser gespeichert', sub: bsProgress(j), info: true },
      { slot: 'stop', label: 'Speichern abbrechen', sub: 'die Teile werden verworfen', fn: () => { if (bsJob === j) j.ac.abort(); } }] : [];
  }
  // Kadri Helper vom Server abgewiesen, der Browser bekommt die Datei ohne Anmeldung (src/080 hdlDiagProbe): hier weitermachen
  function bsAfterHelper(u, on, id) {
    if (!bsCan(u)) return false;
    bsRemember(u, true); bsEndRemember(u, false);
    browserStore(u, { on: on, after: true, job: id || '', say: 'Dieser Server lässt Kadri Helper nicht zu – Kadri speichert im Browser weiter, Seite bitte offen lassen' });
    return true;
  }
  // Schon bekannt, dass dieser Server Kadri Helper abweist: gleich im Browser
  function bsInstead(u, back) {
    if (!bsKnown(u)) return false;
    browserGet(u, null, { known: true, back: back, say: 'Dieser Server lässt Kadri Helper nicht zu – Kadri speichert im Browser, Seite bitte offen lassen' });
    return true;
  }
  // Erweiterungsmenü (chrome/popup.js über prelude.js): Stand dieser Seite, Abbrechen
  if (typeof KADRI_HOOKS !== 'undefined' && KADRI_HOOKS && !IN_FRAME) KADRI_HOOKS.saveState = (op) => {
    if (op === 'cancel' && bsJob) bsJob.ac.abort();
    const j = bsLast;
    return { job: j && (j.state === 'run' || j.state === 'done') ? j.o.job || '' : '', save: j ? { state: j.state, name: j.name || pageTitle() || '', why: j.why, pct: j.total ? Math.floor(j.got / j.total * 100) : 0, got: j.got, total: j.total, end: j.t1 } : null };
  };
