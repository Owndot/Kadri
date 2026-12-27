    // ----- Vorschaubild beim Spulen auf der Leiste -----
    // Sofort ein Bild, auch bei schlechtem Netz:
    //  1) beim Berühren zuerst das nächstgelegene gemerkte Bild, wenn es aus der Nähe ist – abgedunkelt, bis das richtige da ist. Liegt
    //     es weiter weg, sagt es nichts über die Stelle: dann ein graues Feld in der Form des Videos mit Ladeanzeige
    //  2) dann genau ein Schlüsselbild der Fingerstelle (src/128, wenige KB, bis zu drei Abrufe nebeneinander); der Film hält seine
    //     Abrufe so lange an, wenn er weit genug vorausgeladen ist
    //  3) läuft der Film ruhig, kommt im Hintergrund ein Raster über die ganze Länge dazu – erst grob, dann feiner
    //  4) gibt es denselben Film in einer kleineren Fassung, kommen die Bilder von dort („zweites Video“, nur zum Nachsehen): der Film
    //     bleibt in voller Qualität, ein Vorschaubild kostet nur einen Bruchteil und ist entsprechend schneller da
    //  5) in der Lupe (Finger unter der Leiste, Ausschnitt 20–60 s) dazu die Bilder ZWISCHEN den Schlüsselbildern: alle 0,15–0,4 s eins
    // Firefox auf dem Handy: Dort lassen sich Videobilder oft nicht kopieren. Der Kasten zeigt dann das Anzeige-Element selbst (Schlüsselbild:
    // livePic, Lupe: clipPic). Zeigt der Bildtest (src/061), dass es geht, merkt sich Kadri dazu wie überall das Gesehene.
    // Wo src/128 nicht passt (verschlüsselte oder andere Streams, Userscript mit nativem Laden): ein zweites, stummes Video in der
    // kleinsten Qualität springt an die Fingerstelle.
    const pv = document.createElement('video');
    pv.className = 'vpv'; pv.muted = true; pv.preload = 'auto';
    pv.setAttribute('playsinline', ''); pv.setAttribute('webkit-playsinline', ''); pv.disablePictureInPicture = true;
    const pvc = document.createElement('canvas');
    pvc.className = 'vpc'; pvc.width = 192; pvc.height = 108;
    let pvcx = null;
    try { pvcx = pvc.getContext('2d'); } catch (e) {}
    const pvBox = h('div', { class: 'vpbox g' }, pv, h('i', { class: 'vpl' }), pvc);   // vpl: Ladefeld, solange kein passendes Bild da ist
    const pvTime = h('b', { class: 'g' }, '0:00');   // im Glas des Designs (Glas/Schlicht)
    const prev = h('div', { class: 'vprev', 'aria-hidden': 'true' }, pvBox, pvTime);
    wrap.append(prev);
    const pvs = { key: '', src: '', hls: null, want: -1, lastWant: -1, busy: false, kind: '', grid: [], gridOn: false, autoGrid: false, userDone: false, lv: 0 };
    const thumbs = new Map();   // Zeit-Fach -> { c: kleines Bild, t: genaue Zeit }
    let bucket = 0;             // Fachbreite in Sekunden (≈ Länge / 300), einmal pro Video festgelegt
    const bucketFor = () => {
      if (!bucket) { const d = isFinite(M().duration) && M().duration > 0 ? M().duration : pv.duration; if (isFinite(d) && d > 0) bucket = Math.max(0.5, d / 300); }
      return bucket || 1;
    };
    function thumbsDrop() { thumbs.clear(); bucket = 0; fineDrop(); }   // anderes Video: kein gemerktes Bild gilt mehr
    function prevReset() {
      if (pvs.hls) { try { pvs.hls.destroy(); } catch (e) {} }
      // (mitten im Ziehen bleibt die Fingerstelle gemerkt – sonst gälte danach ein Bild vom Filmanfang als das passende)
      pvs.hls = null; pvs.src = ''; pvs.key = ''; pvs.want = -1; if (!prev.classList.contains('on')) pvs.lastWant = -1; pvs.busy = false; pvs.grid = []; pvs.gridOn = false; pvs.userDone = false;
      pvs.reloaded = false; pvs.loadAt = 0; pvs.lv = 0;
      clearInterval(pvs.wd); clearTimeout(pvs.settle); pvs.target = -1; pvs.retried = -1;
      // gemerkte Bilder gehören zum Video, nicht zur Quelle der Vorschau – sie bleiben (auch bei anderer Qualität)
      prev.classList.remove('img', 'live', 'fine');
      try { pv.removeAttribute('src'); pv.load(); } catch (e) {}
    }
    st.cancelDashPreview = (key) => {
      if (key === dashUrlKey(pvs.key) || key === dashUrlKey(pvs.src)) prevReset();
    };
    st.cleanup.push(prevReset);
    st.cleanup.push(() => { thumbsDrop(); });
    // Kleinste Qualität desselben Videos (lädt viel schneller); Streams nutzen ohnehin die kleinste Stufe
    // Natives Laden in die Vorschau: dieselbe Entscheidung wie beim Hauptplayer (src/170) – zulässige Adresse mit eigenem
    // Dateibeleg; unmittelbar vor jeder Zuweisung neu geprüft. Sonst nur Zeit bzw. die bewachte hls.js-Vorschau.
    // Ein angemeldeter Dateibeleg ist nach dem Start des Hauptplayers verbraucht (P3-4) – die Vorschau erbt ihn nicht.
    // H2 (b): In der Erweiterung lädt auch die Vorschau keine Netzadresse nativ (src/010 NATIVE_NET_START) – dort nur die
    // bewachte hls.js-Vorschau oder Bilder des laufenden eigenen Videos, sonst nur die Zeit.
    const prevTypeOk = (u) => !!u && playbackAllowed(u) && mediaTypeFor(st, u) === 'file';
    const prevDirectOk = (u) => NATIVE_NET_START && prevTypeOk(u);
    function previewSrc(key) {
      if (st.mode !== 'own') return key;
      if (st.hls) return st.cur;
      const curRes = st.srcRes[st.cur] || 0;
      // (kleinere Datei nur mit eigenem Dateibeleg – eine Endung genügt nicht)
      const low = st.sources.filter((u) => (st.srcRes[u] || 0) >= 144 && prevTypeOk(u)).sort((x, y) => st.srcRes[x] - st.srcRes[y])[0];
      return low && curRes && st.srcRes[low] < curRes ? low : st.cur;
    }
    // Gespiegelt (Facebook in Kadri): Facebook zeigt das Video schärfer als die fertige MP4 – deshalb spiegelt
    // Kadri. Die MP4 desselben Videos (sicher erkannt, gleiche Video-ID) taugt aber für das kleine Vorschaubild.
    // Passt ihre Länge nicht, wird sie nicht genommen (dann nur die Zeit). Neu geprüft höchstens alle 1,5 s.
    let fbPrevAt = 0;
    function fbPrevSrc() {
      if (!FB_TRY_OWN || st.mode !== 'capture') return '';
      const bad = st.fbBad || [];
      if (Date.now() - fbPrevAt > 1500) {
        fbPrevAt = Date.now();
        let u = fbSureSources(orig, null, true).filter((x) => bad.indexOf(x) < 0)[0];
        if (u) st.fbGuess = '';
        else if (!st.fbPrev || st.fbPrev === st.fbGuess) { u = fbGuessSrc(bad); if (u) st.fbGuess = u; }
        if (u) st.fbPrev = u;
      }
      return st.fbPrev && bad.indexOf(st.fbPrev) < 0 ? st.fbPrev : '';
    }
    // Noch unsicher, welches Video läuft (z. B. Facebook-Startseite: die Stücke wurden schon vor dem Öffnen geladen)?
    // Die Datei aus dem Beitrag rund um das Video nehmen – nur wenn dort genau EIN Video steckt. Ob sie wirklich passt,
    // prüft danach die Länge (auf Bruchteile einer Sekunde genau); passt sie nicht, bleibt es bei der Zeit.
    function fbGuessSrc(bad) {
      const keep = lastNear;
      let c = [];
      try { if (localNear(orig)) c = lastNear.filter((x) => x.kind === 'full' && x.asset && /^https?:/i.test(x.u) && bad.indexOf(x.u) < 0); } catch (e) {}
      lastNear = keep;   // nur nachgesehen – die Diagnose bleibt, wie sie war
      if (!c.length || new Set(c.map((x) => x.asset)).size !== 1) return '';
      return c.map((x) => x.u).sort((a, b) => (fbRes(a) || 1e4) - (fbRes(b) || 1e4))[0];
    }
    function prevLoad() {
      const key = st.mode === 'own' ? st.cur : fbPrevSrc();
      if (!playbackAllowed(key)) { if (pvs.src) prevReset(); prev.classList.add('noimg'); st.prevWhy = st.mode === 'own' ? 'keine Quelle' : 'nur Zeit (gespiegelt, keine passende Datei)'; return false; }
      if (pvs.key === key) return !prev.classList.contains('noimg');
      prev.classList.remove('noimg');
      // gespiegelt und ein anderes Video (Facebook spielt schon das nächste Reel)? Gemerkte Bilder gehören zum alten
      if (st.mode !== 'own' && pvs.key && assetOf(pvs.key) !== assetOf(key)) { thumbsDrop(); }
      prevReset();
      const u = previewSrc(key);
      if (!playbackAllowed(u)) { prev.classList.add('noimg'); return false; }
      pvs.key = key;
      pvs.src = u;
      if (st.hls && typeof Hls !== 'undefined' && hlsFetchLoader()) {
        pvs.listAt = Date.now(); pvs.full = false;
        const activePreview = () => vp === st && pvs.hls === hp && pvs.src === u && st.cur === key;
        const allowed = (url) => activePreview() && playbackAllowed(u) && playbackAllowed(url);
        const unavailable = () => { prev.classList.add('noimg'); st.prevWhy = 'nur Zeit (Stream-Fehler der Vorschau)'; };
        // R1/HLS: dieselbe Sitzungsentscheidung wie der Hauptplayer (src/125) – die Vorschau gehört zum Öffnungsvorgang
        const hp = new Hls(hlsSafeConfig({ enableWorker: false, autoStartLoad: false, startLevel: 0,
          maxBufferLength: 2, maxMaxBufferLength: 4, backBufferLength: 0 },
          guardedHlsLoader(allowed, (context) => !activePreview() || recoverHlsLevel(hp, context, allowed, pv, true), null, openingSession())));
        pvs.hls = hp;
        hp.on(Hls.Events.MANIFEST_PARSED, () => {
          if (!activePreview()) return;
          if (!pruneHlsLevels(hp, allowed)) { unavailable(); return; }
          pvs.lv = pvs.full ? 0 : hlsPicLevel(hp.levels);
          hp.loadLevel = pvs.lv;
          hp.startLoad();
        });
        // Zuerst nur die Stückliste der kleinsten Stufe; das Video dazu (ganze Stücke) erst, wenn Einzelbilder hier nicht gehen
        hp.on(Hls.Events.LEVEL_LOADED, (ev, d) => { if (activePreview() && !pvs.full) { if (!hlsPeekable(d.details)) hlsFull(); else if (prev.classList.contains('on') && pvs.lastWant >= 0) prevShow(pvs.p, pvs.lastWant); } });
        hp.on(Hls.Events.ERROR, (ev, d) => { if (activePreview() && d && d.fatal) unavailable(); });
        hp.loadSource(u);
        if (!PeekView.can() || pk.no) hlsFull();
      } else {
        if (!prevDirectOk(u)) {
          prevReset(); pvs.key = key; prev.classList.add('noimg');
          st.prevWhy = prevTypeOk(u) ? 'nur Zeit (kein natives Laden, H2)' : 'nur Zeit (Quelle ohne Dateibeleg)';
          return false;
        }
        pv.src = u;
        pvs.loadAt = Date.now();
      }
      return true;
    }
    // So scharf, wie der Kasten es braucht (nie größer als das Video), so viele, wie das Gerät gut verträgt.
    // long: längste Seite · bytes: Obergrenze für alle gemerkten Bilder zusammen
    const THUMB = (() => {
      let m = 0;
      try { m = navigator.deviceMemory || 0; } catch (e) {}
      return FF_MOBILE || m && m < 4 ? { long: 192, bytes: 14e6 } : { long: 256, bytes: 32e6 };
    })();
    function thumbDims(z) {   // das Seitenverhältnis bleibt immer das des Videos
      const w = z[0], hh = z[1], L = THUMB.long;
      const k = Math.min(1, L / Math.max(w, hh), Math.sqrt(L * L * 9 / 16 / (w * hh)));
      return [Math.max(16, Math.round(w * k)), Math.max(16, Math.round(hh * k))];
    }
    // aktuelles Bild eines Videos merken (Vorschau-Video oder – kostenlos – das laufende Video selbst) oder ein einzelnes dekodiertes Bild
    function snap(v, when) {
      v = v || pv;
      const z = v.displayWidth ? [v.displayWidth, v.displayHeight] : sizeOf(v);
      if (!z) return null;
      const tt = when != null ? when : v.currentTime;
      const d = thumbDims(z);
      const c = document.createElement('canvas');
      c.width = d[0]; c.height = d[1];
      try { const g = c.getContext('2d'); g.imageSmoothingQuality = 'medium'; vidDraw(g, v, 0, 0, d[0], d[1]); } catch (e) { return null; }
      const k = Math.round(tt / bucketFor());
      thumbs.delete(k); thumbs.set(k, { c: c, t: tt });
      thumbsThin(k, Math.max(64, Math.min(200, Math.floor(THUMB.bytes / (d[0] * d[1] * 4)))));
      return c;
    }
    // Höchstens THUMB.bytes Bilder (je Bild Breite × Höhe × 4 Byte). Zu viele: das Bild mit den nächsten Nachbarn entfällt (die ganze Länge bleibt abgedeckt), nicht das älteste
    function thumbsThin(k, most) {
      thumbMost = most;
      while (thumbs.size > thumbMost) {
        const L = Array.from(thumbs.keys()).sort((a, b) => a - b);
        let worst = 1, gap = Infinity;
        for (let i = 1; i + 1 < L.length; i++) if (L[i + 1] - L[i - 1] < gap && L[i] !== k) { gap = L[i + 1] - L[i - 1]; worst = i; }
        thumbs.delete(L[worst]);
      }
      prev.dataset.n = String(thumbs.size);   // (für Diagnose/Tests: so viele Bilder gemerkt)
    }
    // Firefox auf dem Handy kann Videobilder oft nicht kopieren. Dort merkt Kadri sich die geladenen Einzelbilder selbst (ihre Bytes) und
    // zeigt sie unmittelbar im Anzeige-Element des Kastens (src/128 PeekView), immer eins nach dem anderen und nur das neueste am Finger.
    const lp = { want: null, busy: false };
    function keepPic(it, t) {
      const k = Math.round(t / bucketFor());
      thumbs.delete(k); thumbs.set(k, { c: it, t: t });
      let n = 0;
      thumbs.forEach((x) => { n += x.c.size || (x.c.getContext ? x.c.width * x.c.height * 4 : 3e4); });
      thumbsThin(k, clamp(Math.floor(THUMB.bytes * thumbs.size / n), 24, 200));
    }
    async function livePic() {
      if (lp.busy) return;
      lp.busy = true;
      try {
        while (vp === st && lp.want && !pk.no && prev.classList.contains('on') && !document.hidden) {
          const x = lp.want;
          lp.want = null;
          if (!better(x.t)) continue;
          if (!pk.view || pk.view.dead) {
            if (pk.view) { viewClose(); if (++pk.views > 3) { peekFail(); return; } }
            viewOpen();
          }
          clearTimeout(pk.tm);
          const view = pk.view, ok = await view.show(x.it);
          if (vp !== st || pk.view !== view) continue;
          if (!ok) { if (!x.again && !lp.want) { x.again = true; lp.want = x; } continue; }
          const z = own() && sizeOf(vid), f = sizeOf(pk.v);
          const zz = pk.src instanceof DashPeek ? sizeOf(orig) : pk.small && pk.of === pk.small ? z : null;
          if (zz && f && Math.abs(f[0] / f[1] / (zz[0] / zz[1]) - 1) > 0.05) { peekFail(); return; }   // andere Form: anderes Video
          if (prev.classList.contains('fine') && !better(x.t)) continue;   // (inzwischen steht ein genaueres Bild der Lupe da)
          prev.classList.remove('noimg', 'fine'); prev.classList.add('live'); prev.dataset.box = '1';
          painted(x.t, true);
        }
      } finally { lp.busy = false; }
    }
    // Beim Anschauen nebenbei Bilder merken (je Fach eins, höchstens jede Sekunde): Gesehenes erscheint beim Spulen sofort
    let mainSnapAt = 0, thumbRevision = -1, thumbMost = 180, thumbFor = '';
    // Nur bereits dekodierte Bilder des aktiven Controllers. Kein zusätzlicher
    // Abruf und kein Übertrag zwischen zwei Ladeversuchen, auch bei gleicher URL.
    function currentFrames() {
      if (!st.ctl || st.ctl.dead || !ownsMedia() || !playbackAllowed(st.cur)) return false;
      if (thumbRevision !== st.sourceRevision) {
        thumbRevision = st.sourceRevision;
        thumbsDrop(); mainSnapAt = 0;
        prev.classList.remove('img', 'stale');
        prev.dataset.n = '0';
      }
      return true;
    }
    // Spielt das Element der Seite (gespiegelt, Direktmodus, beim Laden)? Seine Bilder gelten nur für genau dieses Video.
    function pageFrames() {
      const d = origLen(orig), id = (orig.currentSrc || '') + '|' + (isFinite(d) ? Math.round(d) : '');
      if (thumbFor !== id) { if (thumbFor && st.mode !== 'own') { thumbsDrop(); prev.classList.remove('img', 'stale'); prev.dataset.n = '0'; peekDrop(); } thumbFor = id; }
      return !orig.mediaKeys;   // (geschütztes Video lässt sich nicht kopieren)
    }
    const mainSnap = () => {
      const m = st.mode === 'own' ? vid : orig, own = m === vid;
      if (bigPic(m) && pk.src && !pk.src.dead) { if (!own) pageFrames(); return; }   // (die Bilder kommen aus der Datei selbst)
      if (calmFor(m) < CALM || prev.classList.contains('on') || document.hidden || !ffPicHow(m)) { if (FF_MOBILE && !own) pageFrames(); return; }   // (nichts zu kopieren, aber anderes Video = gemerkte Bilder weg)
      if (own ? st.ctl && !currentFrames() : !pageFrames()) return;
      const revision = st.sourceRevision, mode = st.mode;
      const now = Date.now();
      if (now - mainSnapAt < 1000 || thumbs.has(Math.round(m.currentTime / bucketFor()))) return;
      mainSnapAt = now;
      // erst, wenn der Browser gerade nichts zu tun hat (kein Ruckeln mitten in einer Bewegung)
      const go = () => { if (vp === st && st.mode === mode && revision === st.sourceRevision && (!own || ownsMedia()) && calmFor(m) >= CALM) snap(m); };
      if (window.requestIdleCallback) requestIdleCallback(go, { timeout: 1500 }); else go();
    };
    // Gleich nach einem Sprung kann ein Video noch das alte Bild halten, obwohl es die neue Zeit schon meldet (der Browser stellt das
    // neue Bild erst danach durch). Ohne Bildmeldung mit passender Zeit gilt sein Bild deshalb erst, wenn der Sprung kurz her ist.
    const jumped = new WeakMap(), onJump = (e) => jumped.set(e.target, performance.now());
    [vid, orig].forEach((m) => ['seeking', 'seeked', 'loadstart'].forEach((n) => { m.addEventListener(n, onJump); st.cleanup.push(() => m.removeEventListener(n, onJump)); }));
    const calmFor = (m) => (m.seeking || m.readyState < 2 ? 0 : performance.now() - (jumped.get(m) || 0));
    const CALM = 250;
    // Finger berührt die Leiste: das gerade sichtbare Bild ist das erste Vorschaubild – ohne jeden Abruf
    function nowSnap() {
      if (st.ctl && st.mode === 'own' && !currentFrames()) return;
      const ok = (m) => calmFor(m) >= CALM && m.videoWidth > 0 && !!ffPicHow(m);
      const own = st.mode === 'own' && M() === vid && ok(vid), m = own ? vid : orig;   // (eigene Kopie lädt noch: das Bild der Seite läuft)
      if (own || ok(orig) && pageFrames()) snap(m);
    }
    vid.addEventListener('timeupdate', mainSnap);
    vid.addEventListener('seeked', () => setTimeout(mainSnap, CALM + 20));
    const pageSnap = () => { if (st.mode !== 'own') mainSnap(); };
    orig.addEventListener('timeupdate', pageSnap);
    st.cleanup.push(() => orig.removeEventListener('timeupdate', pageSnap));
    // Zeigen, wenn es näher an der Fingerstelle liegt als das bisher gezeigte Bild (oder noch keins da ist)
    function better(t) {
      if (!prev.classList.contains('img') || pvs.shownT == null) return true;
      return Math.abs(t - pvs.lastWant) < Math.abs(pvs.shownT - pvs.lastWant);
    }
    function paint(c, t) {
      if (FF_MOBILE && scr.on && scr.z && clip.c && clip.c.has(pvs.lastWant)) { clipPic(); return; }   // (die Lupe hat hier schon das genaue Bild)
      if (FF_MOBILE && c && !c.getContext) { lp.want = { it: c, t: t }; livePic(); return; }   // (Bytes eines Bildes: das Element zeigt es)
      if (!pvcx || !c) return;
      let form = pvc.width !== c.width || pvc.height !== c.height;
      if (form) { pvc.width = c.width; pvc.height = c.height; }
      try { pvcx.drawImage(c, 0, 0); } catch (e) { return; }
      if (FF_MOBILE) { form = form || prev.classList.contains('live'); lp.want = null; prev.classList.remove('live', 'fine'); }
      painted(t, form);
    }
    function painted(t, form) {
      pvs.shownT = t;
      prev.dataset.t = String(Math.round(t * 10) / 10);
      prev.classList.add('img');
      st.prevWhy = pk.src instanceof DashPeek ? 'Bilder aus einer kleinen Stufe des Streams (gespiegelt, ' + (ds.proof ? 'Adressen, Länge und Stückgrenzen passen)' : 'Bildvergleich passt)') : st.mode === 'own' ? 'Bilder' + (pk.small && pk.of === pk.small ? ' aus der kleinen Fassung' : '') : st.fbGuess && st.fbPrev === st.fbGuess ? 'Bilder aus der MP4 des Beitrags (gespiegelt, Länge passt)' : 'Bilder aus der MP4 (gespiegelt)';
      staleCheck();
      if (!prev.classList.contains('img')) return;
      if (pvs.t1st && !pvs.got) { pvs.got = true; st.prevFirst = Date.now() - pvs.t1st; }   // (Diagnose: wie lange bis zum ersten Bild)
      if (prev.classList.contains('on') && (form || prev.classList.contains('timeonly'))) prevPlace();   // Kasten in der Form dieses Bildes
    }
    // Gezeigtes Bild nicht das der Fingerstelle (das richtige lädt noch)? Aus der Nähe: abgedunkelt stehen lassen. Weiter weg – mehr als
    // 10 s, bei langen Filmen mehr als etwa eine Fingerspitze auf der Leiste – gar nicht zeigen: Ein Bild vom Anfang hilft bei
    // Minute 20 nicht. Dann steht das graue Ladefeld da (data-box ohne „img“, src/120), bis ein passendes Bild kommt.
    const nearSpan = () => { const d = M().duration; return Math.max(10, isFinite(d) ? d / 120 : 0); };
    function staleCheck() {
      const c = prev.classList, off = pvs.shownT == null || pvs.lastWant < 0 || pvs.keyT != null && Math.abs(pvs.shownT - pvs.lastWant) <= Math.abs(pvs.keyT - pvs.lastWant) + 0.001 ? 0 : Math.abs(pvs.shownT - pvs.lastWant);
      if (off > nearSpan()) c.remove('img');
      // Solange der Finger zieht, bleibt ein Bild aus unmittelbarer Nähe hell (sonst flackert es bei jedem Schritt); liegt er, zeigt das
      // Abdunkeln, dass das genaue Bild noch kommt
      const moving = performance.now() - pk.moved < 90;
      c.toggle('stale', c.contains('img') && off > Math.max(moving ? 4 : 1.5, bucketFor() * (moving ? 2 : 1.5)));
    }
    // Kommt an der Fingerstelle überhaupt noch ein Bild? Sonst kein Ladefeld, nur schon Gesehenes oder die Zeit
    function noPics(peek, key) {
      if (key) return false;
      if (st.mode !== 'own') return !(pk.side && !pk.side.listed);
      const c = st.ctl;
      return !!peek || !PeekView.can() || !!c && (c.dead || !!(c.sb && c.final && !c.peek) || !!(pk.src && pk.src.dead) && pk.of === c);
    }
    function boxOff() { if (prev.classList.contains('img')) return; prev.dataset.box = ''; prev.classList.add('noimg'); prevPlace(); }   // aufgegeben: nur die Zeit
    // ----- Einzelbilder (src/128): Fingerstelle zuerst, dann das Raster -----
    // src: Bildquelle (Mp4Peek/HlsPeek) · view: Anzeige-Element, nur solange gebraucht (Handys haben wenige Decoder)
    const pk = { src: null, of: null, no: false, v: null, view: null, views: 0, jobs: new Map(), ready: [], now: '', at: new Map(), want: -1, moved: 0, last: 0, busy: false,
      tm: 0, feed: 0, idle: 0, tries: 0, miss: 0, got: 0, grid: null, gridN: 0, spent: 0, took: 0, ended: 0, side: null, sideFor: '', sideSrc: '', hold: null, holdTm: 0,
      vel: 0, wantAt: 0, size: 0, small: null, smallFor: '', smallBad: [], code: null, codeBad: 0 };
    function netInfo() {
      try { const c = navigator.connection; if (c) return { save: !!c.saveData, slow: /2g$/.test(c.effectiveType || ''), wifi: c.type === 'wifi' || c.type === 'ethernet', cell: c.type === 'cellular' }; } catch (e) {}
      return { save: false, slow: false, wifi: false, cell: false };
    }
    function viewClose() {
      clearTimeout(pk.tm);
      if (pk.code) pk.code.close();
      pk.code = null;
      if (pk.view) pk.view.close();
      if (pk.v) { pk.v.remove(); if (FF_MOBILE && prev.classList.contains('live') && !prev.classList.contains('fine')) { pvs.shownT = null; prev.classList.remove('img', 'live'); } }
      pk.v = pk.view = null;
    }
    function viewOpen() {
      pk.v = document.createElement('video');
      pk.v.className = 'vpv'; pk.v.muted = true; pk.v.preload = 'auto'; pk.v.disablePictureInPicture = true;
      pk.v.setAttribute('playsinline', '');
      if (FF_MOBILE) pv.after(pk.v); else pvBox.prepend(pk.v);   // (dort ist es selbst zu sehen: über dem leeren Vorschau-Video)
      pk.view = new PeekView(pk.v);
    }
    function peekDrop() {   // andere Quelle: nichts Laufendes gilt mehr (gemerkte Bilder bleiben – sie gehören zum Video)
      pk.jobs.forEach((j) => j.r.halt());
      pk.jobs.clear(); pk.ready = []; pk.at.clear(); pk.want = -1; pk.grid = null; pk.miss = pk.got = pk.tries = pk.views = 0;
      pk.src = pk.of = null; pk.now = '';
      viewClose();
    }
    st.cleanup.push(() => {
      clearTimeout(pk.feed); clearTimeout(pk.idle); clearInterval(pk.holdTm); pk.hold = null;
      if (pk.src instanceof HlsPeek) pk.src.dead = true;
      peekDrop();
      if (pk.side) pk.side.close();
      if (pk.small) pk.small.close();
    });
    // Stream: Stückliste der kleinsten Stufe (Vorschau-Instanz) – bis sie da ist, die der laufenden Stufe des Films
    const hlsPeekable = (d) => !pk.no && PeekView.can() && HlsPeek.can(d);
    const hlsOld = () => pvs.full || !PeekView.can() || pk.no;   // Ersatzweg: hls.js spielt die Vorschau selbst
    function hlsList(low) {
      if (pk.no) return null;
      const L = (st.hls && st.hls.levels) || [], P = (pvs.hls && pvs.hls.levels) || [];
      const p0 = P[pvs.lv] || P[0];
      if (p0 && p0.details && hlsPeekable(p0.details)) return p0.details;
      const l = L.find((x) => x.details && hlsPeekable(x.details));
      return l && (!low || L.length === 1) ? l.details : null;
    }
    const hlsRate = (d) => { const l = ((st.hls && st.hls.levels) || []).concat((pvs.hls && pvs.hls.levels) || []).find((x) => x.details === d); return (l && l.bitrate) || 0; };
    // Stufe für die Bilder: die kleinste, die für den Kasten reicht (ab 144 Zeilen, höchstens 900 kbit/s). Langsame Leitung oder
    // Datensparen: die kleinste überhaupt
    function hlsPicLevel(L) {
      const n = netInfo(), bw = (st.hls && st.hls.bandwidthEstimate) || 0;
      if (n.save || n.slow || bw && bw < 2e6) return 0;
      const i = L.findIndex((l) => Math.min(l.width || 0, l.height || 0) >= 144);
      return i > 0 && L[i].bitrate <= 9e5 ? i : 0;
    }
    function hlsFull() {
      if (pvs.full || !pvs.hls) return;
      pvs.full = true;
      if (pk.src instanceof HlsPeek) peekDrop();
      if (pvs.lv) { pvs.lv = 0; pvs.hls.loadLevel = 0; }   // hier lädt hls.js ganze Stücke: dann doch die kleinste Stufe
      pvs.hls.attachMedia(pv);
      if (prev.classList.contains('on') && pvs.lastWant >= 0) prevSeek(pvs.lastWant);
    }
    // Gespiegelt/direkt: Das Video der Seite läuft beim Ziehen einfach weiter – die Bilder kommen aus der Datei selbst: Kadri liest
    // davon nur das Inhaltsverzeichnis und einzelne Bilder, immer anonym, über denselben geprüften Leser. Kein natives Laden (H2),
    // kein zweites Video. Welche Datei?
    //  · Direktmodus: genau die, die das Element der Seite nachweislich lädt (außer der Server hat Kadri schon abgewiesen)
    //  · Facebook/Instagram: die fertige Datei mit derselben Video-Kennung (nie geraten)
    // Andere Länge = anderes Video: nie verwendet.
    function sideFile() {
      const bad = st.fbBad || [], ok = (u) => bad.indexOf(u) < 0 && playbackAllowed(u);
      if (st.mode === 'direct') {
        const u = srcOf(orig);
        if (/^https?:/i.test(u) && ok(u) && elemLoadsOneFile(orig) && !/^(?:Zugriff abgelehnt|Server liefert keine)/.test(st.ctlWhy || '')) return { u: u, tol: 1.5 };
      }
      if (!FB_TRY_OWN) return null;
      const p = playingAsset(orig), L = p ? assetFiles(orig).filter((x) => ok(x.u)).sort((a, b) => (a.res || 1e4) - (b.res || 1e4)) : [];
      return L.length ? { u: L[0].u, tol: p.strong ? 1.5 : 0.6 } : null;
    }
    let sideAt = 0;
    function sideOpen() {
      if (st.mode === 'own' || !mp4cSupported() || netInfo().save || Date.now() - sideAt < 1500) return;
      sideAt = Date.now();
      const p = playingAsset(orig), src = srcOf(orig), id = (p ? p.asset : '') + '|' + src;
      if (pk.side && !pk.side.dead && pk.sideFor === id) return;
      const f = sideFile();
      if (!f) return;
      if (pk.side) { pk.side.close(); pk.side = null; }
      const u = f.u, want = origLen(orig);
      pk.sideFor = id; pk.sideSrc = src;
      const same = () => vp === st && st.mode !== 'own' && pk.side === c && srcOf(orig) === src;
      const c = new Mp4Ctl(document.createElement('video'), u, { allowed: (x) => same() && playbackAllowed(u) && playbackAllowed(x), anonOnly: true, picsOnly: true, bg: bgFirst(u), noteBg: () => noteBgOrigin(u) });
      pk.side = c;
      c.openList().then((ok) => {
        if (!same()) return;
        if (!ok || !isFinite(want) || Math.abs(c.duration - want) > f.tol) {
          st.prevWhy = ok ? 'nur gemerkte Bilder (Datei ' + Math.round(c.duration) + ' s, Video ' + Math.round(want) + ' s – anderes Video)' : 'nur gemerkte Bilder (' + c.stats.why + ')';
          (st.fbBad || (st.fbBad = [])).push(u); c.close(); pk.side = null;
        } else if (prev.classList.contains('on') && pvs.lastWant >= 0) prevShow(pvs.p, pvs.lastWant);
      });
    }
    // Gespiegelt, und die Seite spielt einen DASH-Stream: Bilder aus einer kleinen Stufe desselben Manifests, ohne Cookies und Anmeldung.
    // Nur, wenn Länge, Stückgrenzen und Bildvergleich zu genau diesem Video passen (src/129) – sonst bleibt es bei schon Gesehenem.
    // Firefox auf dem Handy: Gibt es dort keinen Bildvergleich, genügt für die Vorschau der Beleg des Downloads (src/129 dashPicProof).
    const ds = { src: null, info: null, gen: 0, bad: null, at: 0, ran: 0, proof: null };
    function dashSide() {
      const s = ds.src, now = performance.now();
      if (s && now - ds.at < 1000) return s.dead ? null : s;
      if (!s && now - ds.at < 300 || !dashInfo.size || st.mode === 'own') return s && !s.dead ? s : null;
      ds.at = now;
      let info = null, gen = 0, alt = '', proof = null;   // (alt: bei mehreren Servern genau der verglichene bzw. der, von dem das Video lädt)
      try {
        gen = dashEpochOf(orig).gen;
        info = dashPicCands(orig, true).find((p) => {
          let x = dashPicFor(orig, p);
          if (!x.ok && FF_MOBILE) { x = dashPicProof(orig, p, s && !s.dead && ds.info === p && ds.gen === gen && ds.proof); if (x.ok) proof = x; }
          alt = x.alt || ''; return x.ok;
        }) || null;
      } catch (e) { info = null; }
      if (s && !s.dead && ds.info === info && ds.gen === gen) return s;
      if (s) { s.dead = true; ds.src = null; }
      if (!info) { dashWarm(); return null; }
      if (ds.bad === info) return null;
      ds.info = info; ds.gen = gen; ds.proof = proof;
      const same = () => vp === st && st.mode !== 'own' && ds.src === n && dashEpochOf(orig).gen === gen, n = dashPicSource(info, (x) => same() && playbackAllowed(x), netInfo().save || netInfo().slow, [], alt);
      return ds.src = n;
    }
    function dashWarm() {   // Bildvergleich nebenher (nicht im Datensparmodus)
      if (netInfo().save || CONFIG.seekPreview !== 'thumb' || performance.now() - ds.ran < 3000 || !dashInfo.size) return;
      ds.ran = performance.now();
      dashPicRun(orig, 60000).then((r) => { if (vp === st && r && r.ok && st.mode !== 'own') { ds.at = 0; idleStart(); if (prev.classList.contains('on') && pvs.lastWant >= 0) prevShow(pvs.p, pvs.lastWant); } });
    }
    st.cleanup.push(() => { if (ds.src) ds.src.dead = true; });
    // Eigener Player: „zweites Video“ nur für die Bilder – dieselbe Aufnahme in einer kleineren Fassung. Woher? Nur, was nachweislich zu
    // genau diesem Element gehört: Kadris Qualitätsliste, die <source>-Kinder des Elements mit Größenangabe, bei Facebook/Instagram die
    // Dateien derselben Video-Kennung. Nie geraten, nie aus der Nähe auf der Seite. Gelesen wird nur ihr Inhaltsverzeichnis und danach einzelne Bilder, immer anonym, über denselben
    // geprüften Leser; der Film selbst bleibt in seiner Qualität. Andere Länge oder andere Form = anderes Video: nie verwendet.
    function smallFile() {
      const c = st.ctl, cur = Math.min(vid.videoWidth, vid.videoHeight);
      if (st.mode !== 'own' || !c || c.dead || !Mp4Peek.can(c) || !cur || !(c.duration > 0)) return '';
      // Lohnt es sich? Das zweite Inhaltsverzeichnis (rund 450 Byte je Filmsekunde) muss weniger kosten als 15 Bilder der großen Datei
      const k = pk.of === c && pk.src && !pk.src.dead && pk.src.key(c.duration / 2), pic = k && k.size || c.total / c.duration * 0.3;
      if (pic < 3e4 || c.duration * 450 > 15 * pic) return '';
      const L = st.sources.map((u) => ({ u: u, res: st.srcRes[u] || 0 }));
      if (srcOf(orig) && (st.sources.indexOf(srcOf(orig)) >= 0)) Array.from(orig.querySelectorAll('source[src]')).slice(0, 16).forEach((s) => {
        L.push({ u: s.src, res: mediaSourceRes(s) });
      });
      if (META) { try { assetFiles(orig).forEach((x) => L.push({ u: x.u, res: x.res })); } catch (e) {} }
      return (L.filter((x) => x.u !== st.cur && /^https?:/i.test(x.u) && !PLAYLIST_RE.test(x.u) && x.res >= 144 && x.res <= cur * 0.75 && pk.smallBad.indexOf(x.u) < 0 && playbackAllowed(x.u))
        .sort((a, b) => a.res - b.res)[0] || {}).u || '';
    }
    function smallDrop(bad) {
      const s = pk.small;
      if (!s) return;
      if (bad) pk.smallBad.push(s.url);
      pk.small = null; pk.smallFor = '';
      if (pk.of === s) peekDrop();
      s.close();
    }
    function smallOpen() {   // → true, solange gerade geöffnet wird
      if (netInfo().save) return false;
      const id = st.cur + '|' + st.sourceRevision;
      if (pk.small && (pk.smallFor !== id || pk.small.dead)) smallDrop(pk.small.dead);
      if (pk.small) return !pk.small.listed;
      const u = smallFile();
      if (!u) return false;
      pk.smallFor = id;
      const same = () => vp === st && st.mode === 'own' && pk.small === c && pk.smallFor === st.cur + '|' + st.sourceRevision;
      const c = new Mp4Ctl(document.createElement('video'), u, { allowed: (x) => same() && playbackAllowed(u) && playbackAllowed(x), anonOnly: true, picsOnly: true, bg: bgFirst(u), noteBg: () => noteBgOrigin(u) });
      pk.small = c;
      c.openList().then((ok) => {
        if (!same()) { if (pk.small === c) smallDrop(false); return; }
        if (!ok || !(Math.abs(c.duration - M().duration) <= 1)) smallDrop(true);
      });
      return true;
    }
    function smallNow() {
      const s = pk.small;
      return s && !s.dead && s.listed && pk.smallFor === st.cur + '|' + st.sourceRevision && Mp4Peek.can(s) ? s : null;
    }
    function peekOf() {
      if (!PeekView.can()) return null;
      let of = null;
      if (st.mode === 'own') {
        if (st.ctl) {
          of = Mp4Peek.can(st.ctl) ? st.ctl : null;
          of = of && smallNow() || of;
        }
        else if (st.hls && !pvs.full) { of = hlsList(); if (!of || of !== (pvs.hls && (pvs.hls.levels[pvs.lv] || pvs.hls.levels[0]) || {}).details && st.hls.levels.length > 1) prevLoad(); }
      } else if (M() !== early) { sideOpen(); of = pk.side && pk.sideSrc === srcOf(orig) && Mp4Peek.can(pk.side) ? pk.side : dashSide(); }
      if (!of) { if (pk.src) peekDrop(); return null; }
      if (pk.of !== of) {
        if (pk.src instanceof HlsPeek && !pk.src.dead && pk.jobs.size && st.hls) return pk.src;   // (kleinere Liste ist da: erst das Laufende zu Ende)
        if (pk.src instanceof HlsPeek) pk.src.dead = true;
        peekDrop();
        pk.of = of;
        const u = st.cur, h = st.hls;
        pk.src = of instanceof DashPeek ? of : st.mode !== 'own' || st.ctl ? new Mp4Peek(of) :
          new HlsPeek({ frags: of.fragments, rate: hlsRate(of), session: openingSession(), allowed: (x) => vp === st && st.hls === h && st.cur === u && playbackAllowed(u) && playbackAllowed(x) });
      }
      return pk.src.dead ? null : pk.src;
    }
    const thumbAt = (t) => thumbs.has(Math.round(t / bucketFor()));
    const keyTime = (k) => (pk.at.has(k.id) ? pk.at.get(k.id) : k.t);   // (genaue Zeit steht bei Streams erst im Bild)
    const keyHave = (k) => thumbAt(keyTime(k));
    const keyBusy = (k) => pk.jobs.has(k.id) || pk.now === k.id || pk.ready.some((x) => x.k.id === k.id);
    function peekWant(t) {
      const now = performance.now();
      if (Math.abs(t - pk.want) > 0.05 || pk.want < 0) {   // Tempo des Fingers (Filmsekunden je Sekunde, geglättet)
        const dt = now - pk.wantAt, v = pk.want >= 0 && dt > 4 && dt < 250 ? (t - pk.want) / dt * 1000 : 0;
        pk.vel = pk.vel * v > 0 ? pk.vel * 0.5 + v * 0.5 : v;
        pk.moved = pk.wantAt = now;
      }
      pk.want = t; pk.tries = 0;
      clearTimeout(pk.feed);
      pk.feed = setTimeout(peekFeed, prev.classList.contains('on') ? 0 : 30);   // ein kurzer Tipp auf die Leiste lädt kein Bild
    }
    // Was als Nächstes laden? Beim Ziehen das Bild der Stelle, an der der Finger sein wird, wenn es ankommt (Tempo × bisherige Ladezeit) –
    // auf guter Leitung bis zu vier zugleich, sonst zwei, damit laufend welche ankommen. Liegt der Finger still, sofort das richtige;
    // ist kein Platz, weicht der am weitesten entfernte Abruf. Danach die Nachbarn für die Feinsuche, dann das Raster ringsum.
    const swift = () => pk.got > 0 && pk.took < (pk.size < 4e4 ? 450 : 260);   // (kleine Bilder: es wartet nur die Laufzeit, nicht die Leitung)
    function nextTo(t) {
      const d = M().duration, step = Math.max(2, d / Math.max(200, bar.clientWidth || 340) * 4);
      for (let i = 1; i <= 4; i++) for (const s of pk.vel < 0 ? [-i, i] : [i, -i]) {
        const x = t + s * step, k = x >= 0 && x < d ? pk.src.key(x) : null;
        if (k && !keyHave(k) && !keyBusy(k)) return k;
      }
      return null;
    }
    function peekFeed() {
      clearTimeout(pk.feed);
      const src = pk.src;
      if (vp !== st || !src || src.dead || !prev.classList.contains('on')) return;
      const again = (ms) => { clearTimeout(pk.feed); pk.feed = setTimeout(peekFeed, ms); };
      const now = performance.now(), rest = now - pk.moved > 90, t = pvs.lastWant, k = src.key(t);
      if (!k) return;
      pvs.keyT = keyTime(k);
      const most = swift() ? 4 : 2;
      if (!rest) {
        if (keyHave(k)) { const n = nearest(t); if (n && better(n[1])) paint(n[0], n[1]); }
        staleCheck();
        if (pk.jobs.size < most && now - pk.last > (most > 2 ? 40 : 110)) {
          const d = M().duration, x = Math.min(d - 0.1, Math.max(0, t + pk.vel * Math.min(0.7, (pk.took || 250) / 1000 + 0.05))), a = src.key(x);
          const g = a && !keyHave(a) && !keyBusy(a) ? a : !keyHave(k) && !keyBusy(k) ? k : null;
          if (g) peekLoad(g, g === k);
        }
        again(most > 2 ? 30 : 60);
        return;
      }
      staleCheck();
      if (!keyHave(k) && !keyBusy(k)) {
        if (pk.tries >= 4) { boxOff(); return; }
        // Langsame Leitung: was weit weg liegt, macht Platz für das eine Bild, auf das man wartet
        const L = Array.from(pk.jobs.values()).sort((a, b) => Math.abs(b.k.t - t) - Math.abs(a.k.t - t)), slow = !pk.got || pk.took > 500;
        L.forEach((j, i) => { if (slow ? Math.abs(j.k.t - t) > (M().duration || 0) * 0.04 : i < L.length - 2) { j.r.halt(); pk.jobs.delete(j.k.id); } });
        peekLoad(k, true);
        return;
      }
      if (keyHave(k)) { const n = nearest(t); if (n && better(n[1])) paint(n[0], n[1]); staleCheck(); }
      // Finger liegt, sein Bild ist da: die Nachbarn und dann das Raster rund um die Stelle füllen
      if (keyHave(k) && pk.jobs.size < (most > 2 ? 3 : 2) && !netInfo().save) { const g = nextTo(t) || gridNext(t); if (g) { peekLoad(g, false); again(0); } }
    }
    async function peekLoad(k, user) {
      const src = pk.src, r = src.reader(), job = { k: k, r: r, user: user }, t0 = pk.last = performance.now();
      pk.jobs.set(k.id, job);
      let it = null, err = null;
      try { it = await src.load(k, r); } catch (e) { err = e || {}; }
      if (pk.jobs.get(k.id) === job) pk.jobs.delete(k.id);
      if (vp !== st || pk.src !== src) return;
      if (it) {
        pk.miss = 0; pk.got++; pk.spent += it.size || 0; pk.size = it.size || 1e6; pk.took = performance.now() - t0; pk.ended = performance.now();
        if (it.t !== undefined) pk.at.set(k.id, it.t);
        const S = st.prevStat || (st.prevStat = { n: 0, ms: 0, b: 0, code: 0, el: 0 });   // (Diagnose: nur Zahlen)
        S.n++; S.ms += pk.took; S.b += it.size || 0;
        pk.ready.push({ k: k, it: it });
        peekDraw();
      } else if (err.kind !== 'abort') {
        if (user) pk.tries++;
        pk.miss++;
        if (err.kind === 'changed' || err.kind === 'stale' || pk.miss >= (pk.got ? 8 : err.kind === 'transient' ? 6 : 2)) { peekFail(); return; }
        if (user) await new Promise((x) => setTimeout(x, 150 * pk.miss));
        if (vp !== st || pk.src !== src) return;
      }
      peekFeed();
    }
    // Einzelbilder gehen hier nicht: Streams nehmen den Ersatzweg (hls.js), sonst bleiben die gemerkten Bilder
    function peekFail() {
      const hls = pk.src instanceof HlsPeek && !(pk.src instanceof DashPeek);
      if (pk.src instanceof DashPeek) { pk.src.dead = true; ds.bad = ds.info; }
      if (pk.small && pk.of === pk.small) { smallDrop(true); if (prev.classList.contains('on') && pvs.lastWant >= 0) prevShow(pvs.p, pvs.lastWant); return; }   // zurück zur Datei des Films
      if (hls) { pk.src.dead = true; pk.no = true; }
      const of = pk.of;
      peekDrop();
      if (!hls) { pk.of = of; pk.src = { dead: true }; return; }
      prevReset(); prevLoad(); hlsFull();
    }
    const own = () => st.mode === 'own';
    function put(c, t) {
      if (c && prev.classList.contains('on') && better(t)) { paint(c, t); if (prev.classList.contains('img')) { prev.classList.remove('noimg'); prev.dataset.box = '1'; prevPlace(); } }
    }
    async function peekDraw() {   // geladene Bilder nacheinander zeigen und merken – das nächste am Finger zuerst
      if (pk.busy) return;
      pk.busy = true;
      try {
        while (vp === st && pk.src && pk.ready.length && !document.hidden) {
          const on = prev.classList.contains('on'), src = pk.src;
          if (on) pk.ready.sort((a, b) => Math.abs(a.k.t - pvs.lastWant) - Math.abs(b.k.t - pvs.lastWant));
          const x = pk.ready.shift();
          if (FF_MOBILE) {
            if (st.ctl && own() && !currentFrames()) return;
            const t = keyTime(x.k);
            keepPic(x.it, t); st.prevStat.el++;
            if (on && better(t)) paint(x.it, t);
            continue;
          }
          // Schneller Weg: direkt dekodieren. Geht das nicht oder hat das Bild eine andere Form als der Film, nimmt dieselben Bytes das Element
          if (pk.codeBad < 2 && pk.codeOff !== src && PeekCode.can(x.it)) {
            clearTimeout(pk.tm); pk.now = x.k.id;
            const code = pk.code || (pk.code = new PeekCode()), f = await code.show(x.it), z = sizeOf(own() ? vid : orig);
            if (vp !== st || pk.src !== src) { if (f) f.close(); continue; }
            if (f && (!z || Math.abs(f.displayWidth / f.displayHeight / (z[0] / z[1]) - 1) <= 0.05)) {
              if (st.ctl && own() && !currentFrames()) { f.close(); return; }
              const t = keyTime(x.k), c = snap(f, t);
              f.close(); put(c, t); st.prevStat.code++;
              continue;
            }
            if (f) { f.close(); pk.codeOff = src; } else if (code === pk.code) { pk.code = null; pk.codeBad++; }
          }
          if (!pk.view || pk.view.dead) {
            if (pk.view) { viewClose(); if (++pk.views > 3) { peekFail(); return; } }
            viewOpen();
          }
          clearTimeout(pk.tm); pk.now = x.k.id;
          const view = pk.view, ok = await view.show(x.it);
          if (vp !== st || pk.src !== src || pk.view !== view) continue;
          if (!ok) { if (x.again) pk.tries++; else if (!document.hidden) { x.again = true; pk.ready.push(x); } continue; }
          if (st.ctl && st.mode === 'own' && !currentFrames()) return;
          if (pk.small && pk.of === pk.small && sizeOf(vid) && Math.abs(pk.v.videoWidth / pk.v.videoHeight / (vid.videoWidth / vid.videoHeight) - 1) > 0.05) { peekFail(); return; }   // andere Form: anderes Video
          const t = keyTime(x.k);
          put(snap(pk.v, t), t); st.prevStat.el++;
        }
      } finally {
        pk.busy = false; pk.now = '';
        clearTimeout(pk.tm);
        if (!prev.classList.contains('on')) pk.tm = setTimeout(() => { if (!pk.jobs.size && !prev.classList.contains('on')) viewClose(); }, 8000);
      }
      peekFeed();
    }
    // Raster über die ganze Länge, erst grob, dann immer feiner (Bitumkehr) · near: nächstes am Finger
    function gridNext(near) {
      const d = M().duration, src = pk.src;
      if (!src || !isFinite(d) || d <= 0) return null;
      if (!pk.grid) {
        const N = Math.round(Math.max(12, Math.min(144, thumbMost * 0.75, d / 3))), bits = Math.ceil(Math.log2(N)), L = [];
        for (let i = 0; i < 1 << bits; i++) { let r = 0; for (let b = 0; b < bits; b++) if (i >> b & 1) r |= 1 << (bits - 1 - b); if (r < N) L.push((r + 0.5) * d / N); }
        pk.grid = L; pk.gridN = N;
      }
      if (pk.spent > (netInfo().wifi ? 12e6 : 4e6)) return null;
      const L = near === undefined ? pk.grid : pk.grid.slice().sort((a, b) => Math.abs(a - near) - Math.abs(b - near));
      for (const g of L.slice()) {
        const k = src.key(g);
        if (k && (keyHave(k) || keyBusy(k) || k.j && src.plain)) { pk.grid.splice(pk.grid.indexOf(g), 1); continue; }
        if (k) { pk.grid.splice(pk.grid.indexOf(g), 1); return k; }
        if (near === undefined) return null;
      }
      return null;
    }
    // Im Hintergrund: nur, wenn der Film weit genug vorausgeladen ist, ein Bild nach dem anderen und höchstens die halbe Zeit (auf guter
    // Leitung zwei nebeneinander ohne Pause)
    const aheadOf = (m) => { const b = m.buffered, t = m.currentTime; for (let i = 0; i < b.length; i++) if (b.start(i) <= t + 0.1 && b.end(i) > t) return isFinite(m.duration) && b.end(i) >= m.duration - 1 ? 1e6 : b.end(i) - t; return 0; };
    // Erster Vorrat: Liegt der Film 5 s voraus, lädt er für höchstens 4 s nicht weiter vor als 6 s (nichts wird abgebrochen; unter
    // 5 s gehört die Leitung ihm allein). In dieser Zeit kommen die ersten Bilder über die ganze Länge – dann zeigt schon das erste Spulen überall etwas.
    // Ein kleiner Grundstock (LEAST) kommt schon vorher, ab 2,5 s Vorlauf und einzeln – aber nur, wenn die Bilder winzig sind (unter 40 KB,
    // zusammen unter 1 MB): Auf einer Leitung, die der Film fast allein braucht, fände das erste Spulen sonst nichts vor.
    const FIRST = 48, LEAST = 28;
    const ease = { on: null, tm: 0, left: 4000, at: 0, old: null };
    function easeOff() {
      clearTimeout(ease.tm);
      const w = ease.on; ease.on = null;
      if (!w) return;
      ease.left -= performance.now() - ease.at;
      if (ease.old) { try { Object.assign(w.config, ease.old); } catch (e) {} ease.old = null; } else w.ease(false);
    }
    function easeOn() {
      const w = st.mode === 'own' ? st.ctl || st.hls : null;
      if (ease.on || !w || ease.left < 300 || pk.got >= FIRST || netInfo().save) return;
      if (w === st.ctl && w.tight()) return;   // (großer Film, knappe Leitung: der Film lädt weiter vor, die Bilder kommen daneben)
      ease.on = w; ease.at = performance.now(); ease.tm = setTimeout(easeOff, ease.left);
      if (w === st.ctl) w.ease(true);
      else { ease.old = { maxBufferLength: w.config.maxBufferLength, maxMaxBufferLength: w.config.maxMaxBufferLength }; w.config.maxBufferLength = w.config.maxMaxBufferLength = MP4C.ease; }
    }
    st.cleanup.push(easeOff);
    // Der große Filmvorrat (src/170 ctlRoom) wartet höchstens 8 s auf den ersten Vorrat an Bildern
    st.picsFirst = () => {
      if (CONFIG.seekPreview !== 'thumb' || !pk.src || pk.got >= FIRST || pk.grid && !pk.grid.length || document.hidden || netInfo().save || thin.at) return false;
      if (!pk.firstAt) pk.firstAt = performance.now();
      return performance.now() - pk.firstAt < 8000;
    };
    // Ist der Vorrat des Films beim Abspielen (nicht nach einem Sprung) schon einmal fast ausgegangen, gehört die Leitung für eine Minute
    // zuerst dem Film: Bilder im Hintergrund erst wieder ab 15 s Vorrat. Bilder unter dem Finger bleiben davon unberührt.
    const thin = { t: -1, had: false, at: 0 };
    function lineThin(own, ahead) {
      const t = vid.currentTime, now = performance.now();
      if (!own || st.bridge || vid.paused || Math.abs(t - thin.t) > 2) thin.had = false;
      else if (ahead >= 5) thin.had = true;
      else if (thin.had && ahead < 2) { thin.had = false; thin.at = now; }
      thin.t = t;
      return !!thin.at && now - thin.at < 60000;
    }
    function idleStart() { clearTimeout(pk.idle); pk.idle = setTimeout(idleRun, 300); }
    function idleRun() {
      clearTimeout(pk.idle);
      if (vp !== st || CONFIG.seekPreview !== 'thumb') return;
      const own = st.mode === 'own', n = netInfo(), m = own ? vid : orig, ahead = m.readyState >= 2 ? aheadOf(m) : 0;
      const scarce = lineThin(own, ahead);
      let ms = 700;
      if (!prev.classList.contains('on') && !document.hidden && ahead >= 2.5 && smallOpen()) { pk.idle = setTimeout(idleRun, 120); return; }   // (erst das zweite Video, dann seine Bilder)
      if (pk.src && ahead >= 5 && !scarce) easeOn();
      if (ease.on && (ahead < 2 || pk.got >= FIRST || ease.on !== (st.ctl || st.hls) || document.hidden)) easeOff();
      // Die eigene Kopie holt seit über 3 s auf, zu sehen ist so lange das Bild der Seite: die Leitung ist knapp. Dann schon ein Vorrat aus
      // der kleinen Fassung (höchstens zwei zugleich, zusammen unter 1 MB) – sonst fände das erste Spulen nichts vor.
      const early = own && st.bridge && !orig.paused && vid.readyState >= 1 && pk.got < LEAST;
      if (!early) pk.slowAt = 0; else if (!pk.slowAt) pk.slowAt = performance.now();
      const meager = early && performance.now() - pk.slowAt > 3000 && !n.save && !n.slow;
      if (meager && !prev.classList.contains('on') && !document.hidden && peekOf() && smallOpen()) { pk.idle = setTimeout(idleRun, 120); return; }
      const spare = meager && !!pk.src && (pk.of === pk.small || !!st.hls);
      const tiny = pk.size < 4e4, least = tiny && pk.got < LEAST, brisk = tiny && pk.got > 0 && pk.took < 300;
      const quick = !!ease.on || swift() && ahead >= 15;
      if (!n.save && !document.hidden && !prev.classList.contains('on') && pk.jobs.size < (ease.on && swift() ? 3 : quick || spare && brisk ? 2 : 1) && pk.ready.length < (quick ? 3 : 1) && (spare || ahead >= (n.slow ? 1e6 : scarce ? 15 : ease.on ? 5 : least ? 2.5 : pk.got < 6 ? 6 : 10)) && peekOf()) {
        const wait = quick || brisk && (least || spare) ? 0 : pk.took - (performance.now() - pk.ended);
        if (wait > 0) ms = wait;
        else {
          const k = gridNext();
          if (k) { peekLoad(k, false).then(idleStart2); if (quick || spare && brisk) idleStart2(); return; }
          if (pk.grid && !pk.grid.length || pk.spent > 4e6 && !n.wifi) { easeOff(); return; }   // fertig
        }
      }
      pk.idle = setTimeout(idleRun, Math.max(40, Math.min(700, ms)));
    }
    const idleStart2 = () => { clearTimeout(pk.idle); pk.idle = setTimeout(idleRun, 40); };
    function peekStop() {   // Finger weg: die Leitung gehört wieder dem Film
      pk.want = -1; clearTimeout(pk.feed);
      pk.jobs.forEach((j) => j.r.halt()); pk.jobs.clear();
      if (pk.src) { idleStart(); clearTimeout(pk.tm); pk.tm = setTimeout(() => { if (!pk.busy && !pk.jobs.size && !prev.classList.contains('on')) viewClose(); }, 8000); }
    }
    // Leitung für die Vorschaubilder frei halten: liegt der eigene Film weit genug voraus, lädt er nicht weiter, solange der Finger
    // auf der Leiste ist; wird der Vorrat knapp, sofort wieder
    function lineHold(on) {
      const free = () => { const h = pk.hold; pk.hold = null; if (!h || vp !== st) return; if (h === st.ctl) h.pause(false); else if (h === st.hls) { try { h.startLoad(vid.currentTime || -1); } catch (e) {} } };
      clearInterval(pk.holdTm); pk.holdTm = 0;
      if (!on || st.mode !== 'own') { free(); return; }
      const care = () => {
        if (vp !== st || st.mode !== 'own' || !prev.classList.contains('on')) { lineHold(false); return; }
        // Läuft noch das Bild der Seite (die eigene Kopie holt erst auf), stockt beim Warten nichts – dann kurz auch ohne Vorrat
        const a = aheadOf(vid), what = st.ctl || st.hls, b = st.bridge && vid.readyState >= 1 && !orig.paused && Date.now() - pvs.t1st < 3000;
        if (pk.hold && (pk.hold !== what || a < 2.5 && !b)) free();
        else if (!pk.hold && what && pk.src && (a >= 5 || b) && a < 1e6) { pk.hold = what; if (what === st.ctl) what.pause(true); else { try { what.stopLoad(); } catch (e) { pk.hold = null; } } }
      };
      setTimeout(care, 0);
      pk.holdTm = setInterval(care, 400);
    }
    function nearest(t) {
      let best = null;
      thumbs.forEach((x) => { if (!best || Math.abs(x.t - t) < Math.abs(best.t - t)) best = x; });
      const f = fineAt(t);
      if (f && (!best || Math.abs(f.t - t) <= Math.abs(best.t - t) + 0.05)) best = f;
      return best && [best.c, best.t];
    }
    // ----- Lupe: Zwischenbilder -----
    // Ein Schlüsselbild kommt oft nur alle 2–10 s. In der Lupe liest Kadri darum die ganze Bildgruppe der Fingerstelle (vom Schlüsselbild
    // bis zum nächsten; bei Streams ein Stück), dekodiert sie der Reihe nach und merkt sich alle paar Zehntel ein Bild – erst am Finger,
    // dann ringsum im Ausschnitt. Das Schlüsselbild steht wie bisher sofort da und wird genauer, sobald die Zwischenbilder kommen.
    // Eigener Vorrat, etwas schärfer als die übrigen Bilder; geht es hier nicht (kein Dekodierer, Gruppe zu groß für die Leitung),
    // bleibt es bei den Schlüsselbildern.
    const FINE = THUMB.long > 200 ? { long: 320, bytes: 40e6 } : { long: 224, bytes: 16e6 };
    const fine = { L: [], done: new Set(), job: null, src: null, off: null, miss: 0, bps: 0, spent: 0, n: 0, tm: 0, rest: 0 };   // L: [{ t, c, g }] nach Zeit sortiert
    function fineDrop() { fineHalt(); clearTimeout(fine.rest); fine.L = []; fine.done.clear(); clipClose(); }
    function fineHalt() { const j = fine.job; fine.job = null; clearTimeout(fine.tm); if (j) { j.r.halt(); if (j.run) j.run.close(); } }
    st.cleanup.push(fineDrop);
    function fineAt(t) {
      const L = fine.L;
      if (!L.length) return null;
      let lo = 0, hi = L.length - 1;
      while (lo < hi) { const m = (lo + hi) >> 1; if (L[m].t < t) lo = m + 1; else hi = m; }
      return lo && t - L[lo - 1].t < Math.abs(L[lo].t - t) ? L[lo - 1] : L[lo];
    }
    function fineKeep(f, t, g) {   // ein dekodiertes Bild an seinen Platz
      const w = f.displayWidth, hh = f.displayHeight, k = Math.min(1, FINE.long / Math.max(w, hh)), c = document.createElement('canvas');
      c.width = Math.max(16, Math.round(w * k)); c.height = Math.max(16, Math.round(hh * k));
      const x = c.getContext('2d'); x.imageSmoothingQuality = 'medium'; x.drawImage(f, 0, 0, c.width, c.height);
      const L = fine.L;
      let i = L.length;
      while (i && L[i - 1].t > t) i--;
      L.splice(i, 0, { t: t, c: c, g: g });
      // Zu viele: die vom Finger am weitesten entfernte Gruppe entfällt ganz (und darf später neu kommen)
      if (L.length * c.width * c.height * 4 > FINE.bytes) {
        const far = Math.abs(L[0].t - pvs.lastWant) > Math.abs(L[L.length - 1].t - pvs.lastWant) ? L[0].g : L[L.length - 1].g;
        if (far !== g) { fine.L = L.filter((y) => y.g !== far); fine.done.delete(far); }
      }
      return c;
    }
    const fineStep = () => clamp(scr.z / 150, 0.15, 0.4);
    // Wie groß darf eine Gruppe sein? Was in etwa 2,5 s ankommt; bis das Tempo bekannt ist, 1,5 MB
    const fineCap = () => { const n = netInfo(); return n.save || n.slow ? 4e5 : clamp(fine.bps ? fine.bps * 2.5 : 1.5e6, 4e5, PEEK.group); };
    // Nächste Gruppe: die am Finger, dann abwechselnd in Zugrichtung und dahinter, solange sie im Ausschnitt der Lupe liegen
    function fineNext() {
      const src = pk.src, t = pvs.lastWant, cap = fineCap(), g0 = src.group(t, cap), n = netInfo();
      if (g0 && !fine.done.has(g0.id)) return g0;
      if (n.save || n.slow || fine.spent > (n.wifi ? 60e6 : 24e6)) return null;
      const d = M().duration, back = pk.vel < 0, S = [{ t: g0 ? g0.b + 0.02 : t + 2, s: 1 }, { t: g0 ? g0.a - 0.05 : t - 2, s: -1 }];
      if (back) S.reverse();
      for (let i = 0; i < 40; i++) {
        const x = S[i % 2];
        if (x.t < Math.max(0, scr.ws) || x.t > Math.min(d - 0.1, scr.ws + scr.z)) { if (S[1 - i % 2].t < scr.ws || S[1 - i % 2].t > scr.ws + scr.z) return null; continue; }
        const g = src.group(x.t, cap);
        if (g && !fine.done.has(g.id)) return g;
        x.t = g ? x.s > 0 ? Math.max(g.b + 0.02, x.t + 0.1) : Math.min(g.a - 0.05, x.t - 0.1) : x.t + 2 * x.s;
      }
      return null;
    }
    function fineFeed() {
      clearTimeout(fine.tm);
      const src = pk.src;
      if (vp !== st || !scr.on || !scr.z || scr.mode === 'cancel' || !src || src.dead || !src.group || fine.off === src || !(FF_MOBILE ? PeekClip.can() : PeekRun.can() && pk.codeBad < 2) || document.hidden) return;
      if (fine.src !== src) { fineHalt(); clipClose(); fine.src = src; fine.done.clear(); fine.miss = 0; }   // (Bilder derselben Aufnahme aus anderer Quelle gelten weiter)
      clipPic();
      const t = pvs.lastWant, j = fine.job;
      if (j) {   // Finger ist weit weg von dem, was gerade lädt? Dann hat seine Stelle Vorrang
        if (t >= j.g.a - 1 && t <= j.g.b + 1 || j.run || performance.now() - j.at < 250) return;
        const g = src.group(t, fineCap());
        if (!g || fine.done.has(g.id) || g.id === j.g.id) return;
        fineHalt();
      }
      // Erst das Schlüsselbild der Fingerstelle – es ist viel kleiner und sofort da
      const k = src.key(t);
      if (k && !keyHave(k) && pk.tries < 2 && !fineNear(t)) { fine.tm = setTimeout(fineFeed, 40); return; }
      const g = fineNext();
      if (g) fineLoad(src, g);
    }
    const fineNear = (t) => { if (clip.c && clip.c.has(t)) return true; const f = fineAt(t); return !!f && Math.abs(f.t - t) < 1; };
    async function fineLoad(src, g) {
      const job = fine.job = { g: g, r: src.reader(), run: null, at: performance.now() }, step = fineStep(), live = () => vp === st && fine.job === job && pk.src === src;
      let ok = false, kind = '';
      try {
        const x = await src.pics(g, job.r), ms = performance.now() - job.at;
        if (!live()) return;
        if (job.r.read > 3e4 || job.r.read === undefined) fine.bps = (g.hi ? g.hi - g.lo : job.r.read) / Math.max(20, ms) * 1000;
        fine.spent += g.hi ? g.hi - g.lo : job.r.read || 0;
        const z = sizeOf(own() ? vid : orig);
        let next = -1, last = -1;
        if (FF_MOBILE) {
          job.run = { close: () => {} };   // (ein begonnenes Einlegen läuft zu Ende)
          if (!clip.c || clip.c.dead) clipOpen();
          const c = clip.c;
          ok = await c.add(g, x, pvs.lastWant, CLIP, (id) => fine.done.delete(id));
          if (ok) fine.done.add(g.id); else if (clip.c === c) clipClose();
        } else {
        job.run = new PeekRun();
        ok = await job.run.run(x, (f, ft) => {
          if (!live()) return false;
          if (z && Math.abs(f.displayWidth / f.displayHeight / (z[0] / z[1]) - 1) > 0.05) { fine.off = src; return false; }   // andere Form (gedreht, nicht quadratische Punkte)
          if (ft < next || ft < last) return true;
          next = ft + step * 0.98; last = ft;
          const c = fineKeep(f, ft, g.id);
          fine.n++;
          if (scr.on && Math.abs(ft - pvs.lastWant) < 2) put(c, ft);
          return true;
        });
        }
      } catch (e) { kind = (e && e.kind) || 'x'; }
      if (!live()) return;
      fine.job = null;
      fine.done.add(g.id);   // (auch nach einem Fehler: nicht dieselbe Stelle endlos)
      if (ok) { fine.miss = 0; st.prevFine = fine.n; } else if (kind !== 'abort' && ++fine.miss >= 2) fine.off = src;
      if (st.ctl && own() && !currentFrames()) return;
      if (ok) { const f = fineAt(pvs.lastWant); if (f) put(f.c, f.t); staleCheck(); }
      fineFeed();
    }
    // Firefox auf dem Handy: Die Lupe zeigt das Zwischenbild im Element selbst (src/128 PeekClip) – kein Dekodierer, keine Kopie. Sobald es zu
    // sehen ist, gibt das Element der Schlüsselbilder seinen Dekodierer frei (Handys haben wenige).
    // Beim Ziehen zielt sie auf die Stelle, an der der Finger sein wird, wenn das Bild da ist (Tempo × bisherige Dauer); liegt er, auf die genaue.
    const CLIP = 12e6, clip = { c: null, v: null, busy: false, bad: 0, took: 0.12 };
    function clipOpen() {
      clipClose();
      const v = clip.v = document.createElement('video');
      v.className = 'vpv vpf'; v.muted = true; v.preload = 'auto'; v.disablePictureInPicture = true; v.setAttribute('playsinline', '');
      (pk.v || pv).after(v);
      clip.c = new PeekClip(v); clip.bad = 0;
    }
    function clipClose() {
      if (!clip.c) return;
      clip.c.close(); clip.v.remove(); clip.c = clip.v = null;
      if (prev.classList.contains('fine')) { pvs.shownT = null; prev.classList.remove('fine', 'img', 'live'); }
    }
    async function clipPic() {
      if (clip.busy || !clip.c) return;
      clip.busy = true;
      try {
        for (let c; vp === st && (c = clip.c) && scr.on && scr.z && prev.classList.contains('on') && !document.hidden && c.has(pvs.lastWant);) {
          const t = pvs.lastWant, t0 = performance.now(), ahead = t0 - pk.moved < 90 ? t + pk.vel * Math.min(0.4, clip.took) : t, goal = c.has(ahead) ? ahead : t, was = c.at;
          const at = await c.go(goal), z = sizeOf(own() ? vid : orig), f = sizeOf(clip.v);
          if (vp !== st || clip.c !== c || !prev.classList.contains('on')) return;
          if (at < 0 || z && f && Math.abs(f[0] / f[1] / (z[0] / z[1]) - 1) > 0.05) {   // geht nicht oder hat eine andere Form: bei den Schlüsselbildern bleiben
            if (at < 0 && !c.dead && ++clip.bad < 3) continue;
            fine.off = fine.src; clipClose();
            const n = nearest(pvs.lastWant);
            if (n) paint(n[0], n[1]);
            return;
          }
          clip.bad = 0;
          if (at !== was) clip.took = clip.took * 0.6 + (performance.now() - t0) / 2500;
          if (prev.classList.contains('fine') && pvs.shownT === at) {   // schon zu sehen
            if (goal === t && pvs.lastWant === t) return;   // der Finger ist nicht weiter
            await new Promise((x) => setTimeout(x, 25)); continue;
          }
          if (st.ctl && own() && !currentFrames()) return;
          const form = !prev.classList.contains('live');
          if (pk.v) { const v = pk.v; pk.view.close(); v.remove(); pk.v = pk.view = null; }
          lp.want = null; st.prevFine = ++fine.n;
          prev.classList.remove('noimg'); prev.classList.add('live', 'fine'); prev.dataset.box = '1';
          painted(at, form);
        }
      } finally { clip.busy = false; }
    }
    // Einen Sprung des Vorschau-Videos starten (bricht einen laufenden ab – der Browser meldet nur den letzten)
    function seekTo(t, kind) {
      pvs.busy = true; pvs.kind = kind; pvs.target = t; pvs.since = Date.now();
      try { pv.currentTime = t; } catch (e) { pvs.busy = false; return; }
      // Wächter: Ist der Sprung fertig, aber die Meldung („seeked“) kam nicht an (kommt bei Streams vor), selbst
      // weitermachen. Ein langsamer Sprung (schwaches Netz, große Datei) wird NICHT neu gestartet – das würde ihn nie
      // fertig werden lassen; erst nach 6 s ein einziger neuer Versuch.
      clearInterval(pvs.wd);
      pvs.wd = setInterval(() => {
        if (!pvs.busy) { clearInterval(pvs.wd); return; }
        if (!pv.seeking && pv.readyState >= 2 && Date.now() - pvs.since > 400) { clearInterval(pvs.wd); onSeeked(); return; }
        if (Date.now() - pvs.since > 6000) {
          clearInterval(pvs.wd); pvs.busy = false;
          if (pvs.retried !== pvs.target && pvs.kind === 'user' && prev.classList.contains('on')) { pvs.retried = pvs.target; pvs.want = pvs.target; }
          pump();
        }
      }, 400);
    }
    // Reihenfolge: zuerst die Fingerstelle, in Pausen das Raster – beim Spulen das Rasterbild nahe am Finger zuerst
    function pump() {
      if (pvs.busy || pv.readyState < 1) return;
      let t = -1, kind = '';
      if (pvs.want >= 0) { t = pvs.want; kind = 'user'; pvs.want = -1; }
      else {
        if (prev.classList.contains('on') && pvs.lastWant >= 0 && pvs.grid.length > 1) {
          pvs.grid.sort((a, b) => Math.abs(a - pvs.lastWant) - Math.abs(b - pvs.lastWant));
        }
        while (pvs.grid.length && t < 0) { const g = pvs.grid.shift(); if (!thumbs.has(Math.round(g / bucketFor()))) { t = g; kind = 'grid'; } }
      }
      if (t < 0) return;
      seekTo(t, kind);
    }
    function startGrid() {
      if (FF_MOBILE) return;   // dort keine gemerkten Bilder (lassen sich nicht kopieren) – das Video selbst zeigt die Stelle
      const d = pv.duration;
      // Beim ersten Ziehen hat deine Fingerstelle Vorrang – das Raster startet erst, wenn ihr Bild da ist
      if (prev.classList.contains('on') && !pvs.userDone) { pvs.autoGrid = true; return; }
      if (pvs.gridOn || !isFinite(d) || d <= 0) return;
      pvs.gridOn = true;
      const N = 30, order = [];
      for (let i = 0; i < N; i++) order.push(((i * 7) % N + 0.5) * d / N);   // gestreut statt der Reihe nach
      pvs.grid = order;
      pump();
    }
    function prevSeek(t) {
      pvs.want = t; pvs.lastWant = t;
      // Finger hat Vorrang: ein Rasterbild, das gerade lädt, wird abgebrochen (kommt später wieder dran)
      if (pvs.busy && pvs.kind === 'grid') { pvs.grid.push(pvs.target); pvs.want = -1; seekTo(t, 'user'); return; }
      pump();
      // Finger steht still, aber das Vorschau-Video lädt noch eine alte Stelle → gleich zur neuen springen
      clearTimeout(pvs.settle);
      pvs.settle = setTimeout(() => {
        if (pvs.busy && pvs.want >= 0 && Math.abs(pvs.target - pvs.want) > bucketFor() * 1.5) { const w = pvs.want; pvs.want = -1; seekTo(w, 'user'); }
      }, 160);
    }
    pv.addEventListener('loadedmetadata', () => {
      pvs.busy = false;
      // Kleinere Qualität gewählt, aber andere Länge? Dann lieber die laufende Quelle nehmen
      const md = M().duration;
      const guess = st.mode !== 'own' && !!st.fbGuess && pvs.src === previewSrc(st.fbGuess);   // Datei aus dem Beitrag: genauer prüfen
      const off = isFinite(md) && isFinite(pv.duration) && Math.abs(pv.duration - md) > (guess ? 0.6 : 3);
      if (st.mode !== 'own') {   // gespiegelt: Datei passt nicht zum Video → nie wieder nehmen, nur die Zeit zeigen
        if (off || !isFinite(md)) {
          st.prevWhy = isFinite(md) ? 'nur Zeit (Datei ' + Math.round(pv.duration) + ' s, Video ' + Math.round(md) + ' s – anderes Video)' : 'nur Zeit (Länge des Videos unbekannt)';
          (st.fbBad || (st.fbBad = [])).push(pvs.src); const k = pvs.key; prevReset(); pvs.key = k; prev.classList.add('noimg'); prev.classList.remove('img'); return;
        }
      } else if (pvs.src !== st.cur && off && prevDirectOk(st.cur)) {
        const key = pvs.key; pvs.src = st.cur; pv.src = st.cur; pvs.key = key; return;
      }
      bucketFor();
      if (prev.classList.contains('on')) prevPlace();   // (Form vorher unbekannt: jetzt der Kasten)
      if (pvs.autoGrid) startGrid();
      pump();
    });
    pv.addEventListener('seeked', () => { if (pvs.busy) onSeeked(); });
    function onSeeked() {
      pvs.busy = false; clearInterval(pvs.wd);
      if (FF_MOBILE) {
        // Vorschau-Video direkt zeigen (statt eines kopierten Bildes)
        if (prev.classList.contains('on')) { prev.dataset.t = String(Math.round(pv.currentTime * 10) / 10); prev.classList.add('img', 'live'); prevPlace(); }
        pump();
        return;
      }
      if (pvs.kind === 'user' && !pvs.userDone) { pvs.userDone = true; if (pvs.autoGrid) setTimeout(startGrid, 0); }
      const c = snap();
      if (c && prev.classList.contains('on')) {
        // neues Bild oder ein gemerktes – je nachdem, was näher an der Fingerstelle liegt
        const n = nearest(pvs.lastWant);
        if (n && Math.abs(n[1] - pvs.lastWant) < Math.abs(pv.currentTime - pvs.lastWant)) { if (better(n[1])) paint(n[0], n[1]); }
        else if (better(pv.currentTime)) paint(c, pv.currentTime);
      }
      pump();
    }
    // Ladefehler: war es eine kleinere Qualität, die laufende Quelle nehmen (einmal); sonst nur die Zeit
    // einmal neu laden (gleiche Quelle) – Server stockt beim ersten Mal manchmal, wenn der Player gerade selbst lädt
    function pvReload() {
      if (pvs.reloaded || !playbackAllowed(pvs.key) || !prevDirectOk(pvs.src) || pvs.hls) return false;
      pvs.reloaded = true;
      const k = pvs.key, s = pvs.src;
      setTimeout(() => {
        if (vp !== st || pvs.key !== k || pvs.src !== s || !playbackAllowed(k) || !prevDirectOk(s)) return;
        try { pv.removeAttribute('src'); pv.load(); } catch (e) {}
        pvs.loadAt = Date.now(); pv.src = s;
      }, 800);
      return true;
    }
    pv.addEventListener('error', () => {
      if (!pvs.key) return;   // (Quelle wurde absichtlich entfernt)
      if (st.mode === 'own' && pvs.src && pvs.src !== st.cur && !st.hls && prevDirectOk(st.cur)) { const k = pvs.key; pvs.src = st.cur; pv.src = st.cur; pvs.key = k; return; }
      if (pvReload()) return;
      prev.classList.add('noimg');
      st.prevWhy = 'nur Zeit (Ladefehler ' + ((pv.error && pv.error.code) || '?') + ')';
    });
    // Streams: Raster gleich nach dem Start vorholen (kleinste Stufe, wenig Daten)
    // Vorwärmen nach dem Start: Streams holen gleich das Raster (kleinste Stufe, wenig Daten),
    // Dateien nur ihr Inhaltsverzeichnis (wenige KB) – dann wartet auch das erste Ziehen nicht darauf
    st.prevWarm = () => {
      if (CONFIG.seekPreview !== 'thumb') return;   // Spulen im Bild: kein Vorschaubild nötig (spart Daten)
      if (st.mode !== 'own') { sideOpen(); dashWarm(); idleStart(); return; }
      if (!st.cur) return;
      if (st.ctl) { idleStart(); return; }
      if (st.hls) {
        if (netInfo().save) return;   // Datensparmodus: Bilder erst, wenn wirklich gespult wird
        pvs.autoGrid = true; pvs.userDone = true;
        if (!hlsList(true)) { prevLoad(); if (pv.readyState >= 1) startGrid(); }
        idleStart();
      }
      else {
        // Dateien: das Inhaltsverzeichnis (wenige KB). Im WLAN, wenn das Video ein paar Sekunden ruhig läuft, dazu
        // 8 Bilder über die Länge verteilt (wenige MB) – so zeigt schon das erste Spulen überall ein Bild. (Das ganze
        // Raster gleich zu holen belegte bei großen Dateien das Netz – das erste Spulen musste dann warten.)
        pv.preload = 'metadata';
        prevLoad();
        let wifi = false;
        try { const c = navigator.connection; wifi = !!c && !c.saveData && (c.type === 'wifi' || c.type === 'ethernet'); } catch (e) {}
        if (wifi) setTimeout(() => {
          if (vp !== st || st.mode !== 'own' || vid.paused || vid.readyState < 3 || prev.classList.contains('on') || pvs.gridOn || pvs.grid.length) return;
          const d = pv.duration;
          if (!isFinite(d) || d <= 0 || pv.readyState < 1) return;
          for (let i = 0; i < 8; i++) pvs.grid.push((i + 0.5) * d / 8);
          pump();
        }, 3000);
      }
    };
    // ----- Spulen „im Bild“ (wie Samsung Internet) -----
    // Nur beim Wischen übers Video (src/240) – und auf der Leiste nur, wenn du „Spul-Vorschau: Im Bild“ gewählt hast. Dann springt
    // das Video selbst an die Stelle: das echte Bild in voller Größe, ohne zweite Kopie. Sicher: immer nur EIN Sprung auf einmal;
    // zieht der Finger weiter, wird danach nur die neueste Stelle angesprungen. Mit begrenzter Bedienung nur im geladenen Teil.
    // Sonst (Standard) gilt auf der Leiste überall dasselbe – eigener Player, beim Laden, Direktmodus, gespiegelt: Das Video läuft
    // beim Ziehen einfach weiter, nur das kleine Bild zeigt, was an der Fingerstelle kommt. Gesprungen wird beim Loslassen.
    const liveMode = () => CONFIG.seekPreview !== 'thumb' && (M() === early ? earlyLive() : st.mode === 'direct' ? origFullDrive() || !!loadedRange(orig.currentTime) : true);
    const live = { on: false, busy: false, want: -1, t0: 0, tm: 0, at: 0, moved: 0, took: -1 };
    // Bild-Ebene beim Spulen im Bild: Chrome auf Android zeichnet ein Video als eigene Ebene am Bildschirm vorbei.
    // Ändert sich darüber etwas (die großen Zahlen beim Wischen), erneuert es beim schnellen Springen manchmal nur das
    // Rechteck um die Zahlen – dort steht dann ein Bild einer anderen Stelle, wie ausgeschnitten. Darum liegt während
    // des Spulens eine gewöhnliche Ebene über dem Video, in die jedes neue Bild ganz hineingezeichnet wird – Zahlen
    // und Bild werden so immer gemeinsam und vollständig erneuert. Nach dem Loslassen weg, sobald das Video an der Stelle sein Bild zeigt. (Firefox-Handy kann
    // Videobilder nicht kopieren – dort ohne Ebene.)
    // Gilt für jedes sichtbare Bild – auch für das Element der Seite beim Laden und im Direktmodus. Sie liegt über Standbild
    // und Spiegelbild. (Geschütztes Video lässt sich nicht kopieren: dort ohne Ebene.)
    const layer = { cv: null, src: null, id: 0, sizes: new Set(), hideTm: 0 };
    function layerDraw() {
      const c = layer.cv, v = layer.src;
      if (!c || !v || !v.videoWidth || !v.videoHeight || v.readyState < 2) return;
      const k = Math.min(1, 1280 / Math.max(v.videoWidth, v.videoHeight));
      const w = Math.round(v.videoWidth * k), h = Math.round(v.videoHeight * k);
      layer.sizes.add(v.videoWidth + '×' + v.videoHeight);
      try {
        if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
        c.getContext('2d').drawImage(v, 0, 0, w, h);
        c.style.objectFit = vid.style.objectFit || 'contain';
        c.style.transform = vid.style.transform || '';
        c.style.visibility = 'visible';
      } catch (e) {}
    }
    function layerOn() {
      const v = shownPic();
      if (FF_MOBILE || !v.videoWidth || v.mediaKeys || orig.mediaKeys) return;
      clearTimeout(layer.hideTm);
      layer.src = v;
      if (!layer.cv) {
        layer.cv = document.createElement('canvas');
        layer.cv.className = 'vposter vlayer';
        layer.cv.style.visibility = 'hidden';
      }
      const under = [st.bridge && st.bridge.el, st.posterCv].filter((x) => x && x.parentNode === vid.parentNode)
        .reduce((a, x) => (a.compareDocumentPosition(x) & 4 ? x : a), vid);   // über allem, was gerade Bild ist
      if (!layer.cv.isConnected || under.compareDocumentPosition(layer.cv) & 2) under.after(layer.cv);
      layerDraw();
      const id = ++layer.id;
      if (v.requestVideoFrameCallback) {
        const cb = () => { if (id !== layer.id) return; layerDraw(); v.requestVideoFrameCallback(cb); };
        v.requestVideoFrameCallback(cb);
      }
    }
    function layerOff() {
      if (!layer.cv) return;
      // Erst weg, wenn das Video selbst das Bild an der neuen Stelle zeigt (sonst blitzt kurz das alte auf) und die großen
      // Zahlen ausgeblendet sind (ihr Verblassen erneuert sonst wieder nur ihr Rechteck). So lange läuft das Bild hier weiter.
      const t0 = Date.now();
      const check = () => {
        if (live.on || !layer.cv) return;
        const v = shownPic();
        if (v !== layer.src) layerOn();
        if (Date.now() - t0 >= 700 && !v.seeking && v.readyState >= 2 || Date.now() - t0 > 3000) { layer.id++; layer.src = null; layer.cv.remove(); return; }
        layer.hideTm = setTimeout(check, 100);
      };
      clearTimeout(layer.hideTm);
      layer.hideTm = setTimeout(check, 100);
      if (layer.sizes.size > 1) st.scrubSizes = Array.from(layer.sizes).join(', ');
      layer.sizes.clear();
    }
    const onLayerSeek = () => { if (live.on) layerDraw(); };
    vid.addEventListener('seeked', onLayerSeek); orig.addEventListener('seeked', onLayerSeek);
    st.cleanup.push(() => { orig.removeEventListener('seeked', onLayerSeek); clearTimeout(layer.hideTm); layer.id++; if (layer.cv) layer.cv.remove(); });
    function liveTo(t) {
      const m = M(), d = m.duration;
      if (isFinite(d) && d > 1) t = Math.min(t, d - 0.5);   // nicht ins Ende (Reels-Seiten springen dort weiter)
      if (st.mode === 'direct' && !(origFullDrive() ? reachable(t) : loadedRange(t))) return;
      if (m === early && !earlyLive(t)) return;   // Seitenbild nicht steuerbar: erst beim Loslassen springen
      if (!live.on) { live.on = true; live.at = performance.now(); live.t0 = m.currentTime; layerOn(); }
      else if (layer.src !== shownPic()) layerOn();   // mitten im Wischen umgeschaltet (eigene Kopie fertig)
      if (Math.abs(t - live.want) > 0.05) live.moved = performance.now();
      live.want = t;
      if (!live.busy) livePump();
    }
    function livePump() {
      const m = M();
      if (live.want < 0 || !live.on) { live.busy = false; return; }
      const t = live.want, now = performance.now();
      // Langsame Leitung (letzter Sprung über 0,5 s, oder noch keiner gemessen) und die Stelle ist nicht geladen: nicht jede
      // Zwischenstelle ansteuern – jede kostete ein ganzes Filmstück. Kurz warten, bis der Finger ruht; höchstens 0,25 bzw. 1,5 s.
      const far = !(m.buffered && Array.from({ length: m.buffered.length }, (_, i) => i).some((i) => m.buffered.start(i) <= t && m.buffered.end(i) > t));
      if (far && (live.took < 0 ? now - live.at < 250 : live.took > 500 && now - live.at < 1500) && now - live.moved < 100) {
        live.busy = true; live.tm = setTimeout(livePump, 105 - (now - live.moved)); return;
      }
      live.want = -1; live.busy = true; live.at = now;
      st.userSeekAt = Date.now();
      const done = (e) => { if (far) live.took = performance.now() - now + (e ? 0 : 1); m.removeEventListener('seeked', done); clearTimeout(live.tm); live.busy = false; if (live.want >= 0) livePump(); };
      m.addEventListener('seeked', done);
      live.tm = setTimeout(() => done(), 1200);   // keine Meldung (kommt bei Streams vor)? trotzdem weiter
      try { m.currentTime = t; } catch (e) { done(); }
    }
    // Ende: back = zurück an die Stelle vor dem Ziehen (Hochwischen über die Leiste war kein Spulen)
    function liveEnd(back) {
      if (!live.on) return;
      live.on = false; live.want = -1;
      layerOff();
      if (back) { st.userSeekAt = Date.now(); try { M().currentTime = live.t0; } catch (e) {} }
    }
    st.liveTo = liveTo; st.liveEnd = liveEnd; st.liveMode = liveMode;
    // p: Stelle auf der Leiste (0…1, für den Platz der Vorschau) · tt: Zeit (mit Lupe nicht p × Länge)
    function prevShow(p, tt) {
      const d = M().duration, fin = isFinite(d) && d > 0;
      if (!fin && tt == null) return;
      const t = tt != null ? tt : p * d;
      pvTime.textContent = fmtTime(t);
      const big = liveMode(), wasEarly = M() === early, thumb = CONFIG.seekPreview === 'thumb';
      if (fin && thumb && !prev.classList.contains('on')) { nowSnap(); pvs.t1st = Date.now(); pvs.got = false; }
      if (big && !wrap.classList.contains('scrubx')) liveTo(t);
      prev.classList.toggle('tonly', !fin);   // Live-Stream mit Zurückspulen: nur die Zeit (eigene Klasse – bleibt nicht hängen)
      const own = st.mode === 'own', cached = fin && thumb && (!own || wasEarly || !!st.ctl || !!st.hls && !hlsOld());
      let img = false, dry = false;   // img: Kasten zeigen (Bild oder Ladefeld)
      if (cached) {
        const peek = peekOf(), key = peek && peek.key(t);
        pvs.lastWant = t; pvs.keyT = key ? keyTime(key) : null;
        const n = (st.ctl && own ? currentFrames() : true) && nearest(t);
        if (n && better(n[1])) paint(n[0], n[1]);   // sofort das nächstgelegene gemerkte Bild (abgedunkelt), dann das richtige
        staleCheck();
        if (key) { clearTimeout(pk.tm); peekWant(t); if (pk.of === st.ctl && !pk.small) smallOpen(); }   // (gibt es eine kleine Fassung? Ihre Bilder sind schneller da)
        // Kein Bild an dieser Stelle zu bekommen (z. B. kennt nur die Seite die Datei): nur schon Gesehenes zeigen, sonst nur die Zeit –
        // nicht dauerhaft ein Bild von anderswo. Lädt noch etwas, steht ein Bild aus der Nähe abgedunkelt da, sonst das Ladefeld.
        const none = noPics(peek, key);
        dry = !key && !none;
        img = prev.classList.contains('img') ? !(none && prev.classList.contains('stale')) : !none && !(dry && Date.now() - pvs.t1st > 12000);   // (kennt Kadri die Datei nach 12 s noch nicht: nur die Zeit)
        prev.classList.toggle('noimg', !img);
        if (none && !img) st.prevWhy = st.prevWhy && /^nur /.test(st.prevWhy) ? st.prevWhy : 'nur Zeit und schon Gesehenes (' + (own ? 'an dieser Stelle keine Einzelbilder' : 'Datei für Kadri nicht lesbar') + ')';
        lineHold(true);
        if (scr.z && scr.on) { clearTimeout(fine.rest); fineFeed(); }
      } else if (fin && thumb && own && prevLoad() && !prev.classList.contains('noimg')) {
        img = true;
        // Vorschau-Video lädt seit über 5 s nicht einmal sein Inhaltsverzeichnis? Einmal neu anstoßen
        if (pv.readyState === 0 && pvs.loadAt && Date.now() - pvs.loadAt > 5000) pvReload();
        pvs.lastWant = t;
        const n = nearest(t);
        if (n && better(n[1])) paint(n[0], n[1]);   // sofort das nächstgelegene gemerkte Bild …
        staleCheck();
        prevSeek(t);                                // … und die genaue Stelle nachschärfen
        if (pv.readyState >= 1) startGrid(); else pvs.autoGrid = true;
      }
      // Der Finger liegt still, und die eigene Kopie wird gerade erst fertig: von selbst nachholen
      clearTimeout(pvs.again);
      const again = () => {
        if (vp !== st || !prev.classList.contains('on')) return;
        if (dry || (M() === early) !== wasEarly) { const tx = pvTime.textContent; prevShow(pvs.p, t); pvTime.textContent = tx; } else if (wasEarly) pvs.again = setTimeout(again, 150);
      };
      if (dry || wasEarly) pvs.again = setTimeout(again, 150);
      pvs.p = p; prev.dataset.box = img ? '1' : '';
      prevPlace();
      prev.classList.add('on');
      wrap.classList.add('scrub');   // Knöpfe darüber kurz ausblenden, damit die Vorschau frei steht
    }
    // Form des Kastens: die des gezeigten Bildes. Ist noch keins da, die des Videos, das man gerade sieht – die eigene Kopie
    // kennt ihre Größe beim Laden noch nicht. Kennt sie niemand, gibt es keinen Kasten, nur die Zeit (nie eine geratene Form).
    function sizeOf(v) { return v && v.videoWidth > 0 && v.videoHeight > 0 ? [v.videoWidth, v.videoHeight] : null; }
    function prevForm() {
      const c = prev.classList;
      if (c.contains('img') && !c.contains('live')) return [pvc.width, pvc.height];
      return c.contains('live') && (c.contains('fine') && sizeOf(clip.v) || sizeOf(pk.v) || sizeOf(pv)) || sizeOf(shownPic()) || sizeOf(PIC()) || sizeOf(orig) || sizeOf(pv);
    }
    // Größe und Platz der Vorschau über der Fingerstelle
    function prevPlace() {
      const f = prevForm(), p = pvs.p;
      const img = !!f && (!liveMode() && prev.classList.contains('img') && !prev.classList.contains('noimg') || prev.dataset.box === '1');
      const [vw, vh] = f || [1, 1];
      let w = innerWidth > innerHeight ? 184 : 164, hh = w * vh / vw;
      const maxH = innerWidth > innerHeight ? 110 : 150;
      if (hh > maxH) { hh = maxH; w = hh * vw / vh; }   // Hochkant-Videos nicht zu groß
      pvBox.style.width = Math.round(w) + 'px'; pvBox.style.height = Math.round(hh) + 'px';
      const br = bar.getBoundingClientRect(), wr = wrap.getBoundingClientRect();
      const pw = img ? w : 64;
      prev.classList.toggle('timeonly', !img);   // ohne Bild (auch „Im Bild“): nur die Zeit, kein leerer/alter Kasten
      const x = br.left - wr.left + 7 + p * (br.width - 14);   // Mitte des Punkts
      prev.style.width = Math.round(pw) + 'px';
      prev.style.left = Math.round(clamp(x - pw / 2, 8, wr.width - pw - 8)) + 'px';
      prev.style.bottom = Math.round(wr.bottom - br.top + 6) + 'px';
    }
    function prevHide() {
      // (Diagnose: Spulen ganz ohne Bild mitzählen)
      if (pvs.t1st && !pvs.got && !prev.classList.contains('noimg')) st.prevMiss = (st.prevMiss || 0) + 1;
      pvs.t1st = 0; pvs.got = false;
      prev.classList.remove('on', 'stale'); wrap.classList.remove('scrub');
      peekStop();
      fineHalt(); clearTimeout(fine.rest);
      if (fine.L.length || clip.c) fine.rest = setTimeout(fineDrop, clip.c ? 8000 : 45000);   // (gleich noch einmal ziehen: die Bilder sind noch da)
      lineHold(false);
    }

