    // ----- Steuerleisten ein-/ausblenden -----
    function scheduleHide() {
      clearTimeout(st.hideTimer);
      st.hideTimer = setTimeout(() => {
        if (!M().paused && !st.barDrag && !wrap.querySelector('.vchrome :focus-visible')) wrap.classList.remove('ctl');
      }, 3200);
    }
    wrap.querySelector('.vchrome').addEventListener('focusout', () => { if (vp === st) scheduleHide(); });
    function showControls() { const was = wrap.classList.contains('ctl'); wrap.classList.add('ctl'); scheduleHide(); if (!was) updateUI(); }
    function toggleControls() { if (wrap.classList.contains('ctl')) { wrap.classList.remove('ctl'); clearTimeout(st.hideTimer); } else showControls(); }

    // Fortschritt (weiß) + schon geladener Bereich (halbhell) + Rest (dunkel)
    function paintBar(p) {
      const m = M();
      let b = p;
      try {
        const br = m.buffered, c = m.currentTime, d = m.duration;
        for (let i = 0; i < br.length; i++) {
          if (br.start(i) <= c + 0.5 && br.end(i) >= c) { b = isFinite(d) && d > 0 ? br.end(i) / d : p; break; }
        }
      } catch (e) {}
      if (p >= 0.999) b = 1;
      const P1 = (p * 100).toFixed(2), B1 = (Math.max(p, b) * 100).toFixed(2);
      bar.style.setProperty('--trk', 'linear-gradient(to right,#000 ' + P1 + '%,rgba(0,0,0,.42) ' + P1 + '%,rgba(0,0,0,.42) ' + B1 + '%,rgba(0,0,0,.18) ' + B1 + '%)'   /* umgedreht: wird per invert(1) weiß */);
    }

    // ----- Anzeige aktualisieren -----
    // Nur schreiben, was sich geändert hat – und Zeitleiste/Zeiten nur, solange sie zu sehen sind (beim Einblenden
    // aktualisiert showControls sofort). Spart beim normalen Schauen ständige Stil-Neuberechnungen.
    const uiLast = { cur: '', dur: '', play: null, len: null, mini: '' };
    // Am Ende angehalten (Reels: kurz VOR dem Ende, damit die Seite nicht zum nächsten springt) – aber nur, solange es
    // noch dort steht (nicht nach Zurückspulen)
    function heldAtEnd(m) {
      m = m || M();
      const d = m.duration;
      return !!st.endHold && m.paused && isFinite(d) && d > 0 && m.currentTime >= d - 1.5;
    }
    st.heldAtEnd = heldAtEnd;
    // Spulbereich: Datei/Video = 0 … Länge. Live-Stream mit Zurückspulen (z. B. ARD live) = der Bereich, den der Stream
    // zurückhält (ab 1 min; rechts ist „live“). Sonst (reines Live) kein Spulen.
    // (hls.js gibt Live-Streams eine endliche, wachsende Länge – dort fragen, ob die Liste „live“ ist)
    const hlsDetails = () => {
      try { const h = st.mode === 'own' && st.hls; if (!h) return null; return h.latestLevelDetails || ((h.levels || [])[h.currentLevel] || {}).details || null; } catch (e) { return null; }
    };
    const hlsLive = () => { const dt = hlsDetails(); return !!(dt && dt.live); };
    // Länge der Anzeige: { len, live }. „Live“ nur mit Beleg – eine noch unbekannte Länge (es lädt) ist kein Live-Stream.
    //  Eigener Player: HLS sagt es selbst (Liste ohne Ende), eine Datei ist nie live. Solange er lädt, gilt die Länge, die
    //  das Video der Seite schon kennt. Video der Seite: Kamerastrom, oder „unendlich“ bleibt länger als LIVE_MS stehen
    //  (manche Seiten tragen die echte Länge erst kurz nach dem Start ein).
    const LIVE_MS = 3000, inf = { m: null, src: '', at: 0, tm: 0 };
    const good = (x) => (isFinite(x) && x > 0 ? x : 0);
    st.cleanup.push(() => clearTimeout(inf.tm));
    function lenOf(m) {
      const d = m.duration;
      if (m === vid && st.mode === 'own') {
        const dt = hlsDetails();
        if (dt && dt.live) return { len: 0, live: true };
        return { len: good(d) || (dt && good(dt.totalduration)) || good(st.expectDur) || (m.readyState < 1 ? good(orig.duration) : 0), live: false };
      }
      if (d !== Infinity) { inf.m = null; return { len: good(d), live: false }; }
      if (m.srcObject) return { len: 0, live: true };
      if (inf.m !== m || inf.src !== m.currentSrc) {
        inf.m = m; inf.src = m.currentSrc; inf.at = Date.now();
        clearTimeout(inf.tm); inf.tm = setTimeout(() => { if (vp === st) updateUI(); }, LIVE_MS + 50);
      }
      return { len: 0, live: Date.now() - inf.at >= LIVE_MS };
    }
    const lenText = (l) => (l.len ? fmtTime(l.len) : l.live ? 'Live' : NO_LEN);
    function seekRange(m) {
      m = m || M();
      const d = m.duration;
      if (isFinite(d) && d > 0 && !(m === vid && hlsLive())) return { a: 0, b: d, len: d, live: false };
      try {
        const s = m.seekable;
        if (s && s.length) {
          const a = s.start(0), b = s.end(s.length - 1);
          if (isFinite(a) && isFinite(b) && b - a >= 60) return { a: a, b: b, len: b - a, live: true };
        }
      } catch (e) {}
      return null;
    }
    // Live-Rand: wo „live“ ist – hls.js spielt Live bewusst ein paar Stücke hinter dem Ende der Liste (liveSyncPosition)
    const liveEdge = (r) => { try { const p = st.mode === 'own' && st.hls && st.hls.liveSyncPosition; if (isFinite(p) && p > r.a) return Math.min(r.b, p); } catch (e) {} return r.b; };
    // Live: wie weit hinter live („−5:30“), nah am Live-Rand „LIVE“
    const behind = (r, t) => { if (!lenOf(M()).live) return fmtTime(t); const e = liveEdge(r); return e - t < 8 ? tr('LIVE') : '−' + fmtTime(e - t); };
    function updateUI() {
      // captureStream ist ein Live-Strom, seine Uhr startet bei null.
      // Nur für die Anzeige das Original lesen. M() bleibt die Steuergrenze.
      const m = st.mode === 'capture' ? orig : M();
      const held = heldAtEnd(m);
      const L = lenOf(m), d = L.len, hasLen = d > 0;
      // angehalten am Ende: als fertig zeigen (volle Leiste, Endzeit) · eigener Player lädt noch: die Stelle, an der es weitergeht
      const c = held ? m.duration : m === vid && st.mode === 'own' && m.readyState < 1 ? (st.bridge ? orig.currentTime : st.startTime) || 0 : m.currentTime;
      if (uiLast.len !== hasLen) { uiLast.len = hasLen; wrap.classList.toggle('nolen', !hasLen); }   // Live-Stream: keine Linie
      if (hasLen) {
        const mf = 'scaleX(' + Math.min(1, Math.max(0, c / d)).toFixed(3) + ')';
        if (mf !== uiLast.mini) { uiLast.mini = mf; miniFill.style.transform = mf; }
      }
      const pk = !m.paused ? 'pause' : (held || m.ended) ? 'replay' : 'play';   // am Ende: „noch einmal“ statt Play
      if (uiLast.play !== pk) { uiLast.play = pk; setIcon(bPlay, P[pk]); }
      if (!wrap.classList.contains('ctl') && !st.barDrag) return;   // Leisten aus: Zeiten und Zeitleiste ruhen lassen
      const dvr = hasLen ? null : seekRange(m);   // Live mit Zurückspulen
      const tc = dvr ? behind(dvr, c) : fmtTime(c), td = lenText(L);
      if (tc !== uiLast.cur) { uiLast.cur = tc; tCur.textContent = tc; }
      if (td !== uiLast.dur) { uiLast.dur = td; tDur.textContent = td; }
      if (!st.barDrag) {
        const p = hasLen ? Math.min(1, c / d) : dvr ? clamp((c - dvr.a) / dvr.len, 0, 1) : 0;
        bar.value = String(Math.round(p * 1000));
        paintBar(p);
      }
    }
    const onMediaEv = (e) => {
      const fromOrig = e.currentTarget === orig;
      if (onOrig() !== fromOrig) { if (fromOrig && st.mode === 'own' && vid.readyState < 1) updateUI(); return; }   // eigener Player lädt: Zeit des Seitenbilds zeigen
      if (e.type === 'waiting' && !st.bridge) spin.classList.add('on');   // (die stumme Kopie hinter dem nahtlosen Start lädt unsichtbar)
      if (e.type === 'playing' || e.type === 'canplay') spin.classList.remove('on');
      if (e.type === 'pause' && !st.swipeHold) showControls();   // (kurze Pause beim Wischen übers Video: Leisten nicht zeigen)
      updateUI();
    };
    ['timeupdate', 'durationchange', 'play', 'pause', 'waiting', 'playing', 'canplay', 'seeked'].forEach((t) => {
      vid.addEventListener(t, onMediaEv);
      orig.addEventListener(t, onMediaEv);
      st.cleanup.push(() => orig.removeEventListener(t, onMediaEv));
    });

