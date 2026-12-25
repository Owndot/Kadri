// Kadri – winziges Skript IN der Seite (Chrome/Vivaldi: „MAIN world“).
// Das eigentliche Skript läuft abgetrennt von der Seite. Dieses hier macht nur zwei Dinge, die von dort nicht gehen:
//  1. Mitlesen: Stream-Listen (.m3u8/.mpd – oder am „Content-Type“ erkannt, auch ohne Endung) und auf
//     Facebook/Instagram die API-Antworten, die die Seite ohnehin lädt, gehen als Text an Kadri (Ereignis „kadri-net“).
//     Keine Anfrage und keine Antwort wird verändert. Die letzten Meldungen werden aufgehoben und noch einmal
//     geschickt, wenn Kadri später startet (eingebettete Fenster laden Kadri erst, wenn ein Video auftaucht).
//  2. Schild (nur auf Zuruf, solange Kadri ein Video der Seite spiegelt): Die Seite erfährt nicht, dass sie verdeckt ist
//     (Wischen zum Startbildschirm, Bild-in-Bild) – sonst hielte z. B. Facebook sein Video und damit den Spiegel an.
//     Kadri selbst bekommt die Meldung trotzdem („kadri-vis“).
(function () {
  'use strict';
  if (window.__kadriNet) return;
  try { Object.defineProperty(window, '__kadriNet', { value: true }); } catch (e) { return; }
  // Kadri fragt „bist du da?“ (kein sichtbares Merkmal an der Seite)
  document.addEventListener('kadri-ping', () => { try { document.dispatchEvent(new Event('kadri-pong')); } catch (e) {} });
  const keepName = (wrap, orig) => {
    try { Object.defineProperty(wrap, 'toString', { value: () => Function.prototype.toString.call(orig), configurable: true }); } catch (e) {}
    try { Object.defineProperty(wrap, 'name', { value: orig.name, configurable: true }); } catch (e) {}
  };

  // ---------- 1. Mitlesen ----------
  const PL = /\.(m3u8|mpd)(\?|#|$)/i;
  const META = /(^|\.)(facebook\.com|instagram\.com|threads\.net|threads\.com|messenger\.com)$/i.test(location.hostname);
  const API = /graphql|\/api\//i;
  const kindOf = (u) => (PL.test(u) ? 'pl' : META && API.test(u) ? 'api' : '');
  const abs = (u) => { try { return new URL(u, location.href).href; } catch (e) { return String(u); } };
  const PL_CT = /mpegurl|dash\+xml/i;
  const ctKind = (ct) => (PL_CT.test(ct || '') ? (/dash/i.test(ct) ? 'mpd' : 'm3u8') : '');
  // aufheben: die letzten 40 Meldungen, zusammen höchstens ~6 MB
  const keep = [];
  let kept = 0;
  const fire = (d) => { try { document.dispatchEvent(new CustomEvent('kadri-net', { detail: d })); } catch (e) {} };
  const send = (k, u, f, t) => {
    if (typeof t !== 'string' || (!t && k !== 'src') || t.length > 4e6) return;
    const d = JSON.stringify({ k: k, u: u, f: f || '', t: t });
    keep.push(d); kept += d.length;
    while (keep.length > 40 || kept > 6e6) kept -= keep.shift().length;
    fire(d);
  };
  // Kadri ist (neu) da: alles Aufgehobene noch einmal
  document.addEventListener('kadri-hello', () => { keep.slice().forEach(fire); });
  // S4b-4: Beginn eines neuen Mediums (loadstart) je Videoelement – nur echte Browser-Ereignisse, rein beobachtend. Kadri in
  // eingebetteten Fenstern startet oft erst danach; es erfährt den Zeitpunkt dann hier (Ereignis „kadri-ls“ am Element).
  const lsKeep = [];
  const lsFire = (v, t) => { try { v.dispatchEvent(new CustomEvent('kadri-ls', { detail: t })); } catch (e) {} };
  document.addEventListener('loadstart', (e) => {
    const v = e.target;
    if (!e.isTrusted || !v || v.tagName !== 'VIDEO') return;
    const t = Date.now();
    for (let i = lsKeep.length - 1; i >= 0; i--) if (lsKeep[i][0] === v) lsKeep.splice(i, 1);
    lsKeep.push([v, t]); if (lsKeep.length > 16) lsKeep.shift();
    lsFire(v, t);
  }, true);
  document.addEventListener('kadri-ls-hello', () => { lsKeep.slice().forEach((x) => lsFire(x[0], x[1])); });
  // Stream-Liste ohne Endung, nur am Content-Type erkannt: Adresse melden (und den Text)
  const byType = (u, finalU, ct, text) => {
    const k = ctKind(ct);
    if (!k || PL.test(u)) return false;
    send('src', abs(u), k, '');
    if (typeof text === 'string' && text) send('pl', abs(u), finalU, text);
    return true;
  };
  // Antwort mitlesen, aber höchstens max Zeichen: zu Große gar nicht erst ganz einlesen (Länge vorab, sonst Stück für
  // Stück und abbrechen) – Stream-Listen sind klein, ein versehentlich mitgelesenes Video wäre riesig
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
  const of = window.fetch;
  if (typeof of === 'function') {
    const wf = function (input) {
      const p = of.apply(this, arguments);
      try {
        const u = typeof input === 'string' ? input : (input && input.url) || String(input || '');
        const k = kindOf(u);
        p.then((r) => {
          try {
            if (!r || !r.ok) return;
            if (k) { readCapped(r, 4e6).then((t) => send(k, abs(u), r.url, t), () => {}); return; }
            const ct = r.headers.get('content-type');   // nur die Kopfzeile – kostet fast nichts
            if (ctKind(ct)) readCapped(r, 4e6).then((t) => byType(u, r.url, ct, t), () => byType(u, r.url, ct, ''));
          } catch (e) {}
        }, () => {});
      } catch (e) {}
      return p;
    };
    keepName(wf, of);
    window.fetch = wf;
  }
  const XP = window.XMLHttpRequest && window.XMLHttpRequest.prototype;
  const xinfo = new WeakMap();
  if (XP && XP.open) {
    const oo = XP.open;
    const wo = function (m, url) {
      try {
        const u = String(url), k = kindOf(u);
        const had = xinfo.has(this);
        xinfo.set(this, { u: u, k: k });   // (open kann mehrmals kommen – die letzte Adresse zählt; unsichtbar für die Seite)
        if (!had) {
          this.addEventListener('load', function () {
            try {
              if (this.status >= 400) return;
              const xi = xinfo.get(this) || {}, u = xi.u, k = xi.k, rt = this.responseType;
              const txt = !rt || rt === 'text';
              if (k) {
                if (txt) send(k, abs(u), this.responseURL, this.responseText);
                else if (rt === 'json' && k === 'api' && this.response) send(k, abs(u), this.responseURL, JSON.stringify(this.response));
                return;
              }
              const ct = this.getResponseHeader('content-type');
              if (ctKind(ct)) byType(u, this.responseURL, ct, txt ? this.responseText : '');
            } catch (e) {}
          });
        }
      } catch (e) {}
      return oo.apply(this, arguments);
    };
    keepName(wo, oo);
    XP.open = wo;
  }

  // hls.js kennt als einzige Instanz die Zuordnung von Element, MediaSource,
  // Einstieg und tatsächlich gepuffertem Fragment. Keine Suchläufe über fremde
  // Player und kein Netzabruf. Für das Inhaltsskript ist dies nur ein Hinweis.
  const watched = new WeakSet(), attached = new WeakMap();
  // Letzter Hinweis je Video aufgehoben: In eingebetteten Fenstern startet Kadri erst danach, und ein kurzes Video ist dann
  // schon ganz geladen – es käme kein weiterer. Auf „kadri-hello“ noch einmal; Kadri prüft ihn wie einen neuen.
  const bufKeep = [];
  const bufFire = (v, d) => { try { v.dispatchEvent(new CustomEvent('kadri-buffer', { composed: true, detail: d })); } catch (e) {} };   // (composed: auch aus dem Schattenbaum)
  document.addEventListener('kadri-hello', () => { bufKeep.slice().forEach((x) => { const v = x[0].deref(); if (v) bufFire(v, x[1]); }); });
  function observeHls() {
    try {
      const H = window.Hls, proto = H && H.prototype;
      if (!proto || watched.has(proto) || !H.Events || !H.Events.FRAG_BUFFERED ||
          typeof proto.on !== 'function' || typeof proto.loadSource !== 'function') return;
      const attach = proto.attachMedia;
      if (typeof attach !== 'function') return;
      const wrap = function () {
        const result = attach.apply(this, arguments);
        try {
          const video = this.media;
          if (video && video.tagName === 'VIDEO') {
            attached.set(video, { player: this, blob: video.src });
            if (!watched.has(this)) {
              watched.add(this);
              this.on(H.Events.FRAG_BUFFERED, (_, data) => {
                try {
                  const v = this.media, frag = data.frag;
                  const link = attached.get(v);
                  if (!link || link.player !== this || link.blob !== v.src || !frag || frag.type !== 'main' ||
                      frag.sn === 'initSegment' || !this.url || !frag.url || !v.src.startsWith('blob:')) return;
                  const d = JSON.stringify([v.src, this.url, frag.url]);
                  if (typeof WeakRef === 'function') {
                    for (let i = bufKeep.length - 1; i >= 0; i--) { const o = bufKeep[i][0].deref(); if (!o || o === v) bufKeep.splice(i, 1); }
                    bufKeep.push([new WeakRef(v), d]); if (bufKeep.length > 16) bufKeep.shift();
                  }
                  bufFire(v, d);
                } catch (e) {}
              });
            }
          }
        } catch (e) {}
        return result;
      };
      keepName(wrap, attach);
      proto.attachMedia = wrap;
      watched.add(proto);
    } catch (e) {}
  }
  document.addEventListener('load', (e) => {
    if (e.target && e.target.tagName === 'SCRIPT') observeHls();
  }, true);
  observeHls();

  // Andere oder abgeschottete Player (gebündeltes hls.js, Shaka …): nur auf Nachfrage von Kadri, ob der Blob dieses
  // Videos eine MediaSource ist und keine zweite offen ist. Keine Adresse, kein Eingriff in fremde Player.
  const mediaSources = new Map();   // Blob-Adresse → WeakRef(MediaSource)
  let sourcesLost = false;
  const sourceOf = (u) => { const w = mediaSources.get(u); return w && w.deref(); };
  const isSource = (o) => (typeof MediaSource === 'function' && o instanceof MediaSource) ||
    (typeof ManagedMediaSource === 'function' && o instanceof ManagedMediaSource);
  const ocu = window.URL && URL.createObjectURL;
  if (typeof ocu === 'function' && typeof WeakRef === 'function') {
    const wc = function (o) {
      const u = ocu.apply(this, arguments);
      try {
        if (isSource(o)) {
          mediaSources.set(u, new WeakRef(o));
          if (mediaSources.size > 64) mediaSources.forEach((w, k) => { if (!w.deref()) mediaSources.delete(k); });
          if (mediaSources.size > 64) {
            const old = mediaSources.keys().next().value, ms = sourceOf(old);
            if (ms && ms.readyState !== 'closed') sourcesLost = true;   // Eindeutigkeit nicht mehr belegbar
            mediaSources.delete(old);
          }
        }
      } catch (e) {}
      return u;
    };
    keepName(wc, ocu);
    URL.createObjectURL = wc;
  }
  window.addEventListener('kadri-ms-ask', (e) => {
    try {
      const v = e.composedPath()[0], own = v && v.tagName === 'VIDEO' && sourceOf(v.currentSrc);
      if (!own || own.readyState === 'closed' || sourcesLost) return;
      for (const u of mediaSources.keys()) {
        const ms = sourceOf(u);
        if (ms && ms !== own && ms.readyState !== 'closed') return;
      }
      v.dispatchEvent(new CustomEvent('kadri-ms', { detail: v.currentSrc }));
    } catch (x) {}
  }, true);

  // ---------- 2. Schild ----------
  let shield = false;
  document.addEventListener('kadri-ctl', (e) => {
    try { const d = JSON.parse(e.detail); if (d && typeof d.shield === 'boolean') shield = d.shield; } catch (x) {}
  });
  // Abfragen „verdeckt?“: bei Schild immer „sichtbar“
  const DP = Document.prototype;
  const wrapGetter = (prop, fake) => {
    const d = Object.getOwnPropertyDescriptor(DP, prop);
    if (!d || !d.get) return;
    const g = d.get;
    const ng = function () { return shield && this === document ? fake : g.call(this); };
    keepName(ng, g);
    try { Object.defineProperty(DP, prop, { get: ng, configurable: true, enumerable: d.enumerable }); } catch (e) {}
  };
  wrapGetter('hidden', false);
  wrapGetter('visibilityState', 'visible');
  wrapGetter('webkitHidden', false);
  wrapGetter('webkitVisibilityState', 'visible');
  const hf = DP.hasFocus;
  if (typeof hf === 'function') {
    const nhf = function () { return shield && this === document ? true : hf.call(this); };
    keepName(nhf, hf);
    DP.hasFocus = nhf;
  }
  // Die Meldung selbst: ganz vorn abfangen (läuft vor allen Skripten der Seite), Kadri bekommt sie als „kadri-vis“
  const stopVis = (e) => {
    if (!shield || e.target !== document) return;
    e.stopImmediatePropagation();
    try { document.dispatchEvent(new Event('kadri-vis')); } catch (x) {}
  };
  window.addEventListener('visibilitychange', stopVis, true);
  window.addEventListener('webkitvisibilitychange', stopVis, true);
})();
