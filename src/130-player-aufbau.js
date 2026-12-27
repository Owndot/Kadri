  // opts.userTap: nur onPlayerTap setzt es (echter Tipp – isTrusted – auf Kadris Knopf, src/100/260). Davon hängt die angemeldete Typprobe ab
  // (B-3): höchstens eine je Öffnungsvorgang, nur im Hauptfenster, nur für die beim Tipp festgehaltene Adresse des
  // Originals – spätere Änderungen an orig.src durch die Seite erweitern das nicht.
  function openBrowserPlayer(orig, opts) {
    if (!orig) return;
    const generation = ++playerGeneration;
    if (vp) closePlayer();
    closeDiag();
    ui();
    hidePill();
    if (!root.querySelector('style.vpcss')) { const s = document.createElement('style'); s.className = 'vpcss'; s.textContent = VP_CSS; root.append(s); }

    const srcRes = {};
    const st = {
      orig: orig, sources: FB_MIRROR && (orig.captureStream || orig.mozCaptureStream) ? (FB_TRY_OWN ? fbSureSources(orig, srcRes) : []) : playerSources(orig, srcRes), srcRes: srcRes, idx: 0, hls: null, mode: 'own', cur: '',
      capFallback: FB_TRY_OWN,   // passt die Datei doch nicht (andere Länge): sofort spiegeln
      startTime: orig.currentTime || 0, back: false, loadTimer: 0, hideTimer: 0, u2: 0, locked: false,
      dim: 0, fit: 'contain', speed: 1, wasFs: false, cleanup: [], barDrag: false, orient: '',
      level: 1,      // Lautstärke 0–2 (über 1 = Verstärkung)
      bright: 1,     // Helligkeit 0,15–1,5 (unter 1 = abdunkeln, über 1 = Bild aufhellen)
      actx: null, gain: null, srcNode: null, boostWarned: false,
      framed: IN_FRAME, rfs: false, fsWait: null,   // eingebettetes Fenster: Hauptseite übernimmt Vollbild/Drehen
    };
    st.authProbe = opts && opts.userTap === true && !IN_FRAME ? { key: mediaEvidenceKey(srcOf(orig)), left: 1 } : null;
    { const t = backPlace(orig); if (t > 0) { st.startTime = t; st.back = true; } }   // zuletzt im Player gesehene Stelle (src/260)
    st.sess = m4session();   // R1-Lebenszyklus: eine Sitzungsentscheidung je Öffnungsvorgang, nur sinkend (src/127, src/170)
    vp = st;
    // Identität des Originals beim Öffnen, über alle Ladeversuche hinweg.
    // Eine spätere Auswahl darf keinen neuen Kontext für den alten Player schaffen.
    st.playbackCurrent = mediaOutputContext(orig);
    const playbackCtx = () => mediaRegistry.contextFor(orig);
    // Gemeinsamer Quellenbestand: Kontext des Originals und Kennungen der zulässigen Wiedergabekandidaten.
    st.media = { orig: null, own: null };
    try {
      st.media.orig = playbackCtx();
      const pr = mediaRegistry.selectPlayback(st.media.orig, st.sources);
      st.sources = pr.sources; st.srcIds = pr.ids;
    } catch (e) { st.media.orig = null; }
    // Spät erkannte MPDs bleiben für die gespeicherte Auswahl gesperrt, auch nach Cacheverdrängung.
    const blockedPlayback = new Set();
    st.noteDashPlayback = (key) => {
      if (st.sources.some((u) => dashUrlKey(u) === key)) blockedPlayback.add(key);
      if (key === dashUrlKey(st.fbPrev)) st.fbPrev = '';
      if (st.cancelDashPreview) st.cancelDashPreview(key);
    };
    const playbackAllowed = (u) => !blockedPlayback.has(dashUrlKey(u)) && mediaRegistry.playbackAllowed(playbackCtx(), u);
    // Zeitmessung fürs Öffnen (Diagnose): ab dem Antippen des Knopfs
    st.openStat = openTimes = { t0: tapAt && performance.now() - tapAt < 4000 ? tapAt : performance.now(), how: '' };
    // Tonverstärkung vorbereiten, solange der Tipp auf "Player" noch "frisch" ist (sonst startet der Ton stumm)
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) { st.actx = new AC(); if (st.actx.state === 'suspended') st.actx.resume().catch(() => {}); }
    } catch (e) { st.actx = null; }

    // ----- Oberfläche -----
    const wrap = h('div', { class: CONFIG.openUi === 'controls' ? 'vp ctl' : 'vp' });   // „Nur Bild“: ohne Leisten öffnen
    const vid = document.createElement('video');
    vid.className = 'vv';
    vid.setAttribute('playsinline', '');
    vid.setAttribute('webkit-playsinline', '');
    vid.preload = 'auto';
    const dimEl = h('div', { class: 'vdim' });
    const amb = document.createElement(FF_MOBILE ? 'video' : 'canvas');   // Ambient-Modus (siehe unten)
    amb.className = 'vamb';
    if (FF_MOBILE) {
      amb.muted = true; amb.setAttribute('playsinline', ''); amb.disablePictureInPicture = true;
      amb.style.objectFit = 'fill';
    }
    const ambPic = FF_MOBILE ? document.createElement('canvas') : amb;   // (dort das Mini-Bild daneben, für den eigenen Player)
    ambPic.className = 'vamb'; ambPic.width = 32; ambPic.height = 18;
    const gest = h('div', { class: 'vgest' });
    // Anzeige für Gesten (Text + Füllstand) als Glaskapsel
    const indTxt = h('span', null, '');
    const indFill = h('i');
    const ind = h('div', { class: 'vind g', 'aria-live': 'polite' }, indTxt);
    const seekBig = h('b', null, '0:00'), seekRest = h('small', null, ''), seekDelta = h('i', null, '');
    const seekFill = h('span', { class: 'vseekf' }), seekLine = h('span', { class: 'vseekl' }, seekFill);
    const seekBox = h('div', { class: 'vseek', 'aria-live': 'polite' }, seekBig, seekRest, seekLine, seekDelta);
    // Anzeige fürs doppelte Tippen: Glasscheibe mit Kreispfeil (vor = gespiegelt) – die Zahl zeigt die Sekunden
    const mkSfx = (dir) => {
      const sv = document.createElementNS(NS, 'svg');
      sv.setAttribute('viewBox', '0 0 24 24');
      const mir = document.createElementNS(NS, 'g');
      if (dir > 0) mir.setAttribute('transform', 'matrix(-1 0 0 1 24 0)');
      const spin = document.createElementNS(NS, 'g');
      spin.setAttribute('class', 'spin');
      const arc = document.createElementNS(NS, 'path');
      arc.setAttribute('class', 'arc'); arc.setAttribute('d', 'M12 4.6 A8.4 8.4 0 1 1 4.73 8.8');
      const head = document.createElementNS(NS, 'path');
      head.setAttribute('class', 'head'); head.setAttribute('d', 'M8.7 4.6 L12.6 2 L12.6 7.2 Z');
      spin.append(arc, head); mir.append(spin);
      const t = document.createElementNS(NS, 'text');
      t.setAttribute('x', '12'); t.setAttribute('y', '15.7'); t.setAttribute('text-anchor', 'middle');
      t.textContent = String(SKIP());
      sv.append(mir, t);
      const el = h('div', { class: 'vsfx g ' + (dir > 0 ? 'r' : 'l'), 'aria-live': 'polite' }, h('i'), sv);
      el.lab = t;
      return el;
    };
    const sfxL = mkSfx(-1), sfxR = mkSfx(1);
    const miniLoad = h('i', { class: 'ld' }), miniFill = h('i'), mini = h('div', { class: 'vmini', 'aria-hidden': 'true' }, miniLoad, miniFill);
    const sideMark = h('u'), sideTxt = h('b', { 'aria-hidden': 'true' }, ''), sideIco = icon(P.vol);
    const side = h('div', { class: 'vside g r', 'aria-live': 'polite' }, indFill, sideMark, sideTxt, sideIco);
    const spin = h('div', { class: 'vspin on' });
    const ib = (ic, label, cls) => { const b = h('button', { class: 'vb' + (cls ? ' ' + cls : ''), 'aria-label': label }); b.append(icon(ic)); return b; };
    const chip = (ic, label, aria) => { const b = h('button', { class: 'vchip', 'aria-label': aria }); b.append(icon(ic), h('span', null, label)); return b; };
    const bClose = ib(P.close, 'Schließen', 'g');
    const tSpan = h('span'), tSmall = h('small');
    const title = h('div', { class: 'vtitle' }, tSpan, tSmall);
    // Titel der Seite (bei eingebetteten Fenstern: der Hauptseite) – ohne Titel nur die Adresse, nicht doppelt
    const setTitle = () => { const t = pageTitle(), ho = pageHost(); tSpan.textContent = (t || ho).slice(0, 90); tSmall.textContent = t ? ho : ''; tSmall.hidden = !t; };
    setTitle();
    const bSpeed = h('button', { class: 'vb vtext', 'aria-label': 'Geschwindigkeit' }, '1×');
    // Kadri: Knopf immer – kennt der Browser kein Bild-in-Bild für Webseiten, erklärt er den Weg über den Startbildschirm
    const bPip = document.pictureInPictureEnabled || IS_KADRI ? ib(I.pip, 'Bild-in-Bild', 'vtool') : null;
    const bDl = ib(I.download, 'Herunterladen (z. B. mit YTDLnis)');
    const bShare = ib(I.share, 'Link teilen');
    bDl.hidden = !SHOW_DOWNLOAD;   // wird sichtbar, sobald eine echte Videodatei läuft
    const bBack = h('button', { class: 'vb vskip g', 'aria-label': SKIP() + ' s zurück' }, h('i', { class: 'ring' }), skipIcon(false));
    const bPlay = ib(P.pause, 'Wiedergabe', 'vplay g');
    const bFwd = h('button', { class: 'vb vskip g', 'aria-label': SKIP() + ' s vor' }, h('i', { class: 'ring' }), skipIcon(true));
    const tCur = h('span', { class: 'vtime' }, '0:00');
    const NO_LEN = '–:––';   // Länge noch unbekannt
    const tDur = h('span', { class: 'vtime' }, NO_LEN);
    const tLoad = h('span', { class: 'vload', 'aria-hidden': 'true' }, '');   // „Geladen bis 2:02“ (src/160)
    const bar = h('input', { type: 'range', min: '0', max: '1000', value: '0', class: 'vbar', 'aria-label': 'Position' });
    const bQual = chip(P.hd, 'Auto', 'Qualität');
    const bFit = chip(P.fit, 'Format', 'Bildformat');
    const bRot = chip(P.rotate, 'Drehen', 'Drehen');
    const bLock = chip(P.lock, 'Sperren', 'Bedienung sperren');
    // Aufteilung („oben schlank“): oben nur Download und ⋮ (Titel bleibt lesbar), unten am Daumen CC,
    // Bildformat, Bild-in-Bild, Drehen. Teilen, In App öffnen, Qualität, Tempo, Tonspur, Standbild, Einstellungen: im ⋮-Menü.
    // Teilen/Qualität/Tempo bleiben als unsichtbare Knöpfe (.vstash) bestehen – das Menü löst sie aus.
    const bMore = ib(I.more, 'Mehr');
    const bSubs = chip(P.cc, 'Untertitel', 'Untertitel');   // unten: Untertitel (leuchtet, wenn an)
    const bRep = chip(P.repeat, 'Wiederholen', 'Wiederholen');   // unten: Aus → 1× → ∞ → Aus
    const repNum = h('b', { class: 'vrepn' }, ''); bRep.append(repNum);
    const subEl = h('div', { class: 'vsub', 'aria-live': 'polite' });
    const bUnlock = ib(P.lock, 'Entsperren', 'vunlock g');
    const menu = h('div', { class: 'vmenu g', role: 'menu' });
    bQual.hidden = true;   // erscheint, sobald es Qualitätsstufen gibt
    if (ambPic !== amb) wrap.append(ambPic);
    wrap.append(amb, vid, dimEl, subEl, gest, spin,
      h('div', { class: 'vchrome' },
        h('div', { class: 'vscrim' }),
        h('div', { class: 'vtop' }, bClose, title, h('div', { class: 'vcluster g ia' }, bDl, bMore)),
        h('div', { class: 'vmid' }, bBack, bPlay, bFwd),
        h('div', { class: 'vbot ia' }, h('div', { class: 'vrow' }, tCur, bar, tDur, tLoad), h('div', { class: 'vhead' }, h('div', { class: 'vtools g solo' }, bLock), h('div', { class: 'vtools g' }, bSubs, bRep, bFit, bPip, bRot))), h('div', { class: 'vstash' }, bShare, bQual, bSpeed)),
      ind, side, seekBox, sfxL, sfxR, mini, menu, bUnlock);
    root.append(wrap);
    st.cleanup.push(() => closeDiag(wrap));
    // Lupen-Glas für alle Glasflächen (Größe kommt erst nach dem Einblenden; ändert sie sich, wird neu berechnet)
    requestAnimationFrame(() => wrap.querySelectorAll('.g').forEach(lensWatch));
    st.cleanup.push(() => { if (lensRO) wrap.querySelectorAll('.g').forEach((e) => lensRO.unobserve(e)); });
    // Der Lichtschein (Ambient) ragt über den Rand hinaus – der Player-Bereich darf dadurch nie verrutschen
    wrap.addEventListener('scroll', () => { if (wrap.scrollTop || wrap.scrollLeft) { wrap.scrollTop = 0; wrap.scrollLeft = 0; } }, { passive: true });
    if (toastEl) { wrap.append(toastEl); toastEl.classList.add('g'); lensWatch(toastEl); }   // Hinweise IM Player (im Vollbild wäre alles daneben unsichtbar) – gleiches Glas wie die Knöpfe
    st.wrap = wrap; st.vid = vid;
    st.aspect = 'contain'; st.zoom = 1; st.panX = 0; st.panY = 0; st.qualPinned = null;

    // was gerade steuert: eigenes Video oder das Original. H2 (b): Ein gespiegeltes Original mit Netzadresse (src/260
    // origDriveOk) steuert Kadri nicht – Start und Spulen ließen es selbst laden (natives HLS nicht ausschließbar). Die
    // Bedienung wirkt dann nur auf die eigene Spiegelansicht (srcObject, kein Netzabruf); die Seite spielt unverändert.
    // Direktmodus (src/165): das Original selbst, über einen Griff mit denselben Grenzen für Start und Sprung.
    // Eigener Player lädt noch (keine Länge, kein Bild): Bedienung ab der ersten Sekunde. Gleiche Schnittstelle wie ein
    // Videoelement; Länge und Stelle kommen vom Video der Seite, Sprünge führt earlySeek aus (src/170), Pause gilt auch
    // dann noch, wenn die eigene Kopie fertig geladen ist (userHold).
    const early = {
      get paused() { return !!st.userHold; }, get ended() { return false; }, get seeking() { return false; }, get readyState() { return vid.readyState; },
      get duration() { return hlsLive() ? NaN : lenOf(vid).len || NaN; },
      get currentTime() { return (st.bridge ? orig.currentTime : st.startTime) || 0; }, set currentTime(t) { if (isFinite(t)) earlySeek(t); },
      get buffered() { return vid.buffered; }, get seekable() { return vid.seekable; }, get videoWidth() { return vid.videoWidth; }, get videoHeight() { return vid.videoHeight; },
      get currentSrc() { return vid.currentSrc; }, get audioTracks() { return vid.audioTracks; }, get error() { return vid.error; },
      get playbackRate() { return vid.playbackRate; }, set playbackRate(v) { vid.playbackRate = v; if (st.bridge) { try { orig.playbackRate = v; } catch (e) {} } },   // (das sichtbare Bild ist noch das der Seite)
      play() {
        const was = st.userHold;
        st.userHold = false; earlyResume();
        if (was) spin.classList.add('on');
        vid.play().catch(() => {}); updateUI(); return Promise.resolve();
      },
      // Beim Ziehen nur kurz festhalten (src/170). Sonst wirklich anhalten – auch das Video der Seite, das noch zu sehen und zu
      // hören ist (App verlassen, Sleep-Timer, Kopfhörertaste …)
      pause() {
        if (st.swipeHold) { earlyHold(); return; }
        st.userHold = true; vid.pause();
        if (st.bridge) bridgeEnd('angehalten'); else commitOwnLoad();
        updateUI();
      },
      addEventListener(t, f, o) { vid.addEventListener(t, f, o); orig.addEventListener(t, f, o); }, removeEventListener(t, f, o) { vid.removeEventListener(t, f, o); orig.removeEventListener(t, f, o); },
    };
    const isEarly = () => st.mode === 'own' && vid.readyState < 1 && !st.handed;
    const M = () => (st.mode === 'direct' ? drive : st.mode === 'capture' && origDriveOk(orig) ? orig : isEarly() ? early : vid);
    // Ton beim Spiegeln: Chrome spielt ihn weiter über das Original. Firefox (mozCaptureStream) leitet ihn in die
    // Spiegelung um – dort kommt er also aus unserem Video, und die Lautstärke wird dort geregelt.
    const VOL = () => (st.mode === 'direct' || (st.mode === 'capture' && !FF_CAP) ? orig : vid);

