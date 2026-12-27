  // Nur für die ausdrückliche App-Auswahl (Videoknopf oder Menü). Die Freigabe
  // bleibt an Ursprung und Ziel gebunden, auch beim verzögerten Intent-Versuch.
  async function sendVideoToApp(v, current, { url, lookup, beforeOpen, message }) {
    if (!current()) return;
    // Bei gespiegelten Beiträgen liefert der Adapter direkt die fertige Adresse.
    if (lookup) {
      toast('Suche die Videodatei …');
      url = await lookup(v, current);
      if (!current()) return;
      if (!url) { toast('Keine Videodatei gefunden'); return; }
    }
    const allowed = mediaOutputFor(url, current, v);
    if (!allowed()) { toast('Keine Quelle für dieses Video gefunden'); return; }
    let target = url;
    if (!lookup && needsResolve(url)) {
      toast('Bereite Video vor …');
      target = await finalUrl(url, allowed);
      if (!current()) return;
      if (!target || !allowed(target)) {
        toast('Videoadresse konnte nicht bestätigt werden. App wurde nicht geöffnet.');
        return;
      }
    }
    if (beforeOpen) beforeOpen();
    const hint = message || (target !== url ? 'Wird im Videoplayer geöffnet (Weiterleitung aufgelöst) …' : '');
    openExternal(target, v, CONFIG.player, hint, null, allowed);
  }
  function openExternal(u, v, pkg, msg, fallback, allowed = mediaOutputFor(u)) {
    if (!u || !allowed(u)) { toast('Keine Quelle für dieses Video gefunden'); return false; }
    try { if (v) v.pause(); } catch (e) {}
    toast(msg || 'Wird im Videoplayer geöffnet …');
    if (!allowed(u)) return false;
    const intent = intentUrl(u, pkg, fallback);
    lastIntent = { url: u, t: Date.now(), how: '' };
    // Weg 1: wie ein angetippter Link – funktioniert auch aus dem abgeschirmten Bereich zuverlässig
    let left = false;
    const onLeave = () => { left = true; };
    addEventListener('blur', onLeave, true);
    onVisChange(onLeave, true);
    try {
      const a = document.createElement('a');
      a.href = intent;
      a.rel = 'noreferrer';
      a.style.cssText = 'display:none';
      (root || document.documentElement).appendChild(a);
      if (allowed(u)) a.click();
      a.remove();
      lastIntent.how = 'Link';
    } catch (e) { lastIntent.how = 'Link-Fehler'; }
    // Weg 2: Hat sich nach kurzer Zeit nichts getan (keine App, keine Auswahl), direkt navigieren
    setTimeout(() => {
      removeEventListener('blur', onLeave, true);
      offVisChange(onLeave, true);
      if (left || document.hidden) { lastIntent.how += ' → Browser verlassen ✓'; return; }
      if (!allowed(u)) return;
      try { location.href = intent; lastIntent.how += ' → Weg 2'; } catch (e) { lastIntent.how += ' → Weg 2 Fehler'; }
      setTimeout(() => {
        if (!document.hidden && document.hasFocus()) {
          lastIntent.how += ' → nichts passiert';
          toast('Player hat sich nicht geöffnet – lange auf „Player" drücken und Diagnose schicken');
        }
      }, 1200);
    }, 900);
    return true;
  }
  // ---------- Direkter Download einer Videodatei ----------
  function fileNameFor(u) {
    const ext = ((String(u).split(/[?#]/)[0].match(/\.(mp4|webm|mov|m4v|mkv)$/i) || [0, 'mp4'])[1]).toLowerCase();
    const base = String(pageTitle() || pageHost()).replace(/[\\/:*?"<>|\u0000-\u001f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'video';
    return base + '.' + ext;
  }
  function saveBlob(blob, name) {
    const bu = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = bu; a.download = name; a.style.display = 'none';
    (document.body || document.documentElement).appendChild(a);
    a.click();
    setTimeout(() => { a.remove(); URL.revokeObjectURL(bu); }, 120000);
  }
  // Download über den Browser selbst (läuft im Download-Manager weiter, Seite darf zu).
  // Geht nur, wenn die Datei von derselben Seite kommt oder ihr Server sie als Download kennzeichnet.
  function nativeDownload(u, name) {
    const a = document.createElement('a');
    a.href = u; a.download = name; a.rel = 'noopener'; a.style.display = 'none';
    (document.body || document.documentElement).appendChild(a);
    a.click();
    setTimeout(() => a.remove(), 2000);
  }
  function sameOrigin(u) { try { return new URL(u, location.href).origin === location.origin; } catch (e) { return false; } }
  // Android-Browser öffnen Videodateien auch mit download-Attribut oft als Seite (z. B. nach Weiterleitung auf einen
  // anderen Server) – dort gibt es keinen verlässlichen „Im Browser herunterladen“-Weg
  function IS_ANDROID_UA() { try { return /Android/i.test(navigator.userAgent || ''); } catch (e) { return false; } }
  // Nur die Kopfzeilen abfragen (1 Byte): sagt der Server "Anhang/Download"?
  function probeAttachment(u) {
    return new Promise((resolve) => {
      const x = gmXhr();
      if (!x) { resolve(''); return; }
      let done = false, req = null;
      const fin = (v) => { if (done) return; done = true; clearTimeout(t); try { req && req.abort && req.abort(); } catch (e) {} resolve(v); };
      const t = setTimeout(() => fin(''), 6000);
      const look = (r) => {
        const hd = String((r && r.responseHeaders) || '');
        if (!hd) return;
        const ok = r.status >= 200 && r.status < 400;
        const attachment = /content-disposition:\s*attachment/i.test(hd) || /content-type:\s*application\/(octet-stream|force-download|x-download)/i.test(hd);
        fin(ok && attachment ? r.finalUrl || u : '');
      };
      try {
        // (Anmeldung/Cookies nur an die eigene Seite – fremde Server ohne)
        req = x({ method: 'GET', url: u, headers: { Range: 'bytes=0-0', Referer: mediaReferrer(u) }, anonymous: !sessionWish(u), kadriPurpose: 'attachment-probe',
          onreadystatechange: (r) => { if (r && r.readyState >= 2) look(r); },
          onload: (r) => { look(r); fin(''); }, onerror: () => fin(''), ontimeout: () => fin('') });
      } catch (e) { fin(''); }
    });
  }
  // true = Browser hat den Download übernommen
  async function browserDownload(u, allowed = mediaOutputFor(u)) {
    if (!allowed(u)) return false;
    const name = fileNameFor(u);
    if (sameOrigin(u)) { nativeDownload(u, name); return true; }
    const cands = [];
    // Viele Video-Seiten (KVS, "get_file") liefern mit download=true die Datei als Download aus
    if (/\/get_file\//i.test(u) && !/[?&]download=/i.test(u)) cands.push(u + (u.indexOf('?') < 0 ? '?' : '&') + 'download=true&download_filename=' + encodeURIComponent(name));
    cands.push(u);
    for (const c of cands) {
      if (!allowed(c)) return false;
      const target = await probeAttachment(c);
      if (target && allowed(c) && allowed(target)) { nativeDownload(c, name); return true; }
    }
    return false;
  }
  let dlBusy = false;
  function directDownload(u, onFail, allowed = mediaOutputFor(u)) {
    if (!allowed(u)) return;
    if (dlBusy) { toast('Download läuft schon …'); return; }
    dlBusy = true;
    const name = fileNameFor(u);
    let lastPct = -10;
    const prog = (e) => {
      if (!e || !(e.total > 0)) return;
      const pc = Math.floor(e.loaded / e.total * 100);
      if (pc >= lastPct + 10) { lastPct = pc; toast('Lade herunter … ' + pc + ' %'); }
    };
    const ok = (blob, target) => {
      dlBusy = false;
      if (!allowed(target)) return;
      saveBlob(blob, name);
      toast('Gespeichert in Downloads: ' + name);
    };
    const fail = () => { dlBusy = false; if (onFail) onFail(); };
    const big = (b) => b && b.size > 20000;   // winzige Antworten sind Fehlerseiten, kein Video
    // Nur OHNE Kadri-Brücke (Userscript-Manager ohne GM-Anfragen): normal über die Seite. In Kadri gibt es diesen Weg
    // nicht mehr (H1-Vertragsabschluss, Audit 619d387 #2): Er liefe am Schutz der Erweiterung vorbei (DNR-Sperrgrenze,
    // Sitzungsvertrag) und schickte Cookies auch dorthin, wo Kadri ablehnte oder den Ausgang nicht kennt.
    const viaPage = () => {
      if (!allowed(u)) { dlBusy = false; return; }
      fetch(u, { credentials: 'include', referrerPolicy: 'strict-origin-when-cross-origin' }).then(async (r) => {
        const target = r.url || u;
        if (!allowed(target)) { dlBusy = false; return; }
        if (!r.ok) { fail(); return; }
        const b = await r.blob();
        if (big(b)) ok(b, target); else fail();
      }).catch(fail);
    };
    toast('Download startet …');
    // Über die Brücke (Hintergrund): Sitzungswunsch nur für die eigene Site (ownSite, PSL), sonst ausdrücklich anonym
    const x = gmXhr();
    if (!x) { viaPage(); return; }
    // Jeder Fehler der Brücke endet hier – mit wahrheitsgemäßem Grund, ohne zweiten Netzweg (kein Ersatzabruf über die
    // Seite, kein anonymer Wiederholungsversuch). Gilt für Ablehnung, Netzschutz, Schutzfehler, gesperrte Weiterleitung,
    // Netzwerkfehler, Zeitüberschreitung und unbekannten Ausgang (Verbindung getrennt).
    const refused = (r) => {
      dlBusy = false;
      const why = typeof hdlDiagErr === 'function' ? hdlDiagErr(r) : '';
      toast('Download ' + (why ? (/^(nicht zulässig|gesperrt|abgebrochen|Fehler)/.test(why) ? why : 'fehlgeschlagen (' + why + ')') : 'fehlgeschlagen'));
    };
    try {
      x({ method: 'GET', url: u, responseType: 'blob', headers: { Referer: mediaReferrer(u) }, timeout: 0, anonymous: !ownSite(u), kadriPurpose: 'browser-download',
        onprogress: prog,
        onload: (r) => {
          const b = r && r.response, target = (r && r.finalUrl) || u;
          if (!allowed(target)) { dlBusy = false; return; }
          // HTTP-Fehler oder winzige Antwort: kein zweiter Versuch über die Seite (würde Cookies anders senden)
          if (r && r.status >= 200 && r.status < 300 && big(b)) ok(b, target); else fail();
        },
        onerror: refused, ontimeout: refused, onabort: fail });
    } catch (e) { refused({ kadriError: 'protection', error: 'senden' }); }
  }

  let lastIntent = { url: '', t: 0, how: '' };
  let tapAt = 0, openTimes = null;   // Zeitmessung beim Öffnen des Players (Diagnose)
  // Gemeinsame Sperre auch für Langdruck, Frame-Relay und Links. Kein Ersatzfeld im Seiten-DOM.
  let clipboardBusy = false, diagSession = null, pendingShortcut = null;
  async function writeClipboard(text, okMsg) {
    clipboardBusy = true;
    let ok = false;
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch (e) {}   // auch fehlende API und synchrone Ablehnung
    clipboardBusy = false;
    if (diagSession) diagSession.finished(ok, okMsg);
    else if (okMsg && pendingShortcut) {
      const { valid, stop, allowed } = pendingShortcut;
      pendingShortcut = null;
      const current = valid();
      stop();
      if (!current || (allowed && !allowed(text))) return;
      if (ok) toast(okMsg);
      else manualCopy(text, allowed);
    }
  }
  function copyText(text, okMsg, allowed) {
    if (allowed && !allowed(text)) return;
    if (clipboardBusy || diagSession) {
      toast(clipboardBusy ? 'Kopieren blockiert. Bitte laufende Kopie abwarten.' : 'Kopieren blockiert. Bitte zuerst den Dialog schließen.');
      return;
    }
    // Eine verspätete Ablehnung darf keine alte Auswahl erneut anzeigen.
    pendingShortcut = { allowed, ...watchCopyContext(() => { pendingShortcut = null; }, allowed) };
    return writeClipboard(text, okMsg);
  }

