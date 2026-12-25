    // ----- Vorschaubild beim Spulen auf der Leiste -----
    // Ein zweites, stummes Video (in der kleinsten verfügbaren Qualität) springt an die Fingerstelle.
    // Schnell durch: 1) jedes Vorschaubild wird gemerkt, 2) ein Raster von ~30 Bildern wird im Hintergrund vorgeholt
    // (Streams gleich beim Öffnen – billig in kleinster Stufe; große Dateien erst beim ersten Berühren der Leiste),
    // 3) beim Ziehen erscheint sofort das nächstgelegene gemerkte Bild, die genaue Stelle wird danach nachgeschärft.
    const pv = document.createElement('video');
    pv.className = 'vpv'; pv.muted = true; pv.preload = 'auto';
    pv.setAttribute('playsinline', ''); pv.setAttribute('webkit-playsinline', ''); pv.disablePictureInPicture = true;
    const pvc = document.createElement('canvas');
    pvc.className = 'vpc'; pvc.width = 192; pvc.height = 108;
    let pvcx = null;
    try { pvcx = pvc.getContext('2d'); } catch (e) {}
    const pvBox = h('div', { class: 'vpbox g' }, pv, pvc);
    const pvTime = h('b', { class: 'g' }, '0:00');   // im Glas des Designs (Glas/Schlicht)
    const prev = h('div', { class: 'vprev', 'aria-hidden': 'true' }, pvBox, pvTime);
    wrap.append(prev);
    const pvs = { key: '', src: '', hls: null, want: -1, lastWant: -1, busy: false, kind: '', grid: [], gridOn: false, autoGrid: false, userDone: false };
    const thumbs = new Map();   // Zeit-Fach -> { c: kleines Bild, t: genaue Zeit }
    let bucket = 0;             // Fachbreite in Sekunden (≈ Länge / 300), einmal pro Video festgelegt
    const bucketFor = () => {
      if (!bucket) { const d = isFinite(M().duration) && M().duration > 0 ? M().duration : pv.duration; if (isFinite(d) && d > 0) bucket = Math.max(0.5, d / 300); }
      return bucket || 1;
    };
    function prevReset() {
      if (pvs.hls) { try { pvs.hls.destroy(); } catch (e) {} }
      // (mitten im Ziehen bleibt die Fingerstelle gemerkt – sonst gälte danach ein Bild vom Filmanfang als das passende)
      pvs.hls = null; pvs.src = ''; pvs.key = ''; pvs.want = -1; if (!prev.classList.contains('on')) pvs.lastWant = -1; pvs.busy = false; pvs.grid = []; pvs.gridOn = false; pvs.userDone = false;
      pvs.reloaded = false; pvs.loadAt = 0;
      clearInterval(pvs.wd); clearTimeout(pvs.settle); pvs.target = -1; pvs.retried = -1;
      // gemerkte Bilder gehören zum Video, nicht zur Quelle der Vorschau – sie bleiben (auch bei anderer Qualität)
      prev.classList.remove('img', 'live');
      try { pv.removeAttribute('src'); pv.load(); } catch (e) {}
    }
    st.cancelDashPreview = (key) => {
      if (key === dashUrlKey(pvs.key) || key === dashUrlKey(pvs.src)) prevReset();
    };
    st.cleanup.push(prevReset);
    st.cleanup.push(() => { thumbs.clear(); bucket = 0; });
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
      if (st.mode !== 'own' && pvs.key && assetOf(pvs.key) !== assetOf(key)) { thumbs.clear(); bucket = 0; }
      prevReset();
      const u = previewSrc(key);
      if (!playbackAllowed(u)) { prev.classList.add('noimg'); return false; }
      pvs.key = key;
      pvs.src = u;
      if (st.hls && typeof Hls !== 'undefined' && hlsFetchLoader()) {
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
          hp.loadLevel = 0;
          hp.startLoad();
        });
        hp.on(Hls.Events.ERROR, (ev, d) => { if (activePreview() && d && d.fatal) unavailable(); });
        hp.loadSource(u);
        hp.attachMedia(pv);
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
    function thumbDims(v) {
      const vw = v.videoWidth || 16, vh = v.videoHeight || 9;
      return [176, Math.max(40, Math.min(320, Math.round(176 * vh / vw)))];
    }
    // aktuelles Bild eines Videos merken (Vorschau-Video oder – kostenlos – das laufende Video selbst)
    function snap(v, when) {
      v = v || pv;
      if (!(v.videoWidth > 0)) return null;
      const tt = when != null ? when : v.currentTime;
      const d = thumbDims(v);
      const c = document.createElement('canvas');
      c.width = d[0]; c.height = d[1];
      try { c.getContext('2d').drawImage(v, 0, 0, d[0], d[1]); } catch (e) { return null; }
      const k = Math.round(tt / bucketFor());
      thumbs.delete(k); thumbs.set(k, { c: c, t: tt });
      // höchstens ~12 MB Bilder (je Bild Breite × Höhe × 4 Byte – Hochkant-Videos haben größere Bilder, also weniger davon)
      const most = Math.max(48, Math.min(180, Math.floor(12e6 / (d[0] * d[1] * 4))));
      while (thumbs.size > most) thumbs.delete(thumbs.keys().next().value);
      prev.dataset.n = String(thumbs.size);   // (für Diagnose/Tests: so viele Bilder gemerkt)
      return c;
    }
    // Beim Anschauen nebenbei Bilder merken (je Fach eins, höchstens jede Sekunde): Gesehenes erscheint beim Spulen sofort
    let mainSnapAt = 0, thumbRevision = -1;
    // Nur bereits dekodierte Bilder des aktiven Controllers. Kein zusätzlicher
    // Abruf und kein Übertrag zwischen zwei Ladeversuchen, auch bei gleicher URL.
    function currentFrames() {
      if (!st.ctl || st.ctl.dead || !ownsMedia() || !playbackAllowed(st.cur)) return false;
      if (thumbRevision !== st.sourceRevision) {
        thumbRevision = st.sourceRevision;
        thumbs.clear(); bucket = 0; mainSnapAt = 0;
        prev.classList.remove('img', 'stale');
        prev.dataset.n = '0';
      }
      return true;
    }
    const mainSnap = () => {
      if (FF_MOBILE || st.mode !== 'own' || vid.readyState < 2 || vid.seeking || prev.classList.contains('on')) return;
      if (st.ctl && !currentFrames()) return;
      const revision = st.sourceRevision;
      const now = Date.now();
      if (now - mainSnapAt < 1000 || thumbs.has(Math.round(vid.currentTime / bucketFor()))) return;
      mainSnapAt = now;
      // erst, wenn der Browser gerade nichts zu tun hat (kein Ruckeln mitten in einer Bewegung)
      if (window.requestIdleCallback) requestIdleCallback(() => { if (vp === st && revision === st.sourceRevision && ownsMedia() && !vid.seeking) snap(vid); }, { timeout: 1500 });
      else snap(vid);
    };
    vid.addEventListener('timeupdate', mainSnap);
    vid.addEventListener('seeked', () => setTimeout(mainSnap, 120));
    // Zeigen, wenn es näher an der Fingerstelle liegt als das bisher gezeigte Bild (oder noch keins da ist)
    function better(t) {
      if (!prev.classList.contains('img') || pvs.shownT == null) return true;
      return Math.abs(t - pvs.lastWant) < Math.abs(pvs.shownT - pvs.lastWant);
    }
    function paint(c, t) {
      if (!pvcx || !c) return;
      pvs.shownT = t;
      if (pvc.width !== c.width || pvc.height !== c.height) { pvc.width = c.width; pvc.height = c.height; }
      try { pvcx.drawImage(c, 0, 0); } catch (e) { return; }
      prev.dataset.t = String(Math.round(t * 10) / 10);
      prev.classList.add('img');
      st.prevWhy = st.mode === 'own' ? 'Bilder' : st.fbGuess && st.fbPrev === st.fbGuess ? 'Bilder aus der MP4 des Beitrags (gespiegelt, Länge passt)' : 'Bilder aus der MP4 (gespiegelt)';
      if (pvs.t1st && !pvs.got) { pvs.got = true; st.prevFirst = Date.now() - pvs.t1st; }   // (Diagnose: wie lange bis zum ersten Bild)
      staleCheck();
    }
    // gezeigtes Bild weit weg von der Fingerstelle (das richtige lädt noch)? → abgedunkelt
    function staleCheck() {
      prev.classList.toggle('stale', pvs.shownT != null && pvs.lastWant >= 0 && pvs.shownT !== pvs.keyT && Math.abs(pvs.shownT - pvs.lastWant) > Math.max(1.5, bucketFor() * 1.5));
    }
    // ----- Vorschaubilder für den eigenen MP4-/WebM-Weg (src/127 Mp4Peek) -----
    // Fingerstelle zuerst; in Pausen das Raster, das dem Finger am nächsten liegt. Nur beim Spulen, danach wird der Decoder
    // wieder frei (Handys haben wenige).
    const pk = { p: null, c: null, v: null, want: -1, busy: false, tm: 0, grid: null, tries: 0 };
    function peekClose() {
      clearTimeout(pk.tm);
      if (pk.p) pk.p.close();
      if (pk.v) pk.v.remove();
      pk.p = pk.c = pk.v = pk.grid = null; pk.want = -1;
    }
    st.cleanup.push(peekClose);
    function peekOf() {
      const c = st.ctl;
      if (FF_MOBILE || !Mp4Peek.can(c)) return null;
      if (pk.c !== c) {
        peekClose();
        pk.v = document.createElement('video');
        pk.v.className = 'vpv'; pk.v.muted = true; pk.v.preload = 'auto'; pk.v.disablePictureInPicture = true;
        pk.v.setAttribute('playsinline', '');
        pvBox.prepend(pk.v);
        pk.c = c; pk.p = new Mp4Peek(c, pk.v);
      }
      return pk.p.dead ? null : pk.p;
    }
    const thumbAt = (t) => thumbs.has(Math.round(t / bucketFor()));
    function peekGrid() {
      let save = false;
      try { save = !!(navigator.connection && navigator.connection.saveData); } catch (e) {}
      const d = M().duration;
      if (save || !isFinite(d) || d <= 0) return null;
      if (!pk.grid) pk.grid = Array.from({ length: 24 }, (_, i) => (i + 0.5) * d / 24);
      pk.grid.sort((a, b) => Math.abs(a - pvs.lastWant) - Math.abs(b - pvs.lastWant));
      while (pk.grid.length) { const k = pk.p.key(pk.grid.shift()); if (k && !thumbAt(k.t)) return k; }
      return null;
    }
    async function peekRun() {
      if (pk.busy) return;
      pk.busy = true;
      try {
        await new Promise((r) => setTimeout(r, 30));   // nur beim Ziehen: ein kurzer Tipp auf die Leiste lädt kein Bild
        while (vp === st && pk.p && !pk.p.dead && pk.c === st.ctl && prev.classList.contains('on')) {
          const p = pk.p, user = pk.want >= 0, k = user ? p.key(pk.want) : peekGrid();
          if (user) pk.want = -1;
          if (!k) { if (user) continue; break; }
          if (user && thumbAt(k.t)) { const n = nearest(k.t); if (n && better(n[1])) paint(n[0], n[1]); continue; }
          const ok = await p.show(k);
          if (!ok && user && pk.want < 0 && pk.p === p && !p.dead && pk.tries++ < 3 && Math.abs(k.t - pvs.lastWant) <= PEEK.far) {   // misslungen, der Finger wartet noch: gleich noch einmal
            pk.want = pvs.lastWant; await new Promise((r) => setTimeout(r, 150)); continue;
          }
          if (!ok || pk.p !== p || vp !== st || !currentFrames()) continue;
          const c = snap(pk.v, k.t);
          if (c && prev.classList.contains('on') && better(k.t)) { paint(c, k.t); prev.classList.remove('noimg', 'timeonly'); prevPlace(); }
        }
      } finally { pk.busy = false; }
    }
    function nearest(t) {
      const k = Math.round(t / bucketFor());
      for (let i = 0; i <= 8; i++) {
        if (thumbs.has(k + i)) { const x = thumbs.get(k + i); return [x.c, x.t]; }
        if (i && thumbs.has(k - i)) { const x = thumbs.get(k - i); return [x.c, x.t]; }
      }
      return null;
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
      if (pvs.autoGrid) startGrid();
      pump();
    });
    pv.addEventListener('seeked', () => { if (pvs.busy) onSeeked(); });
    function onSeeked() {
      pvs.busy = false; clearInterval(pvs.wd);
      if (FF_MOBILE) {
        // Vorschau-Video direkt zeigen (statt eines kopierten Bildes)
        if (prev.classList.contains('on')) { prev.dataset.t = String(Math.round(pv.currentTime * 10) / 10); prev.classList.add('img', 'live'); }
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
      if (liveMode()) return;   // Spulen im Bild: kein Vorschau-Video nötig (spart Daten)
      if (st.mode === 'capture') { if (fbPrevSrc()) { pv.preload = 'metadata'; prevLoad(); } return; }   // Länge gleich prüfen
      if (st.mode !== 'own' || !st.cur || st.ctl) return;   // (eigener MP4-/WebM-Weg: Bilder holt Mp4Peek beim Ziehen)
      if (st.hls) {
        let save = false;
        try { save = !!(navigator.connection && navigator.connection.saveData); } catch (e) {}
        if (save) return;   // Datensparmodus: Raster erst, wenn wirklich gespult wird
        pvs.autoGrid = true; pvs.userDone = true; prevLoad(); if (pv.readyState >= 1) startGrid();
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
    // Während du ziehst, springt das Video selbst an die Stelle – du siehst das echte Bild in voller Größe. Geht überall
    // gleich, auch beim Spiegeln (dann springt das Video der Seite), ohne zweite Kopie des Videos. Sicher: immer nur EIN
    // Sprung auf einmal; zieht der Finger weiter, wird danach nur die neueste Stelle angesprungen.
    // Direktmodus: immer so (ein zweites Video dürfte Kadri dort nicht laden). Mit begrenzter Bedienung springt das Bild nur
    // innerhalb des geladenen Teils mit, außerhalb erscheint nur die Zeit.
    // Gespiegelt (Facebook, Seiten mit eigener MediaSource): Kadri steuert das Video der Seite, eine zweite Datei lädt es nicht
    // (H2). Darum springt auch dort das große Bild mit, und die kleine Vorschau ist eine Kopie davon.
    const liveMode = () => (M() === early ? earlyLive() : st.mode === 'capture' && M() === orig ? true : st.mode === 'direct' ? origFullDrive() || !!loadedRange(orig.currentTime) : CONFIG.seekPreview !== 'thumb');
    const live = { on: false, busy: false, want: -1, t0: 0, tm: 0 };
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
      if (!live.on) { live.on = true; live.t0 = m.currentTime; layerOn(); }
      else if (layer.src !== shownPic()) layerOn();   // mitten im Wischen umgeschaltet (eigene Kopie fertig)
      live.want = t;
      if (!live.busy) livePump();
    }
    function livePump() {
      const m = M();
      if (live.want < 0 || !live.on) { live.busy = false; return; }
      const t = live.want;
      live.want = -1; live.busy = true;
      st.userSeekAt = Date.now();
      const done = () => { m.removeEventListener('seeked', done); clearTimeout(live.tm); live.busy = false; if (live.want >= 0) livePump(); };
      m.addEventListener('seeked', done);
      if (CONFIG.seekPreview === 'thumb') bigSnap(m === vid ? vid : orig, t);
      live.tm = setTimeout(done, 1200);   // keine Meldung (kommt bei Streams vor)? trotzdem weiter
      try { m.currentTime = t; } catch (e) { done(); }
    }
    // Springt das große Bild selbst mit (beim Laden, im Direktmodus), kommt die kleine Vorschau daraus: eine Kopie des
    // Bildes, das gerade erscheint – kein eigener Abruf, und nie eins von einer anderen Stelle.
    function bigSnap(v, t) {
      if (FF_MOBILE || !v.requestVideoFrameCallback || orig.mediaKeys) return;
      let n = 0;
      const cb = (now, md) => {
        if (vp !== st || !prev.classList.contains('on')) return;
        const at = Math.abs(md.mediaTime - t) < 1 ? md.mediaTime : !v.seeking && Math.abs(v.currentTime - t) < 1 ? v.currentTime : -1;
        if (at < 0) { if (++n < 60) v.requestVideoFrameCallback(cb); return; }
        const c = snap(v, at);
        if (c && better(at)) { paint(c, at); prev.classList.remove('noimg', 'timeonly'); prevPlace(); }
      };
      v.requestVideoFrameCallback(cb);
      // Verdecktes Video der Seite: Der Browser meldet Bilder dort nicht zuverlässig. Steht es schon eine Weile an der Stelle,
      // ist es ihr Bild.
      let k = 0;
      const calm = () => {
        if (vp !== st || !prev.classList.contains('on') || Math.abs(pvs.lastWant - t) > 1 || (pvs.shownT != null && prev.classList.contains('img') && Math.abs(pvs.shownT - t) < 1)) return;
        if (v.seeking || v.readyState < 2 || Math.abs(v.currentTime - t) >= 1) { if (++k < 40) setTimeout(calm, 250); return; }
        cb(0, { mediaTime: v.currentTime });
      };
      setTimeout(calm, 400);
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
      const big = liveMode(), wasEarly = M() === early;
      if (big && !wrap.classList.contains('scrubx')) liveTo(t);
      prev.classList.toggle('tonly', !fin);   // Live-Stream mit Zurückspulen: nur die Zeit (eigene Klasse – bleibt nicht hängen)
      const cached = fin && !liveMode() && st.mode === 'own' && !!st.ctl;
      let img = false, dry = false;
      if (fin && big && CONFIG.seekPreview === 'thumb') {   // Bild kommt aus dem großen (bigSnap)
        pvs.lastWant = t; pvs.keyT = null;
        const n = nearest(t);
        if (n && better(n[1])) paint(n[0], n[1]);
        if (pvs.shownT != null && Math.abs(pvs.shownT - t) > 15) prev.classList.remove('img');
        staleCheck();
        img = prev.classList.contains('img');
        prev.classList.toggle('noimg', !img);
      } else if (cached) {
        const n = currentFrames() && nearest(t), peek = peekOf(), key = peek && peek.key(t);
        pvs.lastWant = t; pvs.keyT = key ? key.t : null;
        if (key) {   // sofort das nächstgelegene gemerkte Bild (abgedunkelt), dann das richtige
          if (n && better(n[1])) paint(n[0], n[1]);
          staleCheck();
          clearTimeout(pk.tm); pk.want = t; pk.tries = 0; prev.classList.add('on'); peekRun();
        } else {
        // Für noch nicht gesehene Stellen nur Zeit. Ungenaue Bilder wie
        // bei der HLS-Vorschau abdunkeln, weit entfernte nie zeigen.
        prev.classList.remove('img', 'live', 'stale');
        if (n && Math.abs(n[1] - t) <= 5) paint(n[0], n[1]);
        }
        img = prev.classList.contains('img'); dry = !key;
        prev.classList.toggle('noimg', !img);
      } else if (fin && !big && prevLoad() && !prev.classList.contains('noimg')) {
        img = true;
        if (!pvs.t1st) { pvs.t1st = Date.now(); pvs.got = false; }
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
    // Größe und Platz der Vorschau über der Fingerstelle
    function prevPlace() {
      const p = pvs.p, img = !(liveMode() && CONFIG.seekPreview !== 'thumb') && prev.classList.contains('img') && !prev.classList.contains('noimg') || prev.dataset.box === '1';
      const vw = PIC().videoWidth || 16, vh = PIC().videoHeight || 9;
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
      if (pk.p) { pk.want = -1; pk.p.stop(); clearTimeout(pk.tm); pk.tm = setTimeout(peekClose, 8000); }
      prev.classList.remove('on', 'stale'); wrap.classList.remove('scrub');
    }

