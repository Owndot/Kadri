    // ===== Direktmodus: Kadris Bedienung am laufenden Video der Seite =====
    // Letzter Weg, wenn Kadri die Medien weder selbst laden (src/127, src/125) noch spiegeln kann (captureStream verweigert
    // fremde Daten ohne CORS-Freigabe): Das Videoelement der Seite spielt weiter und wird nur anders dargestellt. Kadri hebt
    // es mit popover="manual" in die oberste Ebene des Browsers (bildschirmfüllend, unabhängig von Überlauf, Transformation
    // und Stapelfolge der Seite) und legt die eigene Bedienung durchsichtig darüber. Das Element wird weder verschoben noch
    // neu geladen – laufende Abrufe, Puffer und Position bleiben. Beim Verlassen steht alles wie vorher.
    //
    // H2-Grenze (keine ungeprüften nativen Folgeabrufe durch Kadri): Ein Sprung oder Neustart lässt das Element selbst
    // nachladen. Das löst Kadri nur aus, wenn nichts anderes folgen kann als Teile derselben Datei oder Daten, die die Seite
    // selbst liefert (origFullDrive). Sonst gilt die begrenzte Bedienung: Pause und Fortsetzen dessen, was die Seite schon
    // spielt, Spulen nur innerhalb des bereits geladenen Teils, dazu Lautstärke, Tempo, Bild, Vollbild, Untertitel.
    function onOrig() { return st.mode === 'capture' || st.mode === 'direct'; }
    // Element, dessen Bild zu sehen ist
    function PIC() { return st.mode === 'direct' ? orig : vid; }
    st.pic = PIC;
    // Element, dessen Bild man gerade wirklich sieht: beim nahtlosen Start das der Seite bzw. dessen Spiegelbild
    function shownPic() { const b = st.bridge; return st.mode === 'direct' || (b && b.lift) ? orig : b && b.el ? b.el : vid; }
    // Ereignis des sichtbaren Bildes (Bild-in-Bild): eigenes Video immer, das Original nur im Direktmodus
    function picOn(t, f) {
      const g = (e) => { if (st.mode === 'direct') f(e); };
      vid.addEventListener(t, f); orig.addEventListener(t, g);
      st.cleanup.push(() => orig.removeEventListener(t, g));
    }
    // Volle Bedienung? (1) die Seite liefert die Daten selbst (MediaSource/Blob/Stream), oder (2) das Element lädt
    // nachweislich eine einzelne Datei: kein HLS-/DASH-Beleg, kein Abruf eines Videoelements unter einer anderen Adresse
    // (src/040 elemLoadsOneFile – laufend neu geprüft; ein späterer Fremdabruf nimmt die volle Bedienung zurück).
    function origFullDrive() {
      if (origDriveOk(orig)) return true;
      try { return mediaSourceAllowed(orig.currentSrc) && elemLoadsOneFile(orig); } catch (e) { return false; }
    }
    st.directNow = origFullDrive;
    // Geladener Teil um die Stelle t. „Alles geladen“ gilt nur bei einer Liste, die schon an der Adresse erkennbar ist: Tarnt
    // sich HLS als Datei, meldet Chrome 0 bis Filmende (gemessen – gezählt wird dort die Liste, nicht die Stücke), und ein
    // Sprung lüde weit entfernte Stücke nach.
    function loadedRange(t) {
      try {
        const b = orig.buffered, all = b.length === 1 && b.start(0) < 0.5 && b.end(0) > orig.duration - 0.5;
        if (all && !/\.m3u8$/i.test(new URL(orig.currentSrc).pathname)) return null;
        for (let i = 0; i < b.length; i++) if (t >= b.start(i) - 0.05 && t <= b.end(i) - 0.1) return [b.start(i), b.end(i)];
      } catch (e) {}
      return null;
    }
    // Beherrscht der Server keine Bereichsabrufe, kann auch der Browser nicht springen (seekable ist dann 0 bis 0)
    function reachable(t) {
      try { const s = orig.seekable; for (let i = 0; i < s.length; i++) if (t >= s.start(i) - 0.05 && t <= s.end(i) + 0.05) return true; } catch (e) {}
      return false;
    }
    let limitAt = 0;
    function limitNote(msg) { if (Date.now() - limitAt > 1500) { limitAt = Date.now(); toast(msg); } }
    // Steuergriff auf das Original: dieselbe Schnittstelle wie ein Videoelement, Start und Sprung nur in der H2-Grenze
    const drive = {
      get paused() { return orig.paused; }, get ended() { return orig.ended; }, get duration() { return orig.duration; },
      get buffered() { return orig.buffered; }, get seekable() { return orig.seekable; }, get readyState() { return orig.readyState; },
      get seeking() { return orig.seeking; }, get videoWidth() { return orig.videoWidth; }, get videoHeight() { return orig.videoHeight; },
      get currentSrc() { return orig.currentSrc; }, get audioTracks() { return orig.audioTracks; }, get error() { return orig.error; },
      get playbackRate() { return orig.playbackRate; }, set playbackRate(v) { orig.playbackRate = v; },
      get currentTime() { return orig.currentTime; },
      set currentTime(t) {
        if (!isFinite(t)) return;
        if (origFullDrive()) {
          // (unerreichbar: der Browser spränge an den Anfang – dann lieber stehen lassen und sagen, warum)
          if (reachable(t)) orig.currentTime = t; else limitNote('Der Server dieses Videos erlaubt kein freies Spulen');
          return;
        }
        if (loadedRange(t)) { orig.currentTime = t; return; }
        // kurzer Sprung über den Rand des geladenen Teils: bis an den Rand
        const c = orig.currentTime, r = loadedRange(c);
        if (r && Math.abs(t - c) <= 30) {
          const to = clamp(t, r[0], Math.max(r[0], r[1] - 0.3));
          if (Math.abs(to - c) > 0.5) orig.currentTime = to;
        }
        limitNote('Spulen geht bei diesem Video nur im schon geladenen Teil');
      },
      play() {
        const started = orig.readyState >= 1 && (orig.played.length > 0 || orig.currentTime > 0);
        if (origFullDrive() || (started && (!orig.ended || loadedRange(0)))) return orig.play();
        limitNote('Dieses Video bitte zuerst auf der Seite starten');
        return Promise.reject(new Error('nicht zulässig'));
      },
      pause() { orig.pause(); },
      addEventListener(t, f, o) { orig.addEventListener(t, f, o); }, removeEventListener(t, f, o) { orig.removeEventListener(t, f, o); },
    };
    // Kommt dieses Ereignis von dem Element, das gerade gesteuert wird?
    function fromM(e) { return e.target === (st.mode === 'direct' ? orig : isEarly() ? vid : M()); }
    // ----- Darstellung -----
    const LIFT = [['position', 'fixed'], ['inset', '0px'], ['width', '100%'], ['height', '100%'], ['max-width', 'none'], ['max-height', 'none'],
      ['min-width', '0px'], ['min-height', '0px'], ['margin', '0px'], ['padding', '0px'], ['border', '0px none'], ['border-radius', '0px'], ['outline', 'none'],
      ['box-sizing', 'border-box'], ['background', '#000'], ['object-position', '50% 50%'], ['transform-origin', '50% 50%'], ['transition', 'none'],
      ['animation', 'none'], ['visibility', 'visible'], ['opacity', '1'], ['filter', 'none'], ['clip-path', 'none'], ['mask', 'none'], ['mix-blend-mode', 'normal'],
      ['pointer-events', 'none'], ['display', 'block'], ['float', 'none'], ['rotate', 'none'], ['scale', 'none'], ['translate', 'none'], ['zoom', '1'], ['contain', 'none'],
      ['aspect-ratio', 'auto'], ['content-visibility', 'visible']];
    const lay = h('div', { class: 'vlay', popover: 'manual' });   // Bedienung über dem Original (eigene oberste Ebene)
    let lift = null;
    const picStyle = () => [['object-fit', st.aspect || 'contain'], ['transform', vid.style.transform || 'none']];
    // Beim Setzen den Wert der Seite merken; schreibt die Seite später selbst hinein, ist das ihr neuer Wert
    function liftStyle() {
      if (!lift) return;
      const s = orig.style;
      for (const [k, v] of LIFT.concat(picStyle())) {
        const sub = k === 'inset' ? ['top', 'right', 'bottom', 'left'] : [k];
        for (const p of sub) {
          if (s.getPropertyPriority(p) !== 'important' || !lift.css.has(p)) lift.css.set(p, [s.getPropertyValue(p), s.getPropertyPriority(p)]);
          s.setProperty(p, v, 'important');
        }
      }
      lift.own = s.cssText;
    }
    st.liftPic = () => { if (!lift) return; picStyle().forEach(([k, v]) => orig.style.setProperty(k, v, 'important')); lift.own = orig.style.cssText; };
    // Umhängen der Bedienung mitten in einer Fingerbewegung (die eigene Kopie ist gerade fertig): Der Browser nimmt einem
    // umgehängten Element den Finger weg. Leiste und Wischfläche halten ihn darum gleich wieder fest (src/220, src/240).
    st.regrab = [];
    const regrab = () => { for (const f of st.regrab) { try { f(); } catch (e) {} } };
    function liftOriginal() {
      if (lift) return true;
      if (typeof orig.showPopover !== 'function' || typeof lay.showPopover !== 'function' || !orig.isConnected) return false;
      const L = lift = { css: new Map(), attr: (GECKO ? ['popover', 'controls', 'autoplay'] : ['popover', 'controls']).map((a) => [a, orig.getAttribute(a)]), style: orig.hasAttribute('style'), text: orig.style.cssText, own: '', foreign: false, scroll: [], hold: null, mo: null };
      try {
        for (let el = orig.parentElement, n = 0; el && n < 40; el = el.parentElement, n++) if (el.scrollTop || el.scrollLeft) L.scroll.push([el, el.scrollLeft, el.scrollTop]);
        // Platz im Seitenfluss halten: sonst rückt der Rest der Seite nach (Feeds starten dann ein anderes Video)
        const p = orig.parentElement, flow = /^(static|relative|sticky)$/.test(getComputedStyle(orig).position);
        if (p && flow) {
          const r = p.getBoundingClientRect(), b = getComputedStyle(p);
          if (b.display !== 'inline' && b.display !== 'contents' && r.height > 0) {
            L.hold = [p, ['min-height', 'min-width'].map((k) => [k, p.style.getPropertyValue(k), p.style.getPropertyPriority(k)]), p.hasAttribute('style')];
            const w = b.boxSizing === 'border-box' ? [r.height, r.width] : [p.clientHeight - parseFloat(b.paddingTop) - parseFloat(b.paddingBottom), p.clientWidth - parseFloat(b.paddingLeft) - parseFloat(b.paddingRight)];
            p.style.setProperty('min-height', Math.max(0, w[0]) + 'px', 'important'); p.style.setProperty('min-width', Math.max(0, w[1]) + 'px', 'important');
          }
        }
        orig.removeAttribute('controls');
        if (GECKO) orig.removeAttribute('autoplay');   // (Firefox hält ein Video mit „autoplay“ beim Einblenden bis zu einer Sekunde lang an)
        orig.setAttribute('popover', 'manual');
        liftStyle();
        orig.showPopover();
        // Bedienung in eine eigene Ebene darüber (auch wenn wrap schon im Vollbild ist: spätere Ebenen liegen oben)
        lay.append(...Array.from(wrap.childNodes));
        wrap.append(lay);
        wrap.classList.add('direct');
        lay.showPopover();
        regrab();
        if (typeof MutationObserver === 'function') {
          let n = 0;
          L.mo = new MutationObserver(() => {
            if (lift !== L || orig.style.cssText === L.own) return;
            L.foreign = true; L.own = orig.style.cssText;   // die Seite hat selbst geschrieben: beim Verlassen nur die eigenen Angaben zurück
            if (orig.style.getPropertyPriority('position') + orig.style.getPropertyPriority('width') + orig.style.getPropertyPriority('height') !== 'importantimportantimportant' && ++n < 200) liftStyle();
          });
          L.mo.observe(orig, { attributes: true, attributeFilter: ['style'] });
        }
        return true;
      } catch (e) { dropOriginal(); return false; }
    }
    function dropOriginal() {
      const L = lift;
      if (!L) return;
      lift = null;
      if (L.mo) L.mo.disconnect();
      try { if (lay.matches(':popover-open')) lay.hidePopover(); } catch (e) {}
      if (lay.parentNode) { wrap.append(...Array.from(lay.childNodes)); lay.remove(); regrab(); }
      wrap.classList.remove('direct');
      try { if (orig.matches(':popover-open')) orig.hidePopover(); } catch (e) {}
      const s = orig.style;
      const back = (k, v) => { if (s.getPropertyPriority(k) !== 'important' && v[1] !== 'important' && s.getPropertyValue(k)) return; if (v[0]) s.setProperty(k, v[0], v[1]); else s.removeProperty(k); };
      try {
        // erst alles zurück, dann Übergänge wieder zulassen (nichts gleitet sichtbar)
        if (s.cssText !== L.own) L.foreign = true;
        if (!L.foreign) { s.cssText = L.text; s.setProperty('transition', 'none', 'important'); }
        else L.css.forEach((v, k) => { if (k !== 'transition') back(k, v); });
        void getComputedStyle(orig).opacity;
        if (!L.foreign) s.cssText = L.text; else back('transition', L.css.get('transition') || ['', '']);
        if (!L.style && !orig.getAttribute('style')) orig.removeAttribute('style');
        L.attr.forEach(([a, v]) => {
          if (v === null) { if (a === 'popover') orig.removeAttribute(a); return; }
          if (a === 'autoplay' && orig.paused && orig.played.length) orig.pause();   // (angehalten bleibt angehalten; ein neu geladenes Video startet wie sonst)
          orig.setAttribute(a, v);
        });
        if (L.hold) {
          const [p, list, had] = L.hold;
          list.forEach(([k, v, pr]) => { if (v) p.style.setProperty(k, v, pr); else p.style.removeProperty(k); });
          if (!had && !p.getAttribute('style')) p.removeAttribute('style');
        }
        L.scroll.forEach(([el, x, y]) => { if (el.scrollTop !== y) el.scrollTop = y; if (el.scrollLeft !== x) el.scrollLeft = x; });
      } catch (e) {}
    }
    // Vollbild erst nach dem Einblenden erreicht: es läge über dem Element – beide Ebenen wieder nach oben
    // Jede Ebene für sich: Greift die Seite am Videoelement ein (popover-Angabe entfernt, Element verschoben), darf das die
    // Bedienung nicht mitreißen – sie läge sonst unter der Vollbildfläche, unsichtbar für jeden Tipp.
    function raise(el) {
      try {
        if (el.getAttribute('popover') !== 'manual') el.setAttribute('popover', 'manual');
        if (el.matches(':popover-open')) el.hidePopover();
        el.showPopover();
        return true;
      } catch (e) { return false; }
    }
    function restackOriginal() {
      if (!lift) return;
      raise(orig);
      raise(lay);
    }
    // Liegt die Bedienung wirklich oben? Geprüft wird, was ein Tipp in der Bildmitte träfe.
    function layOnTop() {
      const x = innerWidth / 2, y = innerHeight / 2, root = wrap.getRootNode();
      let e = document.elementFromPoint(x, y);
      if (!e) return true;   // (nicht messbar)
      if (root.host) { if (e !== root.host) return false; e = root.elementFromPoint(x, y); }
      return !!e && lay.contains(e);
    }
    // Wächter, solange das Element der Seite gezeigt wird: Bild oder Bedienung verdrängt → beide wieder nach oben. Begrenzt;
    // hält die Seite dagegen, endet der Player an deiner Stelle, statt ohne Bedienung stehen zu bleiben.
    const liftWatch = setInterval(() => {
      const L = lift;
      if (!L || vp !== st || document.hidden || wrap.classList.contains('vgone') || !orig.isConnected) return;
      const pic = orig.matches(':popover-open');
      if (pic && layOnTop()) { L.lost = 0; return; }
      if ((L.lost = (L.lost || 0) + 1) > 5) {
        if (!pic) { if (st.mode === 'direct') { closePlayer(); toast('Diese Seite lässt ihr Video nicht im Player anzeigen'); } else bridgeEnd('Seite greift ein'); }
        else if (L.lost % 8 === 0) raise(lay);
        return;
      }
      if (!pic) liftStyle();
      restackOriginal();
    }, 400);
    st.cleanup.push(() => clearInterval(liftWatch));
    // Tipp landet auf der Fläche statt auf der Bedienung: sofort nach oben holen und zeigen (nicht erst auf den Wächter warten)
    wrap.addEventListener('pointerdown', (e) => {
      if (!lift || e.target !== wrap) return;
      e.stopPropagation();
      restackOriginal();
      showControls();
    });
    st.dropDirect = dropOriginal;
    st.layer = () => (lift ? lay : wrap);   // hierhin gehört, was über dem Bild bedienbar sein soll (Diagnose, src/280)
    st.cleanup.push(dropOriginal);
    // ----- Ein- und Ausstieg -----
    // Zustand der Seite (Ton, Tempo) beim Einstieg merken und beim Verlassen wiederherstellen
    let pageAudio = null;
    function restorePageAudio() {
      const a = pageAudio; pageAudio = null;
      if (!a || !st.playbackCurrent()) return;
      try { orig.volume = a.volume; orig.muted = a.muted; orig.playbackRate = a.rate; } catch (e) {}
    }
    st.leaveDirect = () => { dropOriginal(); restorePageAudio(); };
    // why: Grund, warum der eigene Player nicht geht (für Hinweis und Diagnose). → false: hier nicht möglich
    function useDirect(why) {
      const started = orig.played.length > 0 || orig.currentTime > 0;
      if (!orig.isConnected || !(orig.readyState >= 1) || !orig.videoWidth) return false;
      const prev = st.mode;
      st.mode = 'direct';
      if (orig.paused && !origFullDrive() && !started) { st.mode = prev; return false; }   // nie gespielt, unbelegt: die Seite muss starten
      if (!liftOriginal()) { st.mode = prev; return false; }
      st.cur = ''; st.holdOrig = false; st.directWhy = why || '';
      st.sourceRevision = (st.sourceRevision || 0) + 1;   // späte Ergebnisse früherer Ladeversuche verfallen
      try { vid.srcObject = null; vid.removeAttribute('src'); } catch (e) {}
      const quieted = !!st.quieted;
      releaseOriginalMute(st);
      pageAudio = { volume: orig.volume, muted: orig.muted, rate: orig.playbackRate };
      // stumm gestartetes Seitenvideo: nach deinem Tipp mit Ton, wie im eigenen Player (nur wenn der Browser es zulässt)
      const act = navigator.userActivation;
      if (orig.muted && act && act.hasBeenActive) {
        const ran = !orig.paused;
        try { orig.muted = false; } catch (e) {}
        if (ran) setTimeout(() => { if (vp === st && st.mode === 'direct' && orig.paused && !st.userPauseAt) { try { orig.muted = true; } catch (e) {} drive.play().catch(() => {}); } }, 60);
      }
      kadriShield(true);
      if (st.setPipAllowed) st.setPipAllowed(!META || kadriPage());
      if (st.refreshDl) st.refreshDl();
      drive.playbackRate = st.speed;
      // Lief schon der eigene Player (Original von Kadri angehalten): an dessen Stelle weiter
      if (quieted) {
        st.quieted = false;
        if (Math.abs(orig.currentTime - (st.startTime || 0)) > 1) drive.currentTime = st.startTime || 0;
        if (!st.userHold && !st.swipeHold && !(st.userPauseAt && st.userPauseAt >= (st.userSeekAt || 0))) drive.play().catch(() => {});
      } else if (orig.paused && !orig.ended && !st.userPauseAt && !st.userHold && !st.swipeHold && origFullDrive()) drive.play().catch(() => {});
      dropPoster();
      spin.classList.toggle('on', orig.readyState < 3);
      if (!st.openStat.swap) st.openStat.how = 'Original der Seite';
      st.directFull = origFullDrive();
      wrap.dataset.direct = st.directFull ? 'voll' : 'begrenzt';
      autoOrient(orig.videoWidth, orig.videoHeight);
      layoutVideo();
      refreshQual();
      updateUI();
      if (!st.directFull) toast('Video der Seite: Spulen nur im geladenen Teil');
      return true;
    }
    const onDirectEnd = () => { if (vp === st && st.mode === 'direct') wrap.dataset.direct = origFullDrive() ? 'voll' : 'begrenzt'; };
    orig.addEventListener('seeking', onDirectEnd);
    st.cleanup.push(() => orig.removeEventListener('seeking', onDirectEnd));
