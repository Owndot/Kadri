    // ----- Bedienelemente -----
    // Play nach dem Ende: Sprung an den Anfang ist dann gewollt (nicht als Schleife werten)
    function togglePlay() { const m = M(); if (m.paused) { if (st.heldAtEnd(m)) { try { m.currentTime = 0; } catch (e) {} }   // am Ende angehalten: von vorn
        st.endHold = false; st.userSeekAt = Date.now(); if (m !== early) st.userHold = false; m.play().catch(() => {}); } else { st.userPauseAt = Date.now(); m.pause(); } showControls(); }
    function seekBy(d) {
      const m = M();
      const max = isFinite(m.duration) ? m.duration - 0.5 : m.currentTime + d;
      st.userSeekAt = Date.now();
      try { m.currentTime = clamp(m.currentTime + d, 0, max); } catch (e) {}
      updateUI();
    }
    const SPEEDS = [1, 1.25, 1.5, 2, 0.5, 0.75];
    const AUTO_OVER = 0.14;   // so weit unter 0 % weiterwischen = Auto (dazwischen bleibt es ganz dunkel)
    // Nur wenn ausdrücklich gewünscht (Einstellung autoRotate): Querformat-Videos automatisch drehen
    function autoOrient(w, hgt) {
      if (!CONFIG.autoRotate || !w || !hgt || !isFs()) return;
      st.orient = w > hgt ? 'landscape' : 'portrait';
      lockO(st.orient);
    }
    // Eingebettetes Fenster: Vollbild und Drehen erledigt die Hauptseite für uns (siehe "Eingebettete Fenster")
    function isFs() { return !!(document.fullscreenElement || document.webkitFullscreenElement || (st.framed && st.rfs)); }
    function lockO(o) {
      if (st.framed) { fpost(window.parent, { t: 'orient', o: o || '' }); return; }
      try {
        if (o) screen.orientation.lock(o).catch(() => {});
        else if (screen.orientation && screen.orientation.unlock) screen.orientation.unlock();
      } catch (e) {}
    }
    // Echter Vollbildmodus (dabei zeigt der Browser seinen Hinweis "Zum Beenden…" – nur auf Wunsch)
    function enterFs() {
      if (st.framed) {
        return new Promise((res) => {
          const done = () => { if (st.fsWait === done) st.fsWait = null; clearTimeout(tm); st.wasFs = isFs(); res(); };
          st.fsWait = done;
          fpost(window.parent, { t: 'take', fs: true });
          // Hauptseite antwortet nicht (Skript dort aus)? Dann wie bisher selbst versuchen – der Tipp gilt noch
          const tm = setTimeout(() => {
            if (st.fsWait !== done) return;
            st.fsWait = null;
            if (!fb.ack) { st.framed = false; enterFs().then(res); } else { st.wasFs = isFs(); res(); }
          }, 700);
        });
      }
      try {
        const rq = wrap.requestFullscreen || wrap.webkitRequestFullscreen;
        const pr = rq && rq.call(wrap, { navigationUI: 'hide' });
        if (pr && pr.then) return pr.then(() => { st.wasFs = true; }, () => { st.wasFs = false; });
        if (rq) st.wasFs = true;
      } catch (e) {}
      return Promise.resolve();
    }
    function exitFs() {
      lockO('');
      if (st.framed) fpost(window.parent, { t: 'exitfs' });
      try { if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(() => {}); } catch (e) {}
      st.orient = '';
    }
    const stop = (e) => { e.stopPropagation(); };
    // Vollbild verloren (z. B. durch Drehen)? Beim nächsten Tipp zurückholen – nur mit Tipp erlaubt der Browser das
    function regainFs() {
      if (!CONFIG.startFullscreen || isFs() || vp !== st) return;
      enterFs().then(() => {
        if (!isFs()) return;
        st.fsStart = true;
        st.fsLost = false;
        if (st.orient) lockO(st.orient);
      });
    }
    // (Bild-in-Bild holt das Vollbild NICHT zurück – das würde den Tipp "verbrauchen", den Bild-in-Bild braucht)
    const on = (el, fn) => { if (el) el.addEventListener('click', (e) => { stop(e); if (el !== bClose && el !== bRot && el !== bPip && el !== bDl) regainFs(); fn(); showControls(); }); };
    on(bClose, () => closePlayer());
    on(bPlay, togglePlay);
    const btnSkip = (dir) => {
      const now = Date.now();
      seekBy(dir * SKIP());
      if (st.skipRun && st.skipRun.zone === dir && now < st.skipRun.until) st.skipRun.total += SKIP();
      else st.skipRun = { zone: dir, total: SKIP() };
      st.skipRun.until = now + 650;
      showSkipFx(dir, st.skipRun.total);
    };
    on(bBack, () => btnSkip(-1));
    on(bFwd, () => btnSkip(1));
    const spLabel = (v) => String(v).replace('.', UI_EN() ? '.' : ',') + '×';
    const setSpeed = (v) => { st.speed = v; M().playbackRate = v; bSpeed.textContent = spLabel(v); };
    on(bSpeed, () => setSpeed(SPEEDS[(SPEEDS.indexOf(st.speed) + 1) % SPEEDS.length]));   // unsichtbar – nur für alte Wege
    // Tempo im ⋮-Menü: Liste zum Antippen (wie YouTube), langsam → schnell
    const openSpeed = () => openMenu('Geschwindigkeit', SPEEDS.slice().sort((a, b) => a - b).map((v) => ({
      label: v === 1 ? spLabel(1) + ' · Normal' : spLabel(v), cur: v === st.speed, fn: () => { setSpeed(v); toast(spLabel(v)); },
    })), false, openMore);
    // Bild-in-Bild: kleines Fenster über anderen Apps. Dabei endet das Vollbild – das darf den Player NICHT schließen.
    const pipFallback = () => {
      // Manche Android-Browser kennen nur das automatische Bild-in-Bild: Video im Vollbild + zum Startbildschirm wischen
      const hint = () => toast('Zum Startbildschirm wischen – das Video läuft im kleinen Fenster weiter (Bild-in-Bild für den Browser in den Android-Einstellungen erlauben)');
      if (isFs()) { hint(); return; }
      enterFs().then(() => { if (isFs()) { st.fsStart = true; hint(); } else toast('Bild-in-Bild ist hier nicht möglich'); });
    };
    // Bild-in-Bild nur, wo es zuverlässig läuft: NICHT beim Spiegeln und nicht auf Facebook/Instagram/Threads –
    // dort hält die Seite ihr Video im Hintergrund an, das kleine Fenster stünde still. Dann gibt es weder den
    // Knopf noch das automatische kleine Fenster beim Wischen zum Startbildschirm (auch nicht für das Seitenvideo).
    // (Kadri: im EIGENEN Player auch auf Facebook/Instagram – die Seite kann ihn dort nicht anhalten)
    st.pipOk = !!bPip && (!META || IS_KADRI);
    function setPipAllowed(ok) {
      ok = !!ok && !!bPip && (!META || IS_KADRI);
      if ((!ok || st.mode === 'direct') && st.origNoPip === undefined) {
        st.origNoPip = !!orig.disablePictureInPicture;
        st.cleanup.push(() => { try { orig.disablePictureInPicture = st.origNoPip; } catch (e) {} });
      }
      st.pipOk = ok;
      try { PIC().disablePictureInPicture = !ok; } catch (e) {}
      if (bPip) bPip.style.display = ok ? '' : 'none';
      if (ok) return;
      try { orig.disablePictureInPicture = true; } catch (e) {}
      if (pipIsOurs(PIC())) { try { document.exitPictureInPicture().catch(() => {}); } catch (e) {} }
    }
    st.setPipAllowed = setPipAllowed;
    on(bPip, () => {
      if (!st.pipOk) return;
      const pic = PIC();
      if (pipIsOurs(pic)) { document.exitPictureInPicture().catch(() => {}); return; }
      st.pipAt = Date.now();
      let pr;
      try { pic.disablePictureInPicture = false; pr = pic.requestPictureInPicture(); } catch (e) { pr = Promise.reject(e); }
      Promise.resolve(pr).then(() => { st.pipAt = Date.now(); }, () => { st.pipAt = 0; pipFallback(); });
    });
    const onPipEnter = () => { st.pipAt = Date.now(); st.fsStart = false; };
    const onPipLeave = () => { st.pipAt = Date.now(); };
    picOn('enterpictureinpicture', onPipEnter);
    picOn('leavepictureinpicture', onPipLeave);
    // Herunterladen: Teilen-Menü öffnen (z. B. YTDLnis) – der Player bleibt offen
    // Läuft eine echte Videodatei (MP4/WebM, kein Stream)? Dann lässt sie sich direkt speichern.
    const directUrl = () => (st.mode === 'own' && !st.hls && st.cur && /^https?:/i.test(st.cur) && !PLAYLIST_RE.test(st.cur) && !mediaIsDashManifest(st.cur)) ? st.cur : '';
    // Download und Teilen nur zeigen, wenn sie für DIESES Video auch funktionieren:
    // Download = Datei zum Speichern oder ein Link genau dieses Videos für YTDLnis (dazu ggf. die Helfer-App, hdlProbe)
    // Teilen   = eine Adresse, die eine andere App abspielen kann
    st.refreshDl = () => {
      let link = '';
      try { link = SHOW_DOWNLOAD ? postUrlFor(orig) : ''; } catch (e) {}
      bDl.hidden = !(directUrl() || link || hdlShown() || dashInfo.size);
      hdlProbe();
      hdlRefreshMenu();
    };
    // ---------- Helfer-App: direkte MP4-Downloads (Phase C3) ----------
    // Nur MP4-Dateien, die der Player selbst direkt abspielt (directUrl, kein Stream, kein blob:). Erst ein Tipp auf
    // „Mit der Helfer-App speichern“ startet; der Helfer lädt die Datei ohne Cookies, Referer oder Sitzung des Browsers
    // über den verschlüsselten Kanal. Verlangt der Server eine Anmeldung, scheitert es mit Hinweis – kein anderer Weg.
    // Der Auftrag liegt im Hintergrund (überdauert Browser- und Helfer-Neustart); der Player fragt nur nach dem Stand,
    // solange er offen und sichtbar ist.
    const hdlCurrent = st.playbackCurrent || mediaOutputContext(orig);
    const hdlStandalone = (u) => playbackAllowed(u) && mediaRoleHint(u) === 'unknown' &&
      !['hls', 'dash'].includes(mediaTypeOf(u));
    const hdlUrl = () => {
      const d = directUrl();
      // st.cur ist beim Öffnen zunächst nur ein Kandidat. Das sichtbare Bild kann noch vom Seitenplayer kommen.
      // Erst die tatsächlich geladene eigene Quelle freigeben; auch bei Qualitätswechseln keine alte Datei nehmen.
      if (!d || vid.readyState < 2 || vid.error || vid.srcObject) return '';
      if (!hdlCurrent() || !hdlStandalone(d) || !vid.videoWidth || !vid.videoHeight) return '';
      const c = st.ctl;
      if (c) {
        // MediaSource hat keine Netzadresse. Nur der lebende Controller kennt den Weg
        // von der unveränderten Auswahl über die Endadresse bis zu diesem dekodierten Bild.
        if (c.dead || c.v !== vid || c.url !== d || !c.blob || !c.blob.startsWith('blob:') ||
            c.blob !== vid.src || c.blob !== vid.currentSrc || !mediaUrlOk(c.final) || !hdlStandalone(c.final) ||
            !c.info || !c.info.video || c.info.webm || c.stats.state !== 'spielt' ||
            !['progressiv', 'fragmentiert'].includes(c.stats.path)) return '';
      } else {
        try { if (vid.currentSrc !== new URL(d).href) return ''; } catch (e) { return ''; }
      }
      return !/\.(webm|ogv|ogg|mkv|mov|avi)(\?|#|$)/i.test(d) ? d : '';
    };
    st.hdl = { ok: false, hls: false, dash: false, checked: '', pending: null, gen: 0, job: null, url: '', busy: false, timer: 0 };
    // ---------- Downloadauswahl aus dem gemeinsamen Quellenbestand (P2) ----------
    // Angeboten wird jede MP4, die nach den Belegen eigenständig, an dieses Video gebunden und auswählbar ist – unabhängig
    // davon, was der Player gerade spielt (HLS läuft weiter, nichts wird umgeschaltet). Zwei Herkünfte: (1) die vom eigenen
    // Player tatsächlich geladene Datei (Kontext des eigenen Videoelements; jeder Quellwechsel = neue Epoche), (2) beim
    // Öffnen und im Menü beobachtete Quellen des Originalvideos (Kontext vom Öffnen: wechselt die Seite das Medium, ist er
    // veraltet und davon wird nichts mehr angeboten). Das Menü startet nichts und ruft keine Medien ab; erst der Tipp auf
    // einen Eintrag startet genau einen Auftrag. Der Helfer prüft den Abruf selbst (Netz, Status, Länge, Typ, Signatur).
    if (!st.media) st.media = { orig: null, own: null };
    function hdlOwnObserve() {
      const u = hdlUrl();
      if (!u) return '';
      const c = mediaRegistry.contextFor(vid);
      st.media.own = c;
      const h = Math.min(vid.videoWidth || 0, vid.videoHeight || 0);
      const r = mediaRegistry.observe(c, Object.assign({ url: u, provenance: { kind: 'player', origin: 'own-player' },
        association: { state: 'bound', evidence: ['own-player-loaded'] }, browser: 'loaded' },
        h > 0 ? { quality: { status: 'observed', value: { height: h }, evidenceIds: ['decoded-frame'] } } : {}));
      return r.ok ? r.sourceId : '';
    }
    function hdlOptions(refresh) {
      const caps = { supported: true }, out = [];
      if (!hdlCurrent()) return out;
      const own = hdlOwnObserve();
      if (own && st.media.own) selectDownloads(mediaRegistry.snapshot(st.media.own), caps).forEach((o) => { if (o.sourceId === own) out.push(Object.assign({ ctx: st.media.own, own: true }, o)); });
      if (st.media.orig) {
        if (refresh) mediaObserveLight(orig, st.media.orig);
        // Die aktive Datei darf die Bildprüfung nicht als Seitenangabe umgehen.
        // Alternative <source>-Einträge gelten nur, solange sie am Original stehen.
        const ctx = st.media.orig, id = (u) => u && mediaRegistry.idOf(ctx, u);
        const duplicate = id(directUrl()), final = st.ctl && id(st.ctl.final);
        hdlElementOptions(orig, ctx, mediaRegistry.snapshot(ctx)).forEach((o) => {
          if (o.sourceId !== duplicate && o.sourceId !== final) out.push(Object.assign({ ctx }, o));
        });
      }
      out.forEach((o) => { o.step = st.sourceRevision; });
      return out;
    }
    const hdlAttemptable = (refresh) => hdlOptions(refresh).filter((o) => o.state === 'attemptable');
    // ---------- P4b: HLS-Streams über die Helfer-App ----------
    // Angeboten werden an dieses Video gebundene HLS-Listen: die vom eigenen Player tatsächlich gespielte (hls.js hat
    // Bilder daraus gezeigt) und vom Originalvideo belegte. Erst der Tipp auf „Stream speichern …“ fragt den Helfer nach
    // einem Plan (hlsplan: er lädt und prüft die Listen selbst); erst der Tipp auf eine Option startet (hlsstart).
    function hlsOwnObserve() {
      const u = st.cur, el = vid;   // (eigener Name: die Freigabeprüfung der MP4 oben bleibt in den Mutationsproben eindeutig)
      if (!st.hls || !u || !/^https?:/i.test(u) || !/\.m3u8(\?|#|$)/i.test(u) || mediaIsDashManifest(u) || el.readyState < 2 || el.error) return '';
      const c = mediaRegistry.contextFor(vid);
      st.media.own = c;
      const r = mediaRegistry.observe(c, { url: u, kind: 'hls', provenance: { kind: 'player', origin: 'own-player' },
        association: { state: 'bound', evidence: ['own-player-loaded'] }, browser: 'loaded' });
      return r.ok ? r.sourceId : '';
    }
    function hlsOptions(caps) {
      const out = [];
      if (!hdlCurrent()) return out;
      const own = hlsOwnObserve();
      if (own && st.media.own) selectStreams(mediaRegistry.snapshot(st.media.own), caps).forEach((o) => { if (o.sourceId === own) out.push(Object.assign({ ctx: st.media.own }, o)); });
      if (st.media.orig) {
        const dup = own && st.cur ? mediaRegistry.idOf(st.media.orig, st.cur) : '';
        selectStreams(mediaRegistry.snapshot(st.media.orig), caps).forEach((o) => { if (o.sourceId !== dup) out.push(Object.assign({ ctx: st.media.orig }, o)); });
      }
      for (const o of out) o.current = playerOutputContext();
      return out;
    }
    const hlsAttemptable = (assume) => hlsOptions({ hls: assume || st.hdl.hls }).filter((o) => o.state === 'attemptable');
    // ---------- S3c: DASH-Streams über die Helfer-App ----------
    // MPDs aus der Netzbeobachtung: Diagnose; angeboten nur mit dem Beleg am Originalvideo (src/062, src/105).
    function dashList() {
      if (!st.media || !st.media.orig) return [];
      try { dashObserveFor(orig, st.media.orig); } catch (e) {}
      return selectDashStreams(mediaRegistry.snapshot(st.media.orig)).map((o) => Object.assign({ ctx: st.media.orig }, o));
    }
    // Adresse, für die geprüft wird (caps/find): die geladene eigene Datei, sonst die erste auswählbare Alternative
    function hdlPrimary() {
      const u = hdlUrl();
      if (u) return u;
      const o = hdlAttemptable(false)[0];
      if (o) {
        const r = mediaRegistry.resolveSelection(o.ctx, o.sourceId, o.revision);
        return r.ok ? r.url : '';
      }
      // sonst ein speicherbarer Stream (P4b): caps sagen dann, ob der Helfer HLS kann; find findet einen laufenden Auftrag
      const h = hlsAttemptable(true)[0];
      if (h) {
        const r = mediaRegistry.resolveStream(h.ctx, h.sourceId, h.revision);
        return r.ok ? r.url : '';
      }
      // sonst ein am Originalvideo belegter DASH-Stream (src/062): sonst würde die Helfer-App dafür nie gefragt
      return dashProvenUrl();
    }
    function dashProvenUrl() {
      try {
        const o = dashList().find((x) => x.state === 'attemptable');
        const r = o ? mediaRegistry.resolveDash(o.ctx, o.sourceId, o.revision) : null;
        return r && r.ok && dashProvenNow(orig, r.url) ? r.url : '';
      } catch (e) { return ''; }
    }
    const hdlShown = () => !!(st.hdl.ok && (hdlAttemptable(false).length || (st.hdl.hls && hlsAttemptable(false).length) || (st.hdl.dash && dashProvenUrl())));
    // Gehört der laufende Auftrag zu diesem Player (eine seiner bekannten Quellen)?
    const hdlJobHere = () => !!st.hdl.url && (st.hdl.url === hdlUrl() || !!(st.media.orig && mediaRegistry.idOf(st.media.orig, st.hdl.url)) ||
      !!(st.media.own && mediaRegistry.idOf(st.media.own, st.hdl.url)));
    const hdlActive = (j) => !!j && ['starting', 'unconfirmed', 'running', 'cancelling'].indexOf(j.state) >= 0;
    const hdlText = (j) => tr(j.label) + (j.progress ? ' · ' + j.progress : '');
    // Diagnose der Helfer-Downloads: Zustand liegt seitenweit in 080 (hdlDiags), hier nur die Angaben zur Quelle (ohne Adresse)
    // Angaben zur Quelle beim Tipp festhalten (danach kann der Player schon zu sein)
    // Zustand der eigenen Wiedergabe genau dieser Adresse (nur Zahlen; null = Player zu, anderes Medium oder fehlender Bildbeleg)
    const ranges = (r) => { let t = 0; try { for (let i = 0; i < r.length; i++) t += r.end(i) - r.start(i); } catch (e) {} return Math.round(t); };
    function hdlPlaySample(u) {
      const el = vid;   // (eigener Name: die Freigabeprüfung oben bleibt in den Mutationsproben eindeutig)
      if (vp !== st || !u || hdlUrl() !== u) return null;
      const me = el.error;
      return { rs: el.readyState, w: el.videoWidth || 0, h: el.videoHeight || 0, buf: ranges(el.buffered), played: ranges(el.played),
        err: me ? me.code : 0, paused: !!el.paused };
    }
    function hdlDiagInfo(o, u) {
      return hdlSourceInfo(o, o.own ? hdlPlaySample(u) : null);
    }
    st.hdlDiagText = () => hdlDiagText(hdlDiags[0]);
    hdlDiagChanged = () => { if (vp === st) { try { bDl.dataset.hdlDiag = st.hdlDiagText(); } catch (e) {} } };
    st.cleanup.push(() => { if (vp === st) hdlDiagChanged = null; });
    function hdlSet(j, quiet) {
      const before = st.hdl.job;
      st.hdl.job = j || null;
      if (j) hdlDiagUpdate(j);
      bDl.classList.toggle('on', hdlActive(j));
      if (!quiet && j && before && before.id === j.id && before.state !== j.state && !hdlActive(j)) toast(j.label);
      if (menuOpen() && st.hdl.menu) dlMenu(false, true);   // offenes Menü zeigt den Stand live
      if (hdlActive(j)) hdlWatch(); else hdlStop();
    }
    st.hdlSwap = (id, j) => { if (vp === st && st.hdl.job && st.hdl.job.id === id) hdlSet(j, true); };   // zweiter Auftrag für dieselbe Datei (src/080 hdlSecond)
    st.hdlNews = (j) => { if (vp === st && st.hdl.job && st.hdl.job.id === j.id && st.hdl.job.state !== j.state && hdlActive(st.hdl.job)) hdlSet(j); };
    function hdlStop() { clearTimeout(st.hdl.timer); st.hdl.timer = 0; }
    // Stand abfragen: alle 1,5 s, nur solange der Player offen und die Seite sichtbar ist (Android: Tab im
    // Hintergrund → keine Abfragen; beim Zurückkommen geht es weiter, der Helfer lädt unabhängig davon).
    function hdlWatch() {
      if (st.hdl.timer) return;
      st.hdl.timer = setTimeout(function tick() {
        st.hdl.timer = 0;
        const j = st.hdl.job;
        if (vp !== st || !hdlActive(j)) return;
        if (document.hidden) { st.hdl.timer = setTimeout(tick, 1500); return; }
        helperDl('status', { id: j.id }).then((r) => {
          if (vp !== st || !st.hdl.job || st.hdl.job.id !== j.id) return;
          if (r && r.ok && r.value && r.value.job) { hdlSet(r.value.job); if (!r.value.reachable) hdlWatch(); }
          else hdlWatch();
        });
      }, 1500);
    }
    const onHdlVis = () => { if (!document.hidden && hdlActive(st.hdl.job)) { hdlStop(); hdlWatch(); } };
    onVisChange(onHdlVis);
    st.cleanup.push(() => { hdlStop(); offVisChange(onHdlVis); });
    // Kann der gekoppelte Helfer das? Und läuft für diese Datei schon ein Auftrag (z. B. nach Neustart des Browsers)?
    // Drei getrennte Dinge: pending = die laufende Prüfung (Adresse + Generation), checked = die Adresse, für die
    // caps und find vollständig beantwortet sind, gen = Zähler. Eine veraltete Antwort (anderer Player, neuere
    // Prüfung, Quelle inzwischen ungeeignet oder eine andere) wird verworfen, OHNE die spätere Prüfung derselben
    // Adresse zu sperren. Neu geprüft wird nur auf einen Anlass (Laden, Sprung fertig, Quellwechsel) – keine
    // Schleife, keine Wiederholung von selbst und kein Medienabruf (caps/find fragen nur den Helfer).
    // Zustand der Prüfung am Download-Knopf (im geschlossenen Shadow-DOM; nur Zustand und Zähler, nie eine Adresse) –
    // für die Diagnose der Tests, wenn ein erwarteter Eintrag fehlt.
    // Ist das Download-Menü offen, während die Prüfung läuft, zeigt es danach gleich den neuen Stand (Helfer-Eintrag oder Grund).
    const hdlMark = (s) => {
      st.hdl.state = s;
      try { bDl.dataset.hdl = s; bDl.dataset.hdlGen = String(st.hdl.gen); } catch (e) {}
      if (s !== 'pending' && s !== 'find' && s !== 'stale' && st.hdl.menuList && menuOpen() && menu.querySelector('.vmlist') === st.hdl.menuList) dlMenu(false, true);
    };
    function hdlProbe() {
      if (typeof KADRI_DOWNLOAD !== 'function') return;   // (Firefox/Userscript: kein Kanal zur Helfer-App)
      const u = hdlPrimary();
      if (!u || st.hdl.checked === u || (st.hdl.pending && st.hdl.pending.u === u)) return;
      const gen = ++st.hdl.gen;
      st.hdl.pending = { u, gen };
      hdlMark('pending');
      const current = () => vp === st && !!st.hdl.pending && st.hdl.pending.gen === gen;
      const drop = (why) => { st.hdl.pending = null; hdlMark(why); };
      helperDl('caps').then((r) => {
        if (!current()) return;
        if (hdlPrimary() !== u) { drop('stale'); hdlProbe(); return; }   // (eine jetzt geeignete andere Quelle gleich prüfen)
        const v = r && r.ok && r.value;
        st.hdl.err = (v && v.error) || (r && r.error && r.error.kind) || '';   // fester Code (z. B. unpaired), nie Text
        st.hdl.ok = !!(v && v.supported);
        st.hdl.hls = !!(v && v.supported && v.hls);   // P4b: nur ein Helfer, der HLS meldet (alte: nie)
        st.hdl.dash = !!(v && v.supported && v.dash);   // S3c: nur ein Helfer, der "dashdl" meldet
        st.hdl.dashAlt = !!(v && v.supported && v.dash && v.dashAlt);   // S4b-6: und Server-Alternativen prüft
        st.hdl.dashUrlq = !!(v && v.supported && v.dash && v.dashUrlq);   // S4b-8: und Annex-I-Adressparameter bildet
        st.hdl.dashWebm = !!(v && v.supported && v.dash && v.dashWebm);   // VP9/Opus aus WebM und Rundungsfugen der Zeitleiste
        if (!(v && v.reachable)) { drop('unreachable'); return; }   // vorübergehend: ein späterer Anlass prüft erneut
        if (!st.hdl.ok) { st.hdl.checked = u; drop('unsupported'); return; }
        hdlMark('find');
        st.refreshDl();
        helperDl('find', { url: u }).then((f) => {
          if (!current()) return;
          if (hdlPrimary() !== u) { drop('stale'); hdlProbe(); return; }
          if (!(f && f.ok)) { drop('unreachable'); return; }
          st.hdl.checked = u; st.hdl.url = u; drop('ok');
          // laufender Auftrag zu dieser Datei (z. B. nach Neuöffnen des Players): Diagnose auch dafür, Quelle unbekannt
          if (f.value && hdlActive(f.value) && !hdlDiagFor(f.value.id)) hdlDiagNew({ origin: '?', binding: '?', ageSec: -1, existing: true }, u, f.value);
          hdlSet(f.value && hdlActive(f.value) ? f.value : null, true);
        });
      });
    }
    // Start nach Tipp. Doppelte Tipps: solange ein Start läuft, nichts; dieselbe Datei im Hintergrund → derselbe Auftrag.
    function hdlStart(o, app) {   // app: ausdrücklich mit der Helfer-App, auch wenn der Server sie zuletzt abwies
      if (!o || st.hdl.busy) return;
      // Nur die aktuell gebundene, unveränderte Quelle dieses Players (Revision/Epoche/Dokument geprüft)
      const sel = mediaRegistry.resolveSelection(o.ctx, o.sourceId, o.revision);
      if (!sel.ok || vp !== st || !hdlStandalone(sel.url) || !hdlAttemptable(true).some((now) =>
        now.sourceId === o.sourceId && now.revision === o.revision && now.step === o.step && now.own === o.own)) {
        toast('Die Quelle hat sich geändert – bitte erneut auswählen'); return;
      }
      const u = sel.url;
      if (hdlActive(st.hdl.job) && st.hdl.url === u) { toast(hdlText(st.hdl.job)); return; }
      if (!app && bsInstead(u, () => hdlStart(o, true))) return;
      st.hdl.busy = true;
      toast('Helfer-App startet den Download …');
      const info = Object.assign(hdlDiagInfo(o, u), { stage: 'start' });
      // Nur für die eigene Wiedergabe: nach einem Fehler einmal nachsehen, ob der Browser dieselbe Adresse weiter lädt
      const local = info.play ? () => (st.sourceRevision === o.step ? hdlPlaySample(u) : null) : null;
      hdlStartMp4(u, (pageTitle() || 'Video').slice(0, 100)).then((r) => {
        st.hdl.busy = false;
        // Diagnose unabhängig vom Player: auch wenn er inzwischen zu oder ersetzt ist (Gerätetest R3)
        if (r && r.ok && r.value && r.value.job) hdlDiagNew(Object.assign(info, { existing: !!r.value.existing, name: r.name }), u, r.value.job, local);
        else hdlDiagFailure(info, r);
        if (vp !== st) return;
        if (!r) { toast('Helfer-App nicht erreichbar'); return; }
        if (!r.ok) { toast((r.error && r.error.message) || 'Helfer-App: Verbindung fehlgeschlagen'); return; }
        st.hdl.url = u;
        hdlSet(r.value.job, true);
        toast(r.value.existing ? tr('Läuft schon') + ': ' + hdlText(r.value.job) : (r.value.job.state === 'unconfirmed'
          ? 'Verbindung unterbrochen – Stand wird geprüft' : 'Helfer-App lädt – Fortschritt hier im Menü und in der Benachrichtigung'));
      });
    }
    // P4b: Plan holen (Tipp auf „Stream speichern …“) und die Optionen zeigen; nichts startet von selbst.
    const hlsOptLabel = (x) => (x.height ? x.height + 'p' : tr('Qualität unbekannt')) + ' · ' +
      (x.audio === 'muxed' ? tr('Ton im Stream') : tr('Ton') + ': ' + (x.audio.name || x.audio.lang || tr('eigene Spur')));
    function hlsPlanMenu(o) {
      if (!o || st.hdl.busy) return;
      const sel = mediaRegistry.resolveStream(o.ctx, o.sourceId, o.revision);
      if (!o.current() || !sel.ok) { toast('Die Quelle hat sich geändert – bitte erneut auswählen'); return; }
      st.hdl.busy = true;
      toast('Helfer-App prüft den Stream …');
      const info = Object.assign(hdlDiagInfo(o, sel.url), { stream: true, stage: 'hlsplan' });
      helperDl('hlsplan', { url: sel.url, bind: sel.bind }).then((r) => {
        st.hdl.busy = false;
        if (!r || !r.ok || !r.value || !Array.isArray(r.value.options)) hdlDiagFailure(info, r, sel.url);
        if (vp !== st || !o.current()) return;
        if (!r) { toast('Helfer-App nicht erreichbar'); return; }
        if (!r.ok || !r.value || !Array.isArray(r.value.options)) { toast((r.error && r.error.message) || 'Stream lässt sich nicht speichern'); return; }
        const p = r.value;
        if (p.job && hdlActive(p.job)) { st.hdl.url = sel.url; hdlSet(p.job, true); toast(tr('Läuft schon') + ': ' + hdlText(p.job)); return; }
        const resume = p.job && p.job.state === 'interrupted' ? p.job : null;
        const dur = p.duration > 0 ? fmtTime(p.duration) + ' · ' : '';
        const items = p.options.slice(0, 12).map((x) => ({
          label: (resume ? tr('Fortsetzen') + ': ' : '') + hlsOptLabel(x),
          sub: dur + (x.bandwidth ? Math.round(x.bandwidth / 1000) + ' kbit/s · ' : '') +
            tr(o.identity === 'played' ? 'diese Wiedergabe' : 'laut Seite, Länge/Inhalt ungeprüft') + (x.codecs === 'ok' ? '' : ' · ' + tr('Format wird beim Laden geprüft')),
          fn: () => hlsGo(sel.url, p.planId, x, resume, o) }));
        openMenu(resume ? 'Stream fortsetzen' : 'Stream speichern', items);
      });
    }
    function hlsGo(u, planId, x, resume, o) {
      if (st.hdl.busy || !o.current() || mediaRegistry.resolveStream(o.ctx, o.sourceId, o.revision).url !== u) return;
      st.hdl.busy = true;
      toast(resume ? 'Helfer-App setzt den Download fort …' : 'Helfer-App startet den Download …');
      const info = Object.assign(hdlDiagInfo(o, u), { stream: true, planned: true, stage: resume ? 'hlsresume' : 'hlsstart' });
      const op = resume ? 'hlsresume' : 'hlsstart';
      const args = resume ? { id: resume.id, planId, option: x.id } : { planId, option: x.id, name: (pageTitle() || 'Video').slice(0, 100) };
      helperDl(op, args).then((r) => {
        st.hdl.busy = false;
        if (r && r.ok && r.value && r.value.job) hdlDiagNew(Object.assign(info, { existing: !!r.value.existing }), u, r.value.job, null);
        else hdlDiagFailure(info, r);
        if (vp !== st) return;
        if (!r) { toast('Helfer-App nicht erreichbar'); return; }
        if (!r.ok) { toast((r.error && r.error.message) || 'Helfer-App: Verbindung fehlgeschlagen'); return; }
        st.hdl.url = u;
        hdlSet(r.value.job, true);
        toast(r.value.job.state === 'unconfirmed' ? 'Verbindung unterbrochen – Stand wird geprüft'
          : 'Helfer-App lädt den Stream – Fortschritt hier im Menü und in der Benachrichtigung');
      });
    }
    // S3c: Plan für DASH (der Helfer lädt das MPD, vergleicht Kadris Fingerabdruck, prüft das Profil) und eindeutig
    // zugeordnete Optionen; gestartet wird nur per Tipp (dashstart)
    function dashPlanMenu(d) {
      if (!d || st.hdl.busy) return;
      const sel = mediaRegistry.resolveDash(d.x.ctx, d.x.sourceId, d.x.revision);
      if (!sel.ok) { toast('Die Quelle hat sich geändert – bitte erneut auswählen'); return; }
      // P0-B B2: derselbe Player mit demselben Original und eigener Kandidat frisch – unmittelbar vor dashplan
      const scope = () => vp === st && st.orig === d.v;
      if (!dashOfferStill(d, sel.bind, scope)) { toast(DASH_CHANGED); return; }
      st.hdl.busy = true;
      toast('Helfer-App prüft den Stream …');
      const info = Object.assign(hdlDiagInfo(d.x, d.offer.url), { stream: true, dash: true, stage: 'dashplan' });
      helperDl('dashplan', Object.assign({ url: d.offer.url, fp: d.offer.fp, bind: sel.bind, guard: dashGuard(d, sel.bind, scope) }, dashPlayedArg(d.offer) ? { played: dashPlayedArg(d.offer) } : {},
        d.offer.alt ? { alt: d.offer.alt } : {})).then((r) => {
        st.hdl.busy = false;
        if (!r || !r.ok || !r.value || !Array.isArray(r.value.options)) hdlDiagFailure(info, r);
        if (vp !== st) return;
        if (!r) { toast('Helfer-App nicht erreichbar'); return; }
        if (!r.ok || !r.value || !Array.isArray(r.value.options)) { toast((r.error && r.error.message) || 'Stream lässt sich nicht speichern'); return; }
        const p = r.value;
        // P0-B B2: nach der asynchronen Planantwort VOR jeder Nutzung – auch vor der Übernahme eines laufenden Auftrags
        if (!dashOfferStill(d, sel.bind, scope)) { toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl
        if (p.job && hdlActive(p.job)) { st.hdl.url = d.offer.url; hdlSet(p.job, true); toast(tr('Läuft schon') + ': ' + hdlText(p.job)); return; }
        const its = dashOptionItems(p, d.offer.gate);
        if (!its.length) { toast('Auswahl nicht eindeutig zuordenbar – nicht angeboten'); return; }
        const dur = p.duration > 0 ? fmtTime(p.duration) + ' · ' : '';
        openMenu('DASH-Stream speichern', its.slice(0, 12).map((it) => ({
          label: it.label,
          sub: (it.o.played ? tr('läuft gerade') + ' · ' : '') + dur + (it.o.bandwidth ? Math.round(it.o.bandwidth / 1000) + ' kbit/s · ' : '') + dashFormat(it.o),
          stay: true,
          fn: () => openMenu('Video speichern?', dashAsk(d, it, () => dashGo(d.offer.url, p.planId, it.o, d.x, d, sel.bind))) })));
      });
    }
    function dashGo(u, planId, x, o, d, bind) {
      if (st.hdl.busy) return;
      // unmittelbar vor dashstart erneut (P0-B B2: derselbe Player mit demselben Original): sonst nichts senden
      if (!dashOfferStill(d, bind, () => vp === st && st.orig === d.v)) { toast(DASH_CHANGED); return; }
      st.hdl.busy = true;
      toast('Helfer-App startet den Download …');
      const info = Object.assign(hdlDiagInfo(o, u), { stream: true, dash: true, planned: true, stage: 'dashstart' });
      helperDl('dashstart', { planId, option: x.id, name: (pageTitle() || 'Video').slice(0, 100), guard: dashGuard(d, bind, () => vp === st && st.orig === d.v) }).then((r) => {
        st.hdl.busy = false;
        if (r && r.ok && r.value && r.value.job) hdlDiagNew(Object.assign(info, { existing: !!r.value.existing }), u, r.value.job, null);
        else hdlDiagFailure(info, r);
        if (vp !== st) return;
        if (!r) { toast('Helfer-App nicht erreichbar'); return; }
        if (!r.ok) { toast((r.error && r.error.message) || 'Helfer-App: Verbindung fehlgeschlagen'); return; }
        st.hdl.url = u;
        hdlSet(r.value.job, true);
        toast(r.value.job.state === 'unconfirmed' ? 'Verbindung unterbrochen – Stand wird geprüft'
          : 'Helfer-App lädt den Stream – Fortschritt hier im Menü und in der Benachrichtigung');
      });
    }
    function hdlCancel() {
      const j = st.hdl.job;
      if (!hdlActive(j)) return;
      helperDl('cancel', { id: j.id }).then((r) => {
        if (vp !== st) return;
        if (!r || !r.ok) { toast((r && r.error && r.error.message) || 'Helfer-App nicht erreichbar'); return; }
        hdlSet(r.value.job, true);
        toast(r.value.reachable ? hdlText(r.value.job) : 'Helfer-App nicht erreichbar – Abbruch wird nachgeholt');
      });
    }
    function playerOutputContext(current = () => vp === st) {
      const rev = st.sourceRevision, source = st.cur;
      return mediaOutputContext(orig, () => st.playbackCurrent() && current() && st.sourceRevision === rev && st.cur === source);
    }
    function browserSave(d, allowed) {
      if (!allowed()) return;
      toast('Download wird vorbereitet …');
      browserDownload(d, allowed).then((ok) => {
        if (ok) { toast('Download an Browser übergeben'); return; }
        // Der Server gibt die Datei nicht als Download frei: alle Wege zur Auswahl
        if (allowed()) dlMenu(true);
      });
    }
    // Alle Wege zum Speichern (langes Drücken auf ⬇, oder wenn der Browser nicht darf)
    // An YTDLnis / eine andere App übergeben: Der Browser verliert dabei das Vollbild (und holt es ohne Berührung nicht
    // zurück). Darum: Player hält an, und kommst du zurück, ist er zu – die Seite steht an deiner Stelle.
    const dlOut = (f) => {
      st.dlAt = Date.now(); st.dlCancel = false;
      const r = f();
      // Teilen-Menü abgebrochen? Dann bleibt der Player offen
      if (r && r.then) r.then((ok) => { if (!ok) { st.dlCancel = true; st.dlAt = 0; } });
    };
    const hdlMenuKey = (options) => JSON.stringify(options.map((o) => [o.sourceId, o.revision, o.step, o.state]));
    function hdlRefreshMenu() {
      if (!st.hdl.menuList || !menuOpen() || menu.querySelector('.vmlist') !== st.hdl.menuList) return;
      if (st.hdl.view !== hdlMenuKey(hdlOptions(false))) dlMenu(false, true);
    }
    // Seite schreibt die Stückadressen um: Bilder vergleichen (src/129), solange das Menü offen ist; passt es, erscheint der Eintrag hier
    function dashPics() {
      if (!dashInfo.size || dashProvenUrl()) return;
      dashPicRun(orig, 40000).then((r) => {
        if (vp !== st || !r) return;
        if (r.ok) hdlProbe();
        if (st.hdl.menuList && menuOpen() && menu.querySelector('.vmlist') === st.hdl.menuList) dlMenu(false, true);
      });
    }
    function dlMenu(browserFailed, keep) {
      const d = directUrl();
      let link = '';
      try { link = SHOW_DOWNLOAD ? postUrlFor(orig) : ''; } catch (e) {}
      const items = bsItems();
      st.hdl.menu = false;
      // Prüfung noch nicht fertig oder vorübergehend gescheitert: beim Öffnen erneut fragen (nur den Helfer, kein Medienabruf)
      const channel = typeof KADRI_DOWNLOAD === 'function' && CONFIG.systemHelper !== false;
      if (META && st.media && st.media.orig && hdlCurrent()) mediaObserveLight(orig, st.media.orig);   // inzwischen erkannte Datei (src/060 assetFiles)
      if (channel && !keep) { hdlProbe(); dashPics(); }
      const sources = hdlOptions(!keep);
      st.hdl.view = hdlMenuKey(sources);
      const opts = st.hdl.ok ? sources : [];
      const can = opts.filter((o) => o.state === 'attemptable');
      const sOpts = st.hdl.ok ? hlsOptions({ hls: st.hdl.hls }) : [];
      const streams = sOpts.filter((o) => o.state === 'attemptable');
      const j = hdlActive(st.hdl.job) && hdlJobHere() ? st.hdl.job : null;
      // DASH nur mit dem Beleg am Originalvideo (src/062); sonst nennt der Hinweis unten den Grund.
      let dashD = null;
      try { if (st.hdl.ok && st.media && st.media.orig) dashD = dashOfferFor(dashList(), dashFromOf(orig), { reachable: true, dash: st.hdl.dash, dashAlt: st.hdl.dashAlt, dashUrlq: st.hdl.dashUrlq, dashWebm: st.hdl.dashWebm }, orig); } catch (e) { dashD = null; }
      if (dashD && dashD.offer) dashOfferPin(dashD, orig);   // (für die Nachprüfung vor Plan, Auswahl und Start)
      const dashOk = dashD && dashD.offer ? dashD : null;
      // S4b: Warum kein DASH-Angebot? Dieselben Ebenen wie Webseiten-Knopf und Diagnose (src/046)
      let dashItem = null, dashRead = false, dashMatch = false;
      try {
        const hc = st.hdl.ok ? { known: true, reachable: true, supported: true, dash: !!st.hdl.dash }
          : st.hdl.state === 'unreachable' ? { known: true, reachable: false, error: st.hdl.err || '' }
            : st.hdl.state === 'unsupported' ? { known: true, reachable: true, supported: false } : { known: false };
        const lv = dashLevelsFor(orig, [st.media && st.media.orig ? mediaRegistry.snapshot(st.media.orig) : [], st.media && st.media.own ? mediaRegistry.snapshot(st.media.own) : []], hc, dashD);
        if (lv && lv.first) { dashItem = { label: lv.main, sub: lv.sub, stay: true, fn: () => {} }; dashRead = lv.e1.ok; dashMatch = lv.code === 'E2/element-unproven'; }
      } catch (e) { dashItem = null; }
      if (j || can.length || streams.length || dashOk) {
        st.hdl.menu = true;
        if (j) {
          items.push({ label: 'Helfer-App: ' + tr(j.label), sub: j.progress || 'Stand wird abgefragt', stay: true, fn: () => {} });
          if (j.state !== 'cancelling') items.push({ label: 'Download abbrechen', sub: 'Helfer-App hört sofort auf und löscht die Teil-Datei', fn: hdlCancel });
        } else {
          // je auswählbare MP4 ein Eintrag (beste bekannte Qualität zuerst); keine Qualitätsangabe = unbekannt
          // Ist der Eintrag nachweislich das gesehene Video oder nur von der Seite zugeordnet? (siehe selectDownloads)
          // P4b: Streams – erst Plan (Qualität/Ton wählen), dann Start. Tatsächlich Geladenes (MP4 oder Stream) zuerst,
          // sonst bisherige Reihenfolge (stabile Sortierung).
          const refused = (o) => { const r = mediaRegistry.resolveSelection(o.ctx, o.sourceId, o.revision); return r.ok && bsKnown(r.url); };
          can.slice(0, 4).map((o) => ({ loaded: o.loaded, item: refused(o) ? bsKnownItems((app) => hdlStart(o, app)) : { label: 'Mit Helper herunterladen',
            sub: (o.typeChecked === false ? tr('Video (Typ prüft die Helfer-App)') : 'MP4') + (o.height ? ' · ' + o.height + 'p' : '') + ' · ' + tr('direkt in die Helfer-App · kein neuer Tab') + ' · ' +
              tr(hdlEvidenceText(o)), fn: () => hdlStart(o) } }))
            .concat(streams.slice(0, 2).map((o) => ({ loaded: o.loaded, item: { label: 'Stream mit Helper herunterladen …', sub: tr('als MP4 · Qualität und Ton wählen') + ' · ' +
              tr(hdlEvidenceText(o)), fn: () => hlsPlanMenu(o) } })))
            .concat(dashOk ? [{ loaded: true, item: dashOfferItem(dashOk, () => dashPlanMenu(dashOk)) }] : [])
            .sort((a, b) => Number(!!b.loaded) - Number(!!a.loaded)).forEach((e) => items.push(...[].concat(e.item)));
        }
        if (dashMatch) items.push(dashItem);
      } else if (st.hdl.ok) {
        // erkannt, aber nicht über die Helfer-App: verständlich sagen warum – ohne Adresse
        if (dashItem && dashRead) items.push(dashItem);
        else if ((st.hls || PLAYLIST_RE.test(st.cur || '')) && !st.hdl.hls) items.push({ label: 'Helfer-App: Stream erkannt', sub: 'Diese Helfer-App-Version speichert keine Streams', stay: true, fn: () => {} });
        else if (sOpts.some((o) => o.reason === 'ambiguous' || o.reason === 'not-bound')) items.push({ label: 'Helfer-App: Stream nicht sicher zugeordnet', sub: 'gehört nicht nachweislich zu diesem Video – nicht angeboten', stay: true, fn: () => {} });
        else if (sOpts.some((o) => o.reason === 'protected')) items.push({ label: 'Helfer-App: Stream geschützt', sub: 'verschlüsselt (DRM/AES) – nicht speicherbar', stay: true, fn: () => {} });
        else if (opts.some((o) => o.reason === 'ambiguous' || o.reason === 'not-bound')) items.push({ label: 'Helfer-App: MP4 nicht sicher zugeordnet', sub: 'gehört nicht nachweislich zu diesem Video – nicht angeboten', stay: true, fn: () => {} });
        else if (opts.some((o) => o.reason === 'browser-failed') || (st.mode === 'own' && (() => { const el = vid; return !!el.error; })())) items.push({ label: 'Helfer-App: Video lässt sich nicht abspielen', sub: 'nur nachweislich abspielbare Dateien werden angeboten', stay: true, fn: () => {} });
        else if (d && /\.(webm|ogv|ogg|mkv|mov|avi)(\?|#|$)/i.test(d)) items.push({ label: 'Helfer-App: Format nicht unterstützt', sub: 'die Helfer-App speichert MP4 und HLS (kein WebM/MOV)', stay: true, fn: () => {} });
        else if (dashItem) items.push(dashItem);
        else items.push({ label: 'Helfer-App: keine speicherbare Quelle erkannt', sub: d && !hdlUrl() ? 'Video noch nicht geladen – kurz abspielen und ⬇ erneut tippen' : 'keine MP4-Datei oder kein Stream nachweislich zu diesem Video', stay: true, fn: () => {} });
      } else if (dashItem && dashRead) {
        items.push(dashItem);
      } else if (channel) {
        // Helfer-Kanal vorhanden, Fähigkeit (noch) nicht bestätigt: Stand nennen statt den Helfer-Weg stillschweigend wegzulassen
        const s = st.hdl.state;
        if (s === 'pending' || s === 'find') items.push({ label: 'Helfer-App wird geprüft …', sub: 'Eintrag erscheint gleich hier', stay: true, fn: () => {} });
        else if (s === 'unreachable') items.push(st.hdl.err === 'unpaired' || st.hdl.err === 'rejected' ? { label: pageDlHelperText(st.hdl.err), stay: true, fn: () => {} }
          : { label: 'Helfer-App nicht erreichbar', sub: 'App öffnen und ⬇ erneut tippen', stay: true, fn: () => {} });
        else if (s === 'unsupported') items.push({ label: 'Helfer-App: diese Version kann keine direkten Downloads', sub: 'Helfer-App aktualisieren', stay: true, fn: () => {} });
        else if (d && HDL_FORMAT.test(d)) items.push({ label: 'Helfer-App: Format nicht unterstützt', sub: 'die Helfer-App speichert MP4 und HLS (kein WebM/MOV)', stay: true, fn: () => {} });
        else if (dashItem) items.push(dashItem);
        else items.push({ label: 'Helfer-App: keine speicherbare Quelle erkannt', sub: d && !hdlUrl() ? 'Video noch nicht geladen – kurz abspielen und ⬇ erneut tippen' : 'keine MP4-Datei oder kein Stream nachweislich zu diesem Video', stay: true, fn: () => {} });
      }
      const current = (link || d) && playerOutputContext();
      const linkAllowed = link && mediaOutputFor(link, current, orig);
      const fileAllowed = d && mediaOutputFor(d, () => current() && playbackAllowed(d), orig);
      if (link) items.push({ label: 'Mit YTDLnis', sub: 'direkt öffnen',
        fn: () => { if (linkAllowed()) dlOut(() => toYtdlnis(link, linkAllowed)); } });
      // Browser-Download nur bei einer Datei derselben Herkunft (sonst öffnet der Browser sie als Seite, siehe 105) und nicht
      // auf Android: dort öffnen Browser die Datei auch dann oft als Seite (Weiterleitung auf einen anderen Server)
      // Kadri für Chrome: der Browser lädt jede direkt erreichbare Datei als Datei (src/095 browserFile), auch auf Android.
      if (d && bfCan(d)) items.push(bfItem(d, fileAllowed));
      else if (d && !browserFailed && sameOrigin(d) && !IS_ANDROID_UA()) items.push({ label: 'Im Browser herunterladen',
        sub: 'Download-Manager des Browsers · bleibt auf dieser Seite', fn: () => browserSave(d, fileAllowed) });
      if (d) {
        items.push({ label: 'Im Browser öffnen', sub: 'nur öffnen: neuer Tab, kein Download – dort ⋮ → Herunterladen',
          fn: () => pageDlOpenTab(d, fileAllowed) });
        items.push({ label: 'Hier speichern', sub: 'Player bis zum Ende offen lassen',
          fn: () => directDownload(d, () => toast('Die Seite sperrt den Download'), fileAllowed) });
      }
      const shareAllowed = link ? pageLinkOutputFor(link, current, orig) : fileAllowed;
      if (shareAllowed) items.push({ label: 'Teilen …', sub: 'an eine andere App',
        fn: () => { if (shareAllowed()) dlOut(() => link ? sharePageLink(link, shareAllowed) : shareUrl(d, shareAllowed)); } });
      if (!items.length) { toast('Für dieses Video gibt es keine Datei zum Herunterladen'); return; }
      openMenu('Herunterladen', items, keep);
      st.hdl.menuList = menu.querySelector('.vmlist');
    }
    // Tipp: immer die Auswahl (Helfer-App zuerst, dann YTDLnis, Browser, Teilen) – nie von selbst zur Videodatei
    // navigieren, keinen Browser-Download und keine andere App starten; gehandelt wird erst auf einen Eintrag.
    on(bDl, () => dlMenu());
    bDl.addEventListener('contextmenu', (e) => { e.preventDefault(); e.stopPropagation(); dlMenu(); });
    // Teilen: der Link zum Video – Beitrag (Instagram/Facebook/TikTok …), sonst die Seite. In einem eingebetteten
    // Fenster fragt das Skript die Hauptseite nach ihrer Adresse (nur für das Fenster, das gerade den Player zeigt).
    on(bShare, () => {
      const title = pageTitle();
      const current = playerOutputContext();
      let link = '';
      try { link = postUrlFor(orig); } catch (e) {}
      const local = link || location.href.split('#')[0];
      const localAllowed = pageLinkOutputFor(local, current, orig);
      if (IN_FRAME) {
        if (st.shareWaiting) return;
        st.shareWaiting = true;
        let done = false;
        const finish = (u, t) => {
          if (done) return;
          done = true;
          st.shareWaiting = false;
          if (fb.onPageUrl === finish) fb.onPageUrl = null;
          if (!current()) return;
          // Die URL aus postMessage bleibt eine untypisierte Adresse und braucht die Medienprüfung.
          const parentAllowed = u && mediaOutputFor(u, current);
          if (parentAllowed && parentAllowed()) sharePageLink(u, parentAllowed, t || title);
          else sharePageLink(local, localAllowed, title);
        };
        fb.onPageUrl = finish;
        fpost(window.parent, { t: 'askurl' });
        setTimeout(finish, 500);
        return;
      }
      sharePageLink(local, localAllowed, title);
    });
    // Ein Menü merkt sich nur die Auswahl. Weder Metadaten noch ein Menüaufbau
    // starten Netzarbeit. Ein Wechsel entwertet auch den noch sichtbaren Eintrag.
    let appPending = null;
    function appMenuItem() {
      if (DOWNLOAD_ONLY) return null;
      const url = st.mode === 'own' && st.cur;
      const postId = () => IG ? igCodeFor(orig) : TT ? ttInfo(orig).id : '';
      const id = !url && postId();
      if (!url && !id) return null;
      let released = false;
      const selection = playerOutputContext(() => generation === playerGeneration && (vp === st || (released && !vp)));
      const current = () => selection() && (url ? st.mode === 'own' && playbackAllowed(url) : postId() === id);
      const lookup = url ? null : IG ? igVideoUrl : ttVideoUrl;
      const leave = () => {
        released = true;
        // Nur die bewachte Rückgabe (src/260) darf das Original verstellen.
        closePlayer();
      };
      return { label: 'In App öffnen', sub: 'z. B. VLC', trusted: true, fn: async () => {
        if (!current() || released || (appPending && appPending())) return;
        appPending = current;
        try {
          await sendVideoToApp(orig, current, { url, lookup, beforeOpen: leave });
        } finally {
          if (appPending === current) appPending = null;
        }
      } };
    }
    vid.addEventListener('loadeddata', () => { if (vp === st) st.refreshDl(); });
    // Auch nach einer abgeschlossenen Helferprüfung können Belege hinzukommen oder entfallen.
    const hdlChanged = () => {
      if (vp !== st) return;
      if (st.media.orig && hdlCurrent()) mediaObserveLight(orig, st.media.orig);
      st.refreshDl();
    };
    const hdlObserver = new MutationObserver(hdlChanged);
    hdlObserver.observe(orig, { attributes: true, attributeFilter: ['src', 'type'], childList: true, subtree: true });
    const hdlEvents = ['emptied', 'error', 'loadeddata'];
    hdlEvents.forEach((ev) => orig.addEventListener(ev, hdlChanged));
    st.cleanup.push(() => {
      hdlObserver.disconnect();
      hdlEvents.forEach((ev) => orig.removeEventListener(ev, hdlChanged));
    });
    ['emptied', 'error'].forEach((ev) => vid.addEventListener(ev, hdlChanged));
    ['seeked', 'canplay'].forEach((ev) => vid.addEventListener(ev, hdlRefreshMenu));
    // Wieder geeignet nach einem Sprung/Puffern (z. B. springt die Brücke beim Öffnen): danach kommt kein loadeddata
    // mehr. hdlProbe tut nichts, wenn die Quelle schon geprüft ist oder gerade geprüft wird.
    ['canplay', 'seeked'].forEach((ev) => vid.addEventListener(ev, () => { if (vp === st) hdlProbe(); }));
    st.refreshDl();

