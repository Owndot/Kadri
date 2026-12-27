  // may: Übergabeentscheidung aus handBack, vor jedem Seek und Play erneut geprüft (origStartGuard)
  function watchStall(o, may) {
    let last = o.currentTime, still = 0, n = 0;
    const iv = setInterval(() => {
      n++;
      const c = o.currentTime;
      // läuft, Video weg oder Entscheidung überholt (Quelle, Klassifikation, Element, Dokument, Epoche, neuer Player)
      if (c > last + 0.2 || !o.isConnected || !may()) { clearInterval(iv); return; }
      still++;
      if (still === 3) {
        // kleiner Sprung + Play: bringt hängende Web-Player meist wieder in Gang
        try {
          o.currentTime = c + 0.05;
          if (!may()) { clearInterval(iv); return; }
          const pr = o.play(); if (pr && pr.catch) pr.catch(() => {});
        } catch (e) {}
      }
      if (still >= 7 || n > 12) clearInterval(iv);
      last = c;
    }, 1000);
  }

  // Läuft UNSER Video im kleinen Fenster? (im Shadow-DOM meldet document nur den äußeren Wirt, nicht das Video selbst)
  function pipIsOurs(v) {
    try {
      if (root && root.pictureInPictureElement) return root.pictureInPictureElement === v;
      const d = document.pictureInPictureElement;
      return !!d && (d === v || d === hostEl);
    } catch (e) { return false; }
  }
  // ----- Reels: „Nächstes Reel in 3 … Abbrechen“ -----
  // Facebook zählt am Ende eines Reels selbst herunter und springt dann weiter – auch wenn das Video angehalten ist.
  // Solange der Player offen ist (und kurz danach), tippt das Skript sofort auf „Abbrechen“. Erkannt wird nur ein
  // kleiner Kasten mit Countdown (Reel/Video … Zahl) UND einem Abbrechen-Knopf – sonst wird nichts angetippt.
  const NEXT_RE = /(reel|video|clip)[^\n]{0,40}?\b\d{1,2}\s*(s|sek|sec)?\.?\s*$/i;   // „Next reel in 2“, „Nächstes Video in 3 s“
  const NEXT_WORD_RE = /(next|nächst|weiter|suivant|siguiente|próxim|prossim|następn|volgend|nästa|seuraava|sonraki|следующ|наступн|შემდეგ)|\bin\s+\d/i;
  const CANCEL_RE = /^(cancel|abbrechen|annuler|cancelar|annulla|anuluj|annuleren|avbryt|peruuta|iptal|zrušit|mégse|отмена|скасувати|취소|キャンセル|取消|إلغاء|ביטול|გაუქმება)$/i;
  let nextObs = null, nextOff = 0, nextQ = new Set(), nextT = 0, nextCancels = 0;
  function cancelIn(box) {
    if (!box || box.nodeType !== 1 || (hostEl && (box === hostEl || hostEl.contains(box)))) return false;   // nie im eigenen Player
    const txt = (box.textContent || '').trim();
    if (!txt || txt.length > 140) return false;
    const els = box.querySelectorAll('*');
    let btn = null;
    for (let i = 0; i < els.length && i < 60; i++) {
      const t = (els[i].textContent || '').trim();
      if (t && CANCEL_RE.test(t)) { btn = els[i].closest('[role="button"], button, a') || els[i]; break; }
    }
    if (!btn) return false;
    // Countdown-Text: der Rest ohne den Knopf
    const rest = txt.replace((btn.textContent || '').trim(), ' ').trim();
    if (!NEXT_RE.test(rest) || !NEXT_WORD_RE.test(rest)) return false;
    try { btn.click(); } catch (e) { return false; }
    nextCancels++;
    return true;
  }
  function nextScan() {
    nextT = 0;
    const q = Array.from(nextQ); nextQ.clear();
    for (const n of q) {
      let el = n.nodeType === 1 ? n : n.parentElement;
      // vom geänderten Teil bis zum kleinsten Kasten, der Countdown UND Knopf enthält
      for (let up = 0; el && up < 5; up++, el = el.parentElement) {
        const l = (el.textContent || '').length;
        if (l > 140) break;
        if (cancelIn(el)) return;
      }
    }
  }
  function armNextGuard() {
    clearTimeout(nextOff); nextOff = 0;
    if (nextObs || !document.body) return;
    try {
      nextObs = new MutationObserver((ms) => {
        for (const m of ms) {
          if (m.type === 'characterData') nextQ.add(m.target);
          else for (const a of m.addedNodes) if (a.nodeType === 1 || a.nodeType === 3) nextQ.add(a);
        }
        if (nextQ.size > 400) nextQ = new Set(Array.from(nextQ).slice(-200));
        if (!nextT && nextQ.size) nextT = setTimeout(nextScan, 50);
      });
      nextObs.observe(document.body, { childList: true, subtree: true, characterData: true });
    } catch (e) { nextObs = null; }
  }
  function disarmNextGuard(later) {
    clearTimeout(nextOff);
    nextOff = setTimeout(() => { if (vp) return; if (nextObs) nextObs.disconnect(); nextObs = null; nextQ.clear(); }, later || 0);
  }

  // ----- Übergabe an die Seite -----
  // Ein von Kadri ausgelöster Start des Seitenvideos gilt nur, solange die Übergabe für genau dieses Medium besteht:
  // dieselbe, nicht zurückgenommene Übergabe ohne neuen Player, dasselbe Element im gültigen Dokument, dieselbe Quelle
  // und Medien-Epoche, eine zulässige Adresse ohne bekannte MPD-Identität und ohne abgelehnte HLS-Variante.
  // Jeder Aufruf prüft den heutigen Stand erneut; eine überholte Entscheidung wird nie wieder gültig.
  let handedLast = null;
  // Darf Kadri dieses Original mit dieser Adresse selbst starten oder seine Position ändern? Die Adresse muss
  // zulässig sein (allowed: Registry bzw. Playerveto) und für eine HLS-Hauptliste eine vollständige, gültige
  // Masterentscheidung haben (src/125 hlsNativeStartAllowed). Eine fehlende Entscheidung ist keine Freigabe.
  function origSourceAllowed(st, url, allowed) {
    return !url || (allowed(url) && hlsNativeStartAllowed(st, url));
  }
  // H2 (b): Ein Start oder eine Positionsänderung durch Kadri lässt das Element der Seite selbst laden. Lädt es eine
  // Netzadresse (currentSrc http/https), könnte das natives HLS sein – mit ungeprüften Folgeabrufen, die erst Kadri
  // auslöst. Erlaubt ist das nur, wenn die Seite das Element bereits über einen eigenen Datenstrom (MediaSource/Blob oder
  // srcObject) geladen hat: Dann holt die Seite die Daten selbst, der Browser wählt keine Ressource. Ein Element ohne
  // geladene Daten (readyState 0) startet Kadri nie. Userscript (NATIVE_NET_START): unverändert.
  function origPageDriven(o) {
    if (NATIVE_NET_START) return true;
    try { return !!o.srcObject || /^blob:/i.test(o.currentSrc || o.src || ''); } catch (e) { return false; }
  }
  function origDriveOk(o) {
    if (NATIVE_NET_START) return true;
    try { return !!o && o.readyState >= 1 && origPageDriven(o); } catch (e) { return false; }
  }
  // Nachgewiesene Einzeldatei: Kadri hat die ersten Bytes genau dieser Adresse selbst gelesen und als MP4/WebM erkannt
  // ('file' – nie eine Endung oder Angabe der Seite), das Element hat sie mit endlicher Länge geladen, und kein
  // Videoelement dieses Dokuments hat je etwas anderes geholt als seine eigene Quelle (src/040 elemLoadsOneFile). Ein Sprung
  // lädt dann nur weitere Teile derselben Datei. Wird bei jeder Abfrage neu geprüft.
  function origProvenFile(o) {
    try { return elemLoadsOneFile(o) && mediaTypeOf(o.currentSrc) === 'file'; } catch (e) { return false; }
  }
  // Stelle, an der du im Player warst, wenn Kadri die Seite nicht dorthin stellen darf oder kann (natives HLS, unbelegte
  // Quelle): Beim nächsten Öffnen desselben Videos geht es dort weiter – solange die Seite dieselbe Quelle zeigt und seitdem
  // nicht selbst woanders ist. Nur im Speicher dieses Dokuments, an das Element gebunden.
  const backPlaces = new WeakMap();
  function backPlace(o) {
    const b = backPlaces.get(o);
    if (!b) return 0;
    const d = (o.currentTime || 0) - b.was;
    if (b.url === srcOf(o) && Date.now() - b.at < 6 * 3600e3 && d > -1 && d < 30) return b.t;
    backPlaces.delete(o);
    return 0;
  }
  function origStartGuard(st) {
    const o = st.orig, url = srcOf(o);
    let same = null;
    try { same = mediaOutputContext(o, () => st.handed && handedLast === st && (!vp || vp === st)); } catch (e) { return () => false; }
    // Kontextverlust (Übergabe, Element, Dokument, Epoche, Adresse) bleibt endgültig. Die Quellenentscheidung wird bei
    // jeder Abfrage neu getroffen: ihre negativen Belege sind dauerhaft, positiv wird sie nur durch einen neuen Beleg.
    let valid = true;
    return () => {
      if (!valid) return false;
      try {
        if (!(same() && srcOf(o) === url)) { valid = false; return false; }
        if (!origDriveOk(o) && !origProvenFile(o) && !origBackOk(o)) return false;   // H2 (b): unbelegte Netzadresse oder nicht geladen – Kadri startet/verstellt nicht
        return origSourceAllowed(st, url, (u) => mediaRegistry.playbackAllowed(mediaRegistry.contextFor(o), u));
      } catch (e) { valid = false; return false; }
    };
  }
  function releaseOriginalMute(st) {
    if (!st.muteOwned) return;
    st.muteOwned = false;
    try { if (st.orig.muted) st.orig.muted = false; } catch (e) {}
  }
  // Das Video der Seite springt an deine Stelle und läuft (mit Ton) weiter. Bis es dort ein Bild hat, liegt dein
  // letztes Bild genau darüber – sonst sähe man kurz den Anfang des Videos und dann einen Sprung.
  // Bei der Zurück-Geste passiert das schon in dem Moment, in dem sie erkannt wird (nicht erst nach der Prüfung).
  function handBack(st) {
    if (st.handed) return;
    st.handed = true;
    handedLast = st;
    const o = st.orig;
    releaseOriginalMute(st);
    if (st.playbackCurrent && !st.playbackCurrent()) return;
    // Direktmodus: das Original spielt schon an deiner Stelle – nur anhalten, wenn es angehalten bleiben soll
    if (st.mode === 'direct') { if (st.endHold || st.closePaused) { try { o.pause(); } catch (e) {} } return; }
    const may = origStartGuard(st);
    let target = -1, atEnd = !!st.endHold;
    // Deine Stelle ZUERST merken – wird hls.js beendet, springt das eigene Video auf 0 zurück.
    // Gleiche Länge prüfen, damit nicht z. B. eine Werbung oder ein anderes Video verstellt wird.
    try {
      const t = st.earlyMoved && st.vid.readyState < 1 ? st.startTime : st.vid.currentTime, vd = st.vid.duration, od = origLen(o);
      const sameLen = !isFinite(od) || !isFinite(vd) || Math.abs(od - vd) < 3;
      if (st.mode === 'own' && !st.bridge && !st.bridgeMuted && t > 0 && sameLen) {   // (nahtloser Start noch nicht fertig: die Seite steht schon richtig)
        target = t;
        // am Ende: kurz VOR das Ende stellen und angehalten lassen – sonst springt eine Reels-Seite zum nächsten Video
        if (isFinite(vd) && (st.vid.ended || t >= vd - 1)) { atEnd = true; target = Math.max(0, (isFinite(od) ? od : vd) - 0.3); }
      }
    } catch (e) {}
    // Positionsabgleich ist ein Eingriff am Original wie Play: nur mit aktuell gültiger Übergabeentscheidung. Ohne sie
    // bleibt das Original unverändert (kein Overlay, kein Seek); Ton und Pause folgen wie bisher.
    const off = () => target >= 0 && Math.abs((o.currentTime || 0) - target) > 0.4;
    const inReach = () => { if (origBackReach(o, target)) return true; try { const s = o.seekable; for (let i = 0; i < s.length; i++) if (target >= s.start(i) - 0.05 && target <= s.end(i) + 0.05) return true; } catch (e) {} return false; };
    const place = () => {
      if (!off()) return true;
      if (!may() || !(origDriveOk(o) || inReach())) return false;
      coverOver(o, st.vid);
      try { o.currentTime = target; } catch (e) { return false; }
      backPlaces.delete(o);
      return true;
    };
    const keep = () => {
      if (!off() || atEnd || Math.abs((o.currentTime || 0) - target) < 5) return;
      backPlaces.set(o, { url: srcOf(o), t: target, was: o.currentTime || 0, at: Date.now() });
      st.backNote = 'Kadri macht beim nächsten Öffnen bei ' + fmtTime(target) + ' weiter';
      if (vp !== st) { toast(st.backNote); st.backNote = ''; }
    };
    const placed = place();
    parkBack(o);   // Firefox (src/063): lädt jetzt wieder selbst, gleich an dieser Stelle
    const start = () => {
      try { const pr = o.play(); if (pr && pr.catch) pr.catch(() => {}); } catch (e) {}
      watchStall(o, may);
    };
    const resume = () => {
      if (placed && may()) { start(); return; }
      if (!origDriveOk(o)) return;   // H2 (b): unbelegte Netzadresse – Start bleibt der Seite (keine Probe, kein Start)
      // Typ nur behauptet (Endung) oder unbekannt: eigene Probe, danach dieselbe Übergabe erneut prüfen
      const url = srcOf(o), type = url ? mediaTypeOf(url) : 'none';
      if (type !== 'claimed-file' && type !== '') return;
      mediaProbe(url).then(() => { if (CONFIG.resumeAfterClose && may()) start(); }, () => {});
    };
    // Andere Adresse als die im Player gespielte (z. B. andere Qualität): Beleg für genau diese Adresse holen – eine eigene
    // Typprobe, nur wenn sonst alles für eine einzelne Datei spricht. Danach dieselbe Prüfung; sonst die Stelle merken.
    if (!placed) {
      const type = mediaTypeOf(o.currentSrc);
      if (!NATIVE_NET_START && !origDriveOk(o) && elemLoadsOneFile(o) && (type === 'claimed-file' || type === '')) {
        mediaProbe(o.currentSrc, st.sess).then(() => {
          if (!st.handed || handedLast !== st) return;
          if (!place()) { keep(); return; }
          if (!atEnd && !st.closePaused && CONFIG.resumeAfterClose) start();
        }, () => {});
      } else keep();
    }
    // Video auf der Seite weiterlaufen lassen (Instagram & Co. haben oft keinen Play-Knopf)
    if (atEnd || st.closePaused) { try { o.pause(); } catch (e) {} }   // (nach einem Download: angehalten lassen)
    else if (CONFIG.resumeAfterClose && st.mode === 'own') resume();
    else if (CONFIG.resumeAfterClose) setTimeout(resume, 200);
  }
  // doch nicht geschlossen (Drehen, App-Wechsel): Seite wieder still und angehalten, Player übernimmt wieder
  function unHand(st) {
    if (!st.handed) return;
    st.handed = false;
    removeCover();
    if (st.mode !== 'own') return;
    try { st.quietOriginal(); } catch (e) {}
    if (st.parkSoon) st.parkSoon();
    // (der nahtlose Start war beim Übergeben noch nicht fertig: die eigene Kopie war stumm – jetzt hat sie den Ton)
    if (st.bridgeMuted) { st.bridgeMuted = false; try { st.vid.muted = false; st.vid.play().catch(() => {}); } catch (e) {} }
  }
  let coverEl = null;
  function coverOver(o, src) {
    removeCover();
    if (!root) return;
    // Firefox-Handy kann Videobilder nicht kopieren (wäre ein schwarzer Kasten): dann das Video der Seite
    // unsichtbar lassen, bis es an der richtigen Stelle ein Bild hat – lieber kurz dunkel als Anfang + Sprung
    const hideOrig = () => {
      const c = { _hid: o, _op: o.style.getPropertyValue('opacity'), _pr: o.style.getPropertyPriority('opacity'), remove() {}, style: {} };
      o.style.setProperty('opacity', '0', 'important');
      return c;
    };
    try {
      const r = o.getBoundingClientRect();
      if (FF_MOBILE || r.width < 60 || r.height < 40 || !src.videoWidth || !src.videoHeight || src.readyState < 2) {
        const c = hideOrig(); coverEl = c;
        const gone = () => removeCover(c);
        const onSeeked = () => { if (o.requestVideoFrameCallback) o.requestVideoFrameCallback(() => gone()); else setTimeout(gone, 120); };
        o.addEventListener('seeked', onSeeked, { once: true });
        c._off = () => o.removeEventListener('seeked', onSeeked);
        c._t = setTimeout(gone, 2500);
        return;
      }
      const c = document.createElement('canvas');
      c.className = 'evpcover';
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
      const x = c.getContext('2d');
      x.fillStyle = '#000'; x.fillRect(0, 0, c.width, c.height);
      const cov = getComputedStyle(o).objectFit === 'cover';
      const s = (cov ? Math.max : Math.min)(c.width / src.videoWidth, c.height / src.videoHeight);
      const w = src.videoWidth * s, hh = src.videoHeight * s;
      x.drawImage(src, (c.width - w) / 2, (c.height - hh) / 2, w, hh);
      const place = () => { const q = o.getBoundingClientRect(); c.style.cssText = 'position:fixed;left:' + q.left + 'px;top:' + q.top + 'px;width:' + q.width + 'px;height:' + q.height + 'px;z-index:2147483646;pointer-events:none;opacity:' + (c._out ? 0 : 1) + ';transition:opacity .15s ease'; };
      place();
      root.append(c);
      coverEl = c;
      // mitgehen, falls sich die Seite nach dem Vollbild noch zurechtrückt (Drehen, Leisten)
      c._place = place;
      addEventListener('resize', place); addEventListener('scroll', place, true);
      requestAnimationFrame(place);
      // weg, sobald die Seite an der neuen Stelle ein Bild zeigt – spätestens nach 3 s
      const gone = () => removeCover(c);
      const onSeeked = () => { if (o.requestVideoFrameCallback) o.requestVideoFrameCallback(() => gone()); else setTimeout(gone, 80); };
      o.addEventListener('seeked', onSeeked, { once: true });
      c._off = () => o.removeEventListener('seeked', onSeeked);
      c._t = setTimeout(gone, 3000);
    } catch (e) {}
  }
  function removeCover(c) {
    c = c || coverEl;
    if (!c || c._out) return;
    c._out = true;
    clearTimeout(c._t);
    if (c._off) c._off();
    if (c._hid) {   // nur versteckt: Sichtbarkeit wie vorher
      try { if (c._op) c._hid.style.setProperty('opacity', c._op, c._pr); else c._hid.style.removeProperty('opacity'); } catch (e) {}
      if (coverEl === c) coverEl = null;
      return;
    }
    removeEventListener('resize', c._place); removeEventListener('scroll', c._place, true);
    c.style.opacity = '0';
    setTimeout(() => c.remove(), 180);
    if (coverEl === c) coverEl = null;
  }
  function closePlayer() {
    const st = vp;
    if (!st) return;
    keepLastPlayer(st);
    vp = null;
    // Kleines Fenster (Bild-in-Bild) gleich mitschließen – sonst bliebe es pausiert und tot stehen
    try {
      if (pipIsOurs(st.pic ? st.pic() : st.vid)) { const pr = document.exitPictureInPicture(); if (pr && pr.catch) pr.catch(() => {}); }
      st.vid.disablePictureInPicture = true;   // beendet Bild-in-Bild auch dort, wo exitPictureInPicture nicht greift
    } catch (e) {}
    clearTimeout(st.loadTimer); clearTimeout(st.hideTimer); clearTimeout(st.u2);
    // Schneller zu: Ton aus, Player sofort unsichtbar, Vollbild aus – das Aufräumen (Seite übernimmt, Video und Stream
    // abbauen …) kommt direkt danach, wenn der Bildschirm schon frei ist
    try { st.vid.muted = true; st.vid.pause(); } catch (e) {}
    if (st.framed) {
      // Eingebettetes Fenster (Player einer fremden Seite): Die Hauptseite gibt das Vollbild erst auf unsere Meldung hin
      // frei. Bis dahin wäre sonst kurz der Player der Seite im ganzen Bildschirm zu sehen – also SOFORT melden und unser
      // letztes Bild so lange stehen lassen, bis das Fenster wieder klein ist (spätestens nach 0,4 s)
      try { fpost(window.parent, { t: 'release' }); } catch (e) {}
      let hidden = false;
      const hide = () => { if (hidden) return; hidden = true; removeEventListener('resize', hide); if (st.mode === 'direct') st.leaveDirect(); else if (st.dropDirect) st.dropDirect(); st.wrap.style.display = 'none'; if (st.afterHide) st.afterHide(); };
      addEventListener('resize', hide);
      setTimeout(hide, 400);
      st.hideWait = () => !hidden;
    } else { if (st.mode === 'direct') st.leaveDirect(); else if (st.dropDirect) st.dropDirect(); st.wrap.style.display = 'none'; }
    try { if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(() => {}); } catch (e) {}
    try { if (screen.orientation && screen.orientation.unlock) screen.orientation.unlock(); } catch (e) {}
    handBack(st);   // Seite übernimmt an deiner Stelle (bei der Zurück-Geste schon geschehen)
    if (st.backNote) toast(st.backNote);
    // Mit ✕ geschlossen: unseren Verlaufseintrag wieder entfernen, damit "Zurück" danach normal funktioniert
    if (st.histPushed && location.href === st.histHref) {
      try {
        if (st.histKey ? window.navigation.currentEntry.key === st.histKey : history.length === st.histLength) history.back();
      } catch (e) {}
    }
    if (toastEl && root) { root.append(toastEl); toastEl.style.top = ''; toastEl.classList.remove('g'); toastEl.style.removeProperty('--lens'); toastEl.style.removeProperty('--gb'); if (lensRO) lensRO.unobserve(toastEl); }
    const rest = () => {
      if (st.hls) { try { st.hls.destroy(); } catch (e) {} }
      if (st.actx) { try { st.actx.close(); } catch (e) {} }
      try { st.vid.srcObject = null; st.vid.removeAttribute('src'); st.vid.load(); } catch (e) {}
      if (!vp) kadriShield(false);   // Seite bekommt „verdeckt/sichtbar“ wieder selbst (außer ein neuer Player spiegelt schon)
      st.cleanup.forEach((f) => { try { f(); } catch (e) {} });
      st.wrap.remove();
    };
    // nach dem nächsten Bild (Bildschirm ist dann schon frei); im Hintergrund gibt es keine Bilder → gleich
    // (eingebettet: erst aufräumen, wenn das Fenster wieder klein und unser Bild weg ist)
    if (st.hideWait && st.hideWait()) { st.afterHide = () => setTimeout(rest, 0); return; }
    if (document.hidden || typeof requestAnimationFrame !== 'function') rest();
    else { let done = false; const go = () => { if (!done) { done = true; rest(); } }; requestAnimationFrame(() => setTimeout(go, 0)); setTimeout(go, 250); }
  }

  // Tipp auf "Player": eingebauter Player (Standard) oder externe App
  // Einziger Auslöser eines Öffnungsvorgangs: Kadris Knopf (src/100) bzw. dessen Tipp im Hauptfenster für ein
  // eingebettetes Video (src/035, vom Hintergrund weitergereicht). Der Knopf liegt im Produkt in einem geschlossenen
  // Shadow-DOM, sein Listener in der isolierten Welt der Erweiterung: die Seite erreicht weder ihn noch diese Funktion.
  // trusted (H1 P3-1, zweite Linie): nur true, wenn der Browser den Klick auf Kadris Knopf als echte Nutzereingabe meldet
  // (Event.isTrusted). Alle anderen Aufrufer (Relais eingebetteter Fenster, src/035) übergeben nichts → kein Budget.
  function onPlayerTap(trusted) {
    tapAt = performance.now();
    const v = active;
    if (!v) return;
    if (CONFIG.defaultPlayer === 'external' && !DOWNLOAD_ONLY) {
      if (trusted === true) onPillMain();
      return;
    }
    const go = () => {
      if (toastEl) toastEl.classList.remove('on');
      // Sofort öffnen – nicht auf die HD-Suche warten. Kommt Facebook-HD danach noch, wechselt der Player nahtlos.
      const p = META && (!FB_MIRROR || FB_TRY_OWN) ? fetchHD(v) : PH ? phMp4() : null;
      openBrowserPlayer(v, { userTap: trusted === true });
      const player = vp;
      if (p && META) p.then(() => { if (player && vp === player && player.orig === v && player.upgrade) player.upgrade(); }, () => {});
    };
    // Facebook direkt nach dem Scrollen: noch unklar, welches Video läuft (Nachbarvideos werden vorgeladen)?
    // Dann kurz warten, bis die Wiedergabe es eindeutig macht – höchstens 2,5 Sekunden.
    if (!FB_MIRROR && /(^|\.)facebook\.com$/i.test(location.hostname) && !assetFor(v).sure) {
      const t0 = Date.now();
      toast('Erkenne Video …');
      const poll = () => {
        if (vp) return;
        if (assetFor(v).sure || Date.now() - t0 > 2500) go(); else setTimeout(poll, 150);
      };
      setTimeout(poll, 150);
      return;
    }
    go();
  }

