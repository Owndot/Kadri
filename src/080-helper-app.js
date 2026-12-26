  // ---------- Helfer-App: echte Helligkeit und Lautstärke des Handys ----------
  // Nur noch über den gekoppelten, verschlüsselten Kanal (127.0.0.1:47899, SPAKE2 + Noise KK). Den hat nur die
  // Erweiterung Kadri für Chrome/Vivaldi: ihr Hintergrund führt die Steuerbefehle aus (KADRI_HELPER, nur Pfad, keine
  // Daten). Userscript und Firefox haben ihn noch nicht – dort sendet helper() nichts und meldet „kein Helfer“, der
  // Player läuft wie ohne App. Bewusst kein Rückfall auf den alten Klartext-Port.
  async function helper(path) {
    if (CONFIG.systemHelper === false || typeof KADRI_HELPER !== 'function') return null;
    try { return await KADRI_HELPER(String(path)); } catch (e) { return null; }
  }
  // Direkte MP4-Downloads über denselben Kanal (nur Kadri für Chrome/Vivaldi, KADRI_DOWNLOAD): der Helfer lädt die Datei
  // selbst, ohne Cookies oder Sitzung des Browsers. Sonst (Userscript, Firefox, Helfer aus) gibt es diesen Weg nicht.
  async function helperDl(op, args) {
    if (CONFIG.systemHelper === false || typeof KADRI_DOWNLOAD !== 'function') return null;
    let r = null;
    try { r = await KADRI_DOWNLOAD(op, args || {}); } catch (e) { return null; }
    if (op === 'caps') { try { hdlCapsNote(r); } catch (e) {} }   // nur für die Diagnose; Antwort unverändert
    // Auftrag mit der Endadresse (hdlSecond): unter der Adresse des Videos wiederfinden
    if (op === 'find' && r && r.ok && !r.value && hdlEnds.has(args.url)) { try { r = await KADRI_DOWNLOAD(op, { url: hdlEnds.get(args.url) }); } catch (e) {} }
    return r;
  }
  // MP4 über die Helfer-App starten. Weiß Kadri schon, dass dieser Server die App nur an der Startadresse abweist, bekommt sie gleich
  // die Endadresse (anonym ermittelt, siehe hdlSecond). Gelingt das Ermitteln nicht, bleibt es beim normalen Weg.
  const hdlEnds = new Map();   // Adresse des Videos → zuletzt übergebene Endadresse (nur Arbeitsspeicher, höchstens 16)
  const hdlEndNote = (u, at) => { hdlEnds.delete(u); hdlEnds.set(u, at); if (hdlEnds.size > 16) hdlEnds.delete(hdlEnds.keys().next().value); };
  async function hdlStartMp4(u, name) {
    let at = u;
    if (typeof bsEndKnown === 'function' && bsEndKnown(u)) {
      try { const x = await bsLocate(u); if (x.kind.ext === 'mp4') at = x.at; } catch (e) {}
      if (at !== u) hdlEndNote(u, at);
    }
    const r = await helperDl('start', { url: at, name: name });
    if (r && typeof r === 'object') r.name = name;
    return r;
  }
  // S3g: zuletzt gemeldete Fähigkeiten des Helfers (nur Wahrheitswerte, fester Fehlercode und Zeit) – damit die Diagnose
  // den tatsächlichen Stand zeigt statt einer Annahme. Ändert keine Entscheidung (Menüs fragen weiter selbst nach).
  let hdlCapsSeen = null;
  function hdlCapsNote(r) {
    const v = r && r.ok && r.value;
    hdlCapsSeen = { at: Date.now(), reachable: !!(v && v.reachable), supported: !!(v && v.supported), hls: !!(v && v.supported && v.hls),
      dash: !!(v && v.supported && v.dash), dashAlt: !!(v && v.supported && v.dash && v.dashAlt), dashUrlq: !!(v && v.supported && v.dash && v.dashUrlq), dashWebm: !!(v && v.supported && v.dash && v.dashWebm), dashMpd: !!(v && v.supported && v.dash && v.dashMpd), forms: v && v.supported && Number(v.forms) || 0, error: hdlDiagCode((v && v.error) || (r && r.error && r.error.kind)) };
  }
  // ---------- Diagnose der Helfer-Downloads (Seitenleben, NICHT an den Player gebunden; nie eine Adresse) ----------
  // Je gestartetem oder gefundenem Auftrag: Herkunft/Bindung/Art der Quelle (aus der Registry, ohne Adresse), Alter beim
  // Start, Zustand, Grundcode, Zeit bis zum Fehler und – einmal bei einem HTTP-Fehler – ein Vergleichsabruf aus dem
  // Browser OHNE Cookies und OHNE Referer (1 Byte, Kadris Hintergrund mit Netzschutz). Bleibt nach dem Schließen oder
  // Neuöffnen des Players erhalten; nach dem Schließen fragt die Seite den Stand weiter ab (höchstens 15 min, nur sichtbar).
  // Die Adresse liegt nur im Arbeitsspeicher, bis der Vergleich gelaufen oder der Auftrag beendet ist.
  const hdlDiags = [];   // jüngste zuerst, höchstens 4
  let hdlDiagChanged = null;   // (der offene Player zeigt den Stand am Download-Knopf, für Tests)
  const hdlDiagUrl = new WeakMap();
  const hdlDiagLocal = new WeakMap();   // Blick auf die eigene Wiedergabe derselben Adresse (nur Zahlen, einmal nach dem Fehler)
  const HDL_TERMINAL = ['done', 'failed', 'cancelled'];
  // Beide Menüs verwenden nur aktuell am Original belegte MP4-Dateien.
  // Eine frühere Beobachtung allein bleibt auch nach einer DOM-Änderung im Register.
  // Live-Alternativen bleiben ausdrücklich „laut Seite“ und werden nicht vorab abgerufen.
  // Facebook/Instagram spielen meist über einen Datenstrom; dann steht am Element nur „blob:“. Dort gilt die Datei mit
  // derselben Video-Kennung wie die laufenden Stücke (assetFiles, src/060) – jedes Mal neu geprüft, nie bloße Nähe.
  function hdlElementOptions(v, ctx, snapshot) {
    const ids = new Set();
    function include(u) {
      if (mediaUrlOk(u) && mediaRoleHint(u) === 'unknown' && !['dash', 'hls'].includes(mediaTypeOf(u)))
        ids.add(mediaRegistry.idOf(ctx, u));
    }
    if (!v.srcObject && !v.error && v.readyState >= 2 && v.videoWidth && v.videoHeight) {
      include(v.currentSrc);
      Array.from(v.querySelectorAll('source[src]')).slice(0, 16).forEach((child) => {
        if (child.parentElement === v && /^video\/mp4(?:\s*;|$)/i.test(child.type.trim())) include(child.src);
      });
    }
    if (META) assetFiles(v).forEach((x) => include(x.u));
    return selectDownloads(snapshot, { supported: true }).filter((o) => o.state !== 'attemptable' || ids.has(o.sourceId));
  }
  // Gemeinsame Quellenangaben für Webseitenknopf und Player. Alter = erste Beobachtung, NICHT Token-Gültigkeit.
  function hdlSourceInfo(o, play) {
    let e = null;
    try { e = mediaRegistry.snapshot(o.ctx).find((x) => x.sourceId === o.sourceId) || null; } catch (x) {}
    const first = e && e.provenance && e.provenance[0];
    return { at: Date.now(), identity: o.identity || '?', qstate: e && e.quality ? e.quality.status : '?', play: play || null,
      origin: e ? e.provenance.map((p) => p.kind + '/' + p.origin).join('+') : '?',
      binding: e && e.association ? e.association.state + ':' + e.association.evidence.join(',') : '?',
      kind: e ? e.kind : '?', role: e ? e.role : '?',
      height: e && e.quality && e.quality.status !== 'unknown' && e.quality.value ? e.quality.value.height || 0 : 0,
      ageSec: first && first.observedAt ? Math.max(0, Math.round((Date.now() - first.observedAt) / 1000)) : -1,
      loaded: !!(e && e.browser === 'loaded'), current: !!(e && e.revision === o.revision) };
  }
  const hdlDiagCode = (s) => typeof s === 'string' && /^[a-z0-9_-]{1,40}$/.test(s) ? s : '';
  // Beleg einer Auswahl in festen Worten (Download-Menüs): gesehene Wiedergabe, tatsächlich geladener Stream oder nur
  // von der Seite/dem Adapter behauptet.
  const hdlEvidenceText = (x) => (x && x.identity === 'played' ? 'diese Wiedergabe' : x && x.identity === 'asset' ? 'gleiche Video-Kennung wie die Wiedergabe'
    : x && x.loaded ? 'läuft gerade (Stücke geladen)' : 'laut Seite, Länge/Inhalt ungeprüft');
  // ---------- Aufteilung beider Download-Menüs ----------
  // Oben steht nur, was man fast immer will: die laufende Datei (bzw. der belegte Stream) und ein Weg über den Browser. Alles
  // andere trägt more: true und liegt hinter „Weitere Möglichkeiten …“ (dlTidy), je Datei mit Qualität oder Nummer im Titel.
  // Höhe aus dem Dateinamen (nur Anzeige, nie Beleg oder Reihenfolge): „720.mp4“, „film_720p.mp4“; bei mehreren Angaben keine
  function dlNameRes(u) {
    let s = '';
    try { s = decodeURIComponent(new URL(u).pathname.split('/').pop()).replace(/\.[a-z0-9]{2,4}$/i, ''); } catch (e) { return 0; }
    const all = new Set();
    s.replace(/(?:^|[^0-9])(2160|1440|1080|720|576|540|480|360|240|144)p(?![a-z0-9])/gi, (m, n) => { all.add(n); return m; });
    if (!all.size) { const m = /(?:^|[_.\-])(2160|1440|1080|720|576|540|480|360|240|144)$/.exec(s); if (m) all.add(m[1]); }
    return all.size === 1 ? Number([...all][0]) : 0;
  }
  // Eintrag einer MP4-Datei. n: Platz in der Liste (1 = zuerst genannte), top: steht oben, start(x, app) startet
  function dlMp4Item(x, n, top, start) {
    const r = mediaRegistry.resolveSelection(x.ctx, x.sourceId, x.revision), u = r.ok ? r.url : '';
    const kind = x.typeChecked === false ? tr('Video (Typ prüft die Helfer-App)') : 'MP4', named = x.height ? 0 : dlNameRes(u), q = x.height || named;
    const known = !!u && typeof bsKnown === 'function' && bsKnown(u);
    const which = top ? '' : ' · ' + (q ? q + 'p' : tr('andere Datei') + ' ' + n);
    if (known) return bsKnownItems((app) => start(x, app)).map((it, i) => Object.assign(it, { label: tr(it.label) + which, file: !top }, top && !i ? {} : { more: true }));
    if (top) return { label: 'Mit Helper herunterladen', sub: kind + (q ? ' · ' + q + 'p' : '') + (named ? ' (' + tr('laut Dateiname') + ')' : '') + ' · ' +
      tr('direkt in die Helfer-App · kein neuer Tab') + ' · ' + tr(hdlEvidenceText(x)), fn: () => start(x) };
    return { label: tr('Mit Helper herunterladen') + which, sub: kind + (named ? ' · ' + tr('Qualität laut Dateiname') : '') + ' · ' + tr(hdlEvidenceText(x)), more: true, file: true, fn: () => start(x) };
  }
  // Angebote ordnen: tatsächlich Geladenes zuerst, sonst bisherige Reihenfolge (stabil). Oben bleibt je Art (MP4, HLS, DASH) das
  // erste, sofern es läuft oder überhaupt nichts als laufend belegt ist. list: [{ kind, loaded, item(top) }]
  function dlOffers(list) {
    const any = list.some((e) => e.loaded), seen = new Set(), out = [], names = {};
    list.sort((a, b) => Number(!!b.loaded) - Number(!!a.loaded)).forEach((e) => {
      const top = !seen.has(e.kind) && (!!e.loaded || !any);
      seen.add(e.kind);
      [].concat(e.item(top)).forEach((it) => out.push(top || it.more ? it : Object.assign(it, { more: true, file: true })));
    });
    // gleicher Titel (zwei Dateien mit derselben Qualität, zwei Streams): durchzählen, damit man sie auseinanderhält
    out.forEach((it) => { const n = names[it.label] = (names[it.label] || 0) + 1; if (n > 1) it.label = tr(it.label) + ' (' + n + ')'; });
    return out;
  }
  // Reihenfolge fürs Anzeigen: oben, dann der Rest. rest = 0: nichts einklappen (nur ein Eintrag übrig oder oben nichts zum Antippen)
  function dlTidy(items) {
    const top = items.filter((it) => !it.more), rest = items.filter((it) => it.more);
    return rest.length > 1 && top.some((it) => !it.info && !it.stay) ? { items: top.concat(rest), top: top.length, rest: rest.length } : { items: items, top: items.length, rest: 0 };
  }
  const DL_MORE = { label: 'Weitere Möglichkeiten …', sub: (rest) => (rest.some((it) => it.file) ? 'andere Dateien, öffnen, teilen' : 'andere Wege, öffnen, teilen') };

  // Fehler vor einer Auftragskennung (z. B. hlsplan): ebenfalls behalten, ohne künstlichen Downloadauftrag.
  // url (optional, nur hlsplan): die gewählte Liste – nur für den Browser-Vergleich, wenn der Helfer genau sie als
  // Fehlerstelle meldet; sie verlässt die Seite nicht und wird nach dem Vergleich vergessen.
  // Woher das Manifest für die Planung kam (channel-downloads.js, feste Codes)
  const HDL_VIA = { eigen: 'App hat es selbst geladen', text: 'von Kadri mitgegeben', 'eigen-text': 'App hatte ein anderes, dann von Kadri mitgegeben', 'eigen-ohne': 'App hat es selbst geladen, Text nicht mitgegeben (zu groß)', 'eigen-alt': 'App hat es selbst geladen, sie nimmt noch keinen Text an' };
  const hdlVia = (r) => { const v = r && (r.ok ? r.value : r.error), k = v && v.via; return typeof k === 'string' && Object.prototype.hasOwnProperty.call(HDL_VIA, k) ? k : ''; };
  const hdlViaText = (r) => (hdlVia(r) ? ' manifest=' + hdlVia(r) : '');
  function hdlDiagFailure(info, r, url) {
    const d = Object.assign({ at: Date.now(), state: 'rejected', failAfter: 0 }, info,
      { reason: hdlDiagCode(r && r.error && (r.error.reason || r.error.kind)) || 'unreachable' });
    const diag = r && r.error && r.error.diag;
    // Validate again at the page boundary. Old helpers have no diag; retain their unknown phase.
    if (d.stage === 'hlsplan' && diag && diag.v === 1 &&
        ['source_fetch', 'source_parse', 'source_options', 'video_fetch', 'video_parse', 'audio_fetch', 'audio_parse', 'plan_build'].indexOf(diag.phase) >= 0 &&
        Number.isSafeInteger(diag.playlists) && diag.playlists >= 0 && diag.playlists <= 3) {
      d.planPhase = diag.phase; d.playlists = diag.playlists;
    }
    if (d.stage === 'dashplan') d.via = hdlVia(r);
    // Planungsschritt des Helfers bei DASH (feste Liste): woran die Planung scheiterte
    if (d.stage === 'dashplan' && diag && diag.v === 1 && ['mpd_fetch', 'mpd_given', 'mpd_parse', 'fingerprint', 'profile', 'options', 'network'].indexOf(diag.phase) >= 0) d.dashPhase = diag.phase;
    d.failAfter = Math.max(0, Math.round((Date.now() - d.at) / 1000));
    hdlDiags.unshift(d);
    while (hdlDiags.length > 4) hdlDiags.pop();
    // Nur wenn die fehlgeschlagene Ressource feststeht: die gewählte Liste selbst (Planungsschritt source_fetch, 0 Listen)
    if (url && d.stage === 'hlsplan' && d.planPhase === 'source_fetch' && d.playlists === 0 && /^http_\d{3}$/.test(d.reason)) {
      hdlDiagUrl.set(d, url);
      hdlDiagProbe(d);
    }
    if (typeof hdlDiagChanged === 'function') { try { hdlDiagChanged(); } catch (e) {} }
    return d;
  }
  function hdlDiagFor(id) { return hdlDiags.find((d) => d.id === id) || null; }
  function hdlDiagNew(info, url, job, local) {
    if (!job || !job.id) return null;
    let d = hdlDiagFor(job.id);
    if (!d) {
      d = Object.assign({ id: job.id, at: Date.now(), state: '', reason: '', failAfter: 0, probe: '' }, info);
      hdlDiags.unshift(d);
      while (hdlDiags.length > 4) hdlDiags.pop();
      if (url) hdlDiagUrl.set(d, url);
      if (typeof local === 'function') hdlDiagLocal.set(d, local);
      hdlDiagWatch(d);
    }
    // S3g: DASH-Aufträge als eigener Typ (vorher 'hls', weil sie als Stream starten) – Helfer meldet kind "dash"
    d.type = job.kind === 'dash' || info.dash ? 'dash' : job.kind === 'hls' || info.stream ? 'hls' : 'mp4';
    hdlDiagUpdate(job);
    return d;
  }
  function hdlDiagUpdate(job) {
    const d = job && hdlDiagFor(job.id);
    if (!d || HDL_TERMINAL.indexOf(d.state) >= 0) return;
    const previous = d.state + ':' + d.reason;
    d.state = ['starting', 'unconfirmed', 'running', 'cancelling', 'interrupted', 'done', 'failed', 'cancelled'].indexOf(job.state) >= 0 ? job.state : 'unknown';
    d.reason = hdlDiagCode(job.reason);
    d.tries = typeof job.tries === 'string' && /^\d{1,3}(,\d{1,3}){1,5}$/.test(job.tries) ? job.tries : d.tries || '';   // Antworten je Form (Helfer-App nach 403)
    d.check = hdlDiagCode(job.check);
    d.phase = ['fetch', 'mux', 'verify', 'save'].indexOf(job.phase) >= 0 ? job.phase : '';
    if (d.type === 'hls' || d.type === 'dash') {
      d.done = Number.isSafeInteger(job.done) && job.done >= 0 ? job.done : 0;
      d.of = Number.isSafeInteger(job.of) && job.of >= 0 ? job.of : 0;
      if (d.type === 'hls') d.loc = hdlLocValid(job.loc) || d.loc || null;   // erster gemeldeter Fehlerort bleibt für die Diagnose
    }
    if ((d.state === 'failed' || d.state === 'interrupted') && previous !== d.state + ':' + d.reason) {
      d.failAfter = Math.round((Date.now() - d.at) / 1000);
      if (/^(range_)?http_\d{3}$/.test(d.reason)) { if (!hdlSecondRefused(d)) hdlDiagProbe(d); }
      hdlDiagAfter(d);
    }
    hdlSecondNews(d, job);
    if (HDL_TERMINAL.indexOf(d.state) >= 0 && d.probe !== 'läuft') hdlDiagUrl.delete(d);
    if (typeof hdlDiagChanged === 'function') { try { hdlDiagChanged(); } catch (e) {} }
  }
  // Browser-Vergleich nach einem HTTP-Fehler des Helfers: genau die Adresse, an der der Helfer scheiterte, in drei
  // vergleichbaren Varianten nacheinander. Je eine normale GET-Anfrage (kein Range), abgebrochen bei den Antwort-
  // Kopfzeilen (kein Inhalt; zusätzlich höchstens 256 KiB und 15 s). Alles über Kadris Hintergrund mit dessen Netzschutz
  // (keine privaten Ziele, Weiterleitungen dorthin gesperrt); den Browser-User-Agent setzt der Browser dort immer.
  //   A ohne Cookies und Referer
  //   B mit zulässigem Referer (mediaReferrer: dieselbe Herkunft voll, sonst nur die Herkunft der Seite), ohne Cookies
  //   C wie B plus Browsersitzung – nur wo die bestehende Regel Cookies erlaubt (gleiche Basisdomain wie die Seite)
  //     UND erst nach ausdrücklicher Bestätigung (nativer Dialog der Erweiterung, isolierte Welt: die Seite kann ihn weder
  //     auslösen noch beantworten); ohne Bestätigung, bei Ablehnung oder bei Seite im Hintergrund nicht durchgeführt.
  //     Gelingt schon A oder B, wird gar nicht gefragt
  // Ergebnis ausschließlich Statuscodes bzw. feste Codes – nie Adresse, Kopfzeilen, Cookies oder Antwortinhalt; nichts
  // davon wird gespeichert oder protokolliert.
  // HLS: nur, wenn der Helfer die gewählte Liste selbst als Fehlerstelle meldet (hdlDiagFailure); sonst ist die fehlerhafte
  // Ressource unbekannt und die Hauptliste wäre KEIN Vergleich.
  const HDL_PROBE_MAX = 262144, HDL_LIST_MAX = 2097152;
  // Fehlerort aus dem Helfer (über Kadris Hintergrund): nur bekannte Codes und begrenzte Positionsnummern
  const HDL_LOC_TEXT = { master: 'Hauptliste', video_list: 'Video-Medienliste', audio_list: 'Audio-Medienliste', video_init: 'Video-Init',
    audio_init: 'Audio-Init', video_segment: 'Video-Segment', audio_segment: 'Audio-Segment' };
  function hdlLocValid(l) {
    if (!l || typeof l !== 'object' || !Object.prototype.hasOwnProperty.call(HDL_LOC_TEXT, l.at)) return null;
    if (![l.index, l.variant, l.audio].every((n) => Number.isSafeInteger(n) && n >= -1 && n <= 100000)) return null;
    return { at: l.at, index: l.index, variant: l.variant, audio: l.audio };
  }
  const hdlLocText = (l) => HDL_LOC_TEXT[l.at] + (/_segment$/.test(l.at) && l.index >= 0 ? ' ' + (l.index + 1) : '') +
    (l.at !== 'master' && l.variant >= 0 && !/^audio/.test(l.at) ? ' (Variante ' + (l.variant + 1) + ')' : '') +
    (/^audio/.test(l.at) && l.audio >= 0 ? ' (Audiospur ' + (l.audio + 1) + ')' : '');
  // HLS-Liste wie der Helfer lesen (Reihenfolge: Varianten EXT-X-STREAM-INF, Audiospuren EXT-X-MEDIA TYPE=AUDIO,
  // Init EXT-X-MAP, Segmente) und relativ zur Adresse nach Weiterleitungen auflösen. Nur Adressen, keine Bewertung.
  function hdlParseList(text, base) {
    const ls = String(text).replace(/^\uFEFF/, '').split(/\r?\n/).map((l) => l.trim()).filter((l) => l);
    if (ls[0] !== '#EXTM3U') return null;
    const abs = (r) => { try { return new URL(r, base).href; } catch (e) { return null; } };
    const out = { variants: [], audio: [], segs: [], map: null };
    let pend = false, inf = false;
    for (const l of ls.slice(1)) {
      if (l[0] !== '#') { if (pend) { out.variants.push(abs(l)); pend = false; } else if (inf) { out.segs.push(abs(l)); inf = false; } continue; }
      const a = l.slice(l.indexOf(':') + 1);
      if (l.startsWith('#EXT-X-STREAM-INF:')) pend = true;
      else if (l.startsWith('#EXT-X-MEDIA:') && /(?:^|,)TYPE=AUDIO(?:,|$)/.test(a)) { const m = /(?:^|,)URI="([^"]*)"/.exec(a); out.audio.push(m ? abs(m[1]) : null); }
      else if (l.startsWith('#EXT-X-MAP:')) { const m = /(?:^|,)URI="([^"]*)"/.exec(a); out.map = m ? abs(m[1]) : null; }
      else if (l.startsWith('#EXTINF:')) inf = true;
    }
    return out;
  }
  // H1-Vertragsabschluss: stabile Fehlerart der Brücke (prelude.js r.kadriError, gesetzt im Hintergrund) statt Textraten.
  // Argument: Antwortobjekt der Brücke (onerror) oder – für ältere Aufrufer – nur der Fehlertext.
  //   'session'    Sitzungsauftrag vor dem Abruf abgelehnt      'guard'   Netzschutz, vor dem Abruf
  //   'protection' Schutzregeln fehlen/unbestätigt/nicht zurückgesetzt oder Ausgang unbekannt (Verbindung getrennt)
  //   'boundary'   Weiterleitung/Endadresse gesperrt (bei Sitzung: Netzfehler oder Sperrgrenze, nicht unterscheidbar)
  //   'network', 'timeout', 'aborted'
  function kadriErrKind(r) {
    const k = r && typeof r === 'object' && typeof r.kadriError === 'string' ? r.kadriError : '';
    if (k) return k;
    const t = String((r && typeof r === 'object' ? r.error : r) || '');
    if (/Schutzregeln|Freigabe fehlt|Referrer protection|^getrennt$|^keine Verbindung$|^senden$/.test(t)) return 'protection';
    if (/^nicht erlaubt: (Sitzungs|Ziel außerhalb|Zugangsdaten|keine Sitzung|Dokument unbekannt|Zweck ohne)/.test(t)) return 'session';
    if (/^nicht erlaubt: Weiterleitung/.test(t)) return 'boundary';
    if (/^nicht erlaubt/.test(t)) return 'guard';
    if (/Weiterleitung/.test(t)) return 'boundary';
    return 'network';
  }
  const kadriErrText = (r) => String((r && typeof r === 'object' ? r.error : r) || '');
  // Ein Sitzungsauftrag (Abruf „mit Browsersitzung“ an die eigene Seite) läuft mit Sitzung oder wird vor dem ersten Abruf
  // abgelehnt – nie still ohne Anmeldung. → verständlicher Grund für die Oberfläche, sonst ''. Nie mit Adresse.
  function sessionRefusalText(r) {
    if (kadriErrKind(r) !== 'session') return '';
    const t = kadriErrText(r);
    if (/Sitzungsgrenze nicht darstellbar/.test(t)) return 'nicht zulässig (Anmeldegrenze dieser Seite nicht darstellbar – kein Abruf)';
    if (/außerhalb der Sitzungsgrenze|Zugangsdaten in der Adresse/.test(t)) return 'nicht zulässig (Ziel außerhalb der Anmeldegrenze – kein Abruf)';
    if (/Sitzungswunsch unklar|Zweck ohne Sitzungsvertrag/.test(t)) return 'nicht zulässig (Anmeldewunsch unklar – kein Abruf)';
    return 'nicht zulässig (in diesem Kontext – kein Abruf)';
  }
  // Schutzfehler (Fehlerart 'protection') → wahrheitsgemäßer Text, sonst ''. Ein Schutzfehler bricht sicher ab: kein
  // Ersatzabruf (weder anonym noch über die Seite).
  function protectionErrText(r) {
    if (kadriErrKind(r) !== 'protection') return '';
    if (/Schutzregeln konnten nicht zurückgesetzt werden/.test(kadriErrText(r))) return 'Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)';
    return 'abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)';
  }
  // H1-NOGO N-H1-8: Fehlertext wahrheitsgemäß nach der Fehlerart des Hintergrunds (nie mit Adresse). Eine Sitzung, die in
  // diesem Kontext nicht zulässig ist (Rahmen, fremde Site, Absenderangaben unvollständig), ist kein Netzschutz.
  function hdlDiagErr(r) {
    const k = kadriErrKind(r);
    if (k === 'session') return sessionRefusalText(r);
    if (k === 'protection') return protectionErrText(r);
    if (k === 'guard') return 'gesperrt (Netzschutz)';
    if (k === 'boundary') return 'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt';
    if (k === 'timeout') return 'Zeitüberschreitung';
    if (k === 'aborted') return 'abgebrochen';
    return 'Netzwerkfehler';
  }
  // Liste begrenzt (2 MiB, 15 s) über Kadris Hintergrund laden – Ergebnis nur intern: Text und Adresse nach Weiterleitungen
  function hdlDiagGetList(x, u, headers, anonymous) {
    return new Promise((resolve) => {
      let req = null, fin = false;
      const end = (v) => { if (fin) return; fin = true; try { if (req) req.abort(); } catch (e) {} resolve(v); };
      try {
        req = x({ method: 'GET', url: u, headers: headers, anonymous: anonymous, kadriPurpose: 'diagnose', timeout: 15000, responseType: 'arraybuffer',
          onprogress: (e) => { if (e && e.loaded > HDL_LIST_MAX) end({ err: 'abgebrochen (Größe)' }); },
          onload: (r) => {
            if (!r || r.status !== 200) { end({ err: 'HTTP ' + ((r && r.status) || '?') }); return; }
            let t = '';
            try { t = new TextDecoder('utf-8').decode(new Uint8Array(r.response)); } catch (e) { end({ err: 'nicht lesbar' }); return; }
            end({ text: t, url: (r && r.finalUrl) || u });
          },
          onerror: (r) => end({ err: hdlDiagErr(r) }),
          ontimeout: () => end({ err: 'Zeitüberschreitung' }) });
      } catch (e) { end({ err: 'nicht möglich' }); }
    });
  }
  // Die vom Helfer gemeldete Ressource aus der Hauptliste nachbilden (gleiche Anfrageart wie der anschließende Vergleich)
  async function hdlDiagResolve(x, master, loc, hdr, anonymous) {
    if (loc.at === 'master') return { url: master };
    const m = await hdlDiagGetList(x, master, hdr(master), anonymous);
    if (m.err) return { err: 'Hauptliste ' + m.err };
    const pm = hdlParseList(m.text, m.url);
    if (!pm) return { err: 'nicht nachbildbar' };
    let ml = m, pl = pm;
    if (pm.variants.length) {
      const list = /^audio/.test(loc.at) ? pm.audio[loc.audio] : pm.variants[loc.variant];
      if (!list) return { err: 'nicht nachbildbar' };
      if (/_list$/.test(loc.at)) return { url: list };
      ml = await hdlDiagGetList(x, list, hdr(list), anonymous);
      if (ml.err) return { err: 'Medienliste ' + ml.err };
      pl = hdlParseList(ml.text, ml.url);
      if (!pl) return { err: 'nicht nachbildbar' };
    } else if (/^audio/.test(loc.at) || /_list$/.test(loc.at)) return { err: 'nicht nachbildbar' };
    const res = /_init$/.test(loc.at) ? pl.map : pl.segs[loc.index];
    return res ? { url: res } : { err: 'nicht nachbildbar' };
  }
  function hdlDiagProbeOne(x, u, headers, anonymous) {
    return new Promise((resolve) => {
      let req = null, fin = false;
      const end = (v) => { if (fin) return; fin = true; try { if (req) req.abort(); } catch (e) {} resolve(v); };
      try {
        req = x({ method: 'GET', url: u, headers: headers, anonymous: anonymous, kadriPurpose: 'diagnose', timeout: 15000, responseType: 'arraybuffer',
          onreadystatechange: (r) => { if (r && r.readyState >= 2 && r.status) end('HTTP ' + r.status); },
          onprogress: (e) => { if (e && e.loaded > HDL_PROBE_MAX) end('abgebrochen (Größe)'); },
          onload: (r) => end('HTTP ' + ((r && r.status) || '?')),
          onerror: (r) => end(hdlDiagErr(r)),
          ontimeout: () => end('Zeitüberschreitung') });
      } catch (e) { end('nicht möglich'); }
    });
  }
  // Ausdrückliche Zustimmung für Variante C (Browsersitzung): nur sichtbare Seite, fester Text ohne Adresse.
  function hdlDiagConfirmSession() {
    try {
      if (document.hidden || typeof confirm !== 'function') return false;
      return confirm('Kadri-Diagnose: Der Download ist mit einem HTTP-Fehler fehlgeschlagen.\n\n' +
        'Dieselbe Adresse zusätzlich MIT der Browsersitzung dieser Seite (Cookies) abrufen? Angezeigt wird nur der ' +
        'Statuscode; Cookies und Inhalte werden weder angezeigt noch gespeichert.') === true;
    } catch (e) { return false; }
  }
  function hdlDiagProbe(d) {
    const u = hdlDiagUrl.get(d), x = gmXhr();
    if (d.probe) return;
    // S3g: DASH-Auftrag: die fehlerhafte Ressource ist unbekannt (das MPD wäre KEIN Vergleich) – wie bisher kein Abruf
    if (d.type === 'dash') { d.probe = 'nicht durchgeführt (DASH-Ressource unbekannt)'; return; }
    // HLS-Auftrag: nur mit gemeldetem Fehlerort; die Ressource wird aus der Hauptliste der Seite nachgebildet
    const walk = d.type === 'hls' && d.stage !== 'hlsplan';
    if (walk && !d.loc) { d.probe = 'nicht durchgeführt (HLS-Ressource unbekannt)'; return; }
    if (!x || !u) { d.probe = 'nicht möglich'; return; }
    d.probe = 'läuft';
    const refOf = (v) => { try { return typeof mediaReferrer === 'function' ? mediaReferrer(v) || '' : ''; } catch (e) { return ''; } };
    // dieselbe Site-Entscheidung wie alle Aufrufer und der Hintergrund (src/070 ownSite, PSL)
    const sameSite = (v) => ownSite(v);
    // mode: 'none' (A), 'ref' (B, Referer Pflicht), 'opt' (C, Referer wenn zulässig); anonymous false nur bei C
    const run = async (mode, anonymous) => {
      const hdr = (v) => { const r = mode === 'none' ? '' : refOf(v); return r ? { Referer: r } : {}; };
      let target = u;
      if (walk) {
        const t = await hdlDiagResolve(x, u, d.loc, hdr, anonymous);
        if (t.err) return { text: t.err };
        target = t.url;
      }
      if (mode === 'ref' && !refOf(target)) return { text: 'kein zulässiger Referer', target };
      return { text: await hdlDiagProbeOne(x, target, hdr(target), anonymous), target };
    };
    (async () => {
      const a = await run('none', true);
      // Nur die Helfer-App wird abgewiesen, der Browser bekommt die Datei ohne Anmeldung: Kadri speichert sie selbst (src/095, anonym)
      const free = (r) => /^HTTP 20[06]$/.test(r.text);
      let going = false;
      const go = (r) => { if (!going && free(r) && d.type === 'mp4' && !d.existing && HDL_REFUSED.test(d.reason) && typeof bsAfterHelper === 'function' && bsCan(u)) { going = true; hdlRefused(d, u); } };
      go(a);
      const b = await run('ref', true);
      go(b);
      const ab = (walk ? 'Ressource ' + hdlLocText(d.loc) + ': ' : '') + 'A ohne Cookies/Referer ' + a.text + ' · B mit Referer, ohne Cookies ' + b.text;
      const target = a.target || b.target || '';
      let c = 'nicht zulässig (andere Seite)';
      if (!target) c = 'nicht nachbildbar';
      else if (free(a) || free(b)) c = 'nicht nötig (ohne Anmeldung erreichbar)';   // keine Rückfrage nach Cookies, die niemand braucht
      else if (sameSite(target)) {
        d.probe = ab + ' · C mit Browsersitzung: wartet auf Bestätigung';
        if (typeof hdlDiagChanged === 'function') { try { hdlDiagChanged(); } catch (e) {} }
        c = hdlDiagConfirmSession() === true ? (await run('opt', false)).text : 'nicht ausgeführt (nicht bestätigt)';
      }
      d.probe = ab + ' · C mit Browsersitzung ' + c;
    })().catch(() => { d.probe = 'nicht möglich'; }).then(() => {
      hdlDiagUrl.delete(d);
      if (typeof hdlDiagChanged === 'function') { try { hdlDiagChanged(); } catch (e) {} }
    });
  }
  // ---------- Vom Server abgewiesen, dem Browser gibt er die Datei ohne Anmeldung ----------
  // Zuerst genau ein zweiter Auftrag an die Helfer-App: mit der Endadresse nach den Weiterleitungen, wie sie der Browser anonym bekommt
  // (src/095 bsLocate). Oft prüft nur der erste Server so streng, der Medienserver dahinter nicht. Ohne Weiterleitung oder wieder
  // abgewiesen: Kadri speichert im Browser (bsAfterHelper). Die App bekommt nie Cookies; sie prüft die Adresse wie jede andere selbst.
  const HDL_REFUSED = /^(range_)?http_40[13]$/;
  const hdlStoreNote = (d) => (t) => { d.store = t; if (typeof hdlDiagChanged === 'function') { try { hdlDiagChanged(); } catch (e) {} } };
  async function hdlRefused(d, u) {
    let ok = false;
    try { ok = await hdlSecond(d, u); } catch (e) { d.second = 'nicht möglich'; }
    if (!ok) bsAfterHelper(u, hdlStoreNote(d), [d.id]);
  }
  async function hdlSecond(d, u) {
    if (d.first) return false;   // (war schon der zweite)
    let x = null;
    try { x = await bsLocate(u); } catch (e) { d.second = 'nicht möglich (' + ((e && e.bs) || 'Fehler') + ')'; return false; }
    if (x.at === u.split('#')[0]) { d.second = 'entfällt (keine Weiterleitung)'; return false; }
    if (x.kind.ext !== 'mp4' || hdlEnds.get(u) === x.at) { d.second = 'entfällt'; return false; }
    if (bsJob) { d.second = 'entfällt (anderes Speichern läuft)'; return false; }
    const r = await helperDl('start', { url: x.at, name: d.name || (pageTitle() || 'Video').slice(0, 100) }), job = r && r.ok && r.value && r.value.job;
    if (!job) { d.second = 'nicht gestartet'; return false; }
    hdlEndNote(u, x.at);
    d.second = 'gestartet';
    const info = {};
    ['identity', 'qstate', 'origin', 'binding', 'kind', 'role', 'height', 'ageSec', 'loaded', 'current', 'stage'].forEach((k) => { info[k] = d[k]; });
    const n = hdlDiagNew(Object.assign(info, { at: Date.now(), first: { d: d, u: u } }), null, job);
    // Player und ⬇ auf der Seite folgen dem neuen Auftrag
    if (typeof pageDl !== 'undefined' && pageDl.job && pageDl.job.id === d.id) pageDl.job = job;
    if (typeof vp !== 'undefined' && vp && vp.hdlSwap) vp.hdlSwap(d.id, job);
    toast('Der Server ließ die Helfer-App nicht zu – zweiter Versuch läuft …');
    return !!n;
  }
  // Auch der zweite Auftrag abgewiesen: weiter im Browser. → true, wenn damit alles Nötige veranlasst ist
  function hdlSecondRefused(d) {
    if (!d.first || !HDL_REFUSED.test(d.reason)) return false;
    const f = d.first;
    f.d.second = 'wieder abgewiesen';
    return bsAfterHelper(f.u, hdlStoreNote(f.d), [f.d.id, d.id]);
  }
  // Erste Bytes beim zweiten Auftrag: Diese Site bekommt künftig gleich die Endadresse, die erste Abweisung zählt nicht mehr als Fehler
  function hdlSecondNews(d, job) {
    if (!d.first || d.first.ok || !(d.state === 'done' || d.state === 'running' && job.progress)) return;
    d.first.ok = true; d.first.d.second = 'angenommen';
    if (typeof bsEndRemember === 'function') { bsEndRemember(d.first.u, true); bsSettle([d.first.d.id]); }
    if (d.state !== 'done') toast('Helfer-App lädt – Fortschritt in der Benachrichtigung');
  }
  // Nach einem Fehler: Lädt der Browser im eigenen Player DIESELBE Adresse ohne Fehler weiter? Kein zusätzlicher Abruf –
  // nur gepufferte Sekunden und Fehlercode des Videoelements, jetzt und 20 s später. Hinweis, kein Beweis (der Browser
  // kann Vorgeladenes nachreichen); sagt nichts über Cookies vs. Referer.
  function hdlDiagAfter(d) {
    const f = hdlDiagLocal.get(d);
    hdlDiagLocal.delete(d);
    if (!f) return;
    const a = f();
    if (!a) { d.after = 'Player zu oder anderes Medium – nicht prüfbar'; return; }
    d.after = 'wird 20 s beobachtet';
    setTimeout(() => {
      const b = f();
      d.after = !b ? 'Player zu oder anderes Medium – nicht prüfbar'
        : b.err ? 'Browser-Medienfehler ' + b.err
        : b.buf > a.buf ? 'Browser lud danach weiter (+' + (b.buf - a.buf) + ' s gepuffert, kein Fehler)'
        : 'keine neuen Daten (' + (b.paused ? 'pausiert' : 'evtl. schon vollständig gepuffert') + ') – nicht aussagekräftig';
      if (typeof hdlDiagChanged === 'function') { try { hdlDiagChanged(); } catch (e) {} }
    }, 20000);
  }
  function hdlDiagWatch(d) {
    let n = 0;   // anfangs öfter: eine Abweisung kommt meist in der ersten Sekunde
    const tick = () => {
      if (hdlDiags.indexOf(d) < 0 || HDL_TERMINAL.indexOf(d.state) >= 0 || Date.now() - d.at > 15 * 60e3) { if (d.probe !== 'läuft') hdlDiagUrl.delete(d); return; }
      if (document.hidden) { setTimeout(tick, 3000); return; }
      helperDl('status', { id: d.id }).then((r) => {
        if (r && r.ok && r.value && r.value.job) {
          hdlDiagUpdate(r.value.job);
          if (typeof vp !== 'undefined' && vp && vp.hdlNews) vp.hdlNews(r.value.job);   // offener Player: gleicher Stand in Menü und Knopf
        }
        setTimeout(tick, ++n < 4 ? 700 : 2000);
      });
    };
    setTimeout(tick, 700);
  }
  function hdlDiagText(d) {
    if (!d) return '-';
    const status = /^(?:range_)?http_(\d{3})$/.exec(d.reason || '');
    const type = d.type || (d.dash ? 'dash' : d.stream ? 'hls' : d.kind === 'mp4' ? 'mp4' : '?');
    const phase = d.state === 'rejected' && (d.stage === 'hlsplan' || d.stage === 'dashplan') ? d.stage : status && type === 'mp4' ? (d.reason.indexOf('range_') === 0 ? 'mp4-range' : 'mp4-get') : d.phase || 'unbekannt';
    return 'Typ ' + type + ' · Zustand ' + (d.state || '?') + (d.reason ? ' · Grund ' + d.reason + ' nach ' + d.failAfter + ' s' : '') +
      (d.tries ? ' · Versuche der App ' + d.tries.split(',').map((x) => (x === '0' ? 'keine Antwort' : x)).join(' / ') : '') +
      (d.first ? ' · zweiter Versuch mit der Endadresse' : '') + (d.second ? ' · zweiter Versuch der App mit der Endadresse: ' + d.second : '') +
      (status ? ' · HTTP ' + status[1] : '') + ' · Phase ' + phase + (d.stage ? ' · Aufruf ' + d.stage : '') +
      (d.planPhase ? ' · Planungsschritt ' + d.planPhase + ' · Listen verarbeitet ' + d.playlists + ' · Medienabrufe noch nicht begonnen' : '') +
      (d.dashPhase ? ' · Planungsschritt ' + d.dashPhase : '') + (HDL_VIA[d.via] ? ' · Manifest: ' + HDL_VIA[d.via] : '') +
      (d.check ? ' · Statusabfrage ' + d.check : '') +
      (type === 'hls' ? ' · Planung ' + (d.planned ? 'erfolgreich (erste Option)' : 'unbekannt') +
        (d.planPhase ? ' · Ressourcen 0 (Planung)' : ' · Ressourcen ' + (Number.isSafeInteger(d.done) ? d.done + '/' + d.of + ' (inkl. Init)' : '?') +
        (d.loc ? ' · Fehlerort ' + hdlLocText(d.loc) : ' · genaue Fehlerressource/Segmentzahl unbekannt')) : '') +
      (type === 'dash' ? ' · Planung ' + (d.planned ? 'erfolgreich (gewählte Option)' : d.state === 'rejected' ? 'abgelehnt' : 'unbekannt') +
        (d.state === 'rejected' ? '' : ' · Ressourcen ' + (Number.isSafeInteger(d.done) ? d.done + '/' + d.of + ' (inkl. Init)' : '?')) : '') +
      ' · Quelle ' + (d.kind || '?') + '/' + (d.role || '?') + (d.height ? ' ' + d.height + 'p' : '') + ' · Herkunft ' + (d.origin || '?') +
      ' · Bindung ' + (d.binding || '?') + ' · im Player geladen ' + (d.loaded ? 'ja' : 'nein') +
      ' · Identität ' + (d.identity === 'played' ? 'diese Wiedergabe' : d.identity === 'declared' ? 'laut Seite' : '?') +
      (d.height ? ' · Höhe ' + (d.qstate || '?') : '') +
      (d.play ? ' · Wiedergabe beim Start: Bild ' + d.play.w + 'x' + d.play.h + ' dekodiert, Bereitschaft ' + d.play.rs +
        ', gepuffert ' + d.play.buf + ' s, gespielt ' + d.play.played + ' s' + (d.play.err ? ', Medienfehler ' + d.play.err : '') : '') +
      ' · Alter beim Start ' + (d.ageSec >= 0 ? d.ageSec + ' s' : '?') + (d.existing ? ' · Auftrag bestand schon' : '') +
      ' · Auswahl noch aktuell ' + (d.current === true ? 'ja' : d.current === false ? 'nein' : '?') +
      (d.probe ? ' · Browser-Vergleich (Browser-User-Agent): ' + d.probe : '') + (d.store ? ' · danach im Browser gespeichert: ' + d.store : '') + (d.after ? ' · nach dem Fehler: ' + d.after : '');
  }
  // Einen früher gespeicherten Kopplungsschlüssel des alten Ports nicht weiter aufbewahren.
  try { if (typeof GM_getValue === 'function' && typeof GM_setValue === 'function' && GM_getValue('helperKey', '')) GM_setValue('helperKey', ''); } catch (e) {}
  // ---------- Laden über den Browser (für Server, die nur dem eingeloggten Browser etwas geben) ----------
  // Der Helfer sagt, was er braucht (/pull) – das Skript lädt es mit der Sitzung des Browsers und liefert (/push).
  // Läuft, solange die Seite offen ist (der Player darf zu sein).
  // anon = ohne Cookies: für Adressen fremder Seiten (eine bösartige Playlist darf nicht mit deiner Sitzung woanders abrufen)
  function gmGet(u, off, len, sizeOnly, anon, expectedValidator, expectedTotal = -1, job) {
    return new Promise((res) => {
      if (job && job.cancelled) { res({ st: 499 }); return; }
      const x = gmXhr();
      if (!x) { res({ st: 502 }); return; }
      const ranged = sizeOnly || off >= 0 && len > 0;
      const start = sizeOnly ? 0 : off, count = sizeOnly ? 1 : len;
      if (ranged && (!Number.isSafeInteger(start) || !Number.isSafeInteger(count) || count <= 0 || !Number.isSafeInteger(start + count))) { res({ st: 422 }); return; }
      const headers = { Referer: mediaReferrer(u) };
      if (ranged) headers.Range = 'bytes=' + start + '-' + (start + count - 1);
      if (ranged && !sizeOnly && expectedValidator) headers['If-Range'] = expectedValidator;
      let request, done = false, pendingAbort = false;
      const finish = (value, abort) => {
        if (done) return;
        done = true; clearTimeout(timer);
        if (job) job.aborters.delete(cancel);
        if (abort) { if (request) { try { request.abort(); } catch (e) {} } else pendingAbort = true; }
        res(value);
      };
      const cancel = () => finish({ st: 499 }, true);
      const timer = setTimeout(() => finish({ st: 504 }, true), 60400);
      if (job) job.aborters.add(cancel);
      function parse(r, headOnly) {
        const st = +r.status;
        if (st >= 400) return { st: st };
        if (st !== 200 && st !== 206) return { st: 422 };
        const fields = {};
        String(r.responseHeaders || '').split(/\r?\n/).forEach((line) => {
          const at = line.indexOf(':'); if (at <= 0) return;
          const name = line.slice(0, at).trim().toLowerCase(), value = line.slice(at + 1).trim();
          (fields[name] || (fields[name] = [])).push(value);
        });
        const values = (name) => fields[name] || [];
        const single = (name) => values(name)[0] || '';
        const bad = () => ({ st: 422 });
        const lengths = values('content-length'), transfers = values('transfer-encoding');
        if (lengths.length && transfers.length) return bad();
        if (transfers.length && (transfers.length !== 1 || !/^chunked$/i.test(transfers[0]))) return bad();
        let declared = -1;
        for (const value of lengths) {
          if (!/^\d+$/.test(value) || !Number.isSafeInteger(+value) || declared >= 0 && declared !== +value) return bad();
          declared = +value;
        }
        const encoded = single('content-encoding') && !/^identity$/i.test(single('content-encoding'));
        const etag = single('etag');
        const validator = etag && !/^W\//i.test(etag) ? etag : single('last-modified');
        if (expectedValidator && validator !== expectedValidator) return bad();
        let total = encoded ? -1 : declared, span = -1;
        if (st === 206) {
          const cr = /^bytes (\d+)-(\d+)\/(\d+|\*)$/i.exec(single('content-range'));
          if (!ranged || encoded || values('content-range').length !== 1 || !cr) return bad();
          const a = +cr[1], b = +cr[2]; total = cr[3] === '*' ? -1 : +cr[3];
          if (![a, b, total].every(Number.isSafeInteger) || a !== start || b < a || b >= start + count || total >= 0 && b >= total) return bad();
          span = b - a + 1;
          if (span !== count && (total < 0 || b !== total - 1) || declared >= 0 && declared !== span) return bad();
        }
        if (expectedTotal >= 0 && total >= 0 && total !== expectedTotal) return bad();
        if (headOnly) return { st: st, total: total, validator: validator, body: null };
        const data = r.response;
        if (Object.prototype.toString.call(data) !== '[object ArrayBuffer]') return bad();
        if (!encoded && declared >= 0 && declared !== data.byteLength || span >= 0 && span !== data.byteLength) return bad();
        if (sizeOnly) return { st: st, total: total, validator: validator, body: null };
        if (st === 200) {
          total = data.byteLength;
          if (expectedTotal >= 0 && total !== expectedTotal) return bad();
          if (ranged) {
            if (start >= total) return bad();
            const end = Math.min(start + count, total);
            return { st: 206, total: total, validator: validator, body: start === 0 && end === total ? data : data.slice(start, end) };
          }
        }
        return { st: st, total: total, validator: validator, body: data };
      }
      try {
        request = x({
          method: 'GET', url: u, headers: headers, responseType: 'arraybuffer', timeout: 60000, anonymous: !!anon, kadriPurpose: 'helper-pull',
          onreadystatechange: (r) => {
            // A size probe never needs its body, including unknown-size/ignored Range.
            if (!sizeOnly || r.readyState !== 2 || !(r.status === 200 || r.status === 206)) return;
            if (r.status === 206 && !/content-range:/i.test(r.responseHeaders || '')) return;
            finish(parse(r, true), true);
          },
          onload: (r) => { if (!done) finish(parse(r, false)); },
          onerror: () => finish({ st: 502 }, true), ontimeout: () => finish({ st: 504 }, true), onabort: () => finish({ st: 499 }),
        });
        if (pendingAbort && request) request.abort();
      } catch (e) { finish({ st: 502 }, true); }
    });
  }
  const proxyJobs = new Map();
  let proxyActive = 0;
  const proxyWaiting = [];
  function pumpProxy() {
    while (proxyActive < 2 && proxyWaiting.length) {
      const entry = proxyWaiting.shift();
      if (entry.job.cancelled) { entry.resolve(false); continue; }
      proxyActive++; entry.resolve(true);
    }
  }
  function cancelProxyJob(job) {
    if (job.cancelled) return;
    job.cancelled = true;
    for (let i = proxyWaiting.length - 1; i >= 0; i--) {
      if (proxyWaiting[i].job === job) proxyWaiting.splice(i, 1)[0].resolve(false);
    }
    for (const abort of [...job.aborters]) { try { abort(); } catch (e) {} }
    pumpProxy();
  }
  async function proxyTransfer(job, run) {
    const acquired = await new Promise((resolve) => {
      if (job.cancelled) { resolve(false); return; }
      proxyWaiting.push({ job, resolve }); pumpProxy();
    });
    if (!acquired) return;
    try { if (!job.cancelled) await run(); }
    catch (e) { cancelProxyJob(job); }
    finally { proxyActive--; pumpProxy(); }
  }
  function proxyPause(job, ms) {
    return new Promise((resolve) => {
      let timer;
      const wake = () => { clearTimeout(timer); job.aborters.delete(wake); resolve(); };
      if (job.cancelled) { resolve(); return; }
      job.aborters.add(wake); timer = setTimeout(wake, ms);
    });
  }
  function proxyAlive(reply) {
    if (!reply) return null;
    return reply.ok === true && typeof reply.state === 'string' &&
      !/^(fertig|abgebrochen|Fehler\b)/i.test(reply.state);
  }
  // allow = domains whose browser session may be used, unchanged from the existing policy.
  async function proxyLoop(job, allow) {
    if (proxyJobs.has(job)) return;
    const state = { cancelled: false, aborters: new Set() };
    const ok = (u) => { const d = baseDomain(hostOf(u)); return !!d && (allow || []).indexOf(d) >= 0; };
    proxyJobs.set(job, state);
    const transfers = new Map();
    try {
      let idle = 0;
      while (!state.cancelled) {
        const r = await helper('/pull?job=' + job, 12000, null, null, state);
        if (!r) { if (++idle > 5) break; await proxyPause(state, 1000); continue; }
        idle = 0;
        if (r.done) break;
        const requests = r.reqs || [];
        if (!requests.length) continue; // /pull already provides the idle wait.
        // Keep this pulled batch while status is temporarily unknown; never re-pull it.
        let initialAlive = null;
        for (let attempt = 0; attempt < 3 && !state.cancelled; attempt++) {
          initialAlive = proxyAlive(await helper('/dlstate?id=' + job, 1200, null, null, state));
          if (initialAlive !== null) break; // Confirmed active or terminal, not a transport failure.
          if (attempt < 2) await proxyPause(state, 2000);
        }
        if (initialAlive !== true) { cancelProxyJob(state); break; }
        // Poll only while a batch owns active or queued work, one request at a time.
        let batchDone = false, stopWatch, missedStatus = 0;
        const watcher = (async () => {
          while (!batchDone && !state.cancelled) {
            await new Promise((resolve) => {
              let timer;
              stopWatch = () => { clearTimeout(timer); state.aborters.delete(stopWatch); resolve(); };
              state.aborters.add(stopWatch); timer = setTimeout(stopWatch, 2000);
            });
            if (batchDone || state.cancelled) break;
            const reply = await helper('/dlstate?id=' + job, 1200, null, null, state);
            const alive = proxyAlive(reply);
            if (alive === false || alive === null && ++missedStatus >= 3) cancelProxyJob(state);
            if (alive === true) missedStatus = 0;
          }
        })().catch(() => cancelProxyJob(state));
        try {
          await Promise.all(requests.map((q) => proxyTransfer(state, async () => {
            let g;
            if (!/^https?:\/\//i.test(q.u)) g = { st: 400 };
            else {
              const expected = transfers.get(q.u);
              g = await gmGet(q.u, q.o, q.l, q.s, !ok(q.u), expected && expected.validator, expected ? expected.total : -1, state);
              if (q.s && g.st < 400) transfers.set(q.u, { validator: g.validator, total: g.total });
            }
            if (state.cancelled) return;
            const st = g.st || 502, body = g.body && st < 400 ? g.body : new ArrayBuffer(0);
            const reply = await helper('/push?job=' + job + '&id=' + q.id + '&st=' + st + '&total=' + (g.total == null ? -1 : g.total), 60000, body, null, state);
            if (!reply || reply.ok !== true || st >= 400 && st < 500) cancelProxyJob(state);
          })));
        } finally { batchDone = true; if (stopWatch) stopWatch(); await watcher; }
      }
    } catch (e) { cancelProxyJob(state); }
    finally { cancelProxyJob(state); proxyJobs.delete(job); }
  }
  // Beim Wischen nicht jede Bewegung schicken: immer nur den neuesten Wert, sobald die vorige Antwort da ist
  const helperQ = {};
  function helperSend(kind, v) {
    const q = helperQ[kind] || (helperQ[kind] = { busy: false, want: null });
    q.want = v;
    if (!q.busy) helperPump(kind);
  }
  function helperPump(kind) {
    const q = helperQ[kind];
    if (q.want === null) { q.busy = false; return; }
    const v = q.want;
    q.want = null;
    q.busy = true;
    helper('/' + kind + '?v=' + v.toFixed(3)).then(() => setTimeout(() => helperPump(kind), 25));
  }
  const helperBusy = (kind) => !!(helperQ[kind] && helperQ[kind].busy);

  function finalUrlGM(u, xhr) {
    return new Promise((resolve) => {
      let done = false, req = null;
      // Kopfmeldung und readyState 4 sind keine Erfolgsbestätigung. Erst
      // onload folgt im Prelude auf „done“. Fehler tragen oft die Start-URL.
      const finish = (f, info) => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        lastResolve = info;
        resolve(f);
      };
      const expired = () => {
        if (done) return;
        finish('', 'Zeitüberschreitung');
        try { req && req.abort && req.abort(); } catch (e) {}
      };
      const deadline = performance.now() + 4000;
      const timer = setTimeout(expired, 4000);
      try {
        req = xhr({
          method: 'GET',
          kadriPurpose: 'player-resolve',
          // H1-Vertragsabschluss: Wunsch ausdrücklich (vorher fehlte das Feld – der Prelude machte daraus false)
          anonymous: !ownSite(u),
          url: u,
          headers: { Range: 'bytes=0-1', Referer: mediaReferrer(u) },   // wie der Web-Player der Seite
          timeout: 4000,
          onload: (r) => {
            if (done) return;
            if (performance.now() >= deadline) return expired();
            if (!r || r.error || r.kadriError || (r.readyState != null && r.readyState !== 4) ||
                (r.status !== 200 && r.status !== 206) || !mediaUrlOk(r.finalUrl)) {
              return finish('', 'Keine gültige Antwort');
            }
            finish(r.finalUrl, 'HTTP ' + r.status + (r.finalUrl !== u ? ' → ' + hostOf(r.finalUrl) : ' (keine Weiterleitung)'));
          },
          onerror: (r) => finish('', (typeof hdlDiagErr === 'function' && hdlDiagErr(r)) || 'Anfrage abgelehnt'),
          onabort: () => finish('', 'Abgebrochen'),
          ontimeout: expired,
        });
      } catch (e) { finish('', 'nicht möglich'); }
    });
  }

  // Datei mit den Angaben der Seite anfragen. Ohne Brücke kein Ersatzabruf.
  async function finalUrl(u, allowed) {
    if (allowed && !allowed(u)) return '';
    const xhr = gmXhr();
    if (!xhr) { lastResolve = 'Brücke nicht verfügbar'; return ''; }
    const f = await finalUrlGM(u, xhr);
    return f && (!allowed || allowed(f)) ? f : '';
  }
