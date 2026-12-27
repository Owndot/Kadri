  // ---------- Firefox: das angehaltene Video der Seite lädt nicht nebenher weiter ----------
  // Chromium hört bei einem angehaltenen Video nach ein paar Sekunden Vorrat auf zu laden. Firefox lädt weiter, solange die Leitung nicht
  // deutlich schneller ist als der Film: Bei großen Dateien (1440p, 4K) nahm das verdeckte Original der Seite Kadris eigener Wiedergabe
  // so auf Dauer die halbe Leitung weg (und auf dem Handy einen Dekodierer). Darum wird es geparkt, solange Kadris eigener
  // Dateiplayer (src/127) läuft: Das Element behält Adresse, Ton, Stelle und Platz, gibt aber Verbindung und Dekodierer frei
  // („srcObject = null“ startet die Quellenwahl neu, „preload = none“ hält sie vor dem ersten Abruf an). Zurück geht es an der Stelle, an der du
  // im Player warst, mit einem gewöhnlichen Laden derselben Adresse durch das Element selbst.
  //  - Nur eine nachgewiesene Einzeldatei (src/260 origProvenFile, H2): dieselbe Bedingung, unter der Kadri das Element der Seite
  //    springen lassen darf. Nie blob:, nie srcObject, nie Streams, nie geschützte Videos.
  //  - Die Meldungen, die das Parken selbst auslöst, erreichen weder die Seite noch Kadris eigene Zuhörer: Für beide ist es
  //    dasselbe, angehaltene Video. Geschluckt wird jede Art höchstens einmal. Ändert die Seite die Quelle, gilt sofort wieder
  //    alles wie ohne Parken (ihre Meldungen kommen an, der Player schließt wie bisher).
  //  - Startet die Seite es mehrfach von selbst, gibt Kadri das Parken für dieses Video auf.
  const parked = new Map();   // Element → Zustand (höchstens eines je offenem Player)
  const PARK_EAT = ['abort', 'emptied', 'timeupdate', 'loadstart', 'suspend', 'durationchange', 'ratechange', 'resize'];
  const BACK_EAT = ['loadstart', 'durationchange', 'loadedmetadata', 'loadeddata', 'suspend', 'ratechange', 'resize'];
  const parkSame = (p) => { const o = p.o; return o.getAttribute('src') === p.attr && !o.srcObject && o.currentSrc === p.src && o.isConnected; };
  function parkGate(e) {
    if (!parked.size) return;
    const p = parked.get(e.target);
    if (!p || p.done) return;
    if (!parkSame(p)) { parkEnd(p); return; }   // die Seite hat etwas anderes geladen: ihre Meldung, ihre Einstellungen
    if (e.type === 'error') { parkEnd(p); return; }
    if (e.type === 'play' && !p.back) { if (++p.plays > 3) parkBack(p.o); else setTimeout(() => { if (parked.get(p.o) === p && !p.back && p.o.paused && parkSame(p)) parkNow(p); }, 0); return; }
    if (!p.eat.delete(e.type)) return;
    e.stopImmediatePropagation();
    if (!p.back && e.type === 'suspend') p.eat.clear();   // das Parken ist fertig: alles Weitere kommt von der Seite
    if (p.back && e.type === 'loadeddata') setTimeout(() => { if (parked.get(p.o) === p && p.back) parkEnd(p); }, 0);
  }
  const PARK_EVENTS = Array.from(new Set(PARK_EAT.concat(BACK_EAT, ['play', 'error'])));
  if (GECKO) { if (typeof KADRI_MEDIA_GATE !== 'undefined') KADRI_MEDIA_GATE.on = parkGate; else PARK_EVENTS.forEach((t) => window.addEventListener(t, parkGate, true)); }   // (firefox/prelude.js: vor den Skripten der Seite)
  // Ohne geladene Daten hat ein Video keine eigene Form: „height: auto“ fiele auf ein Ersatzmaß zurück und die Seite verrutschte. Nur wenn das
  // wirklich passiert, hält Kadri die Form fest – als Seitenverhältnis (geht beim Drehen mit), sonst als Maß.
  function parkBox(p, w, h) {
    const o = p.o, off = () => Math.abs(o.offsetWidth - w) > 1 || Math.abs(o.offsetHeight - h) > 1;
    const put = (k, v) => { if (!p.css[k]) p.css[k] = [o.style.getPropertyValue(k), o.style.getPropertyPriority(k), v]; o.style.setProperty(k, v, 'important'); };
    if (!(w > 0) || !(h > 0) || !off()) return;
    if (p.shape) put('aspect-ratio', p.shape);
    if (off()) { put('width', w + 'px'); put('height', h + 'px'); }
  }
  function parkNow(p) {
    const o = p.o, w = o.offsetWidth, h = o.offsetHeight;
    p.eat = new Set(PARK_EAT); p.back = false;
    o.autoplay = false;
    o.preload = 'none';
    o.srcObject = null;
    try { o.currentTime = p.at; } catch (e) {}   // (ohne geladene Daten: die Stelle, an der es weitergeht)
    try { parkBox(p, w, h); } catch (e) {}
  }
  // Länge der Datei am Element, auch während es geparkt ist
  function origLen(o) { const p = parked.get(o); return p && o.readyState < 1 && parkSame(p) ? p.len : o.duration; }
  // Hat das geparkte Element diese Datei vorher schon gezeigt? (gilt weiter als „spielt nachweislich genau diese Adresse“)
  function origSeen(o) { const p = parked.get(o); return !!p && p.seen && parkSame(p); }
  function origParked(o) { const p = parked.get(o); return !!p && !p.back; }
  // Noch dieselbe nachgewiesene Datei wie beim Parken, und reicht sie bis t?
  function origBackOk(o) { const p = parked.get(o); return !!p && parkSame(p) && mediaTypeOf(p.src) === 'file'; }
  function origBackReach(o, t) { const p = parked.get(o); return !!p && parkSame(p) && p.reach.some((r) => t >= r[0] - 0.05 && t <= r[1] + 0.05); }
  function origPark(o) {
    if (!GECKO || typeof o.getAttribute !== 'function') return false;
    const old = parked.get(o);
    if (old) {   // gerade erst zurückgegeben und noch nicht wieder geladen
      if (!old.back || o.readyState >= 1 || !parkSame(old) || !o.paused || old.plays > 3) return false;
      clearTimeout(old.tm); parkNow(old);
      return true;
    }
    if (!o.paused || o.ended || o.error || o.mediaKeys || !/^https?:/i.test(o.currentSrc || '') || !origProvenFile(o)) return false;
    const reach = [];
    try { for (let i = 0; i < o.seekable.length; i++) reach.push([o.seekable.start(i), o.seekable.end(i)]); } catch (e) {}
    const p = { o: o, attr: o.getAttribute('src'), src: o.currentSrc, len: o.duration, at: o.currentTime, reach: reach, seen: o.readyState >= 2 && o.videoWidth > 0, rate: o.playbackRate, css: {}, shape: o.videoWidth > 0 && o.videoHeight > 0 ? o.videoWidth + ' / ' + o.videoHeight : '', bare: !o.hasAttribute('style'), plays: 0, tm: 0, done: false, back: false, eat: null, root: null,
      preload: o.getAttribute('preload'), auto: o.hasAttribute('autoplay') };
    // Medienereignisse verlassen einen Shadow-Bereich nicht: dort an seiner Wurzel abfangen (nach Zuhörern der Seite an derselben Wurzel,
    // vor denen am Video selbst)
    const root = o.getRootNode();
    if (root !== document && root.addEventListener) { p.root = root; PARK_EVENTS.forEach((t) => root.addEventListener(t, parkGate, true)); }
    parked.set(o, p);
    parkNow(p);
    return true;
  }
  // Zurück an die Seite: wieder laden, an der eingestellten Stelle (o.currentTime vorher setzen)
  function parkBack(o) {
    const p = parked.get(o);
    if (!p || p.back) return false;
    if (!parkSame(p)) { parkEnd(p); return false; }
    p.back = true; p.eat = new Set(BACK_EAT);
    if (o.playbackRate !== p.rate) o.playbackRate = p.rate;
    if (o.readyState >= 1) { parkEnd(p); return true; }
    o.preload = 'auto';
    p.tm = setTimeout(() => parkEnd(p), 20000);
    return true;
  }
  // Einstellungen der Seite wiederherstellen, sofern sie sie nicht selbst geändert hat
  function parkEnd(p) {
    if (p.done) return;
    p.done = true;
    clearTimeout(p.tm);
    if (parked.get(p.o) === p) parked.delete(p.o);
    if (p.root) PARK_EVENTS.forEach((t) => p.root.removeEventListener(t, parkGate, true));
    const o = p.o, same = parkSame(p);
    try {
      Object.keys(p.css).forEach((k) => { const c = p.css[k]; if (o.style.getPropertyPriority(k) !== 'important') return; if (c[0]) o.style.setProperty(k, c[0], c[1]); else o.style.removeProperty(k); });
      if (p.bare && o.getAttribute('style') === '') o.removeAttribute('style');
      if (o.getAttribute('preload') === (p.back ? 'auto' : 'none')) { if (p.preload === null) o.removeAttribute('preload'); else o.setAttribute('preload', p.preload); }
      if (p.auto && !o.hasAttribute('autoplay')) { if (same && o.paused) o.pause(); o.setAttribute('autoplay', ''); }   // (pause: nur deshalb jetzt nicht von selbst starten)
    } catch (e) {}
  }
  // Das Element hat wieder Daten (oder es kommt nichts mehr): dann weiter mit f
  function origWhenBack(o, f) {
    parkBack(o);
    const t0 = Date.now(), look = () => { if (!parked.has(o) || o.readyState >= 1 || o.error || Date.now() - t0 > 15000) f(); else setTimeout(look, 60); };
    setTimeout(look, 0);
  }
