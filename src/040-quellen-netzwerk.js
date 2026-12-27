  const DOWNLOAD_ONLY = onSite(CONFIG.downloadOnlySites);
  const SHOW_DOWNLOAD = DOWNLOAD_ONLY || CONFIG.downloadEverywhere || onSite(CONFIG.ytdlpSites);
  // Auch Öffnen und erneutes Schließen desselben Videos entwertet alte Ausgabe- und Suchaufträge.
  let playerGeneration = 0;
  let vp = null;   // Zustand des eingebauten Players (muss vor dem ersten Prüfdurchlauf existieren)
  // ----- Kadri: Spiegeln + Bild-in-Bild -----
  // Facebook hält sein Video an, sobald die Seite verdeckt ist – beim Spiegeln stünde dann auch das kleine Fenster.
  // In Kadri läuft ein Skript IN der Seite (page.js): Solange gespiegelt wird, verbirgt es „verdeckt“ vor der Seite
  // („Schild“). Dabei hält es die Meldung an, bevor irgendwer sie bekommt – auch dieses Skript. Darum reicht es sie
  // als VIS_EV weiter, und die eigenen Zuhörer hören auf beides.
  const VIS_EV = 'kadri-vis';
  function onVisChange(f, cap) { document.addEventListener('visibilitychange', f, cap); if (IS_KADRI) document.addEventListener(VIS_EV, f, cap); }
  function offVisChange(f, cap) { document.removeEventListener('visibilitychange', f, cap); if (IS_KADRI) document.removeEventListener(VIS_EV, f, cap); }
  // Läuft page.js in dieser Seite (Chrome/Vivaldi)? Kurz nachfragen – page.js antwortet sofort. (Kein Merkmal an der
  // Seite, an dem Webseiten Kadri erkennen könnten.) Einmal „ja“ gilt für immer.
  let kadriPageOk = false;
  const kadriPage = () => {
    if (!IS_KADRI) return false;
    if (kadriPageOk) return true;
    try {
      let ok = false;
      const f = () => { ok = true; };
      document.addEventListener('kadri-pong', f);
      document.dispatchEvent(new Event('kadri-ping'));
      document.removeEventListener('kadri-pong', f);
      kadriPageOk = ok;
      return ok;
    } catch (e) { return false; }
  };
  function kadriShield(on) {
    if (!kadriPage()) return;
    try { document.dispatchEvent(new CustomEvent('kadri-ctl', { detail: JSON.stringify({ shield: !!on }) })); } catch (e) {}
  }

  const MEDIA_RE =/\.(m3u8|mpd|mp4|webm|mkv|mov|m4v)(\?|#|$)/i;
  const PLAYLIST_RE = /\.(m3u8|mpd)(\?|#|$)/i;
  const SEGMENT_RE = /(seg|chunk|frag|init)[-_]?\d*\.(mp4|m4s|ts)(\?|$)|[?&](bytestart|byteend|range)=/i;
  // Haupt-Playlist (alle Qualitätsstufen) vor Unter-Playlists (eine Stufe) einordnen:
  // 1. "master" im Namen, 2. "manifest"/"playlist", 3. weniger tief verschachtelt (Haupt-Playlist liegt meist eine Ebene höher)
  function rankPlaylists(list) {
    const score = (u) => {
      let path = u;
      try { path = new URL(u).pathname; } catch (e) {}
      const name = path.split('/').pop() || '';
      const s1 = /master/i.test(name) ? 0 : /(manifest|playlist)/i.test(name) ? 1 : 2;
      return [s1, path.split('/').length];
    };
    return list.map((u, i) => ({ u: u, i: i, s: score(u) }))
      .sort((a, b) => a.s[0] - b.s[0] || a.s[1] - b.s[1] || a.i - b.i)
      .map((x) => x.u);
  }
  const SPLIT_CDN_RE = /(^|\.)(fbcdn\.net|cdninstagram\.com)$/i; // dort sind Netzwerk-Videos nur Bild- ODER Tonspur
  const NS = 'http://www.w3.org/2000/svg';
  const META = /(^|\.)(facebook\.com|instagram\.com|threads\.net|threads\.com|messenger\.com)$/i.test(location.hostname);
  const FB_MIRROR = /(^|\.)facebook\.com$/i.test(location.hostname) && CONFIG.fbMirror !== false;
  // Kadri: auf Facebook zuerst der EIGENE Player mit der fertigen MP4 – aber nur, wenn sicher ist, dass sie zum
  // laufenden Video gehört (gleiche Video-ID wie die gerade geladenen Stücke); sonst spiegeln
  const FB_TRY_OWN = FB_MIRROR && IS_KADRI;
  // Firefox spiegelt mit mozCaptureStream – dabei wandert der Ton in die Spiegelung (siehe Player: VOL)
  const FF_CAP = !HTMLMediaElement.prototype.captureStream && !!HTMLMediaElement.prototype.mozCaptureStream;
  const GECKO = /\bGecko\/\d/.test(navigator.userAgent) && !/like Gecko/.test(navigator.userAgent);   // Firefox
  // Die Firefox-Fassung von Kadri liest Mediendaten wie die Chrome-Fassung (firefox/prelude.js): eigener Player und eigene
  // Bedienung am Original auch dort. Im Userscript bleibt es in Firefox beim Spiegeln.
  const GECKO_OWN = GECKO && IS_KADRI && typeof KADRI_HOOKS !== 'undefined' && !!KADRI_HOOKS && typeof KADRI_HOOKS.pageFetch === 'function';
  // Firefox auf dem Handy: Android liefert Videobilder direkt an die Grafik – auf eine Zeichenfläche kopiert kommen sie
  // meist leer an (Mozilla-Bugs 1479947, 1526207). Ambient-Licht und Spul-Vorschau zeigen dort deshalb Videos selbst statt Kopien.
  // Ob es bei einem Video doch geht, prüft src/061 (ffPicHow) – erst dann gibt es Standbild, Gesehenes und den DASH-Bildvergleich.
  // (Auch bei "Desktop-Seite", daher zusätzlich Touch; "evp-ffmobile" = 1 erzwingt es zum Testen.)
  const FF_MOBILE = GECKO && (/Android|Mobile/.test(navigator.userAgent) || navigator.maxTouchPoints > 0 ||
    (() => { try { return localStorage.getItem('evp-ffmobile') === '1'; } catch (e) { return false; } })());

  // Icons (Material Icons, Apache 2.0)
  const I = {
    play: 'M10 16.5l6-4.5-6-4.5v9zM12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8z',
    open: 'M19 19H5V5h7V3H5c-1.11 0-2 .9-2 2v14c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2v-7h-2v7zM14 3v2h3.59l-9.83 9.83 1.41 1.41L19 6.41V10h2V3h-7z',
    apps: 'M4 8h4V4H4v4zm6 12h4v-4h-4v4zm-6 0h4v-4H4v4zm0-6h4v-4H4v4zm6 0h4v-4h-4v4zm6-10v4h4V4h-4zm-6 4h4V4h-4v4zm6 6h4v-4h-4v4zm0 6h4v-4h-4v4z',
    pip: 'M19 11h-8v6h8v-6zm4 8V4.98C23 3.88 22.1 3 21 3H3c-1.1 0-2 .88-2 1.98V19c0 1.1.9 2 2 2h18c1.1 0 2-.9 2-2zm-2 .02H3V4.97h18v14.05z',
    link: 'M3.9 12c0-1.71 1.39-3.1 3.1-3.1h4V7H7c-2.76 0-5 2.24-5 5s2.24 5 5 5h4v-1.9H7c-1.71 0-3.1-1.39-3.1-3.1zM8 13h8v-2H8v2zm9-6h-4v1.9h4c1.71 0 3.1 1.39 3.1 3.1s-1.39 3.1-3.1 3.1h-4V17h4c2.76 0 5-2.24 5-5s-2.24-5-5-5z',
    download: 'M19 9h-4V3H9v6H5l7 7 7-7zM5 18v2h14v-2H5z',
    player: 'M20 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 14H4V6h16v12zM10 8.5v7l5.5-3.5L10 8.5z',
    share: 'M18 16.08c-.76 0-1.44.3-1.96.77L8.91 12.7c.05-.23.09-.46.09-.7s-.04-.47-.09-.7l7.05-4.11c.54.5 1.25.81 2.04.81 1.66 0 3-1.34 3-3s-1.34-3-3-3-3 1.34-3 3c0 .24.04.47.09.7L8.04 9.81C7.5 9.31 6.79 9 6 9c-1.66 0-3 1.34-3 3s1.34 3 3 3c.79 0 1.5-.31 2.04-.81l7.12 4.16c-.05.21-.08.43-.08.65 0 1.61 1.31 2.92 2.92 2.92s2.92-1.31 2.92-2.92-1.31-2.92-2.92-2.92z',
    more: 'M12 8c1.1 0 2-.9 2-2s-.9-2-2-2-2 .9-2 2 .9 2 2 2zm0 2c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm0 6c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2z',
    sd: 'M19 3H5c-1.11 0-2 .9-2 2v14c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-8 7.5H8.5V10h-2v1h2.5c.55 0 1 .45 1 1v2c0 .55-.45 1-1 1H6v-1.5h2.5v-1H6c-.55 0-1-.45-1-1V9.5c0-.55.45-1 1-1h3.5c.55 0 1 .45 1 1v1zm7 3.5c0 .55-.45 1-1 1h-4.5V8.5H17c.55 0 1 .45 1 1V14zm-4-4h2.5v3.5H14V10z',
    bug: 'M20 8h-2.81c-.45-.78-1.07-1.45-1.82-1.96L17 4.41 15.59 3l-2.17 2.17C12.96 5.06 12.49 5 12 5s-.96.06-1.41.17L8.41 3 7 4.41l1.62 1.63C7.88 6.55 7.26 7.22 6.81 8H4v2h2.09c-.05.33-.09.66-.09 1v1H4v2h2v1c0 .34.04.67.09 1H4v2h2.81c1.04 1.79 2.97 3 5.19 3s4.15-1.21 5.19-3H20v-2h-2.09c.05-.33.09-.66.09-1v-1h2v-2h-2v-1c0-.34-.04-.67-.09-1H20V8zm-6 8h-4v-2h4v2zm0-4h-4v-2h4v2z',
  };

  // ---------- Hilfen ----------
  function unesc(s) {
    return s.replace(/\\\//g, '/').replace(/\\u0025/gi, '%').replace(/\\u0026/gi, '&').replace(/\\u003d/gi, '=').replace(/&amp;/g, '&');
  }
  function hostOf(u) { try { return new URL(u).hostname; } catch (e) { return ''; } }

  // Facebook/Instagram schreiben in den Parameter "efg" (Base64-JSON), wie die Datei kodiert ist:
  // "progressive" = komplettes Video mit Ton, "dash…" = nur Bild- ODER nur Tonspur.
  function efgInfo(u) {
    try {
      const e = new URL(u).searchParams.get('efg');
      if (!e) return '';
      let s = e.replace(/-/g, '+').replace(/_/g, '/');
      while (s.length % 4) s += '=';
      return atob(s);
    } catch (err) { return ''; }
  }
  function encTag(u) {
    const m = efgInfo(u).match(/"vencode_tag"\s*:\s*"([^"]+)"/);
    return m ? m[1] : '';
  }
  function isSplitTrack(u) {
    if (!u || !SPLIT_CDN_RE.test(hostOf(u))) return false;
    if (SEGMENT_RE.test(u)) return true;
    const info = efgInfo(u).toLowerCase();
    if (!info || info.indexOf('progressive') >= 0) return false;
    return /dash|audio|video_only/.test(info);
  }
  const fullUrl = (x) => typeof x === 'string' && x.startsWith('http') && !isSplitTrack(x);

  // ---------- 1) Netzwerk-Quellen (HLS/DASH/MP4) ----------
  // Herkunft am Request, nicht am URL-Text: die Seite darf dieselbe Liste selbst laden.
  // Nur die Kandidatensuche auslassen. Typ-, DASH- und Rollenbelege gelten weiterhin.
  const ownHlsRequests = new WeakSet();
  // Seitenlisten getrennt vom rollenbasierten Index (dort absichtlich ohne Query).
  // Diese Kanten sind nur für die Zuordnung, niemals ein Sitzungs- oder Typbeleg.
  const PAGE_LISTS = 40, PAGE_LIST_ENTRIES = 20000, PAGE_LIST_CHARS = 4e6, PAGE_LISTS_CHARS = 8e6;
  const pageLists = new Map(), bufferedHls = new WeakMap();
  let pageListsLost = false, pageDash = false;   // verdrängte Liste bzw. MPD: keine eindeutige Familie mehr
  document.addEventListener('kadri-buffer', (e) => {
    const v = e.composedPath()[0];   // auch im Schattenbaum das Video selbst
    if (!v || v.tagName !== 'VIDEO' || typeof e.detail !== 'string' || e.detail.length > 16384) return;
    try {
      const row = JSON.parse(e.detail);
      if (!Array.isArray(row) || row.length !== 3 || !row.every(x => typeof x === 'string')) return;
      const [blob, root, part] = row;
      if (!blob.startsWith('blob:') || blob !== v.currentSrc || blob !== v.src ||
          !mediaUrlOk(root) || !mediaUrlOk(part)) return;
      const old = bufferedHls.get(v), key = mediaEvidenceKey(root);
      if (old && old.blob === blob && old.root !== key) { old.conflict = true; return; }
      if (old && old.blob === blob && (old.conflict || old.confirmed)) return;
      bufferedHls.set(v, { blob, root: key, part: mediaEvidenceKey(part) });
    } catch (err) {}
  }, true);
  document.addEventListener('emptied', e => bufferedHls.delete(e.target), true);
  let sources = [];               // [{u, t}]
  let navAt = 0;
  let bodiesRead = 0;
  const isMedia = (u) => typeof u === 'string' && MEDIA_RE.test(u) && !SEGMENT_RE.test(u);

  // Facebook/Instagram: Welches Video lädt der Web-Player gerade wirklich?
  // Die nachgeladenen Bild-/Tonstücke tragen die Video-ID in ihrer Adresse.
  const assetHits = new Map();   // Video-ID -> [Zeitpunkte]
  function assetOf(u) {
    try {
      const j = JSON.parse(efgInfo(u) || '{}') || {};
      const a = String(j.xpv_asset_id || j.asset_id || j.video_id || '');
      return a && a !== 'null' && a !== 'undefined' ? a : '';
    } catch (e) { return ''; }
  }
  // Jede Stück-Adresse nur einmal zählen: Sie wird beim Anfragen UND beim Fertigladen gemeldet.
  // Die zweite Meldung setzt nur den Zeitpunkt auf "angekommen" (wichtig für die Puffer-Zuordnung).
  const splitSeen = new Map();   // Adresse -> Zeitpunkt
  // arrived = echte Ankunftszeit (aus der Ladezeiten-Messung), sonst "jetzt"
  function noteSplit(u, arrived) {
    const a = assetOf(u);
    if (!a) return;
    const now = arrived > 0 && arrived <= Date.now() + 50 ? arrived : Date.now();
    let arr = assetHits.get(a);
    if (splitSeen.has(u)) {
      if (arr && arrived > 0) {
        const i = arr.lastIndexOf(splitSeen.get(u)); if (i >= 0) arr[i] = now;
        arr.lastT = Math.max(arr.lastT || 0, now);
        splitSeen.set(u, now);
      }
      return;
    }
    splitSeen.set(u, now);
    if (splitSeen.size > 4000) splitSeen.delete(splitSeen.keys().next().value);
    if (!arr) { arr = []; arr.total = 0; arr.first = now; assetHits.set(a, arr); }
    arr.push(now);
    arr.lastT = Math.max(arr.lastT || 0, now);
    arr.total++;
    if (arr.length > 60) arr.shift();
    if (assetHits.size > 200) assetHits.delete(assetHits.keys().next().value);
  }
  // ---------- Laufzeitbeleg: lädt ein Videoelement der Seite genau eine Datei? ----------
  // Der Browser meldet jeden Abruf eines Videoelements mit Auslöser 'video' und eigener Adresse (Resource Timing). Natives
  // HLS lädt Unterlisten und Stücke unter anderen Adressen als die am Element; eine einzelne Datei nur unter ihrer eigenen
  // (Teilbereiche derselben Adresse). Jede andere, keinem Videoelement zuzuordnende Adresse ist deshalb ein Veto. Der
  // Beobachter läuft ab Dokumentstart; begrenzt auf 256 Adressen, Überlauf = kein Beleg mehr in diesem Dokument.
  // Kein Veto sind Abrufe, die nachweislich nichts mit dem Inhalt dieses Elements zu tun haben: Startbilder (der Browser
  // meldet auch das poster-Bild mit Auslöser 'video'), Quellen anderer Videoelemente (auch in offenen Shadow-Bereichen),
  // Tonelemente – und alles, was zuletzt vor dem ersten Laden dieser Quelle begann (Unterlisten folgen immer erst danach).
  //  Weiterleitung: Der Browser meldet den ersten Abruf unter der Adresse am Element, alle weiteren Teilbereiche derselben
  //  Datei aber unter dem Ziel der Weiterleitung. Auch das ist kein Veto, wenn es belegt ist (elemRedirected).
  const elemUrls = new Map(), elemSrcs = new Map(), elemPics = new Set();   // Adresse → [erster, letzter Beginn] · Adresse → erstes loadstart (0: unbekannt)
  const elemMeta = new Map(), elemFinals = new Map();   // Adresse → erstes Bildmaß dieser Quelle · Adresse → beim eigenen Lesen gesehenes Weiterleitungsziel
  let elemOverflow = false, elemWatch = false;
  const elemNow = () => (performance.timeOrigin ? performance.timeOrigin + performance.now() : 0);
  function noteElemUrl(u, it, started) {
    if (it !== 'video') return;
    const k = dashUrlKey(u);
    if (!k) return;
    const at = started > 0 ? started : elemNow() || Infinity;
    { const w = elemUrls.get(k); if (w) { w[0] = Math.min(w[0], at); w[1] = Math.max(w[1], at); return; } }
    if (elemUrls.size >= 256) { elemOverflow = true; return; }
    elemUrls.set(k, [at, at]);
    if (!elemSrcs.has(k)) noteElems();   // solange das Element (und sein Startbild) noch da ist
  }
  // Startbild: nur wenn es genau so an einem Videoelement steht und nicht nach Liste oder Medienstück aussieht
  const PIC_NOT_RE = /\.(m3u8?|mpd|ts|m2ts|m4[sva]|mp4|cmf[vat]|webm|mov|aac|mp3|vtt)$/i;
  function noteElemPic(v) {
    try {
      if (!v.poster || !/^https?:/i.test(v.poster) || PIC_NOT_RE.test(new URL(v.poster).pathname)) return;
      const k = dashUrlKey(v.poster); if (k && elemPics.size < 256) elemPics.add(k);
    } catch (e) {}
  }
  function noteElems() {
    let list = [];
    try { list = allVideos(); } catch (e) {}
    list.forEach((v) => { noteElemSrc(v); noteElemPic(v); });
  }
  // Quelladressen aller Videoelemente (auch früherer Zuweisungen, soweit gesehen) – deren eigene Abrufe sind kein Veto
  function noteElemSrc(v, at) {
    try { const k = /^https?:/i.test(v.currentSrc || '') ? dashUrlKey(v.currentSrc) : ''; if (k && elemSrcs.size < 256 && !elemSrcs.has(k)) elemSrcs.set(k, at || 0); } catch (e) {}
  }
  ['loadstart', 'loadedmetadata'].forEach((t) => document.addEventListener(t, (e) => {
    const v = e.target; if (!v || v.tagName !== 'VIDEO') return;
    noteElemSrc(v, t === 'loadstart' ? elemNow() : 0);
    if (t === 'loadedmetadata' && v.videoWidth > 0) { const k = dashUrlKey(v.currentSrc || ''); if (elemSrcs.get(k) > 0 && !elemMeta.has(k)) elemMeta.set(k, elemNow()); }
  }, true));
  function noteElemFinal(u, fin) {
    const k = dashUrlKey(u), f = fin ? dashUrlKey(fin) : '';
    if (k && f && f !== k && (elemFinals.has(k) || elemFinals.size < 256)) elemFinals.set(k, f);
  }
  // Sind die fremden Adressen nur das Weiterleitungsziel der eigenen Datei? Zwei Belege, sonst nein:
  //  (1) Reihenfolge: Eine HLS-Liste allein ergibt nie ein Bild – das Element muss dafür vorher Stücke unter anderen Adressen
  //      holen. Kannte es die Bildmaße, bevor die erste fremde Adresse auftauchte, steckt der Film in der Quelle selbst.
  //      Danach darf es je Quelle genau ein Ziel (Origin und Pfad) geben. Das gilt auch für jede frühere Quelle der Seite.
  //  (2) Ziel gesehen (Dateiindex am Ende: der Browser liest dort schon vor dem ersten Bild): Kadris eigener anonymer Abruf der
  //      Quelle wurde dorthin weitergeleitet (gleiche Origin, gleicher Pfad; die Query trägt oft einen Zeitstempel) – auch wenn
  //      der Server ihn dort ablehnt. Bild vorhanden und insgesamt genau eine fremde Adresse: Bei einer weitergeleiteten
  //      HLS-Liste kämen die Stücke als weitere Adressen dazu.
  //  (3) Inhalt gesehen (nur Firefox, src/170): Kadri hat unter dieser Adresse selbst eine einzelne Datei gelesen und ausgewertet, und das
  //      Element zeigt genau deren Länge und Bildmaße. Dann ist auch jede Umleitung an denselben Ort (Origin und Pfad) dieselbe Datei – manche
  //      Server hängen an jede neue Umleitung einen anderen Zeitstempel, und Firefox liest schon vor dem ersten Bild mehrere Stellen.
  const elemPath = (k) => (k || '').split('?')[0];
  const elemFiles = new Map();   // Adresse → { to, len, w, h }
  function noteElemFile(u, fin, len, w, h) {
    const k = dashUrlKey(u), to = elemPath(dashUrlKey(fin || u));
    if (k && to && len > 0 && w > 0 && h > 0 && (elemFiles.has(k) || elemFiles.size < 64)) elemFiles.set(k, { to: to, len: len, w: w, h: h });
  }
  function elemSeen(v, cur) {
    const f = elemFiles.get(cur), w = v.videoWidth, h = v.videoHeight;
    return f && Math.abs(v.duration - f.len) <= 0.5 && (w === f.w && h === f.h || w === f.h && h === f.w) ? f.to : '';
  }
  function elemRedirected(v, cur, foreign) {
    const path = elemPath, seen = elemSeen(v, cur), since = elemSrcs.get(cur) || 0;
    if (v.videoWidth > 0 && foreign.length === 1 && path(elemFinals.get(cur)) === path(foreign[0][0])) return true;
    const from = Array.from(elemSrcs).filter((x) => x[1] > 0).sort((x, y) => x[1] - y[1]), goal = new Map();
    return elemMeta.has(cur) && foreign.every(([k, at]) => {
      const src = from.filter((x) => x[1] <= at[0]).pop(), meta = src && elemMeta.get(src[0]), to = path(k);
      if (seen && since > 0 && at[0] >= since && to === seen) return true;
      if (!meta || !(at[0] >= meta) || (goal.has(src[0]) && goal.get(src[0]) !== to)) return false;
      goal.set(src[0], to);
      return true;
    });
  }
  let elemWhy = '';   // fester Text für die Diagnose (keine Adressen)
  function elemLoadsOneFile(v) {
    elemWhy = 'Element nicht belegbar';
    if (!elemWatch || elemOverflow || !v || v.srcObject || v.readyState < 1 || !isFinite(v.duration)) return false;
    const cur = /^https?:/i.test(v.currentSrc || '') ? dashUrlKey(v.currentSrc) : '';
    if (!cur) return false;
    const t = mediaTypeOf(v.currentSrc);
    if (t === 'hls' || t === 'dash') { elemWhy = 'Quelle ist ' + t; return false; }
    noteElems(); noteElemSrc(v);
    const since = elemSrcs.get(cur) || 0;
    const foreign = Array.from(elemUrls).filter(([k]) => !elemSrcs.has(k) && !elemPics.has(k));
    const open = foreign.filter((x) => !(x[1][1] < since)), meta = elemMeta.get(cur) || 0;
    if (!open.length) { elemWhy = 'eine Datei'; return true; }
    const ok = elemRedirected(v, cur, foreign);
    elemWhy = (ok ? 'eine Datei, weitergeleitet' : 'fremde Abrufe') + ' (' + open.length + ' Adressen, ' + (meta ? open.filter((x) => x[1][0] < meta).length + ' vor dem Bild' : 'Bildzeit unbekannt') +
      (elemFinals.has(cur) ? ', Ziel gesehen' : '') + ', früher ' + (foreign.length - open.length) + ')';
    return ok;
  }
  function seeUrl(u, arrived, it, started) {
    if (typeof u !== 'string' || u.indexOf('http') !== 0) return;
    noteElemUrl(u, it, started);
    try { dashSee(u, arrived, it, started); } catch (e) {}
    if (SPLIT_CDN_RE.test(hostOf(u))) { noteSplit(u, arrived); return; }
    noteSegment(u);
    if (isMedia(u)) addSource(u);
  }
  // Das Video, von dem in den letzten 20 Sekunden am meisten geladen wurde
  // Wie oft wurde von diesem Video seit dem Start des aktuellen Videos geladen?
  function hitCount(a, since) {
    const arr = assetHits.get(a) || [];
    const from = Math.max(Date.now() - 20000, (since || 0) - 300);
    return arr.filter((t) => t >= from).length;
  }
  function currentAsset(since) {
    const now = Date.now();
    // nur Ladevorgänge NACH dem Start dieses Videos zählen – sonst erwischt man beim Wischen das vorherige
    const from = Math.max(now - 20000, (since || 0) - 300);
    let best = '', bestN = 0, bestLast = 0;
    assetHits.forEach((arr, a) => {
      const n = arr.filter((t) => t >= from).length;
      const last = arr[arr.length - 1] || 0;
      if (n > bestN || (n === bestN && n > 0 && last > bestLast)) { best = a; bestN = n; bestLast = last; }
    });
    if (!best) {   // nichts in den letzten 20 s: zuletzt geladenes Video der letzten Minute
      assetHits.forEach((arr, a) => {
        const last = arr[arr.length - 1] || 0;
        if (last >= Math.max(now - 60000, (since || 0) - 300) && last > bestLast) { best = a; bestLast = last; }
      });
    }
    return best;
  }
  // Facebook lädt beim Scrollen schon die ersten Sekunden der NÄCHSTEN Videos im Feed vor – als kurzen Schwall.
  // Alles aus den ersten 2 Sekunden nach dem ersten Auftauchen eines Videos zählt deshalb nicht (egal wie viele Stücke):
  // nur was danach nachgeladen wird, ist echtes Abspielen.
  const PRELOAD_MS = 2000;
  function effectiveHits(arr, from) {
    const after = (arr.first || 0) + PRELOAD_MS;
    let n = 0;
    for (let i = 0; i < arr.length; i++) if (arr[i] >= from && arr[i] > after) n++;
    return n;
  }
  const playAt = new WeakMap();   // wann dieses Video zuletzt (wieder) zu spielen begann
  document.addEventListener('play', (e) => { const v = e.target; if (v && v.tagName === 'VIDEO') playAt.set(v, Date.now()); }, true);
  // Stärkstes Zeichen: Nur die Stücke des LAUFENDEN Videos landen auch im Puffer dieses Video-Elements.
  // Vorgeladene Nachbar-Reels werden nur geholt, aber nicht eingespeist. Wächst der Puffer, bekommt das Video einen
  // Punkt, dessen Stück gerade eben angekommen ist.
  const bufCredit = new WeakMap();   // Video-Element -> [{t, a: [Video-IDs]}]
  const bufPrev = new WeakMap();
  function bufTotal(v) {
    let n = 0;
    try { const b = v.buffered; for (let i = 0; i < b.length; i++) n += b.end(i) - b.start(i); } catch (e) {}
    return n;
  }
  function watchBuffers() {
    if (document.hidden || !assetHits.size) return;
    const now = Date.now();
    const vids = document.getElementsByTagName('video');
    for (let i = 0; i < vids.length; i++) {
      const v = vids[i];
      if (v.paused && !v.seeking) { bufPrev.set(v, bufTotal(v)); continue; }
      const cur = bufTotal(v), prev = bufPrev.get(v);
      bufPrev.set(v, cur);
      if (prev == null || cur <= prev + 0.15) continue;
      // Punkt nach Nähe aufteilen: was unmittelbar vorher ankam, bekommt fast alles (ein Stück von vor 1 s fast nichts)
      const w = [];
      let sum = 0;
      assetHits.forEach((arr, a) => {
        const dt = now - (arr.lastT || 0);
        if (dt < 2000) { const x = Math.exp(-dt / 350); w.push([a, x]); sum += x; }
      });
      if (!w.length || sum <= 0) continue;
      let list = bufCredit.get(v);
      if (!list) { list = []; bufCredit.set(v, list); }
      list.push({ t: now, w: w.map((e) => [e[0], e[1] / sum]) });
      if (list.length > 80) list.shift();
    }
  }
  // viermal pro Sekunde: genug, um Einspeisen und Ankunft zu trennen (spart Akku) – nur wo es gebraucht wird
  if (META && (!FB_MIRROR || FB_TRY_OWN)) setInterval(watchBuffers, 250);
  ['loadstart', 'emptied'].forEach((t) => document.addEventListener(t, (e) => {
    const v = e.target; if (v && v.tagName === 'VIDEO') { bufCredit.delete(v); bufPrev.delete(v); }
  }, true));
  function creditsFor(v, from) {
    const m = new Map();
    (bufCredit.get(v) || []).forEach((c) => {
      if (c.t < from) return;
      c.w.forEach((e) => m.set(e[0], (m.get(e[0]) || 0) + e[1]));
    });
    return m;
  }
  // Welches Facebook-Video zeigt GENAU dieses Element? sure = sicher erkannt
  function assetFor(v) {
    if (!v) return { asset: '', sure: false, via: '-' };
    const now = Date.now();
    // 1) Video-ID aus dem Beitrag rund um das Video, die gerade auch geladen wird – am sichersten
    try {
      const live = videoIdsFor(v).filter((id) => { const arr = assetHits.get(id); return arr && arr[arr.length - 1] >= now - 90000; });
      if (live.length === 1) return { asset: live[0], sure: true, via: 'Beitrag + Netzwerk' };
    } catch (e) {}
    const since = Math.max(startAt.get(v) || 0, playAt.get(v) || 0);
    const from = Math.max(now - 20000, since - 300);
    // 2) Puffer-Zuordnung: welches Video wird wirklich in DIESES Element eingespeist?
    const cr = creditsFor(v, Math.max(now - 30000, (startAt.get(v) || 0) - 300));
    let cb = '', c1 = 0, c2 = 0;
    cr.forEach((n, a) => { if (n > c1) { c2 = c1; c1 = n; cb = a; } else if (n > c2) c2 = n; });
    if (cb && c1 >= 1.5 && c1 >= c2 * 1.8) return { asset: cb, sure: true, via: 'Puffer (' + Math.round(c1) + ':' + Math.round(c2) + ')' };
    // 3) Echtes Abspielen seit dem Start: ohne die vorgeladenen ersten Stücke
    let best = '', b1 = 0, b2 = 0;
    assetHits.forEach((arr, a) => {
      const n = effectiveHits(arr, from);
      if (n > b1) { b2 = b1; b1 = n; best = a; } else if (n > b2) b2 = n;
    });
    if (best && b1 >= 2 && b1 >= b2 * 2) return { asset: best, sure: true, via: 'Netzwerk (ohne Vorladen)' };
    // 4) unsicher: lieber die Puffer-Spur als die reine Menge (die Menge gewinnt oft ein vorgeladenes Nachbar-Reel)
    if (cb && c1 > c2) return { asset: cb, sure: false, via: 'Puffer (unsicher ' + Math.round(c1) + ':' + Math.round(c2) + ')' };
    return { asset: currentAsset(startAt.get(v) || 0), sure: false, via: 'Netzwerk (unsicher)' };
  }

  // (mpdPending: als MPD behauptete, noch nicht gelesene Adressen – Zustand unten bei urlKey/plInfo)
  function addSource(raw, at) {
    let u;
    try { u = new URL(raw, location.href).href; } catch (e) { return; }
    if (!/^https?:/i.test(u) || SEGMENT_RE.test(u) || SPLIT_CDN_RE.test(hostOf(u))) return;
    const key = dashUrlKey(u);
    if (u.length > MEDIA_IDENTITY_URL_LIMIT) return;
    // Beobachtung ist keine Zulassung (H3, bc830c8): Ein tatsächlich gelesenes, gültiges MPD (dashInfo) bleibt auch ohne
    // Endung als Manifest beobachtbar (Rolle, Bindung, Diagnose) – eine bloße Typbehauptung (Content-Type, verworfener
    // Text) dagegen nicht. Jede Auswahl daraus prüft weiterhin mediaSourceAllowed (src/045).
    const mpd = dashIdentityHasSuffix(key) || dashInfo.has(mediaIdentityKey(u));
    if (!mpd && (mediaKindOf(u, '') === 'dash' || knownMpdIdentity(u))) {
      if (!mpdPending.has(u)) { mpdPending.set(u, Date.now()); if (mpdPending.size > 16) mpdPending.delete(mpdPending.keys().next().value); }
      return;
    }
    if (!mpd && !admitMediaIdentity(key)) return;
    const i = sources.findIndex((s) => s.u === u);
    if (i >= 0) {
      // die Seite lädt sie erneut (z. B. zurück zu einem früheren Video): gilt ab jetzt wieder als neu.
      // Lädt sie nur der eigene Player, bleibt der Zeitpunkt der Seite.
      if (vp && vp.mode === 'own') return;
      sources.splice(i, 1); sources.push({ u, t: Date.now() });
      return;
    }
    sources.push({ u: u, t: typeof at === 'number' ? at : Date.now() });
    if (sources.length > 40) sources.shift();
  }

  // ---------- Nachweis: welcher Stream läuft WIRKLICH? ----------
  // Statt nach dem Zeitpunkt zu raten: Die Stream-Listen (m3u8/mpd), die die Seite ohnehin lädt, werden mitgelesen
  // (kein zusätzlicher Abruf). Daraus ist bekannt, in welchem Ordner die Stücke jedes Streams liegen, welche
  // Unter-Listen zu welcher Haupt-Liste gehören und wie lang das Video ist. Ordner sind nur Diagnosehinweise.
  const urlKey = (u) => { try { const x = new URL(u, location.href); return x.origin + x.pathname; } catch (e) { return String(u).split(/[?#]/)[0]; } };
  const dirOf = (u) => urlKey(u).replace(/[^\/]*$/, '');
  const plInfo = new Map();    // urlKey → { u, kids:Set(urlKey), segDirs:[Ordner], dur, live, t }
  const segHits = new Map();   // Ordner der Stücke → zuletzt geladen
  const plParts = new Map();   // urlKey eines Stücks/Init/Unterliste aus einer gelesenen Liste → Rolle (Quellenmodell)
  // H3 (bc830c8): als MPD behauptete Adressen (Typkennzeichen, Content-Type), deren Text noch nicht gelesen ist – mit dem
  // Zeitpunkt der Beobachtung vorgemerkt (addSource); erst ein gültig gelesenes MPD macht sie zur Beobachtung (notePlaylist).
  // (Hier beim übrigen Listenzustand: notePlaylist und die Ausschnitt-Prüfer ab urlKey sehen ihn.)
  const mpdPending = new Map();   // Adresse -> Zeitpunkt
  const netSeen = { pl: 0, src: 0 };   // Meldungen des Mitlesers in der Seite (page.js) – nur gezählt, für die Diagnose
  // DASH (S2): verworfene MPD-Texte je Grund (nur gezählt) und die letzten beobachteten Abrufe (nur Pfad + Zeit), damit ein
  // später gelesenes MPD seine schon geladenen Stücke noch zuordnen kann. Privat; nie gespeichert; Adressen nie in die Diagnose (dort nur Zählungen).
  const dashRejected = {};
  const dashRejectedKeys = new Set();   // Adressen (volle, ohne #), deren gelesener Text KEIN gültiges MPD war (Inhalt widerlegt Typ/Endung)
  const recentRes = [];   // { k, t, s, it } – it: Initiator laut Resource Timing (nur für die Diagnose-Zählung)
  // S4b-4/S4b-6 P1: Anfragebeginn eines beobachteten Abrufs – aus Resource Timing (startTime) oder vom Mitleser beim Absenden
  // erfasst. null = UNBEKANNT: dann gibt es keinen Zeitpunkt, der die Zugehörigkeit zur aktuellen Medien-Epoche belegt (nie die
  // spätere Ankunft einsetzen). Bindung, Angebot und Diagnose verwenden dieselbe Funktion; Unbekanntes zählt nie als Beleg.
  const resAt = (x) => (x && typeof x.s === 'number' && isFinite(x.s) && x.s > 0 ? x.s : null);
  // Diagnose: was der Resource-Timing-BEOBACHTER (PerformanceObserver) im Hauptthread dieses Fensters tatsächlich meldet –
  // nur Initiator, Endungsklasse und Zeit, nie die Adresse. Unabhängig vom begrenzten Zeitleisten-Puffer (getEntriesByType).
  const obsRes = { n: 0, total: {}, log: [], dropped: 0 };
  // Gelesene gültige MPDs je VOLLER Adresse (ohne #) – zwei MPDs mit gleichem Pfad, aber anderer Query sind zwei Manifeste.
  // (plInfo bleibt nach Pfad geschlüsselt – die HLS-Logik ändert sich nicht.)
  const dashInfo = new Map();
  // Identitätsveto je Dokument, unabhängig von den Analysedaten und den wechselnden Elementkontexten.
  // Nach Überlauf bleiben bisher zugelassene Adressen verfügbar. Eine nicht mehr erfassbare MPD-Adresse wird
  // aus dieser Menge entfernt. Neue Adressen sind ab dann nicht mehr sicher von solchen MPDs unterscheidbar.
  const mediaSourceIdentities = new Set();
  const admittedMediaIdentities = new Set();
  const MEDIA_IDENTITY_URL_LIMIT = 4096;
  const MPD_IDENTITY_LIMIT = 512;
  const MEDIA_ADMISSION_LIMIT = 256;
  let mediaIdentityOverflow = false;
  let overflowMpdFilter = null;
  const dashIdentityHasSuffix = (key) => /\.mpd$/i.test(key.split('?')[0]);
  function mediaIdentityKey(u) {
    try { return u ? dashUrlKey(new URL(u, location.href).href) : ''; } catch (e) { return ''; }
  }
  // Einheitliche Längen- und Formentscheidung für Typbelege (P1): Positive Belege, Probe und jede darauf gestützte
  // Freigabe verlangen die vollständige Eingabe samt Fragment (auch nach Auflösung relativ zur Seite) höchstens
  // MEDIA_IDENTITY_URL_LIMIT Zeichen und http(s) ohne Zugangsdaten (mediaUrlOk) – wie die HLS-Masteraufnahme (src/125).
  // Erst danach entsteht der Schlüssel ohne Fragment. Restriktive Belege (hls, dash) gelten dagegen für den Schlüssel,
  // sobald dieser die Grenze einhält – ein langes Fragment lässt einen Beleg also nie verloren gehen. Überlange
  // Schlüssel erhalten nie einen positiven Beleg, werden nie geprüft und damit nie von Kadri gestartet.
  function mediaEvidenceKey(u) {
    if (typeof u !== 'string' || !u || u.length > MEDIA_IDENTITY_URL_LIMIT) return '';
    let abs = '';
    try { abs = new URL(u, location.href).href; } catch (e) { return ''; }
    if (abs.length > MEDIA_IDENTITY_URL_LIMIT || !mediaUrlOk(abs.split('#')[0])) return '';
    return dashUrlKey(abs);
  }
  function restrictiveEvidenceKey(u) {
    const key = typeof u === 'string' ? mediaIdentityKey(u) : '';
    return key && key.length <= MEDIA_IDENTITY_URL_LIMIT ? key : '';
  }
  function rememberMpdIdentity(key) {
    admittedMediaIdentities.delete(key);
    if (key.length > MEDIA_IDENTITY_URL_LIMIT || dashIdentityHasSuffix(key) || mediaSourceIdentities.has(key)) return;
    if (mediaSourceIdentities.size < MPD_IDENTITY_LIMIT) mediaSourceIdentities.add(key);
    else {
      mediaIdentityOverflow = true;
      overflowMpdFilter ||= new Uint8Array(8192);
      for (const bit of overflowMpdBits(key)) overflowMpdFilter[bit >> 3] |= 1 << (bit & 7);
    }
  }
  // Die Linkfreigabe benötigt auch jenseits des exakten Medienbudgets ein Veto für beobachtete MPDs.
  // Der feste Bitfilter speichert keine Adressen. Kollisionen können einen Link vorsorglich ablehnen.
  function overflowMpdBits(key) {
    const hash = sha256hex(key);
    return [0, 4, 8].map((offset) => parseInt(hash.slice(offset, offset + 4), 16));
  }
  function mayBeOverflowMpd(key) {
    return !!overflowMpdFilter && overflowMpdBits(key).every((bit) => overflowMpdFilter[bit >> 3] & (1 << (bit & 7)));
  }
  function knownMpdIdentity(u) {
    const key = mediaIdentityKey(u);
    return mediaSourceIdentities.has(key) || dashInfo.has(key);
  }
  // ---------- Medientyp einer exakten Adresse (Herkunft, Pfad, Query) nach Belegen ----------
  // hls: gelesener Playlisttext (#EXTM3U) dieser Adresse, ihres Weiterleitungsziels oder als Unterliste genannt,
  //      Content-Type-Meldung des Hintergrunds, Kadris hls.js-Masteranalyse, eigene Probe.
  // file: nur Kadris eigene Probe der ersten Bytes (ISO-BMFF- oder EBML-Kopf).
  // HLS-/DASH-Belege wirken ausschließlich einschränkend und gelten deshalb auch, wenn die Seite sie gemeldet hat.
  // Eine direkte Wiedergabe als Datei stützt sich nie auf Dateiendung oder Behauptungen der Seite allein.
  // Restriktive Belege (hls, dash) werden nie verdrängt: bis 2048 Schlüssel exakt, darüber in einem festen Bitfilter
  // (8 KiB, drei Positionen aus SHA-256 wie bei MPD-Identitäten). Ein Filtertreffer gilt als hls; Kollisionen machen eine
  // Adresse nur vorsichtiger, auch wenn die Seite viele Belege erzeugt. dash wird zusätzlich harte MPD-Identität.
  // Positive Dateibelege (nur eigene Probe) sind getrennt begrenzt; ihr Verlust bedeutet „unbelegt“, nie Freigabe.
  const MEDIA_TYPE_RANK = { file: 1, hls: 2, dash: 3 };
  const restrictiveTypes = new Map();   // Schlüssel -> 'hls' | 'dash'
  let restrictiveFilter = null;
  const fileTypes = new Set();
  function restrictiveTypeOf(key) {
    const t = restrictiveTypes.get(key);
    if (t) return t;
    return restrictiveFilter && overflowMpdBits(key).every((bit) => restrictiveFilter[bit >> 3] & (1 << (bit & 7))) ? 'hls' : '';
  }
  function noteMediaType(u, type) {
    if (!MEDIA_TYPE_RANK[type]) return;
    const key = type === 'file' ? mediaEvidenceKey(u) : restrictiveEvidenceKey(u);
    if (!key) return;
    if (type === 'file') {
      if (restrictiveTypeOf(key)) return;   // ein restriktiver Beleg bleibt bestehen
      fileTypes.delete(key); fileTypes.add(key);
      if (fileTypes.size > 1024) fileTypes.delete(fileTypes.values().next().value);
      return;
    }
    fileTypes.delete(key);
    if (type === 'dash') {   // wie ein gelesenes MPD: harte Identität, aktive Player und gehaltene Ausgaben erfahren es
      rememberMpdIdentity(key);
      if (vp && vp.noteDashPlayback) vp.noteDashPlayback(key);
      noteDashOutput(key);
    }
    const old = restrictiveTypes.get(key);
    if (old === 'dash' || old === type) return;
    if (old || restrictiveTypes.size < 2048) { restrictiveTypes.set(key, type); return; }
    restrictiveFilter ||= new Uint8Array(8192);
    for (const bit of overflowMpdBits(key)) restrictiveFilter[bit >> 3] |= 1 << (bit & 7);
  }
  // 'dash' | 'hls' | 'file' (eigene Probe) | 'claimed-file' (nur Dateiendung) | '' (Typ unbekannt).
  // Nur 'file' ist ein positiver Dateibeleg; 'claimed-file' ist eine Behauptung der Adresse und gibt nichts frei.
  function mediaTypeOf(u) {
    if (typeof u !== 'string' || !u) return '';
    if (mediaIsDashManifest(u)) return 'dash';
    const kind = mediaKindOf(u, '');
    if (kind === 'dash') return 'dash';
    const rkey = restrictiveEvidenceKey(u);
    const restrictive = rkey ? restrictiveTypeOf(rkey) : '';
    if (restrictive) return restrictive;
    if (kind === 'hls') return 'hls';
    const key = mediaEvidenceKey(u);
    if (key && fileTypes.has(key)) return 'file';
    return kind === 'mp4' || kind === 'unsupported' ? 'claimed-file' : '';
  }
  // ---------- Medien ohne CORS-Freigabe: Lesen über den Hintergrund (nur Kadri-Erweiterung, Chrome) ----------
  // Ein Videoelement spielt fremde Medien auch ohne CORS; fetch im Dokument darf sie nicht lesen (oder sieht Content-Range
  // nicht). Dann – und nur dann – liest der Hintergrund dieselbe Adresse mit dem bestehenden Hostrecht: anonym, höchstens
  // 2 MiB je Bereich, ohne eigenes Netz (chrome/background.js, Zweck media-range). Nur innerhalb eines Öffnungsvorgangs
  // (Typprobe, src/127 Mp4Ctl, src/125 HLS-Loader). Die Bytes bleiben in Kadris Bereich: geschlossenes Shadow-DOM und
  // eigene MediaSource – die Seite kann sie so wenig lesen wie vorher.
  // bgOrigins: Origins, deren Antworten dieses Dokument nachweislich nicht lesen konnte (kein zweiter vergeblicher Abruf).
  const bgOrigins = new Set();
  const originOf = (u) => { try { return new URL(u).origin; } catch (e) { return ''; } };
  function bgMediaHook() {
    return IS_KADRI && typeof KADRI_HOOKS !== 'undefined' && KADRI_HOOKS && typeof KADRI_HOOKS.mediaRange === 'function' ? KADRI_HOOKS.mediaRange : null;
  }
  function bgFirst(u) { return !!bgMediaHook() && bgOrigins.has(originOf(u)); }
  function noteBgOrigin(u) { const o = originOf(u); if (o && o !== location.origin && bgOrigins.size < 64) bgOrigins.add(o); }
  // Seite wünscht ausdrücklich keinen Referer: dann sendet auch der Hintergrund keinen
  function pageNoReferrer() {
    try { const m = document.querySelector('meta[name="referrer" i]'); return !!m && /^(no-referrer|same-origin|never)$/i.test((m.content || '').trim()); } catch (e) { return false; }
  }
  // Wie eine fetch-Antwort (status, url, redirected, type 'cors', headers, body); o: { a, b | whole, pin }
  async function bgMedia(u, o, signal) {
    const hook = bgMediaHook();
    if (!hook) throw Object.assign(new Error('nicht verfügbar'), { code: 'protection' });
    const ask = (url, pin) => hook({ url: url, a: o.a, b: o.b, whole: !!o.whole, pin: pin, noref: o.noref === true || pageNoReferrer() }, signal);
    let r = await ask(u, !!o.pin);
    // Endadresse verlangt den Referer (der erste Schritt sendet ihn nur an die Startadresse): einmal direkt nachfragen
    if (!o.pin && r.redirected && (r.status === 401 || r.status === 403) && mediaUrlOk(r.url) && r.url !== u) r = Object.assign(await ask(r.url, true), { redirected: true });
    const h = new Headers();
    for (const k in r.h) { try { h.set(k, r.h[k]); } catch (e) {} }
    let used = false;
    const body = { cancel() { used = true; }, getReader: () => { let sent = false; used = true; return {
      read: () => { const x = sent || !r.bytes.length ? { done: true, value: undefined } : { done: false, value: r.bytes }; sent = true; return Promise.resolve(x); },
      cancel: () => Promise.resolve() }; } };
    return { status: r.status, ok: r.status >= 200 && r.status < 300, url: r.url || u, redirected: r.redirected, type: 'cors', headers: h, body: body,
      get bodyUsed() { return used; }, bytes: r.bytes };
  }
  // Eigene Typprobe: genau ein Abruf der ersten 4096 Bytes (Range), Cookies nur derselben Herkunft, ungehaktes fetch.
  // Ergebnis je exakter Adresse zwischengespeichert (256) und bei jedem Treffer erneut als Beleg angewandt; ein nicht
  // lesbares oder fehlgeschlagenes Ergebnis ('') gilt nur 30 s. Unbelegt bleibt unbelegt: '' gibt nie etwas frei, auch
  // nicht nach Ablauf – dann wird höchstens erneut geprüft.
  // Zeitgrenze (P1): Antwort samt den ersten Bytes binnen PROBE_TIMEOUT_MS, sonst Abbruch (AbortController) und ''.
  // Wirkungen der Probe (P2, nicht vermeidbar ohne Verzicht auf die Probe): Sie ist ein zusätzlicher GET an die Quelle.
  // Eine Einmaladresse kann dadurch verbraucht sein; ignoriert der Server Range, beginnt er die ganze Datei zu senden –
  // das Abbrechen nach 4096 Bytes beendet das Lesen, verhindert aber nicht, dass bereits gesendete Daten übertragen
  // werden. Ein vorübergehender Fehler (z. B. 503) gilt 30 s als unbelegt; nach Verdrängung aus dem Cache (257. Adresse)
  // wird dieselbe Adresse erneut geprüft.
  let probeSaw = '';   // letzte Leseprobe für die Diagnose: nur Weg, Status und Art
  const mediaProbes = new Map();   // Schlüssel -> { p: Promise, type, at }
  const PROBE_MISS_MS = 30000;
  const PROBE_TIMEOUT_MS = 10000;
  const PROBE_BG_LAST = 65535;   // Hintergrundprobe: gleich der erste Bereich des kontrollierten Lesers (src/127 MP4C.head)
  function mediaProbeType(b) {
    const head = String.fromCharCode.apply(null, Array.from(b.subarray(0, 600))).replace(/^(\uFEFF|\xEF\xBB\xBF)/, '').trimStart();
    if (head.startsWith('#EXTM3U')) return 'hls';
    if (DASH_ROOT_RE.test(head)) return 'dash';
    const box = b.length >= 8 ? String.fromCharCode(b[4], b[5], b[6], b[7]) : '';
    if (/^(ftyp|styp|moov|moof|mdat|free|skip|sidx|wide)$/.test(box)) return 'file';
    if (b[0] === 0x1a && b[1] === 0x45 && b[2] === 0xdf && b[3] === 0xa3) return 'file';
    return '';
  }
  // H2 P2-1 (Weiterleitung): Endadresse, an der die eigene Probe einer Adresse eine Datei gelesen hat (nur nach einer
  // Weiterleitung, nur bei 'file'). Die Medienabruf-Eingrenzung (src/170) gibt genau diese eine beobachtete Endadresse
  // zusätzlich frei – jede andere Station (geänderte oder mehrstufige Weiterleitung beim späteren nativen Abruf) bleibt gesperrt.
  const probeFinals = new Map();   // Schlüssel -> Endadresse (Schlüssel)
  function notePerProbeFinal(key, url) {
    const fin = url ? mediaEvidenceKey(url) : '';
    probeFinals.delete(key);
    if (!fin || fin === key) return;
    probeFinals.set(key, fin);
    if (probeFinals.size > 256) probeFinals.delete(probeFinals.keys().next().value);
  }
  function mediaProbeFinal(u) {
    const key = mediaEvidenceKey(u), fin = key ? probeFinals.get(key) : '';
    return fin && mediaTypeOf(fin) === 'file' ? fin : '';
  }
  // R1-Lebenszyklus (src/127 m4session): session = gemeinsame Sitzungsentscheidung des Öffnungsvorgangs. Sie bestimmt die
  // Anmeldedaten unmittelbar vor dem Versand (take) und erfährt jeden Ausgang (settle: Antwortköpfe, oder unklar bei
  // Fehler, CORS-Sperre, Abbruch, Zeitüberschreitung). Zwischenspeicher und laufende Versprechen sind nach Modus getrennt:
  // Ein Befund aus einem anderen Modus (anonym/angemeldet) oder einer älteren Öffnung wird nicht als eigener übernommen;
  // ein Treffer sendet nichts. Ohne session (Fortsetzen nach dem Schließen, src/260): bisheriges Verhalten (same-origin).
  // Modus = der Modus, mit dem diese Probe tatsächlich gesendet wird (nicht der Stand vor take): eine fremde Origin
  // liest Kadri in einem Vorgang immer anonym; senkt take() unerwartet (gleichzeitiger offener Verlauf), wird der Befund
  // nach dem Versand unter dem anonymen Schlüssel abgelegt. So findet mediaProbeNoRange denselben Befund wieder, mit dem
  // der Controller anschließend lädt (kein zweiter Vollabruf), und ein anonymer Befund gilt nie als angemeldeter.
  function probeMode(session, ukey) { return session && (session.cred !== 'same-origin' || !m4sameOrigin(ukey)) ? 'omit' : 'same-origin'; }
  function probeKey(ukey, mode) { return mode === 'omit' ? ukey + '\nomit' : ukey; }
  function mediaProbe(u, session) {
    const ukey = mediaEvidenceKey(u);
    if (!ukey) return Promise.resolve('');
    const mode = probeMode(session, ukey);
    let key = probeKey(ukey, mode);
    const hit = mediaProbes.get(key);
    if (hit && (hit.type === undefined || hit.type || Date.now() - hit.at < PROBE_MISS_MS)) {
      if (hit.type) noteMediaType(u, hit.type);   // bekannter Befund wirkt bei jedem Treffer erneut
      return hit.p;
    }
    const ac = typeof AbortController === 'function' ? new AbortController() : null;
    const run = async () => {
      const f = rawFetch || (typeof fetch === 'function' ? fetch : null);
      if (!f) return '';
      // Entscheidung unmittelbar vor dem Versand; die Probe folgt Weiterleitungen (offen bis zu den Antwortköpfen)
      tk = session ? session.take(ukey, mode === 'same-origin', true) : { cred: 'same-origin', open: false };
      let res;
      // Hintergrundleser: Origin schon als unlesbar bekannt (sofort) oder eigene Probe ohne Befund (danach)
      const viaBg = async () => {
        if (timedOut || !session || !bgMediaHook()) return '';
        session.lower('anonymer Abruf');
        const b = await bgMedia(ukey, { a: 0, b: PROBE_BG_LAST }, ac ? ac.signal : undefined);
        if (b.redirected) noteElemFinal(ukey, b.url);
        probeSaw = 'Hintergrund HTTP ' + b.status + (b.redirected ? ' nach Weiterleitung' : '') + ' · ' + (mediaProbeType(b.bytes.subarray(0, 4096)) || 'keine Mediendaten');
        if (timedOut || !(b.status === 200 || b.status === 206)) return '';
        const type = mediaProbeType(b.bytes.subarray(0, 4096));
        if (!type) return '';
        entry.bg = true;
        // Dieser Vorgang ist jetzt anonym (lower): der Controller sucht den Befund dort. Sonst läse er denselben Anfang noch zweimal –
        // etwa wenn eine Adresse der Seite selbst zu einem fremden Medienserver weiterleitet
        mediaProbes.set(probeKey(ukey, 'omit'), entry);
        if (type === 'file' && b.status === 206) entry.first = { r: b, session: session, at: Date.now() };
        entry.noRange = b.status === 200;
        noteMediaType(u, type); noteMediaType(b.url, type);
        notePerProbeFinal(ukey, type === 'file' && b.redirected ? b.url : '');
        return type;
      };
      if (session && bgFirst(ukey)) { settleProbe('', null); return viaBg(); }
      try {
        res = await f(ukey, { headers: { Range: 'bytes=0-4095' }, credentials: tk.cred, redirect: 'follow', signal: ac ? ac.signal : undefined });
      } catch (e) {
        // ohne lesbare Antwort: CORS-Sperre der Medienserver oder Netzfehler – der Browser unterscheidet das nicht
        if (timedOut || !session || !bgMediaHook()) throw e;
        settleProbe('', null);
        const t = await viaBg();
        if (t) noteBgOrigin(ukey);
        return t;
      } finally { settleProbe(res && res.url ? res.url : (res ? ukey : ''), res || null); }
      // fremder Server lehnt gerade die Anfrage mit Origin-Kopfzeile ab: so nachfragen, wie das Videoelement es täte
      if ((res.status === 401 || res.status === 403) && !m4sameOrigin(res.url || ukey)) return viaBg();
      probeSaw = 'Seite HTTP ' + (res && res.status) + (res && res.redirected ? ' nach Weiterleitung' : '');
      if (!res || !(res.ok || res.status === 206) || !res.body || !res.body.getReader) return '';
      // H2-C: vollständige Antwort trotz Range – der kontrollierte Pfad (src/127) braucht Teilbereiche und fragt dann
      // nicht ein zweites Mal ab (src/170 startCtl, mediaProbeNoRange)
      if (res.status === 200) entry.noRange = true;
      const rd = res.body.getReader();
      let buf = new Uint8Array(0);
      while (buf.length < 4096) {
        const { done, value } = await rd.read();
        if (done || !value) break;
        const n = new Uint8Array(buf.length + value.length); n.set(buf); n.set(value, buf.length); buf = n;
      }
      try { rd.cancel(); } catch (e) {}
      if (timedOut) return '';
      const type = mediaProbeType(buf.subarray(0, 4096));
      if (type) { noteMediaType(u, type); if (res.url) noteMediaType(res.url, type); }
      notePerProbeFinal(ukey, type === 'file' && res.redirected ? res.url : '');
      return type;
    };
    let tk = null;
    const settleProbe = (fin, res) => { if (session && tk) session.settle(tk, fin, res); };
    let timedOut = false, limit = 0;
    const expire = new Promise((resolve) => {
      limit = setTimeout(() => { timedOut = true; settleProbe('', null); try { if (ac) ac.abort(); } catch (e) {} resolve(''); }, PROBE_TIMEOUT_MS);
    });
    const entry = { p: null, type: undefined, at: 0 };
    entry.p = Promise.race([run().catch((e) => { probeSaw = 'Abruf gescheitert (' + ((e && e.code) || 'Netz') + ')'; return ''; }), expire])
      .then((type) => { clearTimeout(limit); entry.type = timedOut ? '' : type; entry.at = Date.now(); return entry.type; });
    // take() lief eben synchron in run(): Befund unter dem tatsächlich gesendeten Modus ablegen
    if (session && tk && tk.cred !== 'same-origin') key = probeKey(ukey, 'omit');
    mediaProbes.delete(key); mediaProbes.set(key, entry);
    if (mediaProbes.size > 256) mediaProbes.delete(mediaProbes.keys().next().value);
    return entry.p;
  }
  // H2-C: Hat die eigene Probe dieser Adresse Range ignoriert (200)? Gilt wie ein unbelegter Befund nur PROBE_MISS_MS –
  // danach darf der Controller mit genau einem eigenen, früh abgebrochenen Abruf erneut prüfen.
  function mediaProbeEntry(u, session) {
    const ukey = mediaEvidenceKey(u);
    return (ukey && mediaProbes.get(probeKey(ukey, probeMode(session, ukey)))) || null;
  }
  // Hat der Hintergrund den Typ gelesen (Dokument selbst durfte nicht)? Dann beginnt auch der Controller dort.
  function mediaProbeViaBg(u, session) { const hit = mediaProbeEntry(u, session); return !!(hit && hit.bg); }
  // Antwort der Hintergrundprobe als erster Bereich des kontrollierten Lesers (src/127): einmalig, nur derselbe
  // Öffnungsvorgang, höchstens zehn Sekunden alt, genau derselbe Bereich. Spart einen gleichen zweiten Abruf.
  function mediaProbeFirst(u, session, last) {
    const hit = mediaProbeEntry(u, session), f = hit && hit.first;
    if (!f) return null;
    hit.first = null;
    return f.session === session && last === PROBE_BG_LAST && Date.now() - f.at < 10000 ? f.r : null;
  }
  function mediaProbeNoRange(u, session) {
    const hit = mediaProbeEntry(u, session);
    return !!(hit && hit.noRange && Date.now() - hit.at < PROBE_MISS_MS);
  }
  // ---------- Angemeldete Typprobe (nur Kadri-Erweiterung, Chrome) ----------
  // Folgt nur auf eine leere eigene Probe (unlesbar, CORS, 401/403) innerhalb eines Öffnungsvorgangs (src/170). Der
  // Hintergrund liest mit der Sitzung der Seite höchstens 4096 Bytes – nur bei gleichem Schema und derselben Site, ohne
  // Weiterleitung – und meldet nur den Typ. 'hls'/'dash' wirken wie bisher dokumentweit einschränkend (noteMediaType,
  // dash als MPD-Identität). Ein 'file' dagegen ist eine sitzungsabhängige Momentaufnahme: Es wird hier NICHT als
  // Dokumentbeleg gespeichert, sondern nur an den Aufrufer zurückgegeben, der es ausschließlich an seinen eigenen
  // Öffnungsvorgang bindet (st.authFile, mediaTypeFor). Kein Zwischenspeicher, kein geteiltes Versprechen: jeder
  // Öffnungsvorgang fragt selbst; die Drosselung je Adresse liegt im Hintergrund und gibt nie 'file' zurück (B-1).
  // Restrisiko: eine Einmal- oder signierte Adresse wird dadurch zusätzlich – mit Sitzung – abgerufen.
  // H2-C: Wofür ein Ergebnis taugt. 'file' trägt nur einen nativen Start (src/170, Vorschau src/230, Übergabe src/125) –
  // in der Erweiterung gesperrt (NATIVE_NET_START); der kontrollierte MP4-Weg liest selbst ohne Sitzung fremder Origins
  // und braucht den Beleg nicht. 'hls'/'dash' schränken nur Wege ein, die in der Erweiterung ohnehin geschlossen sind:
  // hls.js liest dieselbe Adresse mit denselben Rechten wie die gescheiterte eigene Probe, das Original startet Kadri
  // mit Netzadresse nicht (src/260 origDriveOk), Vorschau und nativer Start sind gesperrt. Also keine angemeldete Probe,
  // solange kein Ergebnis eine zulässige Aktion tragen kann. Echter Tipp, Einmalbudget und Drossel bleiben unverändert.
  function authProbeUseful() { return NATIVE_NET_START; }
  function authTypeProbeHook() {
    return IS_KADRI && typeof KADRI_HOOKS !== 'undefined' && KADRI_HOOKS && typeof KADRI_HOOKS.typeProbe === 'function' ? KADRI_HOOKS.typeProbe : null;
  }
  function authProbeSameSite(key) {
    try {
      const u = new URL(key);
      return u.protocol === location.protocol && baseDomain(u.hostname) === baseDomain(location.hostname);
    } catch (e) { return false; }
  }
  function mediaAuthProbe(u) {
    const key = mediaEvidenceKey(u), hook = authTypeProbeHook();
    if (!key || !hook || !authProbeSameSite(key) || restrictiveTypeOf(key) || mediaIsDashManifest(u)) return Promise.resolve('');
    let limit = 0;
    const expire = new Promise((resolve) => { limit = setTimeout(() => resolve(''), PROBE_TIMEOUT_MS + 3000); });
    let asked;
    try { asked = Promise.resolve(hook(key)); } catch (e) { asked = Promise.resolve(''); }
    return Promise.race([asked.catch(() => ''), expire]).then((t) => {
      clearTimeout(limit);
      const type = t === 'file' || t === 'hls' || t === 'dash' ? t : '';
      if (type === 'hls' || type === 'dash') noteMediaType(u, type);   // einschränkend: dokumentweit
      return type;   // 'file' nur für den aufrufenden Öffnungsvorgang
    });
  }
  // Typ einer Adresse für genau einen Öffnungsvorgang: dokumentweite Belege (mediaTypeOf) plus ein angemeldeter
  // Dateibeleg, der diesem Vorgang gehört. Ein restriktiver Beleg sticht ihn immer (mediaTypeOf liefert dann hls/dash).
  // H2 P3-4: Der angemeldete Dateibeleg gilt für genau EINEN nativen Ladevorgang des Hauptplayers (st.authFile =
  // { key, used }). authFileTake verbraucht ihn unmittelbar vor diesem Start – auch wenn der Start danach scheitert.
  // Vorschau, Übergabe an das Original, Qualitätswechsel, Rückfall und ein zweiter Versuch derselben Adresse sehen ihn
  // danach nicht mehr: Sie brauchen einen eigenen, dokumentweiten Beleg.
  function mediaTypeFor(st, u) {
    const t = mediaTypeOf(u);
    if ((t === 'claimed-file' || t === '') && authFileOpen(st, u)) return 'file';
    return t;
  }
  function authFileOpen(st, u) {
    const a = st && st.authFile;
    return !!(a && typeof a === 'object' && a.used === false && a.key && a.key === mediaEvidenceKey(u));
  }
  // → true, wenn dieser Start allein auf dem angemeldeten Beleg beruht (der dann verbraucht ist)
  function authFileTake(st, u) {
    const t = mediaTypeOf(u);
    if ((t !== 'claimed-file' && t !== '') || !authFileOpen(st, u)) return false;
    st.authFile.used = true;
    return true;
  }
  function admitMediaIdentity(key) {
    if (!key || key.length > MEDIA_IDENTITY_URL_LIMIT || dashIdentityHasSuffix(key) ||
        mediaSourceIdentities.has(key) || dashInfo.has(key)) return false;
    if (mediaIdentityOverflow) return admittedMediaIdentities.has(key);
    // Letzte mögliche Auswahlen für den Überlauffall vormerken. Ein Eintrag behauptet keinen Medientyp.
    admittedMediaIdentities.delete(key);
    admittedMediaIdentities.add(key);
    if (admittedMediaIdentities.size > MEDIA_ADMISSION_LIMIT) admittedMediaIdentities.delete(admittedMediaIdentities.values().next().value);
    return true;
  }
  // Schwache Referenzen auf Auswahlen, die ein Menü oder ein laufender Vorgang noch hält.
  const dashOutputWatches = new Set();
  function watchDashOutput(selection) {
    for (const ref of dashOutputWatches) if (!ref.deref()) dashOutputWatches.delete(ref);
    dashOutputWatches.add(new WeakRef(selection));
  }
  function noteDashOutput(key) {
    for (const ref of dashOutputWatches) {
      const selection = ref.deref();
      if (!selection) dashOutputWatches.delete(ref);
      else if (selection.keys.has(key)) selection.blocked = true;
    }
  }
  // Wurzelelement MPD (optional mit Namensraum-Präfix) am Anfang des Textes – Vorprüfung; entscheidend ist dashParse
  // (steht vor dem erneuten Senden durch page.js weiter unten – das ruft notePlaylist sofort beim Start auf)
  const DASH_ROOT_RE = /<(?:[A-Za-z_][\w.-]{0,31}:)?MPD[\s>]/;
  const SEGFILE_RE = /\.(ts|m4s|mp4|m4a|m4v|aac|cmfv|cmfa|webm|mp3)(\?|#|$)/i;
  function isoDur(s) {
    const m = /P(?:(\d+(?:\.\d+)?)D)?T?(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?/.exec(s || '');
    if (!m) return NaN;
    return (+m[1] || 0) * 86400 + (+m[2] || 0) * 3600 + (+m[3] || 0) * 60 + (+m[4] || 0);
  }
  function notePlaylist(reqUrl, finalUrl, text, ownHls) {
    try {
      if (typeof text !== 'string' || text.length > 4e6) return;
      const base = finalUrl || reqUrl;
      const abs = (x) => { try { return new URL(x, base).href; } catch (e) { return ''; } };
      const info = { u: reqUrl, kids: new Set(), segDirs: [], dur: NaN, live: false, t: Date.now() };
      const dirs = new Set();
      const addDir = (a) => { if (!a) return; const d = dirOf(a); try { if (new URL(d).pathname.length > 1) dirs.add(d); } catch (e) {} };
      // Rolle jeder in der Liste genannten Adresse (begrenzt): ein Stück oder Init bleibt ein Stück, auch mit „.mp4“
      const part = (a, role) => { if (!a) return; const k = urlKey(a); if (plParts.get(k) === 'init') return; plParts.delete(k); plParts.set(k, role); if (plParts.size > 4000) plParts.delete(plParts.keys().next().value); };
      const head = text.slice(0, 600).trimStart();
      if (head.startsWith('#EXTM3U')) {
        info.ownHls = !!ownHls;
        const links = new Set(), segments = new Set(), side = new Set();   // side: Ton, Untertitel, Einzelbilder
        let remaining = PAGE_LIST_CHARS; // Zeichen je Liste, zusätzlich zum Eintragslimit
        const record = (set, u) => {
          if (ownHls || set.size >= PAGE_LIST_ENTRIES || !remaining) return;
          const key = mediaEvidenceKey(u);
          if (!key || set.has(key)) return;
          if (key.length > remaining) { remaining = 0; return; }
          set.add(key);
          remaining -= key.length;
        };
        noteMediaType(reqUrl, 'hls'); if (finalUrl) noteMediaType(finalUrl, 'hls');
        const lines = text.split(/\r?\n/);
        let sum = 0, segs = 0, kidNext = false;
        for (let i = 0; i < lines.length; i++) {
          const l = lines[i].trim();
          if (!l) continue;
          if (l[0] === '#') {
            if (l.startsWith('#EXTINF:')) { sum += parseFloat(l.slice(8)) || 0; segs++; }
            else if (l.startsWith('#EXT-X-STREAM-INF')) kidNext = true;
            else if (l.startsWith('#EXT-X-MEDIA:') || l.startsWith('#EXT-X-I-FRAME-STREAM-INF')) { const m = /URI="([^"]+)"/.exec(l); if (m) { record(side, abs(m[1])); info.kids.add(urlKey(abs(m[1]))); part(abs(m[1]), 'media-playlist'); noteMediaType(abs(m[1]), 'hls'); } }
            else if (l.startsWith('#EXT-X-MAP:')) { const m = /URI="([^"]+)"/.exec(l); if (m) { addDir(abs(m[1])); part(abs(m[1]), 'init'); } }
            continue;
          }
          if (kidNext) { record(links, abs(l)); info.kids.add(urlKey(abs(l))); part(abs(l), 'media-playlist'); noteMediaType(abs(l), 'hls'); kidNext = false; }
          else { record(segments, abs(l)); addDir(abs(l)); part(abs(l), 'segment'); }
        }
        if (!ownHls) {
          const key = mediaEvidenceKey(reqUrl);
          if (key) {
            pageLists.delete(key);
            pageLists.set(key, { links, segments, side, size: PAGE_LIST_CHARS - remaining,
              dur: segs && text.indexOf('#EXT-X-ENDLIST') >= 0 ? sum : NaN });
            let total = 0;
            pageLists.forEach((l) => { total += l.size; });
            while (pageLists.size > PAGE_LISTS || (total > PAGE_LISTS_CHARS && pageLists.size > 1)) {
              const old = pageLists.keys().next().value;
              total -= pageLists.get(old).size;
              pageLists.delete(old);
              pageListsLost = true;
            }
          }
        }
        if (segs) { info.live = text.indexOf('#EXT-X-ENDLIST') < 0; if (!info.live) info.dur = sum; }
      } else if (DASH_ROOT_RE.test(head) || DASH_ROOT_RE.test(text.slice(0, 4000))) {
        // DASH: nur ein gültiges MPD (Wurzel MPD, auch mit Namensraum-Präfix wie dash:MPD; sicher geparst, src/038) wird
        // als Manifest geführt – mit Zusammenfassung und (privat) den erwarteten Stück-Adressen. Kein MPD, kaputtes XML,
        // DOCTYPE oder Grenzen überschritten: gezählt und verworfen (kein beliebiges XML als Manifest).
        let parsed = null;
        try { parsed = dashParse(text); } catch (e) { parsed = { error: 'parse' }; }
        if (!parsed || parsed.error) {
          const er = (parsed && parsed.error) || 'parse';
          dashRejected[er] = (dashRejected[er] || 0) + 1;
          [reqUrl, finalUrl].forEach((x) => { const k = x ? dashUrlKey(new URL(x, location.href).href) : ''; if (k) dashRejectedKeys.add(k); });
          if (dashRejectedKeys.size > 200) dashRejectedKeys.delete(dashRejectedKeys.values().next().value);
          return;
        }
        info.kind = 'dash';
        pageDash = true;
        const keys = new Set([mediaIdentityKey(reqUrl), mediaIdentityKey(finalUrl)]);
        keys.delete('');
        for (const key of keys) {
          rememberMpdIdentity(key);
          if (vp && vp.noteDashPlayback) vp.noteDashPlayback(key);
          noteDashOutput(key);
        }
        try { info.dash = dashSummaryFromParsed(parsed); } catch (e) { info.dash = null; }
        try { info.dashFmt = dashRawFormats(parsed); } catch (e) { info.dashFmt = null; }   // S4b: Formatnamen für die Meldungen (src/046)
        // S3c: Strukturfingerabdruck (kadri-dash-fp/1) und S3-Vorprüfung gegen die finale Adresse des MPD (src/039) – für
        // den Plan beim Helfer; nie in Registry, Diagnose oder Speicher (nur Hex und feste Gründe, privat in diesem Fenster)
        let uq = null, win = null;
        try {
          const doc = new URL(base, location.href).href.split('#')[0];
          // H3 (R-PERF): Abdruck samt Planmitgliedschaft mit hartem Zeitbudget (src/038 DASH_BUDGET) – sonst Grund time-limit
          const f = dashWithBudget(DASH_BUDGET.fp, () => dashFingerprint(text, parsed, doc)).v;
          info.dashFp = f && f.fp ? { fp: f.fp, gate: f.gate, url: doc, multi: !!f.multi, urlq: !!f.urlq } : { error: (f && f.error) || 'fp' };
          // S4b-6: mehrere BaseURL – für die Vorprüfung der später gebundenen Auswahl (dashGateFor) Text und Baum behalten
          info.dashTimes = f && f.fp && f.times ? f.times : null;   // Zeiten der Stücke für den Beleg am Videoelement (src/062)
          if (f && f.fp && f.multi) info.dashSrc = { text: text, parsed: parsed, doc: doc };
          // Text für den Helfer (dashPlanArgs, src/105): genau das, woraus Abdruck und Stückadressen stammen
          info.dashText = f && f.fp && text.length <= 2e6 ? text : '';
          // S4b-8: Annex-I-Query je Darstellung aus derselben Auswertung (Gleichlauf mit dem Helfer) – für den Index
          uq = f && f.fp ? (f.urlq || { reps: [] }) : { error: (f && f.error) || 'fp' };
          // P0-B B4: Planfenster aus derselben Expansion wie Abdruck und Vorprüfung (ohne Abdruck: keine → nicht prüfbar)
          win = f && f.fp && Array.isArray(f.win) ? f.win : null;
        } catch (e) { info.dashFp = { error: 'fp' }; uq = { error: 'fp' }; }
        try { info.dashIdx = dashWithBudget(DASH_BUDGET.index, () => dashSegmentIndex(parsed, base, uq, win)).v; } catch (e) { info.dashIdx = null; }
        info.dashHits = []; info.dashInit = 0;
        for (const key of keys) { dashInfo.delete(key); dashInfo.set(key, info); }
        while (dashInfo.size > 40) dashInfo.delete(dashInfo.keys().next().value);
        let chars = 0;   // Manifesttexte zusammen höchstens 4 Mio. Zeichen, die neuesten bleiben
        for (const p of new Set([...dashInfo.values()].reverse())) if ((chars += (p.dashText || '').length) > 4e6) p.dashText = '';
        // H3 (bc830c8): gelesenes MPD als beobachtet nachtragen (mit dem Zeitpunkt seiner Beobachtung, falls vorgemerkt)
        mpdPending.forEach((t, x) => { if (keys.has(mediaIdentityKey(x))) { mpdPending.delete(x); if (!sources.some((s) => s.u === x)) addSource(x, t); } });
        // schon geladene Stücke (Kadri startet in Fenstern oft erst nach den ersten Abrufen) nachträglich zuordnen
        if (info.dashIdx) recentRes.forEach((x) => dashHit(info, x.k, x.t, x.s));   // (mit Anfragebeginn bzw. null = unbekannt)
        info.live = /\btype\s*=\s*["']dynamic["']/.test(text);
        const m = /mediaPresentationDuration\s*=\s*["']([^"']+)["']/.exec(text);
        if (m && !info.live) info.dur = isoDur(m[1]);
        addDir(base);   // DASH: Stücke liegen bei der mpd (oder unter ihrer BaseURL)
        const re = /<BaseURL[^>]*>([^<]+)<\/BaseURL>/g; let b, n = 0;
        while ((b = re.exec(text)) && n++ < 8) { const x = b[1].trim(); addDir(abs(/\/$/.test(x) ? x + 'x' : x)); }
      } else return;
      info.segDirs = Array.from(dirs).slice(0, 12);
      // Eigenes Nachladen darf einen vorhandenen Seitenbeleg auch nicht umdatieren.
      const prev = plInfo.get(urlKey(reqUrl));
      if (info.ownHls && prev && !prev.ownHls) return;
      plInfo.set(urlKey(reqUrl), info);
      if (finalUrl && urlKey(finalUrl) !== urlKey(reqUrl)) plInfo.set(urlKey(finalUrl), info);
      while (plInfo.size > 80) plInfo.delete(plInfo.keys().next().value);
    } catch (e) {}
  }
  // Erweiterung Kadri: Ein winziges Skript IN der Seite (page.js) liest die Stream-Listen und – auf Facebook/Instagram –
  // die API-Antworten mit, die die Seite lädt, und reicht sie hierher. Im abgetrennten Bereich (Userscript im Modus
  // „content“) sieht das Skript diese Anfragen sonst nicht. Nur in der Erweiterung aktiv.
  if (IS_KADRI) {
    document.addEventListener('kadri-net', (e) => {
      // (die Seite kann solche Meldungen auch selbst schicken: nur Text, höchstens ~8 MB, sonst nichts tun)
      if (typeof e.detail !== 'string' || e.detail.length > 8e6) return;
      let d = null;
      try { d = JSON.parse(e.detail); } catch (x) { d = null; }
      if (!d || typeof d.u !== 'string' || typeof d.t !== 'string') return;
      if (d.k === 'pl') { netSeen.pl++; notePlaylist(d.u, typeof d.f === 'string' ? d.f : '', d.t); }
      else if (d.k === 'src') { netSeen.src++; if (typeof KADRI_HOOKS !== 'undefined' && KADRI_HOOKS.onSrc) KADRI_HOOKS.onSrc(d.u, d.f === 'mpd' ? 'mpd' : 'm3u8'); }
      else if (d.k === 'api' && META) { bodiesRead++; try { scanText(d.t); } catch (x) {} }
    });
  }
  // Kadri: Der Hintergrund der Erweiterung meldet Stream-Listen, die der Tab lädt – nach dem, was der Server sagt
  // („Content-Type“), also auch ohne .m3u8 im Namen und aus Hintergrund-Skripten der Seite (Worker), die sonst
  // niemand sieht. Ohne Endung bekommt die Adresse ein Kennzeichen hinter „#“ (geht nicht an den Server), damit der
  // Player sie als Stream lädt.
  if (IS_KADRI && typeof KADRI_HOOKS !== 'undefined') {
    KADRI_HOOKS.onSrc = (u, k) => {
      if (typeof u !== 'string' || !/^https?:/i.test(u) || SEGMENT_RE.test(u)) return;
      noteMediaType(u, k === 'mpd' ? 'dash' : 'hls');   // Content-Type laut Browser, auch für die Adresse ohne Kennzeichen
      if (!PLAYLIST_RE.test(u)) u += k === 'mpd' ? '#kadri.mpd' : '#kadri.m3u8';
      addSource(u);
    };
  }
  // (Die aufgehobenen Meldungen von page.js lässt sich Kadri erst ganz am Ende des Starts nachreichen – src/280: Hier sind die
  // Prüfer aus src/045 noch nicht bereit, und jede Hauptliste eingebetteter Fenster ginge still verloren.)
  // Ein beobachteter Abruf als Stück einer Darstellung eines gelesenen MPD (nur Pfad + Zeit; höchstens 3000 je Manifest)
  // (t: Antwort angekommen; s: Anfrage begonnen – S4b-4: für die Zugehörigkeit zur Medien-Epoche, src/060; null = unbekannt)
  function dashHit(info, k, t, s) {
    const m = dashMatchSegment(info.dashIdx, k);
    if (!m) return;
    if (m.init) { info.dashInit++; return; }
    info.dashHits.push({ rep: m.rep, idx: m.idx, t: t, s: typeof s === 'number' && isFinite(s) && s > 0 ? s : null, alt: m.alt || '' });
    if (info.dashHits.length > 3000) info.dashHits.shift();
  }
  // Kadris eigene Lesezugriffe auf Stücke (Vorschau, Bildvergleich: src/128 HlsPeek). Firefox fragt dabei wie die Seite, darum stehen sie
  // in der Zeitleiste der Seite. Sie sagen nichts darüber, was die Seite abspielt: nie ein Beleg. Im Zweifel (die Seite fragt dieselbe
  // Adresse im selben Augenblick) zählt auch der andere nicht.
  const dashOwn = new Map(), DASH_OWN = Object.freeze({ SLACK: 150, KEEP: 60000, MAX: 1000 });   // Adresse → [{ s, e }] Beginn und Ende, Millisekunden
  function dashOwnRead(u) {   // vor dem Abruf rufen → Funktion für danach
    let k = '';
    try { k = dashUrlKey(new URL(u, location.href).href); } catch (e) {}
    if (!k) return () => {};
    const x = { s: dashNow(), e: Infinity }, L = dashOwn.get(k) || [];
    if (dashOwn.size > DASH_OWN.MAX) dashOwn.forEach((y, j) => { if (y.every((z) => z.e < x.s - DASH_OWN.KEEP)) dashOwn.delete(j); });
    dashOwn.set(k, L.filter((z) => z.e >= x.s - DASH_OWN.KEEP).concat(x));
    return () => { x.e = dashNow() || Infinity; };
  }
  function dashIsOwn(k, s, t) {
    const L = dashOwn.get(k), q = DASH_OWN.SLACK;
    return !!L && L.some((x) => (s === null ? t >= x.s - q : s >= x.s - q && s <= x.e + q));
  }
  function dashSee(u, arrived, it, started) {
    let k = '';
    try { k = dashUrlKey(new URL(u, location.href).href); } catch (e) { return; }
    if (!k) return;
    // arrived: Antwortende (Beobachter) oder 0 (unbekannt, z. B. Mitleser beim Absenden) · started: Anfragebeginn oder fehlt
    // P0-B NO-GO B3: beide auf der Dokumentachse (Resource Timing bzw. dashNow, src/038) – nie Date.now
    const t = arrived > 0 ? arrived : dashNow();
    const s = typeof started === 'number' && isFinite(started) && started > 0 && started <= t ? started : null;
    if (dashIsOwn(k, s, t)) return;
    recentRes.push({ k: k, t: t, s: s, it: typeof it === 'string' ? it : '' });
    if (recentRes.length > 800) recentRes.shift();
    new Set(dashInfo.values()).forEach((p) => { if (p.dashIdx && p.dashIdx.reps.length) dashHit(p, k, t, s); });
  }
  // Initiator → feste Klasse (Browserwerte; Unbekanntes als „sonst“), Endung → anonExt-Klasse (src/280)
  const obsKind = (it) => (it === 'xmlhttprequest' ? 'xhr' : /^(fetch|other|video|audio|img|script|link|css|iframe|beacon|track|navigation)$/.test(it) ? it : 'sonst');
  function obsNote(u, it, t, s) {
    const a = obsKind(String(it || ''));
    let x = '?';
    try { x = anonExt(u); } catch (e) {}
    obsRes.n++;
    obsRes.total[a] = (obsRes.total[a] || 0) + 1;
    const e = { a: a, x: x, t: t };
    if (s > 0 && s <= t) e.s = s;   // Anfragebeginn, soweit Resource Timing ihn liefert (sonst gilt t, siehe resAt)
    obsRes.log.push(e);
    if (obsRes.log.length > 3000) { obsRes.log.shift(); obsRes.dropped++; }
  }
  function noteSegment(u) {
    if (PLAYLIST_RE.test(u) || !(SEGFILE_RE.test(u) || SEGMENT_RE.test(u))) return;
    if (vp && vp.mode === 'own') return;   // Stücke des eigenen Players zählen nicht
    const d = dirOf(u);
    segHits.delete(d); segHits.set(d, Date.now());
    if (segHits.size > 120) segHits.delete(segHits.keys().next().value);
  }
  // Der Stream, aus dem die Seite seit „since“ zuletzt Stücke geladen hat – als Haupt-Liste (alle Qualitäten)
  function playingStream(since) {
    const now = Date.now(), from = Math.max(since || 0, now - 30000);
    let media = null, mediaT = 0;
    segHits.forEach((t, d) => {
      if (t < from || t <= mediaT) return;
      let m = null;
      // (DASH nicht über den Ordner: dort zählen nur zugeordnete Stückfolgen je Darstellung, siehe dashBindingFor)
      plInfo.forEach((p) => { if (!p.ownHls && p.kind !== 'dash' && p.segDirs.some((sd) => d.startsWith(sd)) && (!m || p.t > m.t)) m = p; });
      if (m) { media = m; mediaT = t; }
    });
    if (!media) return null;
    const mk = urlKey(media.u);
    let master = null;
    plInfo.forEach((p) => { if (!p.ownHls && p.kids.has(mk) && (!master || p.t > master.t)) master = p; });
    let u = master ? master.u : '';
    if (!u) {   // Haupt-Liste nicht lesbar: die kurz davor (nach dem letzten Videowechsel) geladene, die nichts anderes enthält
      const near = sources.filter((s) => PLAYLIST_RE.test(s.u) && s.t >= navAt && s.t <= media.t + 500 && s.t >= media.t - 8000 && urlKey(s.u) !== mk)
        .map((s) => s.u).filter((x) => { const p = plInfo.get(urlKey(x)); return !p || (!p.kids.size && !p.segDirs.length); });
      u = rankPlaylists(near).filter((x) => /master|manifest|playlist/i.test(x))[0] || media.u;
    }
    return { u: u, dur: media.dur, live: media.live };
  }
  // Zusammenfassung eines gelesenen DASH-Manifests (src/038) zu dieser Adresse – oder null
  // S3c: was der Plan beim Helfer braucht – nur für ein an GENAU dieses Video gebundenes MPD (Aufrufer prüft die Bindung):
  // finale Adresse, Fingerabdruck, Vorprüfung und die gespielten Darstellungen seit from (Nummern in Dokumentreihenfolge,
  // häufigste zuerst, höchstens 8). null, wenn das MPD nicht (mehr) gelesen vorliegt.
  // alt: Auswahl unter mehreren Servern, die der Bildvergleich belegt hat (src/129) – sonst ergibt sie sich aus den Abrufen
  function dashOfferOf(u, from, alt) {
    let k = '';
    try { k = dashUrlKey(new URL(u, location.href).href); } catch (e) { return null; }
    const p = k && dashInfo.get(k);
    if (!p || !p.dash || p.dash.error || !p.dashFp) return null;
    if (p.dashFp.error) return { error: p.dashFp.error };
    const n = new Map();
    // P0-B NO-GO: derselbe Evidenzvertrag wie die Bindung (src/038 dashHitAdmit); ohne gültige Grenze zählt nichts
    const now = dashNow();
    (p.dashHits || []).forEach((h) => { if (dashHitAdmit(h, from, now) && Number.isInteger(h.rep) && h.rep >= 0 && h.rep <= 4095) n.set(h.rep, (n.get(h.rep) || 0) + 1); });
    const played = Array.from(n.entries()).sort((a, b) => b[1] - a[1] || a[0] - b[0]).slice(0, 8).map((x) => x[0]);
    // (urlq, S4b-8: ein Annex-I-Descriptor wirkt – nur ein Helfer mit dashdl.urlq bildet die Adressen gleich)
    const urlq = !!p.dashFp.urlq;
    if (!p.dashFp.multi) return { url: p.dashFp.url, fp: p.dashFp.fp, gate: p.dashFp.gate, played: played, urlq: urlq };
    // S4b-6: mehrere BaseURL – die Auswahl genau aus der Bindung (dieselbe Entscheidung wie dashBindDecision: nur Treffer mit
    // bekanntem Anfragebeginn ab der Epoche, je Darstellung eine Alternative, widerspruchsfrei); Vorprüfung dieser Projektion
    let why = '';
    alt = alt || '';
    if (!alt) try {
      const r = dashBindDecision({ manifests: [{ key: 'x', hits: p.dashHits || [], duration: 0, checkable: true }], from: from, video: {} }).x;
      if (r.reason === 'alt-mixed' || r.reason === 'alt-competing') why = r.reason; else alt = r.alt || '';
    } catch (e) { why = 'alt-unknown'; }
    if (!alt) return { url: p.dashFp.url, fp: p.dashFp.fp, multi: true, altError: why || 'baseurl-undetermined', gate: null, played: played, urlq: urlq };
    return { url: p.dashFp.url, fp: p.dashFp.fp, multi: true, alt: alt, gate: dashAltGate(p, alt), played: played, urlq: urlq };
  }
  // Vorprüfung einer Auswahl unter mehreren Servern – je Auswahl einmal gerechnet: das MPD ändert sich unter derselben Adresse nicht, ein neuer
  // Text ergibt ein neues info
  function dashAltGate(p, alt) {
    let gate = p.dashGateAlt && p.dashGateAlt.alt === alt ? p.dashGateAlt.gate : null;
    if (!gate) { try { gate = dashWithBudget(DASH_BUDGET.gate, () => dashGateFor(p.dashSrc.text, p.dashSrc.parsed, p.dashSrc.doc, alt)).v; } catch (e) { gate = null; } p.dashGateAlt = { alt: alt, gate: gate }; }
    return gate;
  }
  function dashSummaryOf(u) { const p = dashInfo.get(mediaIdentityKey(u)); return p && p.dash ? p.dash : null; }
  const lenTol = (d) => Math.max(4, d * 0.015);
  // Rolle einer Adresse nach den Belegen des Netzwerks (für das Quellenmodell): aus gelesenen Listen, sonst nach
  // eindeutigen Mustern für Stücke und Einzelspuren. Nur ein Hinweis für die Einordnung – nie eine Transferidentität.
  function mediaRoleHint(u) {
    if (knownMpdIdentity(u)) return 'manifest';
    const k = urlKey(u);
    if (plParts.has(k)) return plParts.get(k);
    const p = plInfo.get(k);
    // (DASH: Manifest nur, wenn genau diese Adresse – samt Query – als gültiges MPD gelesen wurde)
    if (p) return p.kind === 'dash' ? 'unknown' : p.kids.size ? 'master' : 'media-playlist';
    if (SEGMENT_RE.test(u)) return 'segment';
    try { if (isSplitTrack(u)) return 'track'; } catch (e) {}
    return 'unknown';
  }

  try {
    new PerformanceObserver((list) => {
      list.getEntries().forEach((e) => {
        const t = e.responseEnd > 0 && performance.timeOrigin ? performance.timeOrigin + e.responseEnd : 0;
        const s = performance.timeOrigin && e.startTime > 0 ? performance.timeOrigin + e.startTime : 0;
        try { obsNote(e.name, e.initiatorType, t || dashNow(), s); } catch (x) {}
        seeUrl(e.name, t, e.initiatorType, s);
      });
    }).observe({ type: 'resource', buffered: true });
    elemWatch = true;
  } catch (e) {}

  const API_RE = /graphql|\/api\//i;
  let ownFetch = null;   // Kadri für Firefox: Abruf für hls.js (window.fetch lässt sich dort nicht ersetzen und hätte Sonderrechte)
  let rawFetch = null;   // ungehaktes fetch – für eigene Abfragen, die NICHT mitgelesen werden sollen
  try {
    // Antwort mitlesen, aber höchstens max Zeichen: zu Große gar nicht erst ganz einlesen (Länge vorab, sonst Stück für
    // Stück und abbrechen)
    const readCapped = (r, max) => {
      try {
        if (+(r.headers.get('content-length') || 0) > max) return Promise.resolve('');
        const c = r.clone();
        if (!c.body || !c.body.getReader || typeof TextDecoder !== 'function') return c.text().then((t) => (t.length > max ? '' : t));
        const rd = c.body.getReader(), dec = new TextDecoder();
        let out = '', n = 0;
        const pump = () => rd.read().then(({ done, value }) => {
          if (done) return out + dec.decode();
          n += value.length;
          if (n > max) { rd.cancel().catch(() => {}); return ''; }
          out += dec.decode(value, { stream: true });
          return pump();
        });
        return pump();
      } catch (e) { return Promise.resolve(''); }
    };
    const of = GECKO_OWN ? KADRI_HOOKS.pageFetch : window.fetch;
    rawFetch = of ? of.bind(window) : null;
    // Firefox: Abfragen eines Erweiterungs-Skripts laufen sonst als Erweiterung (andere Herkunft) –
    // content.fetch fragt wie die Seite selbst (nötig z. B. für Instagram/TikTok)
    // (Kadri für Firefox: firefox/prelude.js pageFetch, derselbe Weg mit eigenen Kopien der Bytes)
    try { if (!GECKO_OWN && typeof content !== 'undefined' && content && typeof content.fetch === 'function') rawFetch = content.fetch.bind(content); } catch (e) {}
    if (of) {
      const seenFetch = function (input) {
        let u = '';
        // (beim Absenden: der Anfragebeginn ist JETZT – ausdrücklich übergeben, nicht aus der Ankunft geschätzt)
        const ownHls = ownHlsRequests.has(input);
        try {
          u = typeof input === 'string' ? input : (input && input.url) || '';
          if (ownHls) dashSee(u, 0, '', dashNow()); else seeUrl(u, 0, '', dashNow());
        } catch (e) {}
        const p = of.apply(this, arguments);
        if (PLAYLIST_RE.test(u)) p.then((res) => { if (res && res.ok) readCapped(res, 4e6).then((t) => { if (t) notePlaylist(u, res.url, t, ownHls); }, () => {}); }, () => {});
        if (META && API_RE.test(u)) {
          p.then((res) => { if (res) readCapped(res, 8e6).then((t) => { if (t) { bodiesRead++; scanText(t); } }, () => {}); }, () => {});
        }
        return p;
      };
      if (GECKO_OWN) ownFetch = seenFetch; else window.fetch = seenFetch;
    }
    const oo = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function (m, url) {
      try {
        const u = String(url);
        seeUrl(u, 0, '', dashNow());   // (beim Öffnen/Absenden: Anfragebeginn jetzt, Dokumentachse)
        if (PLAYLIST_RE.test(u)) {
          this.addEventListener('load', function () {
            try { if (this.status < 400 && (!this.responseType || this.responseType === 'text')) notePlaylist(new URL(u, location.href).href, this.responseURL, this.responseText); } catch (e) {}
          });
        }
        if (META && API_RE.test(u)) {
          this.addEventListener('load', function () {
            try {
              bodiesRead++;
              if (!this.responseType || this.responseType === 'text') scanText(this.responseText);
              else if (this.responseType === 'json') walk(this.response, [], 0);
            } catch (e) {}
          });
        }
      } catch (e) {}
      return oo.apply(this, arguments);
    };
  } catch (e) {}

  // Wechsel zu einem anderen Video OHNE Neuladen (ARD, YouTube & Co. tauschen nur den Stream im selben Player):
  // Ab hier gelten nur noch Adressen, die danach geladen wurden. Als Zeitpunkt zählt das letzte Mal, dass noch die
  // alte Adresse zu sehen war (nicht erst die Prüfung danach) – so fällt nichts Neues heraus.
  const hrefKey = () => location.href.split('#')[0];
  let lastHref = hrefKey(), hrefSeenAt = Date.now();
  function checkNav() {
    const now = Date.now(), h = hrefKey();
    if (h !== lastHref) { lastHref = h; navAt = Math.max(navAt, hrefSeenAt - 300); try { dashNavMark(); } catch (e) {} }   // (DASH: neue Epochengeneration, src/060)
    hrefSeenAt = now;
  }
  addEventListener('popstate', () => setTimeout(checkNav, 0));

  function recent() {
    const r = sources.filter((s) => s.t >= navAt);
    return (r.length ? r : sources).map((s) => s.u);
  }

