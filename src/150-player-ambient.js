    // ----- Bis in die Kamera-Aussparung zeichnen -----
    // Ohne "viewport-fit=cover" lässt Android im Vollbild oben den Streifen der Statusleiste/Kamera frei – dann sitzt
    // das Video (mittig in der restlichen Fläche) auf dem ganzen Bildschirm sichtbar zu tief. Solange der Player offen
    // ist, erlauben wir der Seite das Zeichnen bis an den Rand; Knöpfe weichen über safe-area weiterhin aus.
    (function edgeToEdge() {
      try {
        // Nur eine vorhandene Angabe ergänzen. Fehlt sie (Seiten fürs große Bild), NICHT neu anlegen: Das änderte die
        // Breite der ganzen Seite – auf großen Seiten mehrere hundert Millisekunden Neuaufbau beim Öffnen und Schließen.
        const m = document.querySelector('meta[name="viewport"]');
        const before = m ? m.getAttribute('content') : null;
        if (!m || before === null) return;
        if (!/viewport-fit\s*=\s*cover/i.test(before)) m.setAttribute('content', before.replace(/,?\s*viewport-fit\s*=\s*\w+/i, '') + ', viewport-fit=cover');
        st.cleanup.push(() => { try { m.setAttribute('content', before); } catch (e) {} });
      } catch (e) {}
    })();

    // ----- Ambient-Modus -----
    // Ein winziges Abbild des aktuellen Bildes (32 Pixel breit) hinter dem Video. Weichzeichnen, Farbe und der weiche
    // Rand werden IM Mini-Bild gerechnet (32 Pixel – kostet nichts); der Bildschirm vergrößert es nur. Früher machte das
    // ein CSS-Weichzeichner über den ganzen Bildschirm – der kostet auf Handys flüssige Bilder.
    // 2–3 Mal pro Sekunde ein neues Bild, sanft überblendet (in einem zweiten Mini-Bild gesammelt).
    let actx = null, accC = null, accX = null;
    try {
      actx = ambPic.getContext('2d');
      accC = document.createElement('canvas'); accC.width = ambPic.width; accC.height = ambPic.height;
      accX = accC.getContext('2d', { alpha: false });
      if (!accX) actx = null;
    } catch (e) { actx = null; }
    // weicher, ovaler Rand (wie eine CSS-Maske): Ellipse 62 % × 58 %, voll bis 38 %, 45 % bei 66 %, weg bei 92 %
    function ambMask(w, h) {
      actx.globalCompositeOperation = 'destination-in';
      actx.filter = 'none';
      actx.setTransform(w * 0.62, 0, 0, h * 0.58, w / 2, h / 2);
      const g = actx.createRadialGradient(0, 0, 0, 0, 0, 1);
      g.addColorStop(0.38, 'rgba(0,0,0,1)'); g.addColorStop(0.66, 'rgba(0,0,0,.45)'); g.addColorStop(0.92, 'rgba(0,0,0,0)');
      actx.fillStyle = g;
      actx.fillRect(-2, -2, 4, 4);
      actx.setTransform(1, 0, 0, 1, 0, 0);
      actx.globalCompositeOperation = 'source-over';
    }
    // Firefox-Handy, gespiegelt: derselbe Bildstrom in einem zweiten, weichgezeichneten Video (kein Kopieren, kein zweites Laden).
    // Den eigenen Player greift Kadri dafür NICHT mehr ab (captureStream): Firefox muss dann jedes Bild in voller Größe ein zweites
    // Mal durch die Grafik schicken und groß weichzeichnen – bei 1440p riss die Wiedergabe auf dem Handy im Sekundentakt ab. Dort gibt es
    // stattdessen das Mini-Bild wie überall, einmal je Sekunde, bei großen Bildern (über 1080p) gar keins.
    let ambTag = '', ambAt = 0;
    function ambFeed(force) {
      const s = ambOn && vp === st && st.mode === 'capture' ? vid.srcObject : null;
      if (!s) { if (amb.srcObject) amb.srcObject = null; ambTag = ''; return; }
      const tag = String(st.mirrorFix || 0);
      // neue Quelle/Spuren: Firefox zeigt neue Spuren eines Stroms erst nach erneutem Zuweisen
      if (amb.srcObject !== s || force || tag !== ambTag) { ambTag = tag; amb.srcObject = null; amb.srcObject = s; }
      if (amb.paused) amb.play().catch(() => {});
    }
    let ambOn = CONFIG.ambient !== false;
    try { const sv = localStorage.getItem('evp-ambient'); if (sv === '0') ambOn = false; else if (sv === '1') ambOn = true; } catch (e) {}
    function ambDraw(first) {
      if (FF_MOBILE) {
        ambFeed(first);
        if (st.mode !== 'own' || bigPic(vid)) { if (actx) actx.clearRect(0, 0, ambPic.width, ambPic.height); return; }
        const now = performance.now();
        if (!st.posterCv && (vid.readyState < 2 || vid.seeking || !first && now - ambAt < 1000 || ffPicHow(vid) !== '2d')) return;
        ambAt = now;
      }
      if (!actx || !ambOn || vp !== st || st.mode === 'direct') return;   // (Direktmodus: das Original liegt darunter)
      // Bild nehmen, das gerade zu sehen ist: beim nahtlosen Start das laufende Bild der Seite, sonst das Sofortbild –
      // bis die eigene Kopie da ist (so ist das Licht gleich beim Öffnen da, nicht erst eine Weile später)
      const br = st.bridge && st.bridge.el;
      const src = br && br.readyState >= 2 && br.videoWidth ? br : vid.readyState >= 2 && vid.videoWidth && !(FF_MOBILE && st.posterCv) ? vid :
        st.posterCv ? st.posterCv : !FF_MOBILE && orig.readyState >= 2 && orig.videoWidth ? orig : null;
      if (!src) return;
      const vw = src.videoWidth || src.width, vh = src.videoHeight || src.height;
      if (!vw || !vh) return;
      const ch = Math.max(8, Math.min(48, Math.round(32 * vh / vw)));
      if (ambPic.height !== ch) { ambPic.height = ch; accC.height = ch; first = true; }
      const w = ambPic.width, h = ambPic.height;
      try {
        accX.globalAlpha = first ? 1 : 0.5;   // sanft überblenden statt flackern
        accX.drawImage(src, 0, 0, w, h);
        actx.clearRect(0, 0, w, h);
        actx.filter = 'blur(3px) saturate(1.45) brightness(.7)';   // entspricht blur(48px) auf voller Größe
        actx.drawImage(accC, 0, 0);
        ambMask(w, h);
      } catch (e) {}
    }
    function setAmbient(on, save) {
      ambOn = on;
      wrap.classList.toggle('amb', on);
      if (on) ambDraw(true);
      if (save) { setSetting('ambient', on); try { localStorage.removeItem('evp-ambient'); } catch (e) {} }   // gilt für alle Seiten
    }
    const ambTimer = setInterval(() => { if (!document.hidden && !M().paused) ambDraw(false); }, 400);
    vid.addEventListener('loadeddata', () => ambDraw(true));
    // gleich beim Öffnen (Sofortbild/Bild der Seite) – nicht erst nach dem ersten Takt
    [0, 120, 300].forEach((ms) => setTimeout(() => ambDraw(ms === 0), ms));
    vid.addEventListener('seeked', () => ambDraw(true));
    st.cleanup.push(() => {
      clearInterval(ambTimer);
      if (FF_MOBILE) amb.srcObject = null;
    });
    setAmbient(ambOn, false);
    // Fortschrittslinie ganz unten: an/aus aus dem Format-Menü (gemerkt), Standard an
    try { if (localStorage.getItem('evp-line') === '0' || CONFIG.progressLine === false && localStorage.getItem('evp-line') !== '1') wrap.classList.add('nomini'); } catch (e) {}

