  // ---------- 3) Passende Quelle für GENAU dieses Video finden ----------
  const FB_ID_RE = /(?:\/videos\/(?:vb\.\d+\/)?(?:[^\/?#]+\/)?|\/reels?\/|[?&]v=|video_id=|story_fbid=)(\d{6,})/g;
  const IG_ID_RE = /\/(?:p|reels?|tv)\/([A-Za-z0-9_-]{5,})/g;
  function idsIn(s, out) {
    if (!s) return;
    let m;
    FB_ID_RE.lastIndex = 0; while ((m = FB_ID_RE.exec(s))) out.push(m[1]);
    IG_ID_RE.lastIndex = 0; while ((m = IG_ID_RE.exec(s))) out.push(m[1]);
  }

  function srcOf(v) {
    if (!v) return '';
    const s = v.currentSrc || v.src || ((v.querySelector && v.querySelector('source[src]')) || {}).src || '';
    if (!/^https?:/i.test(s)) return '';
    if (isSplitTrack(s)) return '';
    return s;
  }

  // Alle Videoadressen im Beitrag rund um das Video sammeln und einordnen:
  // full = komplett mit Ton, split = nur Bild- oder Tonspur, unknown = unklar
  const URL_G = /https?:(?:\\?\/){2}[^"'\s<>]+?\.(?:m3u8|mpd|mp4)(?:[?#][^"'\s<>]*)?/gi;
  function classify(u) {
    const raw = efgInfo(u);
    const info = raw.toLowerCase();
    let j = {};
    try { j = JSON.parse(raw) || {}; } catch (e) {}
    const tag = String(j.vencode_tag || encTag(u) || '');
    let kind = 'unknown';
    if (SEGMENT_RE.test(u)) kind = 'split';
    else if (info.indexOf('progressive') >= 0) kind = 'full';
    else if (/dash|audio|video_only/.test(info)) kind = 'split';
    // Auflösung aus der Kennung lesen, z. B. "…C3.720.dash_h264…_720p" oder "…_360p"
    let res = 0;
    const rms = tag.match(/(\d{3,4})p/g);
    if (rms) res = Math.max.apply(null, rms.map((x) => parseInt(x, 10)));
    if (!res) { const rd = tag.match(/\.(\d{3,4})\./); if (rd) res = +rd[1]; }
    if (!res && /(^|[^a-z])hd([^a-z]|$)/.test(tag.toLowerCase())) res = 720;
    if (!res && /(^|[^a-z])sd([^a-z]|$)/.test(tag.toLowerCase())) res = 360;
    // Welches Video? (dieselbe ID = dasselbe Video in anderer Qualität)
    const asset = String(j.xpv_asset_id || j.asset_id || j.video_id || '') || '';
    return { u: u, tag: tag, kind: kind, res: res, br: +j.bitrate || 0, asset: asset === 'null' ? '' : asset };
  }
  function cleanUrl(s) {
    return unesc(s.split(/&quot;|&#0?39;|&#x27;|&lt;|&gt;/)[0]).replace(/\\+$/, '');
  }
  function collectUrls(text, out, seen, from) {
    if (!text || text.length < 12 || text.indexOf('http') < 0) return;
    URL_G.lastIndex = 0;
    let m;
    while ((m = URL_G.exec(text)) && out.length < 400) {
      const u = cleanUrl(m[0]);
      if (!MEDIA_RE.test(u)) continue;
      if (seen.has(u)) continue;
      seen.add(u);
      const c = classify(u);
      c.from = from;   // nur Herkunftskategorie, kein Ausschnitt aus der Seite
      out.push(c);
    }
  }
  function scanElement(container, out, seen, skipVideo) {
    const els = [container].concat(Array.from(container.getElementsByTagName('*')).slice(0, 4000));
    for (const el of els) {
      const at = el.attributes;
      if (at) for (let j = 0; j < at.length; j++) {
        if (el === skipVideo && /^(src|currentsrc)$/i.test(at[j].name)) continue;
        collectUrls(at[j].value, out, seen, 'Attribut');
      }
      if (el.tagName === 'SCRIPT') collectUrls(el.textContent, out, seen, 'script');
    }
  }

  let lastNear = [];
  const byQuality = (a, b) => (b.res - a.res) || (b.br - a.br);
  // Die ganze Seite nach Video-Adressen durchsuchen – auf großen Seiten (Facebook: viele MB) teuer. Darum nur einmal
  // (der Seitentext enthält auch die Skripte) und das Ergebnis 1,5 s lang merken: beim Öffnen fragt der Player mehrmals.
  let wholeMemo = { at: 0, href: '', n: -1, list: [] };
  function scanWholePage(out, seen) {
    const now = Date.now(), n = document.getElementsByTagName('*').length;
    if (now - wholeMemo.at > 1500 || wholeMemo.href !== location.href || wholeMemo.n !== n) {
      const list = [];
      try { collectUrls(document.documentElement.innerHTML, list, new Set(), 'seite'); } catch (e) {}
      wholeMemo = { at: now, href: location.href, n: n, list: list };
    }
    for (const c of wholeMemo.list) {
      if (out.length >= 400) break;
      if (seen.has(c.u)) continue;
      seen.add(c.u); out.push(Object.assign({}, c));
    }
  }
  // ---------- Facebook: HD-Version mit Ton im Hintergrund nachladen ----------
  const hdCache = new Map();    // Video-ID (asset) -> {found, best, tries, at}
  const hdPending = new Map();  // Video-ID -> Promise
  let hdLog = '-';
  function videoIdsFor(v) {
    const ids = [];
    if (v) metaFor(v, ids);
    return ids.filter((x) => /^\d{12,}$/.test(x));
  }
  function fetchHD(v) {
    if (vp || !v || !/(^|\.)facebook\.com$/i.test(location.hostname)) return null;
    const generation = playerGeneration;
    const since = startAt.get(v) || 0;
    const af = assetFor(v), asset = af.asset;
    if (!asset) { hdLog = 'kein laufendes Video erkannt'; return null; }
    if (!af.sure && hitCount(asset, since) < 2) { hdLog = 'Video wird noch erkannt …'; return null; }   // erst sicher sein, welches Video läuft
    if (hdPending.has(asset)) return hdPending.get(asset);
    const prev = hdCache.get(asset);
    // HD schon da, oder 3× versucht, oder letzter Versuch < 8 s her: nicht nochmal suchen
    if (prev && (prev.best >= 720 || prev.tries >= 3 || Date.now() - prev.at < 8000)) return null;
    const ids = videoIdsFor(v);
    const paths = [];
    const own = ids.indexOf(asset) >= 0 ? [asset].concat(ids.filter((x) => x !== asset)) : ids;   // eigene Seite zuerst
    own.slice(0, 3).forEach((id) => paths.push('/reel/' + id + '/', '/watch/?v=' + id, '/video.php?v=' + id, '/' + id));
    if (!paths.length) { hdLog = 'keine Video-ID zum Nachladen gefunden'; return null; }
    const p = (async () => {
      const found = prev ? prev.found.slice() : [];
      for (const path of paths) {
        // Die Suche darf ihren begonnenen Versuch auswerten. Keine weiteren
        // Sitzungsabrufe aus der Vorbereitung nach Start eines Players.
        if (generation !== playerGeneration || vp) break;
        const logPath = path.split('?')[0];
        try {
          const res = await fetch(location.origin + path, { credentials: 'same-origin', redirect: 'error' });
          if (!res.ok) { hdLog = logPath + ': HTTP ' + res.status; continue; }
          const text = await res.text();
          const out = [], seen = new Set();
          collectUrls(text, out, seen, 'nachgeladen');
          let mine = out.filter((c) => c.asset === asset && c.kind === 'full');
          // HD-Adressen ohne Video-ID-Kennung über die Seitendaten zuordnen
          scanText(text);
          // Nur die eigene Video-ID: die Seite enthält im Reels-Feed auch die nächsten (vorgeladenen) Reels –
          // deren HD-Adressen gehören zu einem ANDEREN Video
          ids.filter((id) => id === asset).forEach((id) => {
            const e = metaMap.get(id);
            if (!e) return;
            [e.hd, e.sd].filter(Boolean).forEach((u) => {
              if (mine.some((c) => c.u === u)) return;
              const c = classify(u);
              if (c.kind === 'split') return;
              if (c.asset && c.asset !== asset) return;   // Adresse sagt selbst: anderes Video
              c.kind = 'full';
              if (!c.res) c.res = u === e.hd ? 720 : 360;
              c.from = 'nachgeladen';
              mine.push(c);
            });
          });
          hdLog = logPath + ': ' + out.length + ' Adressen, ' + mine.length + ' passend' +
            (mine.length ? ', max ' + Math.max.apply(null, mine.map((c) => c.res)) + 'p' : '');
          mine.forEach((c) => { if (!found.some((f) => f.u === c.u)) found.push(c); });
          if (found.some((f) => f.res >= 720)) break;     // HD gefunden – fertig; sonst nächste Seite probieren
        } catch (e) { hdLog = logPath + ': Fehler'; }
      }
      for (let i = found.length - 1; i >= 0; i--) if (found[i].asset && found[i].asset !== asset) found.splice(i, 1);
      const best = found.length ? Math.max.apply(null, found.map((f) => f.res)) : 0;
      hdCache.set(asset, { found: found, best: best, tries: (prev ? prev.tries : 0) + 1, at: Date.now() });
      hdPending.delete(asset);
      return found;
    })();
    hdPending.set(asset, p);
    return p;
  }

  // ---------- Facebook/Instagram: fertige Datei zu genau dem Video, das gerade als Datenstrom läuft ----------
  // Am Element steht dann nur „blob:“. Bewiesen wird die Zuordnung über die Video-Kennung (asset): Die Stücke, die in dieses
  // Element eingespeist werden, tragen sie in ihrer Adresse, die fertige Datei mit Ton ebenso. Einmal sicher erkannt, gilt sie
  // für genau diese Quelle des Elements (gleiche blob-Adresse, gleiche Länge) – ein kurzes Reel ist schnell ganz geladen, danach
  // kommen keine Stücke mehr. Nähe auf der Seite, Reihenfolge oder „zuletzt geladen“ zählen nie.
  // strong: Beleg am Element selbst (Beitrag oder Puffer). Nur aus der Menge des Netzverkehrs erschlossen: Dann muss
  // zusätzlich die Länge laut Datei zur Wiedergabe passen. Eine widersprechende Länge schließt immer aus.
  const assetSeen = new WeakMap();   // Video-Element -> { src, dur, asset, strong }
  function playingAsset(v) {
    if (!META || !v || v.srcObject || v.error || !v.currentSrc) return null;
    const dur = isFinite(v.duration) && v.duration > 0 ? v.duration : 0;
    if (/^https?:/i.test(v.currentSrc)) {
      const a = isSplitTrack(v.currentSrc) ? '' : assetOf(v.currentSrc);
      return a ? { asset: a, strong: true, dur: dur } : null;   // die gespielte Datei nennt sich selbst
    }
    if (!/^blob:/i.test(v.currentSrc)) return null;
    let m = assetSeen.get(v) || null;
    if (m && (m.src !== v.currentSrc || (m.dur && dur && Math.abs(m.dur - dur) > 1))) m = null;
    const af = assetFor(v);
    if (af.sure && af.asset) {
      const strong = !/^Netzwerk/.test(af.via);
      if (!m || (strong && (!m.strong || m.asset !== af.asset))) m = { src: v.currentSrc, dur: dur, asset: af.asset, strong: strong };
    }
    if (m && !m.dur) m.dur = dur;
    if (m) assetSeen.set(v, m); else assetSeen.delete(v);
    return m ? { asset: m.asset, strong: m.strong, dur: dur } : null;
  }
  const efgSeconds = (u) => { try { const n = +(JSON.parse(efgInfo(u) || '{}') || {}).duration_s; return n > 0 ? n : 0; } catch (e) { return 0; } };
  function assetFiles(v) {
    const p = playingAsset(v);
    if (!p) return [];
    const e = metaMap.get(p.asset) || {}, urls = new Set(assetIndex.get(p.asset) || []);
    [e.hd, e.sd].forEach((u) => { if (u) urls.add(u); });
    ((hdCache.get(p.asset) || {}).found || []).forEach((c) => urls.add(c.u));
    if (!urls.size) { const all = []; scanWholePage(all, new Set()); all.forEach((c) => { if (c.asset === p.asset) urls.add(c.u); }); }
    const out = [];
    urls.forEach((u) => {
      const c = classify(u), s = efgSeconds(u);
      if (c.kind === 'split' || isSplitTrack(u) || (c.asset && c.asset !== p.asset) || !mediaUrlOk(u) || mediaKindOf(u, '') !== 'mp4') return;
      if (s && p.dur && Math.abs(s - p.dur) > Math.max(2, p.dur * 0.02)) return;
      if (!p.strong && !(s && p.dur)) return;
      out.push({ u: u, res: c.res || (u === e.hd ? 720 : u === e.sd ? 360 : 0), br: c.br });
    });
    return out.sort(byQuality).filter((x, i, l) => !x.res || l.findIndex((y) => y.res === x.res) === i).slice(0, 4);
  }

  let lastVia = '';
  function qualityResult(group, via) {
    const full = group.filter((c) => c.kind === 'full').sort(byQuality);
    if (!full.length) return null;
    const q = [];
    full.forEach((c) => { if (!q.some((x) => x.res === c.res && x.res)) q.push(c); });
    const splitMax = Math.max.apply(null, [0].concat(group.filter((c) => c.kind === 'split').map((c) => c.res)));
    lastVia = via;
    return { best: q[0].u, alt: '', qualities: q, splitMax: splitMax > q[0].res ? splitMax : 0,
      how: 'mit Ton' + (q[0].res ? ' · ' + q[0].res + 'p' : '') };
  }
  function mediaNear(v) {
    lastVia = '';
    lastNear = [];
    const out = [], seen = new Set();

    // 1) Sicherster Weg: das Video, das der Web-Player gerade lädt (Video-ID aus dem Netzwerk)
    // Nur wenn dieses Video das einzige ist oder gerade selbst läuft – sonst gehört der Netzwerkverkehr evtl. zu einem anderen
    const af = META && (countEligible() <= 1 || !v.paused) ? assetFor(v) : { asset: '', sure: false };
    const byAsset = (asset, via) => {
      scanWholePage(out, seen);
      const mine = out.filter((c) => c.asset === asset);
      ((hdCache.get(asset) || {}).found || []).forEach((c) => { if ((!c.asset || c.asset === asset) && !mine.some((x) => x.u === c.u)) mine.push(c); });
      lastNear = mine;
      const res = qualityResult(mine, via);
      return res || (mine.length ? 'split' : null);
    };
    if (af.asset && af.sure) {
      const res = byAsset(af.asset, 'laufendes Video');
      if (res === 'split') return null;   // nur Spuren ohne Ton für genau dieses Video
      if (res) return res;
    }
    // Unsicher (z. B. Reels: mehrere Videos gleichzeitig vorgeladen)? Erst direkt am Video schauen, raten nur zuletzt.
    const near = localNear(v);
    if (near) return near;
    if (af.asset && !af.sure) {
      const res = byAsset(af.asset, 'laufendes Video (unsicher)');
      if (res && res !== 'split') return res;
    }
    return localNear.fallback || null;
  }
  // 2) Nur die direkte Umgebung des Videos, Ebene für Ebene von innen nach außen
  function localNear(v) {
    localNear.fallback = null;
    const out = [], seen = new Set();

    const local = [], lseen = new Set();
    let el = v;
    for (let lvl = 0; el && el.nodeType === 1 && lvl < 10; lvl++, el = el.parentElement) {
      if (lvl > 0 && el.getElementsByTagName('video').length > 1) break;
      const before = local.length;
      scanElement(el, local, lseen, v);
      if (local.length === before) continue;
      const full = local.filter((c) => c.kind === 'full');
      const ids = new Set(local.filter((c) => c.asset).map((c) => c.asset));
      if (ids.size > 1) break;                 // hier beginnen schon andere Videos – lieber aufhören
      if (full.length) {
        lastNear = local.slice();
        // Gleiche Video-ID: weitere Qualitäten dieses Videos auf der Seite einsammeln
        const id = ids.size ? Array.from(ids)[0] : '';
        if (id) {
          scanWholePage(out, seen);
          const all = local.concat(out.filter((c) => c.asset === id && !lseen.has(c.u)));
          lastNear = all;
          return qualityResult(all, 'Beitrag');
        }
        return qualityResult(local, 'Beitrag');
      }
    }
    if (!lastNear.length) lastNear = local;
    const unk = local.filter((c) => c.kind === 'unknown');
    if (unk.length === 1) localNear.fallback = { best: unk[0].u, alt: '', how: 'Seitendaten' };
    return null;
  }

  function metaFor(v, idsOut) {
    if (!META) return null;
    scanScripts();
    const check = (ids) => {
      for (const id of ids) {
        if (!idsOut.includes(id)) idsOut.push(id);
        if (metaMap.has(id)) { metaFor.lastId = id; return metaMap.get(id); }
      }
      return null;
    };
    metaFor.lastId = '';
    let el = v;
    for (let lvl = 0; el && el.nodeType === 1 && lvl < 18; lvl++, el = el.parentElement) {
      if (lvl > 0 && el.getElementsByTagName('video').length > 1) break;   // weiter oben liegen schon andere Beiträge
      const ids = [];
      const at = el.attributes;
      for (let j = 0; j < at.length; j++) {
        const val = at[j].value;
        if (/^\d{8,}$/.test(val)) ids.push(val);
        else if (val.length < 5000) {
          idsIn(val, ids);
          const jm = val.match(/"video_?id"\s*:\s*"?(\d{6,})/i);
          if (jm) ids.push(jm[1]);
        }
      }
      if (lvl > 0) {
        const as = el.querySelectorAll('a[href]');
        for (let i = 0; i < as.length && i < 60; i++) idsIn(as[i].getAttribute('href'), ids);
      }
      const hit = check(ids);
      if (hit) return hit;
    }
    const ids = [];
    idsIn(location.href, ids);
    return check(ids);
  }

  const startAt = new WeakMap();
  document.addEventListener('loadstart', (e) => { const v = e.target; if (v && v.tagName === 'VIDEO') startAt.set(v, Date.now()); }, true);
  document.addEventListener('play', (e) => { const v = e.target; if (v && v.tagName === 'VIDEO' && !startAt.has(v)) startAt.set(v, Date.now()); }, true);
  // ---------- DASH (S2): Bindung eines gelesenen MPD an dieses Video – nur über Stückfolgen (src/038 dashBindDecision) ----------
  // Gezählt werden Abrufe dieses Fensters seit dem Beginn der aktuellen Medienepoche (loadstart/emptied, Beobachtung, Quellwechsel;
  // nach Seitenwechsel neu),
  // die genau auf die Stück-Adressen einer Darstellung passen. Grenzen (bewusst nicht umgangen):
  //  - Abrufe aus Web-Workern erscheinen nicht in der Ressourcen-Zeitleiste dieses Fensters → keine Treffer → ambiguous.
  //  - Getarnte Stücke (andere Endung, z. B. .jpg) zählen nur, wenn das MPD genau diese Adressen beschreibt; liefert die Seite
  //    Stücke unter anderen Adressen (eigene Umleitung, Blob, Proxy) → keine Treffer → ambiguous.
  //  - SegmentBase/Einzeldatei (Byte-Bereiche derselben Datei): keine Stückfolge erkennbar → ambiguous (nicht-pruefbar).
  //  - Kein Startzeitpunkt bekannt (Kadri erst nach dem Laden im Fenster gestartet): gezählt wird erst ab dem Beobachtungsbeginn
  //    (P0-B NO-GO B3, siehe Medien-Epoche unten) – nie ab dem Seitenstart.
  // ---------- S4b-4: Medien-Epoche je Videoelement (Beginn des aktuellen Mediums) ----------
  // Ein neues Medium im Element (neue MediaSource/Blob-Quelle, neue Datei) beginnt mit loadstart. Gemessen (Desktop-Chromium,
  // eigener Player, dash.js, Shaka, auch im iframe): jedes Init-/Medienstück wird 0–78 ms NACH dem loadstart seines Mediums
  // angefragt, keines davor. Darum zählen für die Bindung nur Abrufe, die nach dem Epochenbeginn ANGEFRAGT wurden
  // (Anfragebeginn, nicht Antwortende – ein vorher begonnener, verspätet eintreffender Abruf gehört zum alten Medium).
  // P0-B NO-GO B3: Identität und Zeit einer Epoche sind getrennt.
  //  - Identität: monotone Generation (dashGenSeq) – JEDE neue Epoche erhält eine neue Generation, auch bei gleicher
  //    Millisekunde, gleicher Quelle oder zurückgestellter Uhr. Zeitstempel (at/by) sind nie die Identität.
  //  - Zeit: dokumentbezogene monotone Achse dashNow() (src/038) – dieselbe wie Resource Timing; nie Date.now.
  //  - safe: nur eine Epoche, deren Beginn der Browser selbst belegt (vertrauenswürdiges loadstart/emptied) oder Kadri selbst
  //    beobachtet hat (Beobachtungsbeginn, Quellwechsel, Seitenwechsel), erlaubt POSITIVE Evidenz. Synthetische Ereignisse der
  //    Seite (isTrusted false) beenden die laufende Epoche (restriktiv), erlauben aber keine Treffer, bis ein echtes Ereignis
  //    oder ein beobachteter Quellwechsel folgt. Eine gebrochene Zeitachse macht jede Epoche des Dokuments unsicher.
  //  - Grenze: loadstart/emptied → genau dieser Zeitpunkt; nicht gesehen (Shadow-DOM, unterdrückt, späte Injektion) →
  //    Beobachtungsbeginn ('beobachtet') bzw. erster Blick auf eine geänderte Quelle ('quellwechsel', auch '' → Quelle);
  //    gefundene Elemente erhalten eigene Listener (Ereignisse im Shadow-DOM erreichen das Dokument nicht).
  //  - kadri-ls (page.js, seitengesteuert) ist NUR Diagnose: keine Rückdatierung, keine Übernahme, nie ein Treffer.
  //  - Seitenwechsel (src/040 checkNav → dashNavMark): neue Generation 'navigation' ab dem Erkennen; sie übernimmt die
  //    Unsicherheit der vorigen Epoche (H3 N-B3-2) und macht sie nie selbst wieder sicher.
  //  Zugehörigkeit eines Abrufs: src/038 dashHitAdmit (Anfragebeginn streng nach der Grenze, Antwortende nicht in der Zukunft).
  const dashEpoch = new WeakMap(), dashEpochLs = new WeakMap(), dashEpochEv = new WeakSet(), dashEpochEl = new WeakSet();
  let dashGenSeq = 0, dashNavGen = 0, dashNavT = 0;
  const dashSrcOf = (v) => { try { return String(v.currentSrc || ''); } catch (e) { return ''; } };
  function dashEpochNew(v, by, safe, src) {
    const broken0 = dashClockBroken, t = dashNow();
    const r = { gen: ++dashGenSeq, t: t, by: by, src: src, nav: dashNavGen, safe: !!safe && isFinite(t) && !broken0 && !dashClockBroken };
    dashEpoch.set(v, r);
    return r;
  }
  function dashEpochEvent(e) {
    const v = e && e.target;
    if (!v || v.tagName !== 'VIDEO' || dashEpochEv.has(e)) return;
    dashEpochEv.add(e);
    dashEpochWatch(v);
    // synthetisch (dispatchEvent der Seite): nur restriktiv – neue Generation, keine positive Evidenz
    if (e.isTrusted === false) dashEpochNew(v, 'seite-' + e.type, false, dashSrcOf(v));
    else dashEpochNew(v, e.type, true, dashSrcOf(v));
  }
  ['loadstart', 'emptied'].forEach((ty) => document.addEventListener(ty, dashEpochEvent, true));
  // Listener am Element selbst (Shadow-DOM: nicht komponierte Medienereignisse erreichen das Dokument nicht)
  function dashEpochWatch(v) {
    if (dashEpochEl.has(v)) return;
    dashEpochEl.add(v);
    try { ['loadstart', 'emptied'].forEach((ty) => v.addEventListener(ty, dashEpochEvent, false)); } catch (e) {}
    try { dashProofWatch(v); } catch (e) {}   // Pufferkanten von Anfang an mitlesen (src/062)
  }
  document.addEventListener('kadri-ls', (e) => {
    const v = e.target;
    if (!v || v.tagName !== 'VIDEO') return;
    const d = dashEpochLs.get(v) || { n: 0 };
    d.n++;
    dashEpochLs.set(v, d);   // nur Diagnose (Anzahl der Seitenmeldungen), nie für die Epoche
  }, true);
  try { document.dispatchEvent(new Event('kadri-ls-hello')); } catch (e) {}
  // Seitenwechsel (src/040 checkNav): ab jetzt gilt für jedes Element eine neue Generation
  function dashNavMark() { dashNavGen++; dashNavT = dashNow(); }
  // Element gesehen (laufendes Video, src/110 tick): Beobachtungsbeginn bzw. unbemerkten Quellwechsel festhalten
  function dashEpochNote(v) {
    if (!v || v.tagName !== 'VIDEO') return;
    dashEpochWatch(v);
    const cur = dashSrcOf(v), r = dashEpoch.get(v);
    if (!r) { dashEpochNew(v, 'beobachtet', true, cur); return; }
    if (cur !== r.src) dashEpochNew(v, 'quellwechsel', true, cur);
  }
  function dashEpochOf(v) {
    dashEpochNote(v);
    let r = dashEpoch.get(v);
    if (!r) r = { gen: 0, t: NaN, by: 'unbekannt', src: '', nav: dashNavGen, safe: false };
    // H3 (N-B3-2): ein Seitenwechsel beginnt eine neue Generation, macht aber eine unsichere Epoche (synthetisches Ereignis)
    // nicht wieder sicher – das kann nur ein echtes Medienereignis oder ein selbst beobachteter Quellwechsel
    else if (r.nav !== dashNavGen) r = dashEpochNew(v, 'navigation', r.safe, r.src);
    const safe = r.safe && !dashClockBroken && isFinite(r.t) && r.t > 0;
    return { from: safe ? r.t : Infinity, by: r.by, at: r.t, gen: r.gen, safe: safe };
  }
  // Grenze, ab der (streng danach angefragte) Abrufe zum aktuellen Medium dieses Videos zählen (Bindung, Angebot, Diagnose);
  // Infinity = keine sichere Epoche (nichts zählt)
  const dashFromOf = (v) => dashEpochOf(v).from;
  const DASH_PIC_FROM = ['keine-treffer', 'zu-wenig-folge', 'nicht-aktiv', 'start-unknown'];
  function dashBindingFor(v) {
    const list = [], seen = new Set();
    dashInfo.forEach((p, key) => { if (p.dash && !p.dash.error && !seen.has(p)) { seen.add(p); list.push({ key: key, p: p }); } });
    if (!list.length || !v) return { list: [], res: {} };
    let others = false;
    try { others = allVideos().some((x) => x !== v && !x.paused && !x.ended && /^blob:/.test(x.currentSrc || '')); } catch (e) {}
    // Beleg am Element je Manifest mit Abrufen (src/062) – Pflicht für ein Angebot; hier nur beigefügt
    const proof = new Map();
    list.forEach((e) => { if (typeof dashProofFor === 'function' && e.p.dashHits && e.p.dashHits.length) proof.set(e.key, dashProofFor(v, e.p)); });
    const res = dashBindDecision({
      manifests: list.map((e) => ({ key: e.key, proven: !!(proof.get(e.key) || {}).ok, hits: e.p.dashHits || [], duration: e.p.dash.type === 'static' ? e.p.dash.duration : 0,
        checkable: !!(e.p.dashIdx && e.p.dashIdx.reps.length), overflow: !!(e.p.dashIdx && e.p.dashIdx.overflow), urlparam: (e.p.dashIdx && e.p.dashIdx.urlparam) || '',
        noplan: !!(e.p.dashIdx && e.p.dashIdx.planNone), combos: e.p.dashIdx ? e.p.dashIdx.combos : null })),
      from: dashFromOf(v), video: { duration: v.duration, othersPlaying: others } });
    proof.forEach((x, k) => { if (res[k]) res[k].proof = x; });
    // Kein Abruf passt zu einer Adresse im Manifest (die Seite schreibt sie um): dann kann der Bildvergleich belegen (src/129) – nur, wenn
    // sonst keines gebunden ist oder in Konkurrenz steht, und nur genau eines
    if (typeof dashPicFor === 'function' && !list.some((e) => { const r = res[e.key]; return r && (r.state === 'bound' || r.reason === 'konkurrenz'); })) {
      const ok = list.filter((e) => {
        const r = res[e.key];
        if (!r || !DASH_PIC_FROM.includes(r.reason)) return false;
        r.pics = dashPicFor(v, e.p);
        return r.pics.ok === true;
      });
      if (ok.length === 1) Object.assign(res[ok[0].key], { state: 'bound', reason: 'bildvergleich', proof: res[ok[0].key].pics, alt: res[ok[0].key].pics.alt || '' });   // (genau der verglichene Server)
    }
    return { list: list, res: res };
  }
  // Videos auch in gekapselten Bereichen (Shadow DOM) finden – viele moderne Player verstecken sie dort.
  // Die Suche dort ist teurer, deshalb nur alle 3 Sekunden.
  // Wie oft: in der ersten Minute (nach Laden oder Videowechsel) alle 3 s, danach alle 15 s – und gleich nach einem
  // Tipp oder wenn etwas zu spielen beginnt (dann tauchen Player meist auf)
  let shadowVids = [], shadowAt = 0;
  const shadowFrom = Date.now();
  const shadowGap = () => (Date.now() - Math.max(shadowFrom, navAt || 0) < 60000 ? 3000 : 15000);
  const shadowSoon = () => { if (Date.now() - shadowAt > 1000) shadowAt = 0; };
  document.addEventListener('pointerdown', shadowSoon, true);
  document.addEventListener('play', shadowSoon, true);
  function scanShadow() {
    const out = [];
    let budget = 8000;
    const visit = (root, depth) => {
      if (depth > 4 || budget <= 0) return;
      const els = root.querySelectorAll('*');
      for (let i = 0; i < els.length && budget > 0; i++, budget--) {
        const sr = els[i].shadowRoot;
        if (!sr) continue;
        const vs = sr.querySelectorAll('video');
        for (let j = 0; j < vs.length; j++) out.push(vs[j]);
        visit(sr, depth + 1);
      }
    };
    try { visit(document, 0); } catch (e) {}
    return out;
  }
  // Fenster ohne eigene Quelle? (Die Adresse hilft nicht: per Skript befüllte Fenster übernehmen die der Seite.)
  function isBlankFrame(fe) {
    const src = (fe.getAttribute('src') || '').trim();
    return !src || /^(about:|javascript:|blob:|data:)/i.test(src) || fe.hasAttribute('srcdoc');
  }
  // Eingebettete Fenster OHNE eigene Adresse (about:blank, srcdoc, blob – von der Seite per Skript befüllt):
  // Dort laufen Userscripts nicht. Weil sie zur Seite gehören, kann die Seite selbst hineinschauen.
  function blankFrameVideos() {
    const out = [];
    const visit = (doc, depth) => {
      if (depth > 3) return;
      const frames = doc.getElementsByTagName('iframe');
      for (let i = 0; i < frames.length; i++) {
        let d = null;
        try { d = frames[i].contentDocument; } catch (e) { d = null; }
        if (!d) continue;                       // fremde Domain: dort läuft das Skript selbst
        if (!isBlankFrame(frames[i])) continue; // normale Seite: dort läuft das Skript selbst
        const vs = d.getElementsByTagName('video');
        for (let j = 0; j < vs.length; j++) out.push(vs[j]);
        visit(d, depth + 1);
      }
    };
    try { visit(document, 0); } catch (e) {}
    return out;
  }
  let frameVids = [], frameAt = 0;
  let lastVidCount = 0;
  function allVideos() {
    const list = Array.prototype.slice.call(document.getElementsByTagName('video'));
    if (Date.now() - shadowAt > shadowGap()) { shadowAt = Date.now(); shadowVids = scanShadow(); }
    shadowVids = shadowVids.filter((v) => v.isConnected);
    shadowVids.forEach((v) => { if (list.indexOf(v) < 0) list.push(v); });
    if (Date.now() - frameAt > 1500) { frameAt = Date.now(); frameVids = blankFrameVideos(); }
    frameVids = frameVids.filter((v) => v.isConnected);
    frameVids.forEach((v) => { if (list.indexOf(v) < 0) list.push(v); });
    lastVidCount = list.length;
    return list;
  }
  // Position eines Videos auf dem Bildschirm – auch wenn es in einem eingebetteten Fenster steckt
  function rectOf(v) {
    const r = v.getBoundingClientRect();
    let fe = null;
    try { const w = v.ownerDocument && v.ownerDocument.defaultView; fe = w && w !== window ? w.frameElement : null; } catch (e) { fe = null; }
    if (!fe) return r;
    const fr = rectOf(fe);   // auch verschachtelte Fenster
    return { left: r.left + fr.left, top: r.top + fr.top, right: r.right + fr.left, bottom: r.bottom + fr.top, width: r.width, height: r.height };
  }

  function countEligible() {
    let n = 0;
    const vids = allVideos();
    for (let i = 0; i < vids.length; i++) if (!(vp && vids[i] === vp.vid) && eligible(vids[i])) n++;   // eigenen Player nicht mitzählen
    return n;
  }


  // Von der Seite selbst per fetch/XHR geladen, laut Netzprotokoll des Browsers
  const pageRequest = key => recentRes.some(x => x.k === key && x.s && (x.it === 'fetch' || x.it === 'xmlhttprequest'));
  // Player, die Kadri nicht beobachten kann (gebündeltes hls.js, Shaka, Start vor der Beobachtung): Zuordnung nur,
  // wenn es nichts zu verwechseln gibt. Die einzige offene MediaSource der Seite gehört zu diesem Video, die Seite
  // hat genau eine HLS-Familie gelesen und kein MPD, ein Bildsegment daraus wurde geladen, die Länge widerspricht
  // nicht. Jede weitere Hauptliste beendet die Eindeutigkeit. Nicht gemerkt, sondern jedes Mal neu geprüft.
  function soleStream(v) {
    if (v.srcObject || v.ownerDocument !== document || pageListsLost || pageDash || !pageLists.size ||
        !/^blob:/i.test(v.currentSrc) || sources.some(x => mediaIsDashManifest(x.u))) return '';
    const children = new Set();
    pageLists.forEach(l => { l.links.forEach(k => children.add(k)); l.side.forEach(k => children.add(k)); });
    const roots = Array.from(pageLists.keys()).filter(k => !children.has(k));
    if (roots.length !== 1) return '';
    const root = pageLists.get(roots[0]);
    const lists = [root].concat(Array.from(root.links, k => pageLists.get(k))).filter(l => l && l.segments.size);
    if (isFinite(v.duration) && lists.some(l => isFinite(l.dur) && Math.abs(l.dur - v.duration) > Math.max(3, l.dur * 0.02))) return '';
    if (!recentRes.some(x => x.s && (x.it === 'fetch' || x.it === 'xmlhttprequest') && lists.some(l => l.segments.has(x.k)))) return '';
    const entry = sources.find(x => mediaEvidenceKey(x.u) === roots[0]);
    if (!entry || !mediaSourceAllowed(entry.u)) return '';
    let answer = '';
    const hear = e => { answer = e.detail; };
    v.addEventListener('kadri-ms', hear);
    try { v.dispatchEvent(new CustomEvent('kadri-ms-ask', { composed: true })); } catch (e) {}
    v.removeEventListener('kadri-ms', hear);
    return answer === v.currentSrc ? entry.u : '';
  }

  // Der Seitenspieler darf keine Adresse einspeisen. Ein gepuffertes
  // Bildsegment muss im Browser-Netzprotokoll UND in der konkreten Variante
  // der mitgelesenen Hauptliste stehen. Nur die Hauptliste wird gewählt.
  function elementStream(v) {
    const hit = bufferedHls.get(v);
    if (!hit) return soleStream(v);
    if (hit.conflict || v.srcObject || hit.blob !== v.currentSrc || hit.blob !== v.src) return '';
    if (hit.confirmed) return hit.confirmed;
    const root = pageLists.get(hit.root);
    if (!root || !pageRequest(hit.part)) return '';
    const inList = list => list && list.segments.has(hit.part);
    if (!inList(root) && !Array.from(root.links).some(k => inList(pageLists.get(k)))) return '';
    const entry = sources.find(x => mediaEvidenceKey(x.u) === hit.root);
    if (!entry || !mediaSourceAllowed(entry.u)) return '';
    hit.confirmed = entry.u;
    return entry.u;
  }

  // Lädt das Element gerade selbst genau die Adresse, die an ihm steht? Dann ist sie eindeutig, auch wenn noch nichts
  // angekommen ist (langsamer Server, Tipp gleich nach dem Start). Nach einem Fehler oder solange src und currentSrc
  // auseinanderlaufen (Quellwechsel), gilt sie nicht.
  function loadingOwn(v) {
    if (v.srcObject || v.error || v.networkState === 3) return false;
    if (v.hasAttribute('src')) return v.src === v.currentSrc;
    return Array.from(v.querySelectorAll(':scope > source[src]')).some((s) => s.src === v.currentSrc);
  }
  function resolve(v) {
    const r = { best: '', alt: '', how: '', ids: [] };
    if (!v) return r;
    // Facebook/Instagram: zuerst die fertigen MP4s mit Ton aus den Seitendaten
    if (META) {
      let m = metaFor(v, r.ids);
      // Gegenprobe mit dem, was gerade WIRKLICH abgespielt wird: Im Reels-Feed steht neben dem Video oft schon
      // die ID des nächsten (vorgeladenen) Reels – dann gehören diese Seitendaten zu einem anderen Video.
      if (m) {
        const af = assetFor(v), hit = metaFor.lastId;
        if (af.sure && af.asset && hit && hit !== af.asset) {
          if (metaMap.has(af.asset)) { m = metaMap.get(af.asset); r.ids.unshift(af.asset); }   // Daten des richtigen Videos
          else if (assetHits.has(hit)) m = null;   // die gefundene ID ist ein anderes, gerade geladenes Video
        }
      }
      if (m) { r.best = m.hd || m.sd; r.alt = m.hd && m.sd ? m.sd : ''; r.how = m.hd ? 'HD' : 'SD'; return r; }
    }
    if (v.currentSrc && v.readyState === 0 && !loadingOwn(v)) return r;
    const u = v.srcObject ? '' : srcOf(v);
    if (u) { r.best = u; r.how = 'Video-Element'; r.list = [{ u: u, how: r.how }]; return r; }

    if (META) {
      const near = mediaNear(v);
      if (near) { r.best = near.best; r.alt = near.alt; r.how = near.how; r.qualities = near.qualities || null; r.splitMax = near.splitMax || 0; return r; }
      if (lastNear.length && lastNear.every((c) => c.kind === 'split')) r.splitOnly = true;
      return r;
    }

    // Auch ohne zuordenbare Wiedergabe bleiben gelesene MPDs für die
    // Diagnose verfügbar. Niemals Ordner, Zeit, Länge oder Nähe als Ersatz.
    checkNav();
    r.dashSeen = recent().filter(x => mediaIsDashManifest(x) && dashSummaryOf(x))
      .slice(-8).map(u => ({ u, how: 'Stream (Netzwerk)' }));
    // Ein Blob oder MediaStream ist keine Einladung, irgendeine zuletzt
    // geladene Adresse zu übernehmen. Nur ein Einstieg, auch nach Fehlern.
    if (v.srcObject || /^blob:/i.test(v.currentSrc || v.src)) {
      const master = elementStream(v);
      if (master) {
        r.best = master; r.how = 'Stream (läuft gerade, geprüft)'; r.proof = 'Stücke';
        r.list = [{ u: master, how: r.how }];
      } else if (!v.srcObject && !v.hasAttribute('src') && !bufferedHls.has(v)) {
        // Native Auswahl aus <source>: nur ausdrücklich am selben Element
        // deklarierte Alternativen hinter der ausgewählten Blob-Quelle.
        const children = Array.from(v.querySelectorAll(':scope > source[src]')).slice(0, 16);
        if (children.length && children[0].src === v.currentSrc) {
          r.list = children.slice(1).map(x => x.src).filter(x => mediaUrlOk(x) && mediaSourceAllowed(x) &&
            !['track', 'segment', 'init'].includes(mediaRoleHint(x))).map(u => ({ u, how: 'Alternative am Video' }));
          if (r.list.length) { r.best = r.list[0].u; r.how = r.list[0].how; }
        }
      }
    }
    return r;
  }

