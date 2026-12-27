    // ----- Menüs: Glas-Blatt von unten -----
    // head: Überschrift (leer = keine) · back: Untermenü – Pfeil ‹ (und die Zurück-Taste) führt dorthin zurück
    let menuTrigger = null;
    function openMenu(head, items, keepScroll, back) {
      const focused = root.activeElement;
      const keyboard = focused && wrap.contains(focused) && focused.matches(':focus-visible');
      const named = (b) => b.getAttribute('aria-label') || (b.firstChild && b.firstChild.textContent);
      const previousLabel = keyboard && menu.contains(focused) && named(focused);
      if (!menuOpen()) menuTrigger = focused && focused.closest('.vchrome') ? focused : null;
      const old = keepScroll && menu.classList.contains('on') ? menu.querySelector('.vmlist') : null;
      const oldTop = old ? old.scrollTop : 0;
      menu.textContent = '';
      st.menuBack = back || null;
      const list = h('div', { class: 'vmlist' });
      if (head || back) {
        const bk = back ? ib(P.back, 'Zurück', 'vmb') : null;
        if (bk) bk.addEventListener('click', (e) => { stop(e); back(); });
        menu.append(h('div', { class: 'vmh' + (back ? ' bk' : '') }, bk, head || ''));   // (h übersetzt die Texte)
      }
      menu.append(list);
      const hit = (b, it) => b.addEventListener('click', (e) => {
        stop(e);
        if (it.trusted && !e.isTrusted) return;
        regainFs();
        if (!it.stay) closeMenu();
        it.fn();
      });
      if (items.head) {
        // Speichern (src/096): „Mehr“ bleibt bei einer Aktualisierung offen; die Zurück-Taste führt daraus zur ersten Ansicht
        const step = (on) => { st.menuBack = on ? () => { view.back(true); } : null; };
        const view = dlSheet(items, items.head, { cls: 'vmi', hit: hit, more: !!(old && old.querySelector('.dls.m')), moved: (on) => { step(on); list.scrollTop = 0; edges(); } });
        if (view.classList.contains('m')) step(true);
        list.append(view);
      } else items.forEach((it) => {
        const b = h('button', { class: 'vmi' + (it.cur ? ' cur' : '') + (it.stack ? ' stack' : ''), role: 'menuitemradio', 'aria-checked': it.cur ? 'true' : 'false' },
          String(it.label), it.sub ? h('small', null, String(it.sub)) : null);
        hit(b, it);
        list.append(b);
      });
      wrap.classList.add('menu');
      menu.classList.add('on');
      const edges = () => {
        list.classList.toggle('mt', list.scrollTop > 1);
        list.classList.toggle('mb', list.scrollTop + list.clientHeight < list.scrollHeight - 1);
      };
      list.addEventListener('scroll', edges, { passive: true });
      if (oldTop) list.scrollTop = oldTop;
      if (keyboard) {
        // Bei Live-Aktualisierungen und geänderten Einstellungen möglichst auf derselben Zeile bleiben.
        const all = Array.from(list.querySelectorAll('button:not(:disabled)')).filter((b) => b.getClientRects().length);
        const target = (previousLabel && all.find((b) => named(b) === previousLabel)) || list.querySelector('.cur') || all[0];
        if (target) target.focus();
      }
      requestAnimationFrame(edges);
    }
    function closeMenu() {
      const restore = menuTrigger && menu.contains(root.activeElement) && root.activeElement.matches(':focus-visible');
      menu.classList.remove('on');
      wrap.classList.remove('menu');
      st.menuBack = null;
      if (restore && vp === st && !st.locked) {
        showControls();
        menuTrigger.focus({ preventScroll: true });
      }
      menuTrigger = null;
      scheduleHide();
    }
    const menuOpen = () => menu.classList.contains('on');
    // Zurück-Taste bei offenem Menü: eine Ebene zurück (Untermenü → ⋮) oder Menü zu – nie gleich den Player schließen
    const menuStepBack = () => { if (st.menuBack) st.menuBack(); else closeMenu(); };
    st.closeMenu = closeMenu;
    menu.addEventListener('keydown', e => {
      if (e.altKey || e.ctrlKey || e.metaKey || !menuOpen()) return;
      if (e.key === 'Tab') { closeMenu(); return; }
      if (e.key === 'Escape') {
        e.preventDefault(); stop(e);
        menuStepBack();
        return;
      }
      if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) return;
      e.preventDefault(); stop(e);
      const buttons = Array.from(menu.querySelectorAll('button:not(:disabled)')).filter((b) => b.getClientRects().length);   // (ohne Eingeklapptes)
      const i = buttons.indexOf(root.activeElement);
      const n = buttons.length;
      if (!n) return;
      const next = e.key === 'Home' ? 0 : e.key === 'End' ? n - 1 : (i + (e.key === 'ArrowDown' ? 1 : -1) + n) % n;
      buttons[next].focus();
    });

    // ----- Bildformat & Zoom -----
    // Jeder Tipp schaltet weiter (wie bei Samsung): Original → Füllen → Strecken → Original. Gezoomt: erst zurück auf 1×.
    const FITS = [{ k: 'contain', label: 'Original' }, { k: 'cover', label: 'Füllen' }, { k: 'fill', label: 'Strecken' }];
    on(bFit, () => {
      let i = FITS.findIndex((a) => a.k === st.aspect);
      if (st.zoom > 1.001 && st.aspect === 'contain') i = FITS.length - 1;   // aus dem Zoom: zurück zu Original
      const a = FITS[(i + 1) % FITS.length];
      st.aspect = a.k; st.zoom = 1; st.panX = st.panY = 0; st.tapZoomed = false;
      zoomTo(1, 0, 0);
      bFit.classList.toggle('on', a.k !== 'contain');
      toast(a.label);
    });

    // ----- Qualität -----
    function qualityItems() {
      const items = [];
      const hls = st.hls;
      if (hls && hls.levels && hls.levels.length > 1) {
        const u = st.cur;
        if (!playbackAllowed(u)) return items;
        const levels = hls.levels.filter((level) => hlsLevelAllowed(level, playbackAllowed));
        if (levels.length < 2) return items;
        items.push({ label: 'Automatisch', sub: 'passt sich der Verbindung an', cur: st.qualPinned === null,
          fn: () => { if (st.hls === hls && playbackAllowed(u)) { hls.currentLevel = -1; st.qualPinned = null; refreshQual(); } } });
        levels.sort((a, b) => (b.height || 0) - (a.height || 0) || (b.bitrate || 0) - (a.bitrate || 0))
          .forEach((level) => {
            const index = hls.levels.indexOf(level);
            const name = level.height ? level.height + 'p' : 'Stufe ' + (index + 1);
            items.push({ label: name, sub: level.bitrate ? (level.bitrate / 1e6).toFixed(1).replace('.', ',') + ' Mbit/s' : '', cur: st.qualPinned === index,
              fn: () => {
                if (vp !== st || st.hls !== hls || !playbackAllowed(u) || !hlsLevelAllowed(level, playbackAllowed)) return;
                const selected = hls.levels.indexOf(level);
                if (selected < 0) return;
                hls.currentLevel = selected; st.qualPinned = selected; refreshQual();
              } });
          });
        return items;
      }
      // Einzeldateien in mehreren Qualitäten (Facebook, Seite A …)
      const files = st.sources.filter((u) => !PLAYLIST_RE.test(u) && st.srcRes[u] && playbackAllowed(u));
      const now = st.mode === 'direct' ? files.find((u) => mediaEvidenceKey(u) === mediaEvidenceKey(st.pageSrc)) : st.cur;   // (Firefox: Video der Seite, src/170)
      if (files.length > 1 && (st.mode === 'own' || now)) {
        files.slice().sort((a, b) => st.srcRes[b] - st.srcRes[a]).forEach((u) => items.push({
          label: st.srcRes[u] + 'p', sub: u === now ? 'läuft gerade' : '', cur: u === now, fn: () => { if (st.mode === 'direct' && u === now) return; st.picked = true; switchSource(u); },
        }));
      }
      return items;
    }
    function refreshQual() {
      const items = qualityItems();
      bQual.hidden = items.length < 2;
      let lab = 'Auto';
      const hls = st.hls;
      if (hls && hls.levels && hls.levels.length) {
        const idx = hls.currentLevel >= 0 ? hls.currentLevel : hls.loadLevel;
        const hgt = hls.levels[idx] && hls.levels[idx].height;
        lab = st.qualPinned === null ? (hgt ? 'Auto ' + hgt + 'p' : 'Auto') : (hgt ? hgt + 'p' : 'Stufe');
      } else if (st.cur && st.srcRes[st.cur]) lab = st.srcRes[st.cur] + 'p';
      else if (PIC().videoHeight) lab = Math.min(PIC().videoWidth, PIC().videoHeight) + 'p';   // (Hochformat: die kurze Seite)
      const sp = bQual.querySelector('span');
      if (sp && sp.textContent !== lab) sp.textContent = lab;
    }
    function switchSource(u) {
      if (vp !== st || !playbackAllowed(u)) return;
      const from = onOrig() ? orig : vid, t = from.currentTime;
      st.expectDur = isFinite(from.duration) && from.duration > 0 ? from.duration : 0;   // muss gleich lang bleiben
      st.prevCur = st.cur || st.pageSrc || '';
      st.sources = [u].concat(st.sources.filter((x) => x !== u));
      st.idx = 0;
      if (isFinite(t) && t >= 0) st.startTime = t;
      tryNext();
    }
    on(bQual, () => { const items = qualityItems(); if (items.length > 1) openMenu('Qualität', items, false, openMore); });   // nur über ⋮ erreichbar

    // ===== ⋯ Mehr: Untertitel, Tonspur, Standbild, Einstellungen =====
    on(bMore, () => { if (menuOpen()) closeMenu(); else openMore(); });   // zweiter Tipp schließt das Menü
    // ----- Wiederholen: Aus → 1× → endlos (∞) → Aus (wie YouTube/Spotify). Am Ende von vorn, solange noch Male übrig -----
    st.repLeft = 0;
    const repShow = () => { bRep.classList.toggle('on', st.repLeft > 0); repNum.textContent = st.repLeft === Infinity ? '∞' : st.repLeft > 0 ? String(st.repLeft) : ''; };
    on(bRep, () => {
      st.repLeft = st.repLeft === 0 ? 1 : st.repLeft === 1 ? Infinity : 0;
      repShow();
      toast(st.repLeft === Infinity ? 'Wiederholen: endlos' : st.repLeft ? 'Wiederholen: 1×' : 'Wiederholen aus');
    });
    // true = es geht von vorn weiter (ein Mal verbraucht)
    st.repeatNow = () => {
      if (st.sleepAtEnd && st.sleepAtEnd()) return true;   // Sleep-Timer „Ende des Videos“: hier Schluss
      if (!(st.repLeft > 0)) return false;
      if (st.repLeft !== Infinity) st.repLeft--;
      repShow();
      const m = M();
      st.endHold = false; st.userSeekAt = Date.now();
      try { m.currentTime = 0; const pr = m.play(); if (pr && pr.catch) pr.catch(() => {}); } catch (e) {}
      return true;
    };
    vid.addEventListener('ended', () => { if (vp === st && st.mode === 'own') { st.repeatNow(); st.sleepHit = false; } });
    on(bSubs, () => openSubs());
    function openMore() {
      const items = [{ label: 'Link teilen', fn: () => bShare.click() }];
      const app = appMenuItem();
      if (app) items.push(app);
      if (!bQual.hidden) { const q = bQual.querySelector('span'); items.push({ label: 'Qualität', sub: q ? q.textContent : '', fn: () => bQual.click() }); }
      items.push({ label: 'Geschwindigkeit', sub: spLabel(st.speed), fn: openSpeed });
      items.push({ label: 'Sleep-Timer', sub: sleepLabel(), fn: openSleep });
      items.push({ label: 'Dialog-Verstärker', sub: CONFIG.dialogBoost ? 'An' : 'Aus', stay: true, fn: () => { toggleDialog(); openMore(); } });
      const at = audioItems();
      if (at.length > 1) items.push({ label: 'Tonspur', sub: (at.find((x) => x.cur) || {}).label || '', fn: () => openMenu('Tonspur', at, false, openMore) });
      items.push({ label: 'Standbild speichern', fn: snapshot });
      items.push({ label: 'Einstellungen', fn: () => openSettings(false) });
      openMenu('', items);   // ohne Überschrift – der ⋮-Knopf sagt schon, was es ist
    }

    // ----- Einstellungen (dauerhaft gespeichert, überstehen Updates) -----
    function openSettings(keep) {
      const yn = (b) => (b ? 'An' : 'Aus');
      const pct = (v) => (+v > 0 ? Math.round(+v * 100) + ' %' : 'Aus');
      const ZONES = [0, 0.1, 0.15, 0.2, 0.25];
      const zone = (v) => ({ 0: 'Aus', 0.1: 'Schmal', 0.15: 'Mittel', 0.2: 'Breit', 0.25: 'Sehr breit' })[+v] || pct(v);
      const zoneTip = (k, a, b) => toast(+CONFIG[k] > 0 ? a + ' ' + Math.round(CONFIG[k] * 100) + ' %: kein Wischen für Helligkeit/Lautstärke' : b + ': Wischen bis ganz an den Rand');
      const next = (k, list) => { const i = list.indexOf(CONFIG[k]); setSetting(k, list[(i + 1) % list.length]); };
      const it = (label, sub, fn) => ({ label: label, sub: sub, stay: true, fn: () => { fn(); openSettings(true); } });
      const lineOn = !wrap.classList.contains('nomini');
      const items = [
        it('Design', CONFIG.lensGlass !== false ? 'Glas' : 'Schlicht', () => setLens(CONFIG.lensGlass === false)),
        it('Ambient', yn(ambOn), () => setAmbient(!ambOn, true)),
        it('Fortschrittslinie', yn(lineOn), () => {
          wrap.classList.toggle('nomini', lineOn); setSetting('progressLine', !lineOn);
          try { localStorage.removeItem('evp-line'); } catch (e) {}
        }),
        it('Vollbild', yn(CONFIG.startFullscreen), () => setSetting('startFullscreen', !CONFIG.startFullscreen)),
        it('Beim Öffnen', CONFIG.openUi === 'controls' ? 'Mit Bedienung' : 'Nur Bild', () => setSetting('openUi', CONFIG.openUi === 'controls' ? 'quiet' : 'controls')),
        it('Sprungweite', SKIP() + ' s', () => {
          next('skipSeconds', [5, 10, 15, 30]);
          [bFwd, bBack].forEach((b) => { const x = b.querySelector('text'); if (x) x.textContent = String(SKIP()); });
          [sfxL, sfxR].forEach((e) => { if (e.lab) e.lab.textContent = String(SKIP()); });
          bBack.setAttribute('aria-label', tr(SKIP() + ' s zurück')); bFwd.setAttribute('aria-label', tr(SKIP() + ' s vor'));
        }),
        it('Spul-Vorschau', CONFIG.seekPreview === 'thumb' ? 'Kleines Bild' : 'Im Bild', () => setSetting('seekPreview', CONFIG.seekPreview === 'thumb' ? 'live' : 'thumb')),
        it('Spul-Lupe', yn(CONFIG.seekZoom !== false), () => setSetting('seekZoom', CONFIG.seekZoom === false)),
        it('Vibration', yn(CONFIG.seekBuzz !== false), () => setSetting('seekBuzz', CONFIG.seekBuzz === false)),
        it('Halten', String(CONFIG.holdSpeed).replace('.', UI_EN() ? '.' : ',') + '×', () => next('holdSpeed', [1.5, 2, 3])),
        // Wischsperre: Streifen am Rand ohne Helligkeit/Lautstärke (Schnelleinstellungen, Home-Geste) – Stufe in Worten
        it('Wischsperre oben', zone(CONFIG.topGuard), () => { next('topGuard', ZONES); zoneTip('topGuard', 'Oberste', 'Oben'); }),
        it('Wischsperre unten', zone(CONFIG.bottomGuard), () => { next('bottomGuard', ZONES); zoneTip('bottomGuard', 'Unterste', 'Unten'); }),
        it('Auto-Drehen', yn(CONFIG.autoRotate), () => setSetting('autoRotate', !CONFIG.autoRotate)),
        it('Beim Verlassen', CONFIG.leaveAction === 'pause' ? 'Anhalten' : 'Weiter', () => setSetting('leaveAction', CONFIG.leaveAction === 'pause' ? 'play' : 'pause')),
        it('Download', CONFIG.downloader === 'share' ? 'Teilen' : 'YTDLnis', () => setSetting('downloader', CONFIG.downloader === 'share' ? 'ytdlnis' : 'share')),
        (!HIDE_NO_HELPER || st.sys || CONFIG.systemHelper === false) &&   // Kadri: nur, wenn der Helfer läuft (oder abgeschaltet ist)
        it('Kadri Helper', yn(CONFIG.systemHelper !== false), () => { setSetting('systemHelper', CONFIG.systemHelper === false); toast('Gilt ab dem nächsten Öffnen des Players'); }),
        it('Sprache', { de: 'Deutsch', en: 'English' }[CONFIG.language] || 'Auto', () => {
          next('language', ['auto', 'de', 'en']);
          toast('Gilt ab dem nächsten Öffnen des Players');
        }),
        it('Zurücksetzen', '', () => {
          resetSettings();
          setAmbient(CONFIG.ambient !== false, false);
          wrap.classList.toggle('nomini', CONFIG.progressLine === false);
          setLens(CONFIG.lensGlass !== false);
          toast('Einstellungen zurückgesetzt');
        }),
      ].filter(Boolean);
      openMenu('Einstellungen', items, keep, openMore);
    }

