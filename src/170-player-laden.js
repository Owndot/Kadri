    // Sofortbild: Bis die eigene Kopie das erste Bild hat (neu laden + an die Stelle springen dauert auf langsamen
    // Servern Sekunden), zeigt der Player das aktuelle Bild des Seitenvideos – er wirkt sofort da.
    function showPoster() {
      if (st.posterCv || !(orig.readyState >= 2) || !orig.videoWidth) return;
      try {
        const k = Math.min(1, 1280 / orig.videoWidth), c = document.createElement('canvas');
        c.className = 'vposter';
        c.width = Math.round(orig.videoWidth * k); c.height = Math.round(orig.videoHeight * k);
        c.getContext('2d').drawImage(orig, 0, 0, c.width, c.height);
        vid.after(c);
        st.posterCv = c;
        st.posterTm = setTimeout(dropPoster, 12000);
      } catch (e) {}
    }
    function dropPoster() { clearTimeout(st.posterTm); if (st.posterCv) { st.posterCv.remove(); st.posterCv = null; } }
    // weg, sobald das eigene Video wirklich läuft (an der richtigen Stelle) – oder beim Spiegeln
    vid.addEventListener('playing', () => { if (st.mode === 'own' && (!st.startTime || Math.abs(vid.currentTime - st.startTime) < 3 || vid.currentTime > 0.5)) dropPoster(); });
    st.cleanup.push(dropPoster);
    // ----- Nahtloser Start (auf allen Seiten): Bis die eigene Kopie an derselben Stelle läuft, zeigt der Player das
    // LAUFENDE Bild der Seite (gespiegelt), der Ton kommt so lange weiter von der Seite. Die eigene Kopie läuft stumm
    // dahinter und holt auf – etwas schneller oder langsamer, große Abstände per Sprung. Stimmt es auf unter 0,1 s,
    // wird umgeschaltet: eigener Ton an, Seite still – man merkt nichts. Klappt das nicht (die Seite hält an, du
    // bedienst schon, nach 10 s): sofort umschalten wie früher (Standbild, bis die Kopie läuft).
    // Firefox: das Spiegeln nimmt dort der Seite den Ton – dort bleibt es beim Standbild.
    function startBridge() {
      if (GECKO || orig.paused || orig.ended || !(orig.readyState >= 2) || !orig.captureStream) return false;
      let ms = null;
      try { ms = orig.captureStream(); } catch (e) { return liftBridge(); }
      if (!ms) return false;
      const el = document.createElement('video');
      el.className = 'vposter vbridge';
      el.muted = true; el.setAttribute('playsinline', '');
      el.srcObject = ms;
      el.play().catch(() => {});
      el.addEventListener('playing', () => { if (!st.openStat.live) st.openStat.live = performance.now(); }, { once: true });
      (st.posterCv || vid).after(el);
      bridgeRun({ el: el, ms: ms });
      return true;
    }
    // Fremde Daten ohne Freigabe lassen sich nicht spiegeln. Dann zeigt der Player so lange das Element der Seite selbst
    // (Darstellung wie im Direktmodus, src/165) – es spielt unverändert weiter, Kadri startet und verstellt dabei nichts.
    // Sobald die eigene Kopie an derselben Stelle läuft, kommt es an seinen Platz zurück.
    function liftBridge() {
      if (NATIVE_NET_START || META || !orig.videoWidth || !liftOriginal()) return false;
      dropPoster();
      bridgeRun({ el: null, ms: null, lift: true });
      st.openStat.live = performance.now();
      return true;
    }
    function bridgeRun(x) {
      const b = Object.assign({ at: Date.now(), seeks: 0, seekAt: 0, lead: 0.35, tm: 0, iv: 0 }, x);
      st.bridge = b;
      spin.classList.remove('on');   // das Bild läuft – kein Ladekreis
      vid.muted = true;
      // Bild der Seite selbst: nichts drängt, solange die eigene Kopie noch lädt (die Ladezeit begrenzt tryNext)
      const late = () => { if (b.lift && vid.readyState < 3 && Date.now() - b.at < 40000) b.tm = setTimeout(late, 1000); else bridgeEnd('nach 10 s'); };
      b.tm = setTimeout(late, 10000);
      b.iv = setInterval(bridgeTick, 50);
      st.openStat.how = 'nahtlos (läuft)';
    }
    function loadedAt(t, len) {
      const f = vid.buffered;
      for (let i = 0; i < f.length; i++) if (f.start(i) <= t + 0.05 && f.end(i) >= t + len) return true;
      return false;
    }
    function bridgeTick() {
      const b = st.bridge;
      if (!b || vp !== st) return;
      if (!st.playbackCurrent()) { bridgeDrop(); return; }
      if (st.mode !== 'own' || st.handed) { if (st.handed) st.bridgeMuted = true; bridgeDrop(); return; }   // (wird gerade geschlossen: die Seite hat schon übernommen)
      if (b.hold && isEarly()) return;   // Finger zieht gerade: das Seitenbild steht
      if (orig.paused || orig.ended) { bridgeEnd('Seite hält an'); return; }
      if (isEarly()) b.at = Math.max(b.at, st.userSeekAt || 0);   // Sprünge beim Laden führt earlySeek aus – das Seitenbild bleibt
      if ((st.userSeekAt || 0) > b.at || (st.userPauseAt || 0) > b.at) { bridgeEnd('du bedienst'); return; }
      if (vid.readyState < 3 || vid.seeking || !ownsMedia()) return;   // eigene Kopie lädt noch
      if (vid.paused) { bridgeEnd('eigene Kopie angehalten'); return; }
      const base = orig.playbackRate || 1;
      const d = orig.currentTime - vid.currentTime;   // > 0: die eigene Kopie ist noch hinten
      if (Math.abs(d) <= 0.08) {
        // Umschalten erst mit etwas Vorrat, sonst stockt es gleich danach – das Bild der Seite läuft ja so lange weiter
        const t = vid.currentTime;
        if (t + 1.2 >= vid.duration || Date.now() - b.at > 8000 || loadedAt(t, 1.2)) bridgeSwap(d); else vid.playbackRate = base;
        return;
      }
      // Schneller Server: die Kopie ist da, bevor das Seitenbild ihre Stelle erreicht. Einmal in den geladenen Daten zurück
      // (kein Abruf), statt zu warten
      if (d < -0.3 && !b.back && loadedAt(orig.currentTime, 1.2)) {
        b.back = true; b.to = orig.currentTime + 0.1 * base; vid.playbackRate = base;
        try { vid.currentTime = b.to; } catch (e) {}
        return;
      }
      if (Math.abs(d) > 1.5) {
        if (b.seeks >= 3) { bridgeEnd('holt nicht auf'); return; }
        b.seeks++; b.seekAt = performance.now(); b.to = orig.currentTime + b.lead * base;
        try { vid.currentTime = b.to; } catch (e) {}   // etwas voraus springen (Springen dauert)
        return;
      }
      vid.playbackRate = base * clamp(1 + 3 * d, 0.25, 2);   // aufholen (stumm – die Tonhöhe ist egal)
    }
    vid.addEventListener('seeked', () => {
      const b = st.bridge;
      if (b && b.seekAt) { b.lead = Math.min(3, (performance.now() - b.seekAt) / 1000 + 0.1); b.seekAt = 0; }   // so lange dauert ein Sprung hier
    });
    // Jemand anderes springt im eigenen Video (du, ein Knopf, die Media-Steuerung) – also nicht an die Stelle, die die
    // Brücke selbst gewählt hat? Dann gilt diese Stelle: sofort umschalten
    vid.addEventListener('seeking', () => {
      const b = st.bridge;
      // (vor dem ersten Abspielen springt die Kopie beim Laden selbst an den Anfangspunkt – das zählt nur, wenn es weit weg ist)
      if (!b || (typeof b.to === 'number' && Math.abs(vid.currentTime - b.to) < 0.5)) return;
      if (st.openStat.own || Math.abs(vid.currentTime - orig.currentTime) > 3) bridgeEnd('gespult');
    });
    vid.addEventListener('playing', () => { st.userHold = false; if (st.mode === 'own' && !st.openStat.own) st.openStat.own = performance.now(); });
    function bridgeSwap(d) {
      if (st.handed) { st.bridgeMuted = true; bridgeDrop(); return; }
      vid.playbackRate = st.speed;
      vid.muted = false;
      try { st.quietOriginal(); } catch (e) {}
      st.openStat.swap = performance.now(); st.openStat.gap = d; st.openStat.how = 'nahtlos';
      bridgeDrop();
      dropPoster();
    }
    // sofort umschalten (wie früher): Standbild an der aktuellen Stelle, bis die eigene Kopie dort läuft
    function bridgeEnd(why) {
      const b = st.bridge;
      if (!b) return;
      if (st.handed) { st.bridgeMuted = true; bridgeDrop(); return; }
      if (!st.playbackCurrent()) { bridgeDrop(); return; }
      const t = orig.currentTime;
      if (st.mode === 'own') {
        const moved = vid.readyState >= 1 && (why === 'gespult' || (st.userSeekAt || 0) > b.at);   // du hast schon eine Stelle gewählt – die bleibt
        dropPoster(); if (!moved) showPoster();   // (Standbild der Seite nur, wenn es auch die Stelle ist, an der es weitergeht)
        try { st.quietOriginal(); } catch (e) {}
        vid.muted = false; vid.playbackRate = st.speed;
        st.startTime = moved ? vid.currentTime : t;
        if (!moved && ownsMedia() && vid.readyState >= 1 && Math.abs(vid.currentTime - t) > 0.3) { try { vid.currentTime = t; } catch (e) {} }
        if (vid.readyState >= 3 && !vid.paused) dropPoster(); else if (!st.userHold) spin.classList.add('on');   // (jetzt wartet man wirklich auf die Kopie)
      }
      st.openStat.how = 'umgeschaltet (' + why + ')'; st.openStat.swap = performance.now();
      bridgeDrop();
    }
    // keepLift: der Direktmodus übernimmt das schon gezeigte Element (kein Aus- und Wiedereinblenden)
    function bridgeDrop(keepLift) {
      const b = st.bridge;
      if (!b) return;
      st.bridge = null;
      clearTimeout(b.tm); clearInterval(b.iv);
      if (b.lift) { if (keepLift !== true && st.mode !== 'direct') dropOriginal(); return; }
      try { b.el.srcObject = null; b.el.remove(); } catch (e) {}
      try { b.ms.getTracks().forEach((tr) => tr.stop()); } catch (e) {}
    }
    st.cleanup.push(() => bridgeDrop());
    // Sprung, während die eigene Kopie noch lädt (Griff early, src/130). Läuft das Bild der Seite noch und darf Kadri es
    // steuern (dieselbe H2-Grenze wie im Direktmodus, src/165), springt es sofort dorthin; die eigene Kopie holt wie immer
    // auf. Sonst bleibt das letzte Bild stehen, und die eigene Kopie beginnt gleich an dieser Stelle.
    function earlyLive(t) { return !!st.bridge && (!orig.paused || !!st.bridge.hold) && !orig.ended && origFullDrive() && (t === undefined || reachable(t)); }
    // Während du ziehst, steht das Seitenbild (wie überall beim Wischen); danach läuft es weiter
    function earlyHold() { if (earlyLive() && !st.bridge.hold) { st.bridge.hold = true; try { orig.pause(); } catch (e) {} } }
    function earlyResume() {
      const b = st.bridge;
      if (!b || !b.hold) return;
      if (earlyLive()) { try { orig.play().catch(() => {}); } catch (e) {} }
      b.hold = false;
    }
    let earlyTm = 0;
    function earlySeek(t) {
      const d = early.duration, to = clamp(t, 0, d > 0 ? Math.max(0, d - 0.5) : t);
      st.userSeekAt = Date.now(); st.startTime = to; st.earlyMoved = true;
      if (earlyLive(to)) {
        const b = st.bridge;
        b.at = Date.now(); b.to = to; b.back = false;
        try { orig.currentTime = to; } catch (e) {}
      } else {
        if (st.bridge) {
          showPoster();
          try { st.quietOriginal(); } catch (e) {}
          st.holdOrig = false; vid.muted = false; vid.playbackRate = st.speed;
          st.openStat.how = 'umgeschaltet (beim Laden gespult)'; st.openStat.swap = performance.now();
          bridgeDrop();
        }
        if (!st.userHold) spin.classList.add('on');
      }
      // Stream, der schon an der alten Stelle lädt: an der neuen anfangen (beim Ziehen nicht für jede Zwischenstelle)
      clearTimeout(earlyTm);
      earlyTm = setTimeout(() => { if (vp === st && isEarly() && st.hls && (st.hls.levels || []).length) { try { st.hls.startLoad(st.bridge ? orig.currentTime + 1 : st.startTime); } catch (e) {} } }, 200);
      updateUI();
    }
    st.cleanup.push(() => clearTimeout(earlyTm));
    // Tempo der Seite: Beim Spiegeln und beim Laden stellt Kadri dein Tempo am Video der Seite ein – nach dem Schließen gilt wieder ihres
    const pageRate = orig.playbackRate;
    st.cleanup.push(() => { try { if (orig.playbackRate !== pageRate) orig.playbackRate = pageRate; } catch (e) {} });
    // Start der eigenen Kopie – außer du hast beim Laden auf Pause getippt oder ziehst gerade (dann beim Loslassen)
    function ownPlay() { if (!st.userHold && !st.swipeHold) vid.play().catch(() => {}); }
    // Eigener Ladeweg steht fest: ein bis dahin weiterlaufendes Original jetzt still und angehalten (src/250)
    function commitOwnLoad() {
      if (!st.holdOrig) return;
      st.holdOrig = false;
      try { st.quietOriginal(); } catch (e) {}
    }
    // Firefox (src/063): Das angehaltene Video der Seite lädt nicht nebenher weiter, solange der eigene Dateiplayer läuft. Große Dateien
    // gleich, sobald er bereit ist; kleine nur, wenn der Vorrat nach ein paar Sekunden noch knapp ist (sonst ist das Original ohnehin fertig).
    let parkTm = 0;
    function parkSoon() {
      clearTimeout(parkTm);
      if (!GECKO) return;
      const look = () => {
        const c = st.ctl;
        if (vp !== st || st.mode !== 'own' || !c || c.dead || !c.sb || st.handed || st.bridge || origParked(orig)) return;
        const big = c.duration > 0 && c.total / c.duration > 6e5, t = performance.now() - st.ctlAt;
        if (st.playbackCurrent() && (big || t > 3000 && c.ahead(vid.currentTime) < 10 && !vid.ended) && origPark(orig)) { st.parks = (st.parks || 0) + 1; wrap.dataset.park = 'an'; return; }
        if (t < 60000) parkTm = setTimeout(look, 700);
      };
      parkTm = setTimeout(look, 60);   // (das Neuwählen der Quelle verwirft noch nicht zugestellte Meldungen – die Seite soll das Anhalten erfahren)
    }
    st.parkSoon = parkSoon;
    function parkOff() { clearTimeout(parkTm); if (origParked(orig)) { parkBack(orig); wrap.dataset.park = 'aus'; } }
    // ----- H2 (Produktentscheidung b): kein nativer Netzabruf eines eigenen Elements in der Erweiterung -----
    // Ein Typbeleg (eigene oder angemeldete Probe) ist eine Momentaufnahme; der spätere Abruf des Elements ist ein neuer
    // Abruf, dessen Antwort der Server frei wählt. Chromium mit eingebautem HLS spielt eine HLS-Liste auch unter Endung
    // .mp4 und Typ video/mp4 und lädt danach Varianten, Init und Stücke selbst – am bewachten hls.js-Loader vorbei, auch an
    // derselben Adresse (Wiederlesen, Selbstverweis; vor dem Senden nicht von einem Dateiabruf unterscheidbar, Bericht
    // H2-NATIVE-MEDIA-THROTTLE). Darum lädt Kadri in der Erweiterung keine Netzadresse nativ (NATIVE_NET_START, src/010):
    // Eine als Datei belegte Quelle wird übersprungen (nächste Quelle, zuletzt Spiegelung des laufenden Originals). Die
    // tabweite Medienabruf-Eingrenzung (chrome/background.js „kadri-scope“) braucht damit kein Wiedergabeweg mehr: Kadri
    // ändert beim Abspielen keine Netzregeln und sperrt keine anderen Medien. Userscript (NATIVE_NET_START): unverändert.
    // H2-C: Eine als Datei belegte Quelle spielt Kadri in der Erweiterung kontrolliert über MediaSource (src/127): geprüfte
    // Teilbereiche, eigene Fragmente, blob: am Element. Scheitert das, folgt die nächste Quelle bzw. die Spiegelung – nie
    // ein nativer Abruf. Der Controller gehört genau einem Ladeschritt (Revision, Quelle, eigener Modus).
    function ctlStop() { if (st.ctl) { const c = st.ctl; st.ctl = null; c.close(); } parkOff(); }
    // R1-Lebenszyklus: die eine Sitzungsentscheidung dieses Öffnungsvorgangs (src/127 m4session, angelegt in src/130).
    // Typprobe und jeder Controller fragen sie unmittelbar vor jedem Abruf; sie sinkt nur. Neuer Öffnungsvorgang = neue
    // Entscheidung (ausdrückliche Auswahl); automatischer Quellenwechsel, Wiederholung und Qualitätswahl gehören dazu.
    function openingSession() { return st.sess || (st.sess = m4session()); }
    st.cleanup.push(() => { st.nativeOn = false; ctlStop(); });
    // Vorrat des eigenen Players bei Dateien: mehr als die Grundwerte aus src/127, begrenzt durch Bitrate, Speicher und Netz. Die ersten
    // Sekunden und die ersten Vorschaubilder gehen vor – wer nur kurz hineinschaut, lädt nicht viel umsonst. Datensparmodus: Grundwerte.
    const ROOM = { ahead: 120, behind: 45, bytes: 48e6, back: 16e6 };
    function ctlRoom(c) {
      const n = netInfo(), bps = c.duration > 0 ? c.total / c.duration : 0;
      if (!bps || n.save) return null;
      const k = (navigator.deviceMemory || 8) < 4 ? 0.5 : 1, m = k * (n.cell ? 0.5 : 1);
      const early = !st.ctlAt || performance.now() - st.ctlAt < 8000 || !!(st.picsFirst && st.picsFirst());
      return { ahead: early ? 0 : Math.min(ROOM.ahead * (n.cell ? 0.5 : 1), ROOM.bytes * m / bps), behind: Math.min(ROOM.behind, ROOM.back * k / bps) };
    }
    // Netz weg mitten im Film (src/127 patience): Solange Vorrat da ist, läuft der Film weiter und Kadri versucht es in Ruhe erneut. Ist der
    // Vorrat verbraucht, noch eine halbe Minute, mindestens aber bis 75 s nach dem Ausfall (kurz nach dem Öffnen ist der Vorrat klein); war
    // gar keiner da (gerade gespult), zehn Sekunden; meldet das Gerät „offline“, fünf Minuten. Antwortet der Server mit einem Fehler, nur bis zum Ende des Vorrats. Erst danach die nächste Quelle bzw. das Video der Seite.
    function ctlPatience(c, ms, why) { return vp === st && st.ctl === c ? netPatience(c.ahead(vid.currentTime), ms, /HTTP/.test(why)) : 0; }
    function netPatience(left, ms, server) {
      if (st.bridge) return ms < 8000 ? 1000 : 0;   // noch läuft das Bild der Seite – niemand wartet
      const now = performance.now();
      if (!ms) st.ctlBare = left <= 1;
      if (left > 1) { st.ctlDry = 0; return ms > 18e5 ? 0 : server || ms > 12e4 ? 10000 : left < 6 ? 1000 : Math.min(5000, 1000 + ms / 4); }
      if (!st.ctlDry) st.ctlDry = now;
      const dry = now - st.ctlDry;
      if (dry > (server ? 0 : navigator.onLine === false ? 3e5 : st.ctlBare ? 1e4 : ms > 75e3 ? 3e4 : 1e9)) return 0;
      if (dry > 1500 && st.ctlTold !== st.ctlDry) { st.ctlTold = st.ctlDry; toast('Keine Verbindung. Das Video geht von selbst weiter.'); }
      return 1000;
    }
    // HLS: hls.js wiederholt selbst rund eine halbe Minute und meldet dann endgültig. Danach dieselben Regeln: derselbe Stream über denselben
    // bewachten Loader noch einmal, solange Vorrat da ist. Klare Absagen (403, 404 …) und alles außer Netzfehlern: wie bisher sofort weiter.
    function hlsPatience(h, data) {
      const code = data.response && data.response.code || 0, now = performance.now();
      if (data.type !== 'networkError' || !/^(frag|level|audioTrack|key)Load(Error|TimeOut)$/.test(data.details || '') || code && code < 500 && code !== 408 && code !== 429 || !vid.buffered.length) return 0;
      if (!st.hlsLost) st.hlsLost = now;
      return netPatience(aheadOf(vid), now - st.hlsLost, code > 0);
    }
    // Abstände höchstens 3 statt 8 s, dafür entsprechend mehr Versuche: gleich lang geduldig, aber nach der Rückkehr des Netzes schneller da
    function hlsRetry() {
      const D = Hls.DefaultConfig && Hls.DefaultConfig.fragLoadPolicy && Hls.DefaultConfig.fragLoadPolicy.default;
      if (!D || !D.errorRetry) return {};
      return { fragLoadPolicy: { default: Object.assign({}, D, { errorRetry: Object.assign({}, D.errorRetry, { maxNumRetry: 10, maxRetryDelayMs: 3000 }) }) } };
    }
    function hlsAgain(live, h, ms) {
      clearTimeout(st.hlsTm);
      st.hlsGo = () => { clearTimeout(st.hlsTm); st.hlsGo = null; if (live()) { try { h.startLoad(vid.currentTime || -1); } catch (e) {} } };
      st.hlsTm = setTimeout(() => { if (st.hlsGo) st.hlsGo(); }, ms);
    }
    const netBack = () => { if (vp !== st) return; if (st.ctl && st.ctl.wake) st.ctl.wake(); if (st.hlsGo) st.hlsGo(); };
    addEventListener('online', netBack);
    st.cleanup.push(() => { removeEventListener('online', netBack); clearTimeout(st.hlsTm); st.hlsGo = null; });
    // ----- Firefox: große Dateien zeigt Kadri über das Video der Seite selbst (Direktmodus, src/165) -----
    // Spielt die Seite genau die Datei, die Kadri sonst ein zweites Mal läse, dann nimmt Kadri dieses Element: ein Laden, ein Dekodierer, sofort
    // da – und nach dem Schließen läuft es ohne Sprung an derselben Stelle weiter. Nur bei großen Bildern oder Bitraten (dort reichte es
    // auf Handys für beides nicht) und nur unter der H2-Bedingung für volle Bedienung: nachgewiesene Einzeldatei (src/260 origProvenFile).
    // Kleine Dateien behalten den eigenen Player; stockt er wiederholt, übernimmt ebenfalls das Video der Seite (pageHeal).
    const PAGE = { px: 3e6, bps: 6e5 };
    try { st.pageOff = !GECKO_OWN || localStorage.getItem('evp-ffeigen') === '1'; } catch (e) { st.pageOff = !GECKO_OWN; }   // („evp-ffeigen“ = 1: immer der eigene Player, zum Testen)
    st.pageSrc = ''; st.pagePx = orig.videoWidth * orig.videoHeight || 0;
    const pageSame = (u) => { const k = mediaEvidenceKey(u); return !!k && k === mediaEvidenceKey(orig.currentSrc); };
    // bps: Bytes je Sekunde laut Datei (0: noch nicht gelesen) → true: übernommen bzw. in Arbeit
    function pageFirst(u, bps) {
      if (st.pageOff || CONFIG.dialogBoost || st.bridge || !pageSame(u)) return false;   // (der Dialog-Verstärker braucht den eigenen Player)
      st.pagePx = Math.max(st.pagePx, orig.videoWidth * orig.videoHeight || 0);
      if (!(bps > PAGE.bps || st.pagePx > PAGE.px)) return false;
      if (parked.has(orig) && orig.readyState < 1 && !orig.error && !st.pageWait) {   // (gerade noch geparkt, src/063: erst muss es wieder Daten haben)
        const rev = st.sourceRevision;
        if (!pageBack(st.startTime || 0, () => { if (vp === st && st.sourceRevision === rev && st.mode === 'own' && !st.handed) { st.idx = Math.max(0, st.idx - 1); tryNext(); } })) return false;
        st.pageWait = true; clearTimeout(st.loadTimer);
        return true;
      }
      return pageTake('große Datei, Video der Seite');
    }
    // Geparktes Video der Seite an der Stelle t wieder laden lassen (nur dieselbe nachgewiesene Datei wie beim Parken), dann f
    function pageBack(t, f) {
      if (!origBackOk(orig)) return false;
      try { orig.currentTime = t; } catch (e) {}
      origWhenBack(orig, f);
      return true;
    }
    // at: Stelle, an der es weitergeht (ohne: wo das Video der Seite gerade ist, bzw. deine beim Laden gewählte Stelle)
    function pageTake(why, at) {
      if (orig.readyState < 1 || !orig.videoWidth || orig.error || orig.ended || orig.mediaKeys || !origProvenFile(orig) || !origFullDrive()) return false;
      const to = at >= 0 ? at : st.back || st.earlyMoved ? st.startTime : -1, src = orig.currentSrc, c = st.ctl;
      if (to >= 0 && !reachable(to) || !useDirect(why)) return false;
      clearTimeout(st.loadTimer);
      st.ctl = null; if (c) c.close();
      st.pageSrc = src; st.pageWait = st.back = st.earlyMoved = false;
      if (to >= 0 && Math.abs(orig.currentTime - to) > (at >= 0 ? 3 : 1)) drive.currentTime = to;
      refreshQual();
      if (st.refreshDl) st.refreshDl();
      if (st.prevWarm) setTimeout(() => { if (vp === st && st.mode === 'direct') st.prevWarm(); }, 1500);
      return true;
    }
    // Stocken zählen (Diagnose): Warten mitten im Film – nicht beim Start, nicht nach einem Sprung
    st.waits = 0; st.waitLeft = [];
    let healed = false, waitAt = [];
    function noteWait(m) {
      const now = performance.now();
      if (vp !== st || st.bridge || m.seeking || m.ended || m.paused || !(m.played.length > 0) || Date.now() - (st.userSeekAt || 0) < 3000 || performance.now() - (jumped.get(m) || 0) < 1500) return;
      st.waits++; st.waitLeft.push(Math.round(aheadOf(m) * 10) / 10); if (st.waitLeft.length > 6) st.waitLeft.shift();
      if (m !== vid || !st.ctl || st.ctl.dead) return;
      waitAt = waitAt.filter((t) => now - t < 30000).concat(now);
      if (waitAt.length >= 3 || waitAt.length === 2 && now - waitAt[0] < 8000) pageHeal();
    }
    vid.addEventListener('waiting', () => { if (st.mode === 'own' && ownsMedia()) noteWait(vid); });
    const onPageWait = () => { if (st.mode === 'direct') noteWait(orig); };
    orig.addEventListener('waiting', onPageWait);
    st.cleanup.push(() => orig.removeEventListener('waiting', onPageWait));
    // Der eigene Player stockt immer wieder: einmal je Öffnen an das Video der Seite übergeben, an deiner Stelle. Bis es dort Daten hat, läuft
    // der eigene weiter. Hast du die Qualität selbst gewählt, bleibt es dabei.
    function pageHeal() {
      if (healed || st.pageOff || st.picked || CONFIG.dialogBoost) return;
      healed = true;
      clearTimeout(parkTm);
      const c = st.ctl, rev = st.sourceRevision, go = () => {
        if (vp !== st || st.handed || st.mode !== 'own' || st.ctl !== c || st.sourceRevision !== rev) return;
        pageTake('eigener Player stockte', vid.currentTime);
      };
      if (!parked.has(orig)) go(); else pageBack(vid.currentTime, go);
    }
    function startCtl(u) {
      if (!mp4cSupported()) { st.nativeWhy = 'kontrollierte Dateiwiedergabe hier nicht verfügbar'; tryNext(); return; }
      // die eigene Typprobe hat gerade eine vollständige Antwort statt eines Teilbereichs erhalten: kein zweiter Abruf
      if (mediaProbeNoRange(u, openingSession())) {
        st.ctlWhy = 'Server liefert keine Teilbereiche (Range ignoriert)'; st.ctlFails = (st.ctlFails || 0) + 1;
        tryNext(); return;
      }
      const rev = st.sourceRevision;
      let ctl = null;
      const current = () => vp === st && st.sourceRevision === rev && st.cur === u && st.mode === 'own' && !!ctl && st.ctl === ctl &&
        st.playbackCurrent() && (!ctl.blob || !vid.hasAttribute('src') || vid.src === ctl.blob);
      st.ctlWhy = ''; st.ctlAt = 0; st.ctlDry = 0;
      ctl = new Mp4Ctl(vid, u, {
        room: () => ctlRoom(ctl),
        // Firefox: Inhalt gelesen – dieselbe Datei wie im Element der Seite und groß? Dann zeigt Kadri dieses Element
        before: (c) => {
          if (!GECKO_OWN || !current()) return false;
          const t = c.info && c.info.sel && c.info.sel.find((x) => x.w > 0);
          if (t) noteElemFile(u, c.final, c.duration, t.w, t.h);
          return pageFirst(u, c.duration > 0 ? c.total / c.duration : 0);
        },
        patience: (ms, why) => ctlPatience(ctl, ms, why),
        allowed: (x) => current() && playbackAllowed(u) && playbackAllowed(x),
        // R1: Eine in diesem Öffnungsvorgang anonym erreichte Endadresse der Seiten-Origin bleibt anonym, auch wenn sie später
        // als eigene Quelle drankommt (automatischer Quellenwechsel nach Ablehnung, Qualitätswechsel): kein zweiter Versuch
        // mit Sitzung an derselben Adresse. Eine neue Auswahl (Schließen, neuer Tipp) beginnt wieder bei der Seite.
        anonOnly: !!(st.anonFinals && st.anonFinals.has(u)),
        session: openingSession(),
        // Dokument darf diese Quelle nicht lesen (keine CORS-Freigabe): gleich bzw. ab dem ersten Abruf über den Hintergrund
        bg: mediaProbeViaBg(u, openingSession()) || bgFirst(u),
        firstRead: (x, last) => mediaProbeFirst(x, openingSession(), last),
        noteBg: (why) => { st.bgWhy = why; if (vp === st) noteBgOrigin(u); },
        onMode: (fin, cred) => {
          if (vp !== st || cred !== 'omit' || !m4sameOrigin(fin)) return;
          const s = st.anonFinals || (st.anonFinals = new Set());
          if (s.size < 64) s.add(fin);
        },
        // gleich an deine Stelle; mit laufendem Seitenbild etwas voraus (so lange, wie ein Abruf hier dauert)
        startAt: (s) => {
          if (!current()) return 0;
          const b = st.bridge;
          if (!b) return st.startTime;
          return (b.to = orig.currentTime + (0.6 + Math.min(1.8, 1.5 * (performance.now() - ctl.t0) / 1000 / Math.max(1, s.requests))) * (orig.playbackRate || 1));
        },
        onReady: () => { if (current()) { st.ctlAt = performance.now(); commitOwnLoad(); parkSoon(); } },   // erst jetzt das Original anhalten (vorher läuft es weiter)
        noteType: (kind) => noteMediaType(u, kind),   // erkannte Liste/Manifest: dokumentweit einschränkend
        onStats: (s) => { if (vp === st) wrap.dataset.ctl = [s.state, s.path, s.requests, s.read, s.appended, s.seeks, s.firstMs, s.why, s.via].join('|'); },
        onFail: (why) => {
          if (!current()) return;
          st.ctl = null; st.ctlWhy = why; st.ctlFails = (st.ctlFails || 0) + 1;
          tryNext();
        },
      });
      st.ctl = ctl;
      ctl.open();
      ownPlay();
    }
    // ----- Laden: Quellen der Reihe nach, zuletzt Bild vom Original übernehmen -----
    // Ein Metadatenereignis selbst kennt weder die Laderevision noch den
    // Absender. Erst die aktuell zugewiesene Ressource darf sie bestätigen.
    let metadataRevision = 0;
    function ownsMedia() {
      if (vp !== st || st.mode !== 'own' || !st.playbackCurrent() || vid.srcObject) return false;
      if (st.hls) return st.hls.media === vid;
      const expected = st.ctl ? st.ctl.blob : st.nativeOn && st.cur;
      return !!expected && vid.src === expected && vid.currentSrc === expected;
    }
    function originalChanged() {
      if (vp !== st || st.playbackCurrent()) return;
      closePlayer();
      toast(orig.isConnected ? 'Die Videoquelle hat sich geändert. Bitte öffne das Video erneut.'
        : 'Das Video wurde von der Seite entfernt.');
    }
    for (const event of ['emptied', 'loadstart']) {
      orig.addEventListener(event, originalChanged);
      st.cleanup.push(() => orig.removeEventListener(event, originalChanged));
    }
    // Entfernen, Dokumentübernahme und Verdrängung aus der Registry lösen
    // kein Medienereignis aus. Die synchronen Auftragswachen gelten sofort.
    const originalWatch = setInterval(originalChanged, 250);
    st.cleanup.push(() => clearInterval(originalWatch));
    const leaveDocument = () => { if (vp === st) { st.closePaused = true; closePlayer(); } };
    addEventListener('pagehide', leaveDocument);
    st.cleanup.push(() => removeEventListener('pagehide', leaveDocument));
    // Bei Verlust des eigenen MediaSource-Objekts keinen weiteren Versuch
    // auf einem fremden Elementinhalt auslösen und keine Abrufe offen lassen.
    vid.addEventListener('emptied', () => {
      if (st.ctl && st.ctl.blob && (vid.srcObject || vid.src !== st.ctl.blob)) {
        clearTimeout(st.loadTimer);
        ctlStop();
      }
    });
    function rememberPosition() {
      if (!ownsMedia() || st.bridge || metadataRevision !== st.sourceRevision ||
          vid.readyState < 1 || !isFinite(vid.currentTime) || vid.ended) return;
      st.startTime = vid.currentTime;
    }
    vid.addEventListener('seeking', rememberPosition);   // schon das Ziel: fällt die Quelle bei diesem Sprung aus, geht es dort weiter
    vid.addEventListener('seeked', rememberPosition);
    vid.addEventListener('timeupdate', rememberPosition);
    function tryNext() {
      if (vp !== st) return;
      if (!st.playbackCurrent()) { originalChanged(); return; }
      clearTimeout(st.loadTimer);
      if (st.hls) { try { st.hls.destroy(); } catch (e) {} st.hls = null; }
      ctlStop();
      if (st.mode === 'direct') { st.leaveDirect(); st.pageSrc = ''; st.holdOrig = !orig.paused; }   // andere Quelle gewählt: Original zurück an seinen Platz
      st.curViaSession = false;
      while (st.idx < st.sources.length && !playbackAllowed(st.sources[st.idx])) st.idx++;
      if (st.idx >= st.sources.length) { useCapture(); return; }
      const u = st.sources[st.idx++];
      st.sourceRevision = (st.sourceRevision || 0) + 1;
      st.cur = u;
      st.mode = 'own';
      if (st.setPipAllowed) st.setPipAllowed(true);
      kadriShield(false);
      if (!st.bridge) spin.classList.add('on');   // (nahtloser Start: das Bild läuft ja schon – kein Ladekreis)
      st.loadTimer = setTimeout(tryNext, 9000);   // lädt nicht? nächste Quelle
      try { vid.srcObject = null; vid.removeAttribute('src'); } catch (e) {}
      if (!playbackAllowed(u)) { tryNext(); return; }
      // Ladeweg nach belegtem Typ, nicht nach Schreibweise (src/040 mediaTypeOf): HLS nur über den bewachten hls.js-Loader.
      // Ohne Beleg zuerst die eigene Typprobe; direkte native Wiedergabe nur mit eigenem Dateibeleg ('file'). Eine
      // Dateiendung ('claimed-file') ist kein Beleg – ohne lesbare Probe wird die Quelle nicht nativ geladen.
      const type = mediaTypeFor(st, u);
      if (type === 'dash') { tryNext(); return; }
      // R1: in diesem Öffnungsvorgang schon anonym erreichte Endadresse – ohne Typprobe (die sendete die Sitzung) direkt
      // in den kontrollierten Weg, dort nur anonym; der Kopf wird dort selbst geprüft (Liste/Manifest → Ablehnung, WebM nur mit geprüftem Index)
      if (!NATIVE_NET_START && type !== 'hls' && st.anonFinals && st.anonFinals.has(u)) { startCtl(u); return; }
      if (type !== 'hls' && type !== 'file' && !PLAYLIST_RE.test(u) && !(st.probed && st.probed.has(u))) {
        // Während der Probe gibt es noch keine Typentscheidung: der Ladetimer ruht (sonst begänne er vor dem Ergebnis
        // die nächste Quelle). Die Probe selbst ist zeitbegrenzt (src/040). Ihr Ergebnis gilt nur für genau diesen
        // Ladeschritt: derselbe Player, dieselbe Revision, dieselbe Quelle, eigener Modus – sonst verfällt es
        // (Schließen, Quellenwechsel, Navigation). Unlesbar, Fehler oder Zeitüberschreitung: kein nativer Start.
        (st.probed || (st.probed = new Set())).add(u);
        st.idx--;
        clearTimeout(st.loadTimer);
        st.loadTimer = 0;
        const rev = st.sourceRevision;
        const current = () => vp === st && st.sourceRevision === rev && st.cur === u && st.mode === 'own' && st.playbackCurrent();
        const again = () => { if (current()) tryNext(); };
        // Leere eigene Probe: angemeldete Typprobe nur mit dem Budget dieses Öffnungsvorgangs (B-3: eins, nur nach echtem
        // Tipp, nur für die beim Tipp festgehaltene Adresse des Originals, verbraucht VOR jeder asynchronen Arbeit – die
        // Seite kann es durch Umschreiben von orig.src, Quellwechsel oder erneutes Auslösen nicht auffüllen) und nur,
        // solange dieser Ladeschritt gilt.
        const viaSession = (t) => {
          const ap = st.authProbe;
          if (t || !current() || !ap || ap.left < 1 || !ap.key || mediaEvidenceKey(u) !== ap.key) return t;
          // R1: in einem anonym gewordenen Öffnungsvorgang kein Brückenauftrag mit Sitzung – und kein stiller anonymer
          // Ersatz: die angemeldete Probe entfällt ganz (Budget bleibt unberührt)
          if (openingSession().cred !== 'same-origin') return t;
          // H2-C: nur, wenn ihr Ergebnis eine zulässige Aktion tragen kann (src/040 authProbeUseful) – sonst null
          // angemeldete Abrufe; das Budget bleibt unberührt, der Verzicht ist in der Diagnose sichtbar.
          if (!authProbeUseful()) { st.authProbeSkipped = (st.authProbeSkipped || 0) + 1; return t; }
          ap.left = 0;
          // Angemeldeter Dateibeleg nur für DIESEN Öffnungsvorgang (B-1): nie dokumentweit, nie für einen späteren
          return mediaAuthProbe(u).then((r) => { if (r === 'file' && current()) st.authFile = { key: mediaEvidenceKey(u), used: false }; return r; });
        };
        mediaProbe(u, openingSession()).then(viaSession, () => '').then(again, again);
        return;
      }
      if (type === 'hls' || PLAYLIST_RE.test(u)) {
        // Kadri lädt hls.js erst jetzt nach (spart auf jeder Seite ~620 KB) – danach dieselbe Quelle noch einmal
        if (typeof Hls === 'undefined' && IS_KADRI && typeof KADRI_HOOKS !== 'undefined' && KADRI_HOOKS.loadHls && !st.hlsTried) {
          st.hlsTried = true; st.idx--;
          const again = () => { if (vp === st && st.cur === u && st.mode === 'own') tryNext(); };
          KADRI_HOOKS.loadHls().then(again, again);
          return;
        }
        if (!IS_KADRI && typeof loadBundledHls === 'function') loadBundledHls();
        if (typeof Hls !== 'undefined' && Hls.isSupported() && typeof Hls.DefaultConfig.loader.prototype.loadInternal === 'function' &&
            hlsFetchLoader()) {
          // Untertitel zeichnet der Player selbst (⋯ → Untertitel) – hls.js lädt sie nur
          const activeHls = () => vp === st && st.hls === hls && st.cur === u && st.playbackCurrent();
          // R1/HLS: JEDER Abruf dieser Instanz (Playlists, Segmente, Init, Schlüssel, Nebenspuren) läuft über denselben
          // geprüften Loader (src/125 hlsSafeConfig) und fragt unmittelbar vor dem Versand die Sitzungsentscheidung des
          // Öffnungsvorgangs: angemeldet nur dieselbe Origin ohne Weiterleitung (Ausnahme: das Manifest mit offenem Ticket,
          // wie der erste MP4-Abruf), sonst ausdrücklich ohne Cookies. Nach anonymem Verlauf (auch aus MP4) erreicht W
          // daher höchstens eine anonyme Anfrage.
          const allowed = (url) => activeHls() && playbackAllowed(u) && playbackAllowed(url);
          // Seitenbild läuft weiter: dorthin, wo es sein wird, wenn das erste Stück da ist (beim Laden der Liste neu bestimmt)
          const from = () => { const t = st.bridge ? (st.bridge.to = orig.currentTime + 1.2 * (orig.playbackRate || 1)) : st.startTime; return t > 1 ? t : -1; };
          const startPosition = from();
          // Masteranalyse für einen späteren nativen Originalstart: beginnt vor dem ersten Abruf (src/125)
          const masterRun = hlsMasterBegin(st, u);
          const hls = new Hls(hlsSafeConfig(Object.assign({ enableWorker: false, subtitleDisplay: false, autoStartLoad: false, startPosition, maxBufferLength: netInfo().save ? 30 : 60 }, hlsRetry()), guardedHlsLoader(allowed, (context) => {
              if (!activeHls()) return true;
              noteHlsDenial(st, u);
              if (!recoverHlsLevel(hls, context, allowed, vid)) return false;
              st.qualPinned = null;
              refreshQual();
              return true;
            }, (response, context) => {
              if (activeHls()) hlsMasterText(st, u, masterRun, (response && response.url) || context.url, response && response.data);
            }, openingSession(), true)));
          st.hls = hls; st.hlsLost = st.ctlDry = 0; st.hlsGo = null;
          hls.on(Hls.Events.ERROR, (ev, data) => {
            if (!activeHls() || !data) return;
            const ms = hlsPatience(hls, data);
            if (!data.fatal) return;
            if (ms) { hlsAgain(activeHls, hls, ms); return; }
            hlsMasterFailed(st, u, masterRun);
            tryNext();
          });
          hls.on(Hls.Events.MANIFEST_PARSED, (ev, data) => {
            if (!activeHls()) return;
            const master = hlsMasterParsed(st, u, masterRun, data);
            if (master && master.urls.some((x) => !allowed(x))) master.denied = true;
            if (!pruneHlsLevels(hls, allowed)) { queueMicrotask(() => { if (activeHls()) tryNext(); }); return; }
            commitOwnLoad();   // Liste lesbar: erst jetzt das Original anhalten (wie bei Dateien – verweigert der Server Kadri die Liste, läuft es weiter)
            hls.startLevel = hls.levels.length - 1;
            hls.startLoad(from());
            ownPlay();
            refreshQual();
          });
          hls.on(Hls.Events.FRAG_LOADED, () => { if (activeHls()) st.hlsLost = st.ctlDry = 0; });
          hls.on(Hls.Events.LEVEL_SWITCHED, () => refreshQual());
          if (!playbackAllowed(u)) { tryNext(); return; }
          hls.loadSource(u);
          hls.attachMedia(vid);
          return;
        }
        // Native HLS-Varianten wären für Kadri nicht prüfbar. Nächste sichere Quelle oder Original spiegeln.
        if (vid.canPlayType('application/vnd.apple.mpegurl')) st.noNativeHlsStart = true;
        tryNext();
        return;
      }
      if (type !== 'file') { tryNext(); return; }   // kein eigener Dateibeleg (auch .mp4 ohne lesbare Probe): nicht nativ
      // H2 (b): Auch ein Dateibeleg erlaubt in der Erweiterung keinen nativen Netzabruf (src/010 NATIVE_NET_START).
      // H2-C: stattdessen kontrolliert über MediaSource.
      if (!NATIVE_NET_START) { if (!pageFirst(u, 0)) startCtl(u); return; }
      const viaSession = authFileTake(st, u);   // H2 P3-4: ab hier verbraucht, auch wenn der Start scheitert
      st.curViaSession = viaSession;
      st.nativeOn = true;
      commitOwnLoad();
      vid.src = u;
      ownPlay();
    }
    vid.addEventListener('loadedmetadata', () => {
      if (!ownsMedia() || vid.readyState < 1 || metadataRevision === st.sourceRevision) return;
      metadataRevision = st.sourceRevision;
      clearTimeout(st.loadTimer);
      // Nach einem Quellwechsel: andere Länge = anderes Video (z. B. ein vorgeladenes Reel) – sofort zurück
      if (st.expectDur && isFinite(vid.duration) && Math.abs(vid.duration - st.expectDur) > 3 && st.prevCur && st.prevCur !== st.cur) {
        const bad = st.cur, back = st.prevCur;
        st.expectDur = 0; st.prevCur = '';
        st.sources = [back].concat(st.sources.filter((x) => x !== bad && x !== back));
        delete st.srcRes[bad];
        st.idx = 0;
        tryNext();
        showInd('Diese Qualität gehörte zu einem anderen Video');
        return;
      }
      st.expectDur = 0;
      // Abweichende Laufzeit widerlegt die Bindung, gleiche Laufzeit beweist sie nicht.
      if (!st.lenOk) {
        const od = origLen(orig), vd = vid.duration;
        // (Firefox kennt bei MP4 aus Teilstücken ohne Längenangabe nur, was die Seite schon geladen hat: Es ist dieselbe Adresse wie im
        // Element der Seite, nur ihre Länge steht dort zu kurz)
        const cut = GECKO_OWN && !!st.ctl && st.ctl.stats.path === 'fragmentiert' && st.cur === orig.currentSrc && od < vd;
        if (!cut && isFinite(od) && od > 1 && isFinite(vd) && vd > 1 && Math.abs(od - vd) > lenTol(od)) {
          (st.fbBad || (st.fbBad = [])).push(st.cur);
          if (!st.capFallback && st.idx < st.sources.length) tryNext();
          else useCapture();
          return;
        }
        st.lenOk = true;
      }
      // (nahtloser Start: gleich an die Stelle, an der die Seite JETZT ist – etwas voraus, Springen dauert)
      const t0 = st.bridge ? orig.currentTime + 0.3 : st.startTime;
      const there = !!st.ctl && st.ctl.startedAt > 0 && Math.abs(st.ctl.startedAt - t0) < 3;   // (src/127 lädt schon ab dieser Stelle)
      const far = st.earlyMoved && Math.abs(vid.currentTime - t0) > 1; st.earlyMoved = false;   // beim Laden gespult: gilt auch für Streams und für „ganz an den Anfang“
      if (((!st.hls && !there && t0 > 1) || far) && isFinite(vid.duration) && vid.duration > t0) { if (st.bridge) st.bridge.to = t0; try { vid.currentTime = t0; } catch (e) {} }
      vid.playbackRate = st.speed;
      autoOrient(vid.videoWidth, vid.videoHeight);
      refreshQual();
      layoutVideo();
      if (st.refreshDl) st.refreshDl();
      if (st.prevWarm) setTimeout(() => { if (vp === st) st.prevWarm(); }, st.hls ? 250 : 1500);   // (Streams: gleich die kleine Stückliste)
      ownPlay();
    });
    vid.addEventListener('error', () => { if (vid.error && ownsMedia()) tryNext(); });

    let waiting = false;
    function waitOrig() {
      spin.classList.add('on');
      if (waiting) return;
      waiting = true;
      const EV = ['loadedmetadata', 'error'], off = () => { waiting = false; EV.forEach((t) => orig.removeEventListener(t, go, true)); };
      const go = () => { off(); setTimeout(() => { if (vp === st && st.mode === 'own' && !st.handed) useCapture(); }, 50); };
      EV.forEach((t) => orig.addEventListener(t, go, true));   // (Fehler einer <source> kommen am Kind an – der Browser versucht dann die nächste)
      st.cleanup.push(off);
    }
    function useCapture() {
      clearTimeout(st.loadTimer);
      if (parked.has(orig) && orig.readyState < 1 && !orig.error) {   // geparkt (src/063): erst muss es wieder Daten haben
        spin.classList.add('on');
        origWhenBack(orig, () => { if (vp === st && st.mode === 'own' && !st.handed && !st.ctl) useCapture(); });
        return;
      }
      // Original mit Netzadresse: Spiegeln hieße nur zusehen (H2 b) oder scheitert ganz (fremde Daten ohne Freigabe). Dann
      // Kadris Bedienung direkt am laufenden Original (src/165) – mit allen Funktionen, die sicher möglich sind.
      // (Facebook/Instagram: Spiegeln bleibt der erste Weg – außer die Seite spielt nachweislich eine einzelne Datei. Die ließe
      // sich gespiegelt nur ansehen, am Original dagegen voll bedienen; Reel-Ende und Countdown gelten dort genauso)
      const netKind = !NATIVE_NET_START && (!GECKO || GECKO_OWN) && !origPageDriven(orig), netOrig = netKind && (!META || origFullDrive());
      bridgeDrop(netOrig);
      // Die Seite lädt ihr Video selbst noch: Erst mit den ersten Daten steht fest, was sicher geht. Jetzt gespiegelt, bliebe
      // es bis zum Schließen beim Zusehen ohne Bedienung.
      if (netKind && !orig.paused && !orig.error && orig.networkState === 2 && orig.readyState < 1) { waitOrig(); return; }
      if (netKind && orig.readyState < 1 && (orig.error || orig.networkState === 3)) {   // nichts da, was sich zeigen ließe
        toast('Die Seite kann dieses Video nicht laden');
        closePlayer();
        return;
      }
      if (netOrig && useDirect(st.ctlWhy)) return;
      dropOriginal();
      dropPoster();
      const originalUrl = srcOf(orig);
      // Ein angehaltenes Original startet Kadri nur mit positiver Quellenentscheidung (src/260 origSourceAllowed) und –
      // H2 (b) – nur, wenn die Seite es selbst über einen eigenen Datenstrom geladen hat (src/260 origDriveOk): Ein
      // Element mit Netzadresse würde beim Start selbst laden (natives HLS nicht ausschließbar). Es wird nur gespiegelt,
      // solange die Seite es abspielt.
      if (orig.paused && ((originalUrl && !origSourceAllowed(st, originalUrl, playbackAllowed)) || !origDriveOk(orig))) {
        st.closePaused = true;
        toast(orig.played.length || orig.currentTime > 0 ? 'Dieses Video lässt sich hier nicht im eigenen Player zeigen' + (st.ctlWhy ? ' – ' + plainWhy(st.ctlWhy) : '')
          : 'Dieses Video bitte zuerst auf der Seite starten');
        closePlayer();
        return;
      }
      st.holdOrig = false;
      if (!st.openStat.swap) st.openStat.how = 'gespiegelt';
      let ms = null, capWhy = '';
      try { ms = orig.captureStream ? orig.captureStream() : (orig.mozCaptureStream ? orig.mozCaptureStream() : null); } catch (e) {
        // H2-C: ehrlicher Grund – Chromium verweigert das Spiegeln fremder Daten ohne Freigabe ausdrücklich („cross-origin“)
        if (e && /cross-origin/i.test(String(e.message))) capWhy = 'fremde Quelle ohne Freigabe: weder lesbar noch spiegelbar';
      }
      if (!ms && useDirect(capWhy)) return;
      if (!ms) { toast('Dieses Video lässt sich hier nicht im eigenen Player zeigen' + ((st.ctlWhy || capWhy) ? ' – ' + plainWhy(st.ctlWhy || capWhy) : '')); closePlayer(); return; }
      st.mode = 'capture';
      st.cur = '';
      // gespiegelt: Bild-in-Bild nur in Kadri mit Schild (sonst hielte die Seite ihr Video im Hintergrund an)
      kadriShield(true);
      if (st.setPipAllowed) st.setPipAllowed(kadriPage());
      if (st.refreshDl) st.refreshDl();
      try { vid.removeAttribute('src'); } catch (e) {}
      vid.srcObject = ms;
      vid.muted = !FF_CAP;   // Chrome: der Ton kommt vom Original-Video · Firefox: aus der Spiegelung
      vid.play().catch(() => {});
      orig.playbackRate = st.speed;
      releaseOriginalMute(st);
      if (orig.paused && !st.userHold && origDriveOk(orig)) orig.play().catch(() => {});
      spin.classList.remove('on');
      autoOrient(orig.videoWidth, orig.videoHeight);
      updateUI();
      watchMirror(ms);
      // H2 (b): nur ansehen – Start, Pause, Spulen bleiben bei der Seite (steht erst fest, wenn das Original geladen hat)
      const drivable = () => {
        if (vp !== st || st.mode !== 'capture') return;
        st.viewOnly = !origDriveOk(orig);
        if (st.viewOnly) showInd('Gespiegelt – Kadri steuert dieses Seitenvideo nicht' + (st.ctlWhy ? ' – ' + plainWhy(st.ctlWhy) : ''));
      };
      if (orig.readyState >= 1) drivable();
      else { orig.addEventListener('loadedmetadata', drivable, { once: true }); st.cleanup.push(() => orig.removeEventListener('loadedmetadata', drivable)); }
      if (st.prevWarm) setTimeout(() => { if (vp === st && st.mode === 'capture') st.prevWarm(); }, 1500);
    }
    // Spiegeln am Leben halten: Facebook/Instagram laden ein Reel am Ende jeder Schleife NEU ins Videoelement.
    // Dabei reißt die Bildübertragung ab (Ton läuft weiter, Bild schwarz) – dann sofort neu verbinden.
    // Firefox: dasselbe Videoelement zeigt neue Spuren eines Stroms nicht an – dort jedes Neuladen nachholen
    let mirrorAt = 0, mirrorWatch = 0, mutedSince = 0, mirrorLater = 0;
    // Firefox liefert für ein angehaltenes, gerade neu geladenes Original kein Bild (schwarz) – das letzte Bild als
    // Standbild darüberlegen, bis wieder echte Bilder ankommen (Chrome zeigt es von selbst weiter)
    function holdFrame() {
      if (!GECKO || vid.readyState < 2 || !vid.videoWidth) return;
      try {
        if (!st.holdCv) { st.holdCv = document.createElement('canvas'); st.holdCv.className = 'vv vhold'; st.holdCv.style.pointerEvents = 'none'; }
        st.holdCv.width = vid.videoWidth; st.holdCv.height = vid.videoHeight;
        st.holdCv.getContext('2d').drawImage(vid, 0, 0);
        st.holdCv.style.cssText = vid.style.cssText + ';pointer-events:none';
        if (st.holdCv.previousSibling !== vid) vid.after(st.holdCv);
      } catch (e) {}
    }
    function dropHold() { if (st.holdCv && st.holdCv.isConnected) st.holdCv.remove(); }
    function rebind(ms) {
      holdFrame();
      st.mirrorFix = (st.mirrorFix || 0) + 1;
      st.mirrorWhy = 'neu zugewiesen';
      wrap.dataset.mirror = st.mirrorFix + ' ' + st.mirrorWhy;
      vid.srcObject = null;
      vid.srcObject = ms;
      vid.play().catch(() => {});
      lastFrame = mirrorAt = Date.now();
      frameLoop();
    }
    function recapture(why) {
      if (vp !== st || st.mode !== 'capture') return;
      const now = Date.now();
      if (now - mirrorAt < 400) {   // nicht im Kreis neu verbinden
        if (GECKO && !mirrorLater) mirrorLater = setTimeout(() => { mirrorLater = 0; recapture(why); }, 410 - (now - mirrorAt));
        return;
      }
      mirrorAt = now;
      let ms2 = null;
      try { ms2 = orig.captureStream ? orig.captureStream() : (orig.mozCaptureStream ? orig.mozCaptureStream() : null); } catch (e) {}
      if (!ms2) return;
      st.mirrorFix = (st.mirrorFix || 0) + 1;
      st.mirrorWhy = why;
      wrap.dataset.mirror = st.mirrorFix + ' ' + why;   // (nur zur Fehlersuche sichtbar)
      if (GECKO) { holdFrame(); vid.srcObject = null; }
      vid.srcObject = ms2;
      vid.muted = !FF_CAP;
      vid.play().catch(() => {});
      lastFrame = now;
      frameLoop();
      watchMirror(ms2);
    }
    // Wann kam hier zuletzt wirklich ein Bild an? (zuverlässigster Hinweis auf "Ton läuft, Bild schwarz")
    let lastFrame = Date.now(), frameLoopId = 0, lastOrigT = -1, still = 0;
    function frameLoop() {
      if (!vid.requestVideoFrameCallback) return;
      const id = ++frameLoopId;
      const cb = () => { if (id !== frameLoopId || vp !== st) return; lastFrame = Date.now(); still = 0; if (st.holdCv) dropHold(); vid.requestVideoFrameCallback(cb); };
      vid.requestVideoFrameCallback(cb);
    }
    function liveVideo() {
      const so = vid.srcObject;
      const tr = so && so.getVideoTracks ? so.getVideoTracks() : [];
      return tr.filter((t) => t.readyState === 'live');
    }
    function watchMirror(ms) {
      try {
        const cur = () => vid.srcObject === ms;   // Meldungen älterer Ströme zählen nicht mehr
        if (GECKO) {
          // Firefox: der Strom bekommt nach dem Neuladen selbst neue Spuren, nur das Videoelement zeigt sie erst nach
          // erneutem Zuweisen (ein frisch abgegriffener Strom bleibt dort dagegen oft stumm)
          let rb = 0;
          ms.addEventListener('addtrack', (e) => {
            if (!e.track || e.track.kind !== 'video') return;
            clearTimeout(rb);
            rb = setTimeout(() => { if (cur() && vp === st && st.mode === 'capture') rebind(ms); }, 40);
          });
        } else {
          // neue Spur: nur neu verbinden, wenn gerade wirklich kein Bild ankommt (sonst unnötiges Flackern)
          ms.addEventListener('addtrack', () => setTimeout(() => { if (cur() && Date.now() - lastFrame > 600) recapture('neue Spur'); }, 300));
          ms.addEventListener('removetrack', () => setTimeout(() => { if (cur() && !liveVideo().length) recapture('Spur entfernt'); }, 30));
          ms.getVideoTracks().forEach((t) => t.addEventListener('ended', () => setTimeout(() => { if (cur()) recapture('Spur beendet'); }, 30)));
        }
      } catch (e) {}
      if (mirrorWatch) return;
      frameLoop();
      // Neues Video im Original (Schleife, nächstes Reel): neu verbinden, sobald es wieder Bild hat
      const onSrc = () => { if (!GECKO) setTimeout(() => recapture('Original neu geladen'), 60); };
      ['loadedmetadata', 'loadeddata'].forEach((t) => orig.addEventListener(t, onSrc));
      // Wächter: Das Original läuft WIRKLICH weiter (Zeit rückt vor), aber hier kommt seit 1 s kein Bild an
      // – oder die Spur ist weg / stumm? Dann neu verbinden.
      mirrorWatch = setInterval(() => {
        if (vp !== st || st.mode !== 'capture' || document.hidden) { mutedSince = 0; return; }
        const ot = orig.currentTime, moving = !orig.paused && lastOrigT >= 0 && ot !== lastOrigT;
        lastOrigT = ot;
        if (!moving) { mutedSince = 0; lastFrame = Math.max(lastFrame, Date.now() - 300); return; }
        const live = liveVideo();
        if (!live.length) { recapture('kein Bild'); return; }
        if (vid.requestVideoFrameCallback && Date.now() - lastFrame > 1000 && !(GECKO && still > 2)) { still++; recapture('Bild steht'); return; }   // (Firefox: meldet der Strom nie ein Bild, hilft Neuverbinden nicht – es nähme nur jede Sekunde das Bild weg)
        if (live.every((t) => t.muted)) {
          if (!mutedSince) mutedSince = Date.now();
          else if (Date.now() - mutedSince > 1200) { mutedSince = 0; recapture('Bild stumm'); }
        } else mutedSince = 0;
      }, 500);
      st.cleanup.push(() => {
        clearInterval(mirrorWatch);
        clearTimeout(mirrorLater);
        dropHold();
        frameLoopId++;
        ['loadedmetadata', 'loadeddata'].forEach((t) => orig.removeEventListener(t, onSrc));
      });
    }

