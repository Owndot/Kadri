  // ---------- Diagnose auch ohne Button: über das Violentmonkey-Menü ----------
  function diagVideo() {
    if (active && active.isConnected) return active;
    const videos = allVideos();
    let best = null, area = 0;
    videos.forEach((v) => { const a = visibleArea(v); if (a > area) { area = a; best = v; } });
    return best || videos[0] || null;
  }
  function videoReport() {
    const vids = allVideos();
    const lines = ['Rahmen: ' + (window.top === window ? 'Hauptseite' : 'eingebettet (iframe) auf ' + location.hostname),
      'Alle Videos (' + vids.length + ', davon im Shadow-DOM: ' + shadowVids.length + '):'];
    vids.slice(0, 8).forEach((v, i) => {
      const r = v.getBoundingClientRect();
      lines.push(' ' + (i + 1) + '. ' + Math.round(r.width) + '×' + Math.round(r.height) +
        ' | ' + (v.paused ? 'pausiert' : 'läuft') + ' | sichtbar ' + Math.round(visibleArea(v)) +
        ' | ' + diagUrl(v.currentSrc || v.src).slice(0, 60));
    });
    const fr = document.getElementsByTagName('iframe');
    lines.push('Eingebettete Fenster (iframes): ' + fr.length + (fr.length ? ' – ' + Array.prototype.slice.call(fr, 0, 4).map((f) => hostOf(f.src) || '-').join(', ') : ''));
    lines.push('Download-Button hier: ' + (SHOW_DOWNLOAD ? 'ja' : 'nein') + ' | nur Download: ' + (DOWNLOAD_ONLY ? 'ja' : 'nein'));
    try {
      lines.push('Oberfläche: ' + (!hostEl ? 'nicht erstellt' :
        (hostEl.isConnected ? 'eingesetzt in ' + (hostEl.parentNode && hostEl.parentNode.nodeName) : 'von der Seite entfernt') +
        ' | display=' + getComputedStyle(hostEl).display + ' | visibility=' + getComputedStyle(hostEl).visibility +
        ' | Button: ' + (pill ? pill.className + ' @ ' + pill.style.left + ',' + pill.style.top + ' | Breite ' + pill.offsetWidth : '-') +
        ' | Bereich: ' + (typeof GM_info !== 'undefined' && GM_info && GM_info.injectInto ? GM_info.injectInto : '?')));
    } catch (e) {}
    return maskUrls(lines.join('\n'));
  }
  // Auch in der Vollfassung nur Herkunft und Pfad. Vor jeder Kürzung neu zusammensetzen,
  // damit weder Benutzerinfo noch Abfrage, Fragment oder Pfadparameter in Ausschnitten landen.
  function diagUrl(raw) {
    try {
      const u = new URL(raw);
      if (u.protocol === 'blob:') return 'blob:';
      if (u.protocol !== 'https:' && u.protocol !== 'http:') return '-';
      return u.origin + maskUrls(u.pathname.replace(/;[^/]*/g, ''));
    } catch (e) { return '-'; }
  }
  // Nur Anzeige. Den Typ an der unveränderten Adresse nachschlagen, auch für Listen ohne Endung.
  function typeShort(u) {
    const type = mediaTypeOf(u);
    if (type === 'hls') return 'M3U8';
    if (type === 'dash') return 'MPD';
    const m = diagUrl(u).match(MEDIA_RE);
    return m ? m[1].toUpperCase() : '?';
  }
  // Zusätzliche Heuristik für lange Kennungen und Parameter in sonstigen Textfeldern.
  function maskUrls(text) {
    return String(text).replace(/([?&#;][A-Za-z0-9_.\-\[\]%]{1,40}=)[^&#\s|…'")]+/g, '$1…').replace(/(#)[A-Za-z0-9_\-]{16,}/g, '$1…')
      .replace(/[A-Za-z0-9_\-~.%+=]{24,}/g, (s) => (/[0-9]/.test(s) && /[A-Za-z]/.test(s) && !/^[a-z]+(\.[a-z]+)+$/i.test(s) ? s.slice(0, 4) + '…' : s));
  }
  // Ende einer Adresse für die Diagnose: ERST bereinigen, dann kürzen (sonst bliebe vom „?token=…“ nur der Wert übrig)
  const urlTail = (u, n) => '…' + diagUrl(u).replace(/^https?:\/\/[^/]+/, '').slice(-n);
  // ---------- Anonymisierte Diagnose (zum Weitergeben) ----------
  // Aus festen technischen Feldern neu zusammengesetzt – NICHT aus der Diagnose oben gefiltert. Keine Hostnamen,
  // Seitenadressen, Pfade, Abfragen, Video-Kennungen, Seitentitel oder Dateinamen. Danach entfernt ein Sicherheitsfilter
  // zusätzlich alles, was wie eine Adresse, Domain oder lange Kennung aussieht.
  const anonKind = (u) => (/^blob:/i.test(u) ? 'blob' : /\.m3u8(\?|#|$)/i.test(u) ? 'hls' : /\.mpd(\?|#|$)/i.test(u) ? 'dash' : /\.(mp4|m4v)(\?|#|$)/i.test(u) ? 'mp4' :
    /\.(m4s|ts|cmfv|cmfa|m4a|aac)(\?|#|$)/i.test(u) ? 'segment-datei' : /^https?:/i.test(u) ? 'sonstige' : '-');
  function anonScrub(t) {
    // Nur diese vollständigen festen Codes des gepinnten Helpers sind öffentliche Protokollbegriffe.
    // Einige sind ≥ 20 Zeichen lang und wurden bisher wie private Kennungen entfernt. Keine allgemeine
    // Ausnahme für „blocked_*“, Unterstriche oder längere Fehlertexte: unbekannte Werte bleiben verborgen.
    // (S4b-6: feste Codes der Server-Alternativen)
    const publicCodes = new Set(['urlparam-unsupported', 'urlparam-conflict', 'urlparam-template', 'mpd-urlparam-unsupported', 'mpd-urlparam-conflict', 'mpd-urlparam-template', 'mpd-urlparam-limits', 'mpd-urlparam-query', 'mpd_urlparam_unsupported', 'mpd_urlparam_conflict', 'mpd_urlparam_template', 'mpd_urlparam_limits', 'mpd_urlparam_query', 'urlparam-unchecked', 'baseurl-undetermined', 'dash-baseurl-undetermined', 'mpd-baseurl-undetermined', 'dash_baseurl_undetermined', 'mpd_baseurl_undetermined', 'no_supported_variant', 'av_duration_mismatch', 'attributes_duplicate', 'stream_inf_without_uri',
      'blocked_automatic_retry', 'blocked_bad_argument', 'blocked_body_too_large', 'blocked_credential_header',
      'blocked_credentials_in_url', 'blocked_headers_too_large', 'blocked_redirect_target',
      'blocked_redirect_without_location', 'blocked_too_many_redirects',
      // feste Gründe der Quellenauswahl (src/045) – sonst verschwände genau der Grund, warum nichts angeboten wird
      'stream-not-supported', 'container-not-supported']);
    return String(t).replace(/[a-z][a-z0-9+.-]*:\/\/\S*/gi, '[entfernt]')
      .replace(/\b(?:[a-z0-9_-]+\.)+[a-z][a-z0-9-]{1,}\b/gi, (m) => (/^\d+(\.\d+)+$/.test(m) ? m : '[entfernt]'))
      .replace(/[A-Za-z0-9_~%+=-]{20,}/g, (m) => publicCodes.has(m) ? m : '[entfernt]');
  }
  // ---------- Fenster und Quellen des Videos (anonym) ----------
  // Für Videos in eingebetteten Fenstern: läuft Kadri dort, sieht der Mitleser in der Seite (page.js) Listen, was spielt
  // das Element (Blob/MSE, HLS, MP4 …), was lädt die Seite (nur Art und Endung, nie Adresse/Host/Pfad), welche Quellen
  // kennt die Registry für GENAU dieses Video und warum bietet die Auswahl sie an oder nicht. Nur Arten und Zählungen.
  const anonExt = (u) => {
    let p = '';
    try { p = new URL(u, location.href).pathname.toLowerCase(); } catch (e) { return '-'; }
    const m = /\.([a-z0-9]{1,5})$/.exec(p), x = m ? m[1] : '';
    return !x ? 'ohne-endung' : /^(m3u8|mpd)$/.test(x) ? 'liste' : /^(ts|m4s|m4v|m4a|aac|cmfv|cmfa)$/.test(x) ? 'stueck' : x === 'mp4' ? 'mp4' : x === 'webm' ? 'webm' :
      /^(jpe?g|png|gif|webp|ico|bmp|svg)$/.test(x) ? 'bild' : /^(txt|json|js|html?|php|css|xml)$/.test(x) ? 'text' : 'andere';
  };
  const anonCount = (o) => Object.keys(o).sort().map((k) => k + ' ×' + o[k]).join(', ') || '-';
  const anonPick = (list) => { const c = {}; (list || []).forEach((x) => { const k = x.state + (x.reason ? '(' + x.reason + ')' : ''); c[k] = (c[k] || 0) + 1; }); return anonCount(c); };
  // DASH-Manifest eines Eintrags: nur Kategorien und Zählungen (keine Kennungen, keine Adressen, keine Sprachcodes)
  function anonDashLine(m) {
    if (m.error) return '    DASH-Manifest: nicht auswertbar (' + m.error + ')';
    const by = (k) => m.tracks.filter((t) => t.kind === k);
    const fam = (ts) => { const c = {}; ts.forEach((t) => t.codecs.forEach((x) => { c[x] = (c[x] || 0) + 1; })); return anonCount(c); };
    const cont = (ts) => Array.from(new Set(ts.map((t) => t.container))).join('/') || '-';
    const v = by('video'), a = by('audio');
    const maxH = v.reduce((h, t) => Math.max(h, t.height || 0), 0);
    const langs = new Set(a.map((t) => t.lang).filter(Boolean)).size;
    return '    DASH-Manifest: ' + (m.type === 'static' ? 'VOD' : m.type === 'dynamic' ? 'Live' : '?') + ' · Perioden ' + m.periods +
      ' · AdaptationSets ' + m.adaptationSets + ' · Darstellungen ' + m.representations +
      ' · Video ' + v.length + (v.length ? ' (' + fam(v) + '; ' + cont(v) + (maxH ? '; bis ' + maxH + 'p' : '') + ')' : '') +
      ' · Audio ' + a.length + (a.length ? ' (' + fam(a) + '; ' + cont(a) + '; Sprachen ' + langs + ')' : '') +
      ' · Text ' + by('text').length + ' · Bild ' + by('image').length + ' · Adressierung ' + (m.addressing.join(',') || '-') +
      ' · Schutz angegeben: ' + (m.protection.signaled ? 'ja (' + (m.protection.systems.join(',') || '?') + (m.protection.defaultKid ? ', KID' : '') + ')'
        : 'nein (Verschlüsselung damit nicht ausgeschlossen)');
  }
  function anonSnapLines(L, snap) {
    snap.slice(0, 24).forEach((s, i) => {
      const q = s.quality && s.quality.status !== 'unknown' && s.quality.value && s.quality.value.height ? s.quality.value.height + 'p (' + s.quality.status + ')' : 'Höhe ?';
      L.push(' ' + (i + 1) + '. ' + s.kind + ':' + s.role + ' · Bindung ' + (s.association ? s.association.state + '(' + s.association.evidence.join(',') + ')' : '?') +
        ' · ' + q + ' · Browser ' + (s.browser || '?') + ' · Herkunft ' + (s.provenance || []).map((x) => x.kind + ':' + x.origin).join(' + ') +
        ' · Download ' + (s.kind === 'dash' ? 'siehe DASH-Ebenen' : s.download ? s.download.state + (s.download.reason ? '(' + s.download.reason + ')' : '') : '?'));
      if (s.manifest) L.push(anonDashLine(s.manifest));
    });
  }
  function diagFrameSources(L) {
    let depth = 0;
    try { for (let w = window; w !== w.parent && depth < 9; w = w.parent) depth++; } catch (e) {}
    let pong = false;
    try { const f = () => { pong = true; }; document.addEventListener('kadri-pong', f); document.dispatchEvent(new Event('kadri-ping')); document.removeEventListener('kadri-pong', f); } catch (e) {}
    L.push('Fenster-Ebene ' + depth + (IN_FRAME ? ' (Kadri hier nachgeladen)' : '') + ' · Mitleser in der Seite ' + (pong ? 'aktiv' : 'fehlt') +
      ' · gemeldete Listen ' + netSeen.pl + ' · per Typ erkannt ' + netSeen.src +
      (IN_FRAME && fui.n ? ' · Knopf/Auswahl ' + (fui.local ? 'hier (Rückfall)' : fui.mode === 'remote' ? 'im Hauptfenster' : fui.mode === 'busy' ? 'nicht nötig' : 'hier') : '') +
      (!IN_FRAME && fuiTop.regs.size ? ' · Video in eingebettetem Fenster: ' + fuiTop.regs.size + ' – dessen Diagnose: lange auf ▶ drücken' : ''));
    const v = diagVideo();
    if (v) {
      let cs = '';
      try { cs = v.currentSrc || ''; } catch (e) {}
      let buf = 0;
      try { for (let i = 0; i < v.buffered.length; i++) buf += v.buffered.end(i) - v.buffered.start(i); } catch (e) {}
      L.push('Video-Element: Quelle ' + (v.srcObject ? 'srcObject' : cs ? anonKind(cs) : 'keine') + ' · ' + (v.paused ? 'pausiert' : 'läuft') +
        ' · Bereitschaft ' + v.readyState + (v.error ? ' · Fehler ' + v.error.code : '') + ' · Auflösung ' + Math.min(v.videoWidth || 0, v.videoHeight || 0) + 'p (' + (v.videoWidth || 0) + '×' + (v.videoHeight || 0) + ')' +
        ' · gepuffert ' + Math.round(buf) + ' s · DRM ' + (v.mediaKeys ? 'ja' : 'nein') + (shadowVids.indexOf(v) >= 0 ? ' · im Shadow-DOM' : '') +
        (v.ownerDocument !== document ? ' · in leerem Unterfenster' : ''));
      // dieselbe Auswertung wie beim Tipp auf ⬇ (ohne Abruf). S3g: mit den zuletzt tatsächlich gemeldeten Fähigkeiten der
      // Kadri Helper (hdlCapsSeen, src/080); noch nie abgefragt: MP4/HLS wie bisher angenommen, DASH ausdrücklich „unbekannt“
      const hc = typeof hdlCapsSeen !== 'undefined' ? hdlCapsSeen : null;
      const caps = hc && hc.reachable && hc.supported ? { reachable: true, supported: true, hls: hc.hls, dash: hc.dash, dashAlt: hc.dashAlt, dashUrlq: hc.dashUrlq, dashWebm: hc.dashWebm } : { supported: true, hls: true };
      const yn = (b) => (b ? 'ja' : 'nein');
      L.push('Helfer-Fähigkeiten: ' + (!hc ? 'noch nicht abgefragt (⬇ antippen fragt ab)'
        : (!hc.reachable ? 'nicht erreichbar' + (hc.error ? ' (' + hc.error + ')' : '') : !hc.supported ? 'keine direkten Downloads'
          : 'MP4 ja · HLS ' + yn(hc.hls) + (hc.hls && hc.hlsVideo ? ' (' + hc.hlsVideo.map((x) => ({ avc: 'H.264', hevc: 'HEVC', av1: 'AV1', vp9: 'VP9' })[x]).filter(Boolean).join(', ') + ')' : '') + ' · DASH ' + yn(hc.dash) + (hc.dash ? ' (WebM VP9/Opus ' + yn(hc.dashWebm) + ' · Manifest von Kadri ' + yn(hc.dashMpd) + ')' : '') + ' · weitere Versuche nach Abweisung ' + yn(hc.forms) + (hc.forms > 1 ? ' (mit Android-Netzschicht)' : '')) + ' · abgefragt vor ' + Math.max(0, Math.round((Date.now() - hc.at) / 1000)) + ' s'));
      let o = null;
      try { o = pageDlOptions(v, caps); } catch (e) {}
      let snap = [];
      try { const c = mediaRegistry.contextFor(v); if (c) snap = mediaRegistry.snapshot(c); } catch (e) {}
      L.push('Quellen am Video (' + snap.length + '):');
      anonSnapLines(L, snap);
      if (o) {
        const dashOk = !!(o.dashOffer && o.dashOffer.offer);
        const hint = o.mp4.length + o.hls.length || dashOk ? '' : pageDlReason(o, caps) + (pageDlReasonSub(o) ? ' – ' + pageDlReasonSub(o) : '');
        L.push('Auswahl MP4: ' + anonPick(o.all) + ' · Auswahl Stream: ' + anonPick(o.allS) + (hint ? ' · Hinweis im Menü: ' + hint : ''));
        // E1 (Manifest), E2 (Elementbezug), E3 (Format) und E4 (Helfer) sind voneinander unabhängig.
        try {
          const lv = dashLevelsFor(v, [snap], dashCapsOf(hc), o.dashOffer);
          if (lv) {
            L.push('Auswahl DASH: Manifest ' + (lv.e1.ok ? 'gelesen · Kandidat' : 'nicht gelesen') + ' · Angebot ' + yn(dashOk));
            L.push(dashLevelsLine(lv));
          }
        } catch (e) {}
      }
      // DASH (S2): Stückprüfung je gelesenem MPD – nur Zählungen und Grund
      try {
        const b = dashBindingFor(v), ep = dashEpochOf(v);
        // S4b-4: Beginn des aktuellen Mediums dieses Videos (loadstart, seite-loadstart, beobachtet, quellwechsel) – ab dann zählen Abrufe
        if (b.list.length) L.push('DASH-Epoche: ' + ep.by + (ep.safe ? '' : ' (unsicher – nichts zählt)') + ' vor ' + (isFinite(ep.at) ? Math.max(0, Math.round((dashNow() - ep.at) / 1000)) : '?') + ' s · gezählt werden Abrufe, die danach angefragt wurden'
          + (dashEpochLs.has(v) ? ' · Seitenmeldungen loadstart ' + dashEpochLs.get(v).n + ' (nur Diagnose)' : ''));
        b.list.forEach((e, i) => {
          const r = b.res[e.key] || {};
          L.push('DASH-Stückprüfung ' + (i + 1) + '/' + b.list.length + ': Treffer ' + (r.hits || 0) + ' · Darstellungen mit Treffern ' + (r.reps || 0) +
            ' · längste Folge ' + (r.run || 0) + ' · Init-Abrufe ' + (e.p.dashInit || 0) + ' · prüfbare Darstellungen ' + (e.p.dashIdx ? e.p.dashIdx.reps.length : 0) + (e.p.dashIdx && e.p.dashIdx.time ? ' (Zeitgrenze)' : '') +
            ' · Ergebnis ' + (r.state === 'bound' ? 'Netzfolge passt' : r.state || '?') + ' (' + (r.reason || '?') + ')' +
            // Beleg am Videoelement (src/062): fester Grund und zwei Zählungen
            (r.proof ? ' · am Video ' + (r.proof.ok ? 'belegt' : 'nicht belegt: ' + r.proof.reason) + ', Pufferkanten passend ' + r.proof.n + ' daneben ' + r.proof.off : '') +
            (r.unknownStart ? ' · Anfragebeginn unbekannt ' + r.unknownStart + ' (start-unknown, nicht gezählt)' : '') +
            // S3g: S3-Vorprüfung dieses MPD (am gelesenen Text, src/039) – fester Code, auch wenn es (noch) nicht gebunden ist
            ' · Vorprüfung ' + (!e.p.dashFp || e.p.dashFp.error ? 'nicht prüfbar' + (e.p.dashFp && /^[a-z0-9-]{1,40}$/.test(e.p.dashFp.error || '') ? ' (' + e.p.dashFp.error + ')' : '')
              : e.p.dashFp.gate && e.p.dashFp.gate.ok ? 'bestanden' : dashGateCode(e.p.dashFp.gate && e.p.dashFp.gate.reason)
                // S4b-5: derselbe Grund, den dashplan des Helfers melden würde (fester Code), und die blockierende Spur
                + (e.p.dashFp.gate && /^[a-z0-9-]{1,40}$/.test(e.p.dashFp.gate.code || '') ? ' (Helfer ' + e.p.dashFp.gate.code.replace(/-/g, '_')
                  + (e.p.dashFp.gate.needs ? ' · nur mit neuem Kadri Helper: ' + (e.p.dashFp.gate.needs === 'webm' ? 'WebM VP9/Opus' : 'Rundungsfugen') : '')
                  + (e.p.dashFp.gate.track ? ' · ' + e.p.dashFp.gate.track + ': ' + (e.p.dashFp.gate.detail || []).filter((x) => /^[a-z-]{1,30}$/.test(x)).join(',') : '') + ')' : '')));
          // Nur Anzeige (src/062 dashProofView): Länge und Pufferkanten ganz ohne Abrufe betrachtet – dafür gibt es kein Angebot
          const pv = !(r.proof && r.proof.ok) && dashProofView(v, e.p);
          // Bildvergleich (src/129): fester Grund und Zählungen
          if (r.pics && r.pics.reason !== 'laenge') { const pr = dashPicRec.get(v); L.push('DASH-Bildvergleich ' + (i + 1) + '/' + b.list.length + ': ' + (r.pics.ok ? 'passt' : 'nicht belegt: ' + r.pics.reason) + ' · gleiche Bilder ' + (r.pics.hits || 0) +
            ' · andere ' + (r.pics.bad || 0) + ' · ohne Aussage ' + (r.pics.calm || 0) + (pr ? ' · gemerkt ' + pr.notes.length + ' · gelesene Stücke ' + pr.segs + ' (' + Math.round(pr.read / 1024) + ' KB)' : '') + ' · Pufferkanten passend ' + r.pics.n + ' daneben ' + r.pics.off +
            (e.p.dashFp && e.p.dashFp.multi ? ' · Server-Auswahlen im Manifest ' + dashPicAlts(e.p).length + ', verglichen Nr. ' + (dashPicAlts(e.p).indexOf(r.pics.alt || '-') + 1 || '-') : '')); }
          if (pv) L.push('DASH-Puffer ' + (i + 1) + '/' + b.list.length + ' (nur Anzeige): Länge weicht ' + Math.abs(pv.dur).toFixed(2) + ' s ab · Pufferkanten ' + pv.edges +
            ' · auf Enden von Bildstücken ' + pv.video + ' · von Tonstücken ' + pv.audio + ' · zufällig wären ' + pv.chance + ' %');
        });
        // Stufe-1-Diagnose: jeder vom Beobachter seit dem Videostart gemeldete Abruf stufenweise gegen dieses MPD
        // (src/038 dashDiagClassify). Nur Zählungen; nur „exakt“ zählt für die Netzfolge.
        const from = dashFromOf(v), now = dashNow();
        b.list.forEach((e, i) => {
          const c = { exact: 0, query: 0, host: 0, number: 0, none: 0, init: 0, 'init-query': 0, 'init-host': 0 };
          let n = 0, noneMedia = 0, unk = 0;
          const miss = [];
          recentRes.forEach((x) => {
            if (resAt(x) === null) { unk++; return; }   // S4b-6 P1: Anfragebeginn unbekannt – nicht zugerechnet, eigens gezählt
            if (!dashHitAdmit(x, from, now)) return;   // (P0-B NO-GO: gemeinsamer Evidenzvertrag, src/038)
            n++;
            let k = 'none';
            try { if (e.p.dashIdx) k = dashDiagClassify(e.p.dashIdx, x.k); } catch (er) {}
            c[k] = (c[k] || 0) + 1;
            if (k === 'none' && /^(xmlhttprequest|fetch|other|video|audio)$/.test(x.it || '')) noneMedia++;
            if (k === 'none' && /^(xmlhttprequest|fetch|video|audio)$/.test(x.it || '')) miss.push(x.k);
          });
          L.push('DASH-Abgleich ' + (i + 1) + '/' + b.list.length + ' (Beobachter-Abrufe seit Videostart ' + n +
            (recentRes.length >= 800 && dashHitAdmit(recentRes[0], from, now) ? ', ältere nicht mehr gespeichert' : '') + '): Stücke exakt ' + c.exact +
            ' · nur Query abweichend ' + c.query + ' · gleicher Pfad, anderer Host ' + c.host + ' · Muster passt, Nummer/Zeitleiste abweichend ' + c.number +
            ' · kein struktureller Treffer ' + c.none + ' (davon xhr/fetch/other/Medien ' + noneMedia + ') · Init exakt ' + c.init +
            ' · Init nur Query abweichend ' + c['init-query'] + ' · Init anderer Host ' + c['init-host'] + ' · für die Netzfolge zählt nur exakt' + (unk ? ' · Anfragebeginn unbekannt ' + unk + ' (start-unknown, nicht gezählt)' : ''));
          // Abrufe ohne Treffer: nur ihre Form (Zeichenart und Länge je Pfadteil), nie Adresse, Host oder Nummer
          if (miss.length && !c.exact) {
            const d = dashDiagUnmatched(e.p.dashIdx, e.key, miss);
            L.push('DASH-Abgleich Form ' + (i + 1) + '/' + b.list.length + ': Vorlage ' + (d.tpl.join(' | ') || '-') + ' · ohne Treffer ' + d.n + ': ' + d.shapes.join(' | ') +
              ' · vom Server der Vorlage ' + d.tplHost + ' · vom Server des Manifests ' + d.docHost + ' · mit einer Stückzeit der Zeitleiste ' + d.time);
          }
        });
      } catch (e) {}
    } else L.push('Video-Element: keines');
    // Beobachter (PerformanceObserver, laufend mitgezählt) – getrennt vom Zeitleisten-Puffer unten (beim Aufruf gelesen)
    try {
      const st = v ? startAt.get(v) : 0, from = v ? dashFromOf(v) : Infinity, nowD = dashNow(), since = {};
      let ns = 0, cand = 0, unkObs = 0;
      obsRes.log.forEach((x) => {
        if (resAt(x) === null) { unkObs++; return; }
        if (!dashHitAdmit(x, from, nowD)) return;   // (P0-B NO-GO: gemeinsamer Evidenzvertrag, src/038)
        ns++;
        const k = x.a + ':' + x.x;
        since[k] = (since[k] || 0) + 1;
        if (/^(xhr|fetch|other|video|audio)$/.test(x.a) && /^(ohne-endung|stueck|mp4|webm|andere)$/.test(x.x)) cand++;
      });
      L.push('Ladevorgänge hier (Beobachter, laufend gezählt, Hauptthread dieses Fensters): gesamt ' + obsRes.n + ' (' + anonCount(obsRes.total) + ')' +
        (v ? ' · seit Videostart' + (st ? '' : ' (Start unbekannt, seit Seitenwechsel)') + ' ' + ns + (obsRes.dropped && obsRes.log.length && dashHitAdmit(obsRes.log[0], from, nowD) ? ', ältere verworfen' : '') +
          ' (Art:Endung: ' + anonCount(since) + ') · Medien-Kandidaten seit Videostart ' + cand +
          (unkObs ? ' · Anfragebeginn unbekannt ' + unkObs + ' (start-unknown)' : '') : '') +
        ' · nicht sichtbar: Abrufe aus Workern, anderen Fenstern, WebSocket/WebRTC');
    } catch (e) {}
    let rs = [];
    try { rs = performance.getEntriesByType('resource'); } catch (e) {}
    const now = performance.now(), cls = {};
    rs.forEach((e) => {
      if (!/^(xmlhttprequest|fetch|video|audio|other)$/.test(e.initiatorType) || now - e.startTime > 120000) return;
      const k = (e.initiatorType === 'xmlhttprequest' ? 'xhr' : e.initiatorType) + ':' + anonExt(e.name);
      cls[k] = (cls[k] || 0) + 1;
    });
    L.push('Ladevorgänge hier (Zeitleisten-Puffer, beim Aufruf gelesen, letzte 2 min, Art:Endung): ' + anonCount(cls) + ' · Zeitleiste ' + rs.length + (rs.length >= 250 ? ' (voll – Neueres fehlt evtl.)' : ''));
  }
  function diagAnon() {
    try { return buildAnonReport(); } catch (e) { return 'Kadri – anonymisierte Diagnose: Fehler'; }
  }
  function diagBrowser() {
    const ua = navigator.userAgent, bm = /(Chrome|Firefox)\/(\d+)/.exec(ua);
    return (bm ? bm[1] + ' ' + bm[2] : '?') + (/Android/.test(ua) ? ' · Android' : '');
  }
  // Stand eines Players (nur Zustände, feste Texte und Zählwerte)
  let lastPlayer = null;
  function anonPlayer(L, p) {
    const v = p.vid;
    L.push('Player: offen · Modus ' + modeText(p) + ' · Wiedergabe ' + (p.hls ? 'hls' : anonKind(p.cur || '')) +
      (v ? ' · Bereitschaft ' + v.readyState + (v.error ? ' · Fehler ' + v.error.code : '') + ' · Auflösung ' + Math.min(v.videoWidth || 0, v.videoHeight || 0) + 'p (' + (v.videoWidth || 0) + '×' + (v.videoHeight || 0) + ')' : '') +
      ' · Helfer-Downloads ' + (p.hdl ? (p.hdl.ok ? 'unterstützt (HLS ' + (p.hdl.hls ? 'ja' : 'nein') + ', DASH ' + (p.hdl.dash ? 'ja' : 'nein') + ')' : p.hdl.pending ? 'wird geprüft' : 'nicht bestätigt') : '-'));
    // H2-C: kontrollierte MP4 – nur Zustand, Weg und Zählwerte; Gründe sind feste Texte, trotzdem geschrubbt
    if (p.ctl || p.ctlWhy) {
      const cs = p.ctl && p.ctl.stats;
      L.push('MP4 kontrolliert: ' + (cs ? cs.state + ' · ' + (cs.path || '-') + (cs.index ? ' (' + cs.index + ')' : '') + ' · ' + anonScrub(cs.codecs || '-') +
        (cs.cred ? ' · ' + cs.cred : '') + ' · ' + cs.requests + ' Abrufe · ' + Math.round(cs.read / 1024) + ' KiB gelesen · Puffer max ' + cs.maxBuffered + ' s' +
        (cs.via ? ' · Leseweg ' + cs.via : '') + (cs.maxInflight > 1 ? ' · bis ' + cs.maxInflight + ' zugleich' : '') +
        (p.ctl.speed > 0 && p.ctl.duration > 0 ? ' · Leitung etwa ' + (p.ctl.speed * 8e-6).toFixed(1) + ', Film ' + (p.ctl.total / p.ctl.duration * 8e-6).toFixed(1) + ' Mbit/s' : '') +
        (GECKO ? ' · Video der Seite ' + (origParked(p.orig) ? 'geparkt' : p.parks ? 'war geparkt' : 'nicht geparkt') : '') + (cs.retries ? ' · ' + cs.retries + ' Wiederholungen' : '') + (cs.gaps ? ' · ' + cs.gaps + ' Netzaussetzer überbrückt (längster ' + Math.round(cs.gapMs / 1000) + ' s)' : '') : 'abgelehnt · ' + anonScrub(p.ctlWhy)));
    }
    if (p.mode === 'direct') L.push('Direktmodus: Original der Seite, Spulen ' + (p.directNow && p.directNow() ? 'frei' : 'nur im geladenen Teil') + ' · Beleg: ' + elemWhy + (p.directWhy ? ' · Grund: ' + anonScrub(p.directWhy) : ''));
    if (p.waits !== undefined) {
      let q = null; try { q = (p.mode === 'direct' ? p.orig : v).getVideoPlaybackQuality(); } catch (e) {}
      L.push('Wiedergabe: ' + p.waits + '× gestockt' + (p.waitLeft.length ? ' (Vorrat dabei ' + p.waitLeft.join(', ') + ' s)' : '') + (q && q.totalVideoFrames ? ' · ' + q.totalVideoFrames + ' Bilder, ' + q.droppedVideoFrames + ' verworfen' : '') +
        (p.mirrorFix ? ' · ' + p.mirrorFix + '× neu verbunden' : '') + (GECKO ? ' · Beleg am Video der Seite: ' + (origProvenFile(p.orig) ? 'eine Datei' : elemWhy || '-') : ''));
    }
    if (p.authProbeSkipped) L.push('Angemeldete Typprobe: ausgelassen (kein verwertbarer Zweck)');
    [['Originalvideo', p.media && p.media.orig], ['eigener Player', p.media && p.media.own]].forEach((c) => {
      if (!c[1]) return;
      let snap = [];
      try { snap = mediaRegistry.snapshot(c[1]); } catch (e) {}
      L.push('Quellen ' + c[0] + ' (' + snap.length + '):');
      anonSnapLines(L, snap);
      // was der eigene Player selbst belegt hat, aber die Auswahl am schwebenden Knopf (Originalvideo) nicht sieht
      try { L.push('  Auswahl MP4: ' + anonPick(selectDownloads(snap, { supported: true })) + ' · Stream: ' + anonPick(selectStreams(snap, { hls: true })) +
        ' · DASH: ' + anonPick(selectDashStreams(snap))); } catch (e) {}
    });
    if (FF_MOBILE) L.push('Firefox auf dem Handy: Videobilder kopierbar: ' + ffPicWhy(p.mode === 'own' && v || p.orig) + (p.prevFine ? ' · Zwischenbilder der Lupe: ' + p.prevFine : ''));   // (nur feste Texte)
    if (probeSaw) L.push('Letzte Leseprobe: ' + probeSaw);
  }
  function keepLastPlayer(p) { try { const L = []; anonPlayer(L, p); lastPlayer = { at: Date.now(), L: L }; } catch (e) {} }
  function buildAnonReport() {
    const L = [];
    L.push('Kadri – anonymisierte Diagnose · ' + (typeof KADRI_VERSION !== 'undefined' ? 'Kadri ' + KADRI_VERSION + ' · ' : '') + 'Skript 19.59');
    L.push('Browser: ' + diagBrowser() + ' · Fenster: ' + (IN_FRAME ? 'eingebettet' : 'Hauptseite') +
      ' · Videos auf der Seite: ' + allVideos().length);
    try { diagFrameSources(L); } catch (e) { L.push('Fenster/Quellen: Fehler'); }
    if (vp) anonPlayer(L, vp); else L.push('Player: geschlossen');
    // Der Player ist beim Aufruf der Diagnose meist schon zu: Stand beim letzten Schließen (nur dieses Dokument, nur im Speicher)
    if (!vp && lastPlayer) { L.push('Letzter Player, geschlossen vor ' + Math.round((Date.now() - lastPlayer.at) / 1000) + ' s:'); lastPlayer.L.forEach((x) => L.push('  ' + x)); }
    // Netzwerk: Art und Rolle der beobachteten Adressen (Rolle aus gelesenen Listen, sonst eindeutige Muster) – nur Zählungen
    const roles = {};
    let net = [];
    try { net = recent(); } catch (e) {}
    // (gelesenes DASH-Manifest: Art nach dem Inhalt, nicht nach der Endung der Adresse)
    net.forEach((u) => { let r = 'unknown'; try { r = mediaRoleHint(u); } catch (e) {} const k = (r === 'manifest' ? 'dash' : anonKind(u)) + ':' + r; roles[k] = (roles[k] || 0) + 1; });
    L.push('Netzwerk (zuletzt beobachtet, Art:Rolle): ' + (Object.keys(roles).sort().map((k) => k + ' ×' + roles[k]).join(', ') || '-') +
      ' · Listen gelesen ' + plInfo.size + ' (davon DASH-Manifeste ' + new Set(dashInfo.values()).size + ')' +
      ' · Rollen aus Listen ' + plParts.size + (Object.keys(dashRejected).length ? ' · MPD-Texte verworfen: ' + anonCount(dashRejected) : ''));
    // S4b-3: Relay-Spur (Hauptfenster ↔ eingebettetes Fenster): Zeit relativ zum ersten Eintrag, Kennung, Schritt, Code
    try {
      const tr0 = fuiTrace.length ? fuiTrace[0][0] : 0;
      L.push('Relay-Spur (' + fuiTrace.length + '): ' + (fuiTrace.length ? fuiTrace.slice(-30).map((e) => '+' + (e[0] - tr0) + 'ms ' + e[1] + ' ' + e[2] + (e[3] ? '(' + e[3] + ')' : '')).join(' | ') : '-'));
    } catch (e) {}
    L.push('Speichern im Browser: ' + bsDiagText());
    L.push('Browser-Download: ' + bfDiagText());
    L.push('Helfer-Downloads (jüngste zuerst): ' + (hdlDiags.length ? '' : '-'));
    hdlDiags.forEach((d, i) => L.push(' ' + (i + 1) + '. ' + hdlDiagText(d)));
    return anonScrub(L.join('\n'));
  }
  // Gleiche Gültigkeit für laufende Kurzbefehle und sichtbare Texte. Keine neue Abfrageschleife.
  function watchCopyContext(invalidate, link) {
    const v = diagVideo();
    const href = location.href, selected = active, count = lastVidCount;
    const sheet = link && (pageDlHist || pageDlBack);
    const player = vp, url = vp && vp.cur, video = vp && vp.vid;
    const media = Array.from(new Set([v, vp && vp.orig, video].filter(Boolean)),
      el => ({ el, src: el.src, current: el.currentSrc, stream: el.srcObject, connected: el.isConnected }));
    const events = new AbortController();
    const options = { signal: events.signal };
    function stop() { events.abort(); }
    function changed(e) {
      // „Teilen“ läuft vor pageDlClose. Nur das Zurück des eigenen Blatts auf dieselbe
      // Adresse ausnehmen. Alle anderen Verlaufswechsel verwerfen die Auswahl.
      if (sheet && href === location.href && (pageDlReturns.get(e) === sheet ||
        (e.type === 'currententrychange' && e.navigationType === 'traverse' &&
         pageDlBack === sheet && pageDlHistTok() !== sheet))) return;
      stop();
      invalidate();
    }
    for (const { el } of media) {
      el.addEventListener('emptied', changed, options);
      el.addEventListener('loadstart', changed, options);
    }
    addEventListener('popstate', changed, options);
    addEventListener('hashchange', changed, options);
    addEventListener('pagehide', changed, options);
    if (window.navigation) window.navigation.addEventListener('currententrychange', changed, options);
    const valid = () => !events.signal.aborted && href === location.href && selected === active &&
      count === lastVidCount && player === vp && url === (vp && vp.cur) && video === (vp && vp.vid) &&
      media.every(({ el, src, current, stream, connected }) => el.src === src && el.currentSrc === current &&
        el.srcObject === stream && el.isConnected === connected);
    return { stop, valid };
  }

  // Eine Sitzung pro Dokument. Ein laufender Browserauftrag überlebt den Dialog.
  function closeDiag(container = root) {
    if (pendingShortcut) { pendingShortcut.stop(); pendingShortcut = null; }
    if (diagSession && (container === root || container.contains(diagSession.box))) diagSession.dispose();
  }
  addEventListener('pagehide', () => closeDiag());

  // Nur der ausdrücklich angeforderte Text, nie ein Vollbericht oder ein Seitenfeld.
  function manualCopy(text, allowed) {
    try {
      showDiagBox({ text, allowed });
    } catch (e) {
      closeDiag();
      toast('Kopieren nicht möglich');
    }
  }

  function showDiagBox(manual) {
    ui();
    closeDiag();
    const previous = root.activeElement || document.activeElement;
    const box = h('div', { class: 'diag', role: 'dialog', 'aria-labelledby': 'diag-title' });
    const label = manual && manual.allowed ? 'Link' : 'Diagnosebericht';
    const ta = h('textarea', { readonly: 'readonly', spellcheck: 'false', 'aria-label': label });
    const status = h('div', { role: 'status' });
    const copy = h('button', { class: 'dfull' }, 'Vollständige Diagnose kopieren (mit Adressen)');
    const anon = h('button', { class: 'danon' }, 'Anonymisiert kopieren');
    const close = h('button', null, 'Schließen');
    let snapshot, state = clipboardBusy ? 'prior' : 'idle';

    function remember() {
      if (snapshot) snapshot.stop();
      snapshot = watchCopyContext(invalidate, manual && manual.allowed);
    }
    function check() {
      if (!box.isConnected) { dispose(); return; }
      if (snapshot && (!snapshot.valid() || (manual && manual.allowed && !manual.allowed(ta.value)))) invalidate();
    }
    function invalidate() {
      if (!snapshot) return;
      if (manual) { dispose(); return; }
      snapshot.stop();
      snapshot = null;
      ta.value = '';
      state = 'idle';
      render('Seite oder Video gewechselt. Bitte neu auswählen.');
    }
    function dispose() {
      if (diagSession !== session) return;
      if (snapshot) snapshot.stop();
      diagSession = snapshot = null;
      ta.value = status.textContent = '';
      box.remove();
      if (previous && previous.isConnected) previous.focus({ preventScroll: true });
    }

    // Volltexte nur direkt im echten Klick. Höchstens eine anonyme Folgekopie,
    // nur solange die Auswahl noch gilt. Die Browseraktivierung kann dann fehlen.
    function render(message) {
      copy.disabled = clipboardBusy;
      anon.disabled = state === 'queued' || state === 'anon';
      status.textContent = [message && tr(message),
        clipboardBusy && state !== 'queued' && tr('Kopie läuft. Schließen bricht sie nicht ab.')].filter(Boolean).join(' ');
    }
    function finished(ok, okMsg) {
      check();
      if (diagSession !== session) return;
      const action = state;
      state = 'idle';
      if (action === 'queued') {
        submit(false);
      } else if (action === 'prior' && okMsg && snapshot) {
        render(ok ? okMsg : 'Vorherige Kopie fehlgeschlagen.');
      } else if (action === 'prior' || !snapshot) {
        render(snapshot ? 'Vorheriger Kopiervorgang beendet.' : 'Seite oder Video gewechselt. Bitte neu auswählen.');
      } else if (ok) {
        render(action === 'full' ? 'Vollständige Diagnose kopiert – enthält Adressen, nur bewusst weitergeben'
          : 'Anonymisierte Diagnose kopiert');
      } else {
        ta.select();
        render('Bitte manuell kopieren. In der Zwischenablage kann noch die Vollfassung stehen.');
      }
    }
    function submit(full) {
      state = full ? 'full' : 'anon';
      writeClipboard(ta.value);
      if (clipboardBusy) render();
    }
    function choose(full) {
      if (diagSession !== session || !box.isConnected || (full ? copy : anon).disabled) return;
      try {
        ta.value = full ? fullReport() : diagAnon();
        remember();
      } catch (e) {
        if (snapshot) snapshot.stop();
        snapshot = null;
        ta.value = '';
        state = 'idle';
        render('Diagnose konnte nicht erstellt werden');
        return;
      }
      ta.select();
      if (!clipboardBusy) submit(full);
      else {
        state = 'queued';
        render('Noch nicht kopiert. Die anonyme Kopie folgt nach der laufenden Kopie, solange der Bericht offen bleibt.');
      }
    }
    const session = { box, dispose, check, finished };
    diagSession = session;
    const buttons = h('div', { class: 'db' });
    if (manual) {
      const title = manual.allowed ? 'Link manuell kopieren' : 'Anonyme Diagnose manuell kopieren';
      box.append(h('div', { class: 'dh', id: 'diag-title' }, title));
      ta.value = manual.text;
      manual.text = '';
      status.textContent = tr('Nicht automatisch kopiert. Markierung lange drücken oder Strg+C verwenden.');
      ta.addEventListener('copy', e => {
        check();
        if (diagSession !== session) e.preventDefault();
        e.stopPropagation();
      });
    } else {
      box.append(h('div', { class: 'dh', id: 'diag-title' }, 'Video-Assistent · Diagnose'),
        h('div', null, 'Die Vollfassung enthält Hosts, Pfade und ggf. IDs. Vor dem Teilen prüfen.'));
      ta.value = diagAnon();
      copy.addEventListener('click', (e) => { if (e.isTrusted === true) choose(true); });
      anon.addEventListener('click', () => choose(false));
      buttons.append(anon, copy);
      render();
    }
    remember();
    close.addEventListener('click', dispose);
    box.addEventListener('keydown', e => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); dispose(); }
    });
    ta.addEventListener('contextmenu', (e) => e.stopPropagation());
    buttons.append(close);
    box.append(ta, status, buttons);
    // Im Vollbild sind Geschwister des Players weder sichtbar noch anklickbar.
    const container = (vp && vp.layer && vp.layer()) || root;
    container.append(box);
    attachHost();
    if (!hostEl || !hostEl.isConnected || !box.getBoundingClientRect().height) throw new Error('Fenster nicht sichtbar');
    ta.focus({ preventScroll: true });
    if (manual) ta.select();
  }
  function fullReport() {
    const v = diagVideo();
    return diag(v, resolve(v)) + '\n' + videoReport();
  }
  function openDiag() {
    try {
      showDiagBox();
    } catch (e) {
      closeDiag();
      // Auch ohne sichtbaren Dialog nur die anonymisierte Fassung ausgeben.
      const t = diagAnon();
      try { prompt('Anonymisierte Diagnose – alles markieren und kopieren:', t.replace(/\n/g, ' | ')); }
      catch (e2) { try { alert(t); } catch (e3) {} }
    }
  }
  try {
    const reg = (typeof GM_registerMenuCommand === 'function' && GM_registerMenuCommand) ||
      (typeof GM !== 'undefined' && GM && typeof GM.registerMenuCommand === 'function' && GM.registerMenuCommand);
    if (reg) reg(window.top === window ? 'Diagnose anzeigen' : 'Diagnose anzeigen (eingebettet: ' + location.hostname + ')', openDiag);
  } catch (e) {}

  // ---------- Vollständige Diagnose (nur auf ausdrückliche Auswahl) ----------
  function modeText(p) {
    return p.mode === 'own' ? 'eigener Player' : p.mode === 'capture' ? 'Spiegelung' : p.mode === 'direct' ? 'Original der Seite (' + (p.directFull ? 'voll' : 'begrenzt') + ' bedienbar)' : '-';
  }
  function diag(v, r) {
    return maskUrls([
      'Video-Assistent 19.60',
      'Seite: ' + diagUrl(location.href),
      'Video-src: ' + (v ? diagUrl(v.currentSrc || v.src).slice(0, 90) : 'kein Video'),
      'Ergebnis: ' + (r.how || 'nichts') + (r.best ? ' – ' + diagUrl(r.best).slice(0, 110) : ''),
      'Zuordnung über: ' + (lastVia || '-') + ' | Laufendes Video: ' + (function () { const f = assetFor(v); return (f.asset || '-') + ' (' + f.via + (f.sure ? ', sicher' : '') + ')'; })() +
        ' | geladene Videos: ' + Array.from(assetHits.keys()).slice(-4).map((a) => a + '×' + assetHits.get(a).length).join(', '),
      'Link zum Video: ' + (function () { try { const u = postUrlFor(v); return diagUrl(u) + ' (' + (postUrlFor.via || '-') + ') | Video-ID im Kasten: ' + (fbVideoId(v) || '-'); } catch (e) { return '-'; } })(),
      'Spiegeln: ' + (vp && vp.mode === 'capture' ? 'aktiv, ' + (vp.mirrorFix || 0) + '× neu verbunden' + (vp.mirrorWhy ? ' (zuletzt: ' + vp.mirrorWhy + ')' : '') : (FB_MIRROR ? 'bereit' : 'aus')),
      'Puffer-Spur: ' + (function () { if (!v) return '-'; const m = creditsFor(v, 0); const l = (bufCredit.get(v) || []).length; return l + ' Zuwächse | ' + (Array.from(m.entries()).map((e) => e[0].slice(-6) + ':' + e[1].toFixed(1)).join(', ') || '-'); })(),
      'HD nachladen: ' + hdLog + ' | Weiterleitung: ' + lastResolve + (PH ? ' | Seite-A-MP4: ' + phLog : '') + (IG ? ' | Instagram-MP4: ' + igLog : '') + (TT ? ' | TikTok: ' + ttLog + ' · ' + diagUrl(ttPostUrl(v)) : ''),
      'Öffnen (zuletzt): ' + (function () {
        const o = openTimes;
        if (!o) return '-';
        const ms = (x) => (x ? Math.round(x - o.t0) + ' ms' : '–');
        return 'sichtbar nach ' + ms(o.vis) + ' · Bild der Seite live nach ' + ms(o.live) + ' · eigenes Video nach ' + ms(o.own) +
          ' · ' + (o.how || '-') + (o.swap ? ' nach ' + ms(o.swap) : '') + (typeof o.gap === 'number' ? ' (Abstand ' + Math.abs(o.gap).toFixed(2) + ' s)' : '');
      })(),
      'Zuletzt geöffnet: ' + (lastIntent.t ? Math.round((Date.now() - lastIntent.t) / 1000) + ' s her | ' + lastIntent.how + ' | ' + hostOf(lastIntent.url) + ' ' + urlTail(lastIntent.url, 50) : '-'),
      'Nächstes-Reel-Countdown abgebrochen: ' + nextCancels + '×',
      'Bild-in-Bild: Browser ' + (document.pictureInPictureEnabled ? 'kann es' : 'kann es für Webseiten nicht (nur Wischen zum Startbildschirm)') +
        ' | im Player: ' + (vp ? (vp.pipOk ? 'erlaubt' : 'aus') + ' (' + (vp.mode === 'capture' ? 'gespiegelt' + (kadriPage() ? ', Schild' : '') : modeText(vp)) + ')' : 'zu') +
        ' | Helfer-Download: ' + (hdlDiags.length ? hdlDiags.map(hdlDiagText).join(' || ') : '-') +
        ' | Vorschau (' + (CONFIG.seekPreview === 'thumb' ? 'kleines Bild' : 'im Bild') + '): ' + (vp ? (vp.prevWhy || (vp.mode === 'own' ? 'noch nicht gespult' : vp.fbPrev && (vp.fbBad || []).indexOf(vp.fbPrev) < 0 ? 'Bilder aus der MP4 (gespiegelt)' : 'nur Zeit (gespiegelt)')) : '-') +
        (vp && vp.prevFirst ? ' · erstes Bild nach ' + (vp.prevFirst / 1000).toFixed(1) + ' s' : '') + (vp && vp.prevMiss ? ' · ' + vp.prevMiss + '× ohne Bild' : '') +
        (vp && vp.prevStat ? ' · ' + vp.prevStat.n + ' Bilder gelesen, je ' + Math.round(vp.prevStat.ms / vp.prevStat.n) + ' ms und ' + Math.round(vp.prevStat.b / vp.prevStat.n / 1024) + ' KB, gezeigt direkt ' + vp.prevStat.code + ' · über Element ' + vp.prevStat.el : '') + (vp && vp.prevFine ? ' · Zwischenbilder der Lupe ' + vp.prevFine : '') +
        (FF_MOBILE ? ' · Firefox auf dem Handy: Videobilder kopierbar ' + ffPicWhy(vp ? (vp.mode === 'own' && vp.vid || vp.orig || active) : active) : '') +
        // H2 (b): natives Laden eigener Quellen (nur Zustand und Grund – keine Adressen)
        ' | Natives Laden: ' + (NATIVE_NET_START ? 'erlaubt (Userscript)' : 'gesperrt (H2)' + (vp && vp.nativeWhy ? ' · ' + vp.nativeWhy : '') +
          (vp && vp.viewOnly ? ' · gespiegelt ohne Steuerung' : '')) +
        (vp && vp.curViaSession ? ' · Quelle mit angemeldetem Einmalbeleg' : '') +
        // H2-C: kontrollierte MP4 (Zustand, Weg, Zählwerte – keine Adressen)
        ' | MP4 kontrolliert: ' + (vp && vp.ctl ? (function (s) {
          return s.state + ' · ' + (s.path || '-') + (s.index ? ' (' + s.index + ')' : '') + ' · ' + (s.codecs || '-') + (s.cred ? ' · ' + s.cred : '') + ' · ' + s.requests + ' Abrufe · ' +
            Math.round(s.read / 1024) + ' KiB gelesen · Puffer max ' + s.maxBuffered + ' s' + (s.via ? ' · Leseweg ' + s.via : '') + (s.retries ? ' · ' + s.retries + ' Wiederholungen' : '') + (s.gaps ? ' · ' + s.gaps + ' Netzaussetzer überbrückt (längster ' + Math.round(s.gapMs / 1000) + ' s)' : '');
        })(vp.ctl.stats) : vp && vp.ctlWhy ? 'abgelehnt · ' + vp.ctlWhy : '-') +
        (vp && vp.authProbeSkipped ? ' · angemeldete Typprobe ausgelassen (kein verwertbarer Zweck)' : '') +
        ' | Lupe: ' + (vp ? vp.lupeWhy || 'noch nicht gespult' : '-') + (vp && vp.scrubSizes ? ' | Bildgrößen beim Spulen: ' + vp.scrubSizes : '') + (vp && vp.subsWhy ? ' | Untertitel der Seite: ' + vp.subsWhy : ''),
      'Stream-Nachweis: ' + (r.proof || '-') + ' | Listen gelesen: ' + plInfo.size + ' | Stück-Ordner: ' + segHits.size +
        (function () { const p = playingStream(navAt); return p ? ' | lädt gerade: ' + hostOf(p.u) + ' ' + urlTail(p.u, 40) : ''; })(),
      'Kodierung: ' + (r.best ? encTag(r.best) || '-' : '-'),
      'IDs am Video: ' + (r.ids.slice(0, 12).join(', ') || '-'),
      'Meta-Einträge: ' + metaCount + ' (Schlüssel: ' + metaMap.size + ') | API-Antworten: ' + bodiesRead + ' | Netzwerk-Quellen: ' + sources.length,
      'Videos auf der Seite: ' + allVideos().length,
      'Browser: ' + diagBrowser(),
      'Reihenfolge beim Tippen (' + ((r.list || []).length) + '):',
    ].concat((r.list || []).map((x, i) => ' ' + (i + 1) + '. ' + x.how + ' | ' + typeShort(x.u) + ' | ' + hostOf(x.u) + ' ' + urlTail(x.u, 40)))
    .concat([
      'Netzwerk-Quellen (letzte 5):',
    ]).concat(recent().slice(-5).map((x) => ' - ' + typeShort(x) + ' | ' + hostOf(x) + ' ' + urlTail(x, 40)))
    .concat([
      'Adressen zu diesem Video (' + lastNear.length + '):',
    ]).concat(lastNear.slice(0, 12).map((c, i) =>
      ' ' + (i + 1) + '. ' + c.kind + ' ' + (c.res ? c.res + 'p' : '?') + ' | ID ' + (c.asset || '-') + ' | ' + (c.tag || 'kein Tag').slice(0, 50) + ' | ' + String(c.from || '').slice(0, 40)
    )).join('\n'));
  }
  // Kadri: page.js hebt seine letzten Meldungen auf – jetzt, wo alles bereit ist, noch einmal schicken lassen
  // (in eingebetteten Fenstern startet Kadri erst, wenn ein Video auftaucht). Muss die letzte Anweisung bleiben.
  if (IS_KADRI) { try { document.dispatchEvent(new Event('kadri-hello')); } catch (e) {} }
})();
