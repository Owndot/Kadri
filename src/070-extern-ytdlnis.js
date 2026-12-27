  // ---------- An externen Player übergeben ----------
  function intentUrl(u, pkg, fallback) {
    const x = new URL(u);
    const title = (pageTitle() || 'Video').slice(0, 120);
    return 'intent://' + x.host + x.pathname + x.search +
      '#Intent;scheme=' + x.protocol.slice(0, -1) +
      ';action=android.intent.action.VIEW;type=video/*;' +
      (pkg ? 'package=' + pkg + ';' : '') +
      (fallback ? 'S.browser_fallback_url=' + encodeURIComponent(fallback) + ';' : '') +
      'S.title=' + encodeURIComponent(title) + ';end';
  }
  // YTDLnis nimmt Links jeder Seite direkt an (als "Video ansehen" mit Paketname) – ohne Teilen-Menü.
  // Ist YTDLnis nicht installiert, öffnet sich dessen Download-Seite.
  const YTDLNIS = 'com.deniscerri.ytdl';
  function toYtdlnis(link, allowed = mediaOutputFor(link)) {
    return openExternal(link, null, YTDLNIS, 'An YTDLnis übergeben …', 'https://github.com/deniscerri/ytdlnis/releases/latest', allowed);
  }
  // ---------- Seite A: komplette MP4-Dateien mit Ton über die eigene Abfrage der Seite ----------
  // (Seite A wird am Hash der zweiten Domain-Ebene erkannt, Endung com/org/net – der Name steht nicht im Quelltext)
  // (der HLS-Stream ist dort an den Web-Player gebunden und bleibt im externen Player schwarz)
  const siteLabelHash = (host) => {
    const p = String(host || '').toLowerCase().replace(/\.$/, '').split('.');
    let x = 0x811c9dc5;
    for (const ch of p.length >= 2 ? p[p.length - 2] : '') { x ^= ch.charCodeAt(0); x = Math.imul(x, 0x01000193) >>> 0; }
    return p.length >= 2 && /^(com|org|net)$/.test(p[p.length - 1]) ? x : 0;
  };
  const PH = siteLabelHash(location.hostname) === 0x507a797;   // Seite A
  let phCache = null, phPending = null, phLog = '-', phHref = '';
  function phMp4() {
    if (!PH) return null;
    if (phHref !== location.href) { phHref = location.href; phCache = null; phPending = null; }   // anderes Video
    if (phCache) return null;
    if (phPending) return phPending;
    let api = '';
    const sc = document.getElementsByTagName('script');
    for (let i = 0; i < sc.length && !api; i++) {
      const t = sc[i].textContent;
      if (!t || t.indexOf('get_media') < 0) continue;
      const m = t.match(/"videoUrl"\s*:\s*"(https?:[^"]*get_media[^"]*)"/);
      if (m) api = unesc(m[1]);
    }
    if (!api) { phLog = 'keine MP4-Abfrage auf der Seite gefunden'; phCache = []; return null; }
    phPending = fetch(api, { credentials: 'include' })
      .then((r) => r.json())
      .then((arr) => {
        const list = (Array.isArray(arr) ? arr : [])
          .filter((x) => x && typeof x.videoUrl === 'string' && x.videoUrl && (x.format === 'mp4' || /\.mp4/i.test(x.videoUrl)))
          .map((x) => ({ u: x.videoUrl, res: parseInt(Array.isArray(x.quality) ? x.quality[0] : x.quality, 10) || 0 }))
          .sort((a, b) => b.res - a.res);
        phCache = list;
        phLog = list.length ? list.length + ' MP4 gefunden (max ' + list[0].res + 'p)' : 'Abfrage ohne MP4';
        phPending = null;
        return list;
      })
      .catch((e) => { phLog = 'Fehler'; phCache = []; phPending = null; return []; });
    return phPending;
  }

  let lastOpen = { v: null, t: 0, idx: 0 };
  let lastResolve = '-';

  // Gehört die Adresse zur Seite selbst (gleiche Domain)? Dann ist sie oft an die Browser-Sitzung gebunden.
  // „Gleiche Seite?“ – für Anmeldung (Cookies) und Helfer-Freigaben. Zweistufige Endungen (co.uk …) und Adressen, unter
  // denen viele FREMDE Betreiber eigene Seiten haben (github.io, netlify.app …), zählen als eigene Endung:
  // angreifer.github.io und opfer.github.io sind verschiedene Seiten.
  const SHARED_SUFFIX = ['github.io', 'gitlab.io', 'netlify.app', 'vercel.app', 'pages.dev', 'workers.dev', 'web.app', 'firebaseapp.com',
    'herokuapp.com', 'appspot.com', 'blogspot.com', 'azurewebsites.net', 'cloudfront.net', 's3.amazonaws.com', 'onrender.com', 'fly.dev',
    'glitch.me', 'repl.co', 'surge.sh', 'ngrok.io', 'ngrok-free.app', 'duckdns.org', 'myshopify.com', 'wixsite.com', 'wordpress.com',
    'tumblr.com', 'neocities.org', 'r2.dev', 'b-cdn.net', 'translate.goog', 'carrd.co', 'webflow.io', 'framer.app', 'notion.site'];
  // H1-Vertragsabschluss: In Kadri gibt es die Public Suffix List auch hier (tools/build.js bettet vendor/psl.js ein) –
  // dieselbe Site-Entscheidung wie der Hintergrund für alle Aufrufer. Die kurze Liste unten gilt nur ohne sie (Userscript).
  // H1-Mandantengrenzen: SHARED_SUFFIX ist zugleich die einzige Quelle der Mandantengrenzen in vendor/psl.js
  // (tools/make-psl.js übernimmt sie als zusätzliche Regeln; die strengere Trennung gilt). Nach jeder Änderung der Liste
  // node tools/make-psl.js – sonst schlägt tests/psl_release_check.js fehl.
  function baseDomain(host) {
    if (typeof pslBase === 'function') return pslBase(host);
    const h = String(host || '').toLowerCase().replace(/\.$/, '');
    if (/^[\d.]+$/.test(h) || h.indexOf(':') >= 0) return h;   // IP-Adresse: nur sie selbst
    const p = h.split('.');
    for (const s of SHARED_SUFFIX) if (h === s || h.endsWith('.' + s)) return p.slice(-(s.split('.').length + 1)).join('.');
    // co.uk, com.au, … (zweite Stufe kurz, Land zweistellig)
    return p.length > 2 && p[p.length - 1].length === 2 && p[p.length - 2].length <= 3 ? p.slice(-3).join('.') : p.slice(-2).join('.');
  }
  // Sitzungswunsch der Aufrufer (H1-Vertragsabschluss): true nur für ein Ziel der eigenen Site (PSL, wie der Hintergrund).
  // Jeder Aufrufer setzt damit anonymous ausdrücklich: anonymous: !ownSite(u). Ob die Sitzung dann zulässig ist (Grenze,
  // Kontext, Schema …), entscheidet der Hintergrund – sonst lehnt er vor dem Abruf ab, nie still anonym.
  function ownSite(u) {
    try { const h = new URL(u, location.href).hostname, s = baseDomain(location.hostname); return !!h && !!s && baseDomain(h) === s; } catch (e) { return false; }
  }
  // Firefox: Der Hintergrund kann dort nicht sicher feststellen, dass ein Auftrag aus dem gerade sichtbaren Dokument kommt, und nimmt darum
  // keinen mit Anmeldung an. Kadri stellt dort von vornherein nur Aufträge ohne Anmeldung – es gibt keinen zweiten Versuch.
  const sessionWish = (u) => !GECKO_OWN && ownSite(u);
  function needsResolve(u) {
    if (!u || PLAYLIST_RE.test(u) || META) return false;
    const h = hostOf(u);
    return !!h && baseDomain(h) === baseDomain(location.hostname);
  }
  // Strict origin comparison includes scheme and effective port. Never alter the media URL.
  function mediaReferrer(url, page = location.href, automaticRedirects = !IS_KADRI) {
    try {
      const source = new URL(page), target = new URL(url);
      if (!/^https?:$/.test(source.protocol) || !/^https?:$/.test(target.protocol) ||
          source.protocol === 'https:' && target.protocol === 'http:') return '';
      source.username = ''; source.password = ''; source.hash = '';
      // GM transports cannot portably recompute custom headers at every redirect.
      // HTTPS sources therefore send none; HTTP sources send at most their origin.
      if (automaticRedirects) return source.protocol === 'https:' ? '' : source.origin + '/';
      return source.origin === target.origin ? source.href : source.origin + '/';
    } catch (e) { return ''; }
  }
  // Violentmonkey/Tampermonkey: darf Weiterleitungen zu anderen Servern verfolgen und die Endadresse lesen
  function gmXhr() {
    try { if (typeof GM_xmlhttpRequest === 'function') return GM_xmlhttpRequest; } catch (e) {}
    try { if (typeof GM !== 'undefined' && GM && typeof GM.xmlHttpRequest === 'function') return GM.xmlHttpRequest; } catch (e) {}
    return null;
  }
