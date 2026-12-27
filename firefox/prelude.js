// Kadri – Inhaltsskript (wird um das eigentliche Skript aus src/ gelegt, siehe tools/build.js).
// Stellt dem Skript dieselben Werkzeuge bereit wie ein Userscript-Manager (GM_…), aber mit Mitteln der Erweiterung:
//   GM_xmlhttpRequest → Anfrage im Hintergrund (background.js), Antwort kommt zurück
//   GM_getValue/GM_setValue → Speicher der Erweiterung (vor dem Start einmal geladen, danach sofort lesbar)
//   GM_registerMenuCommand → Tipp auf das Kadri-Symbol bei den Erweiterungen
(function () {
  'use strict';
  const api = globalThis.browser || globalThis.chrome;
  if (!api || !api.runtime || !api.runtime.id) return;
  // Das Skript startet erst, wenn der Speicher gelesen ist – dann laufen die ersten Skripte der Seite schon. Wer Medienmeldungen vor der Seite
  // sehen muss (src/063), bekommt seinen Platz darum hier und sofort. Ohne Abnehmer (on) geschieht nichts.
  const KADRI_MEDIA_GATE = { on: null };
  try {
    ['abort', 'emptied', 'timeupdate', 'loadstart', 'suspend', 'durationchange', 'ratechange', 'resize', 'loadedmetadata', 'loadeddata', 'play', 'error']
      .forEach((t) => window.addEventListener(t, (e) => { if (KADRI_MEDIA_GATE.on) KADRI_MEDIA_GATE.on(e); }, true));
  } catch (e) {}

  function start(cache) {
    // ---------- Speicher ----------
    const GM_getValue = (k, d) => (Object.prototype.hasOwnProperty.call(cache, 'gm:' + k) ? cache['gm:' + k] : d);
    const GM_setValue = (k, v) => {
      cache['gm:' + k] = v;
      try { const p = api.storage.local.set({ ['gm:' + k]: v }); if (p && p.catch) p.catch(() => {}); } catch (e) {}
    };
    // ---------- Abrufe wie die Seite selbst ----------
    // In Firefox hat fetch eines Erweiterungsskripts Sonderrechte: Es umgeht CORS und schickt mit „same-origin“ auch Cookies an
    // fremde Server. Kadri will das nicht. content.fetch fragt genau wie die Seite (und wie ein Inhaltsskript in Chrome): fremde
    // Server nur mit deren Freigabe und nie mit Cookies. Darum läuft jeder Abruf des Skripts darüber – auch die von hls.js. Die Antwort gehört der Seitenumgebung; Bytes kommen als eigene Kopie an, Fehler als eigene Fehler.
    // Gibt es content.fetch nicht, gibt es gar keinen Abruf – nie den mit Sonderrechten.
    const KADRI_PAGE = typeof content !== 'undefined' && content && typeof content.fetch === 'function' ? content : null;
    const ownErr = (e) => { const x = new (e && e.name === 'TypeError' ? TypeError : Error)(String((e && e.message) || e)); if (e && e.name) x.name = String(e.name); return x; };
    const ownBytes = (b) => { const v = new Uint8Array(b), u = new Uint8Array(v.length); u.set(v); return u; };
    const pageAnswer = (r) => {
      const get = async (f) => { try { return await f(); } catch (e) { throw ownErr(e); } };
      const body = r.body ? {
        getReader() {
          const rd = r.body.getReader();
          return {
            read: () => get(async () => { const x = await rd.read(); return x.done ? { done: true, value: undefined } : { done: false, value: ownBytes(x.value) }; }),
            cancel: () => get(async () => { await rd.cancel(); }),
          };
        },
        cancel: () => get(async () => { await r.body.cancel(); }),
      } : null;
      return {
        status: r.status, ok: r.ok, statusText: r.statusText, url: r.url, redirected: r.redirected, type: r.type, headers: r.headers, body,
        get bodyUsed() { return r.bodyUsed; },
        clone: () => pageAnswer(r.clone()),
        text: () => get(async () => String(await r.text())),
        json: () => get(async () => JSON.parse(await r.text())),
        blob: () => get(async () => r.blob()),
        arrayBuffer: () => get(async () => ownBytes(await r.arrayBuffer()).buffer),
      };
    };
    const pageFetch = async (input, init) => {
      if (!KADRI_PAGE) throw new TypeError('kein Abruf im Seitenkontext');
      try { return pageAnswer(await KADRI_PAGE.fetch(input, init)); } catch (e) { throw ownErr(e); }
    };
    const fetch = pageFetch;   // (window.fetch lässt sich in Firefox nicht ersetzen – hls.js bekommt den Abruf darum ausdrücklich, src/125)
    // ---------- Oberfläche eingebetteter Videos im Hauptfenster (src/035-fenster-oberflaeche.js) ----------
    // send: Meldung an den Hintergrund (der prüft streng und leitet nur innerhalb desselben Tabs weiter: aus einem
    // eingebetteten Fenster nur an das Hauptfenster, vom Hauptfenster nur an genau das gemeldete Dokument).
    // onMsg: setzt das Skript; nimmt nur Meldungen des Hintergrunds an (nie von Seiten oder anderen Fenstern direkt).
    const KADRI_FRAMEUI = {
      send: (m) => api.runtime.sendMessage(Object.assign({}, m, { t: 'kadri-fui' })).catch(() => null),
      onMsg: null,
    };
    try {
      api.runtime.onMessage.addListener((m, sender, reply) => {
        if (!m || m.t !== 'kadri-fui-in' || typeof KADRI_FRAMEUI.onMsg !== 'function') return;
        if (!sender || sender.id !== api.runtime.id || sender.tab) return;   // nur vom Hintergrund der Erweiterung
        let r = null;
        try { r = KADRI_FRAMEUI.onMsg(m); } catch (e) { r = null; }
        reply(r && typeof r === 'object' ? r : null);
      });
    } catch (e) {}
    // ---------- Anfragen ----------
    // Binärdaten (ArrayBuffer/Uint8Array) als Base64 schicken – Nachrichten an den Hintergrund können nur Text/JSON
    // (vorher wurde daraus der Text „[object ArrayBuffer]“ – „Über den Browser laden“ kam beim Helfer kaputt an)
    const toB64 = (u8) => { let s = ''; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); };
    const binOf = (d) => (d instanceof ArrayBuffer ? new Uint8Array(d) : ArrayBuffer.isView(d) ? new Uint8Array(d.buffer, d.byteOffset, d.byteLength) : null);
    const fromB64 = (s) => { const bin = atob(s); const u8 = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i); return u8; };
    // Zweck der Anfrage (H1-NOGO N-H1-4, wie chrome/prelude.js): nur diese festen Werte gehen an den Hintergrund, alles
    // andere als ''. Ohne Zweck kann der Hintergrund 'refuse'-Zwecke (Diagnose C) nicht erkennen und ablehnen.
    const PURPOSES = ['player-resolve', 'subtitle', 'attachment-probe', 'browser-download', 'diagnose', 'helper-pull'];
    function GM_xmlhttpRequest(o) {
      o = o || {};
      let port = null, done = false, aborted = false;
      const chunks = [];
      let size = 0;
      const call = (fn, arg) => { try { if (typeof fn === 'function') fn(arg); } catch (e) {} };
      // kadriError: stabile Fehlerart des Hintergrunds (H1-Vertragsabschluss) – 'session' (Sitzungsauftrag vor dem Abruf
      // abgelehnt), 'guard' (Netzschutz, vor dem Abruf), 'protection' (Schutzregeln fehlen/unbestätigt/nicht zurückgesetzt
      // oder Ausgang unbekannt), 'boundary' (Weiterleitung/Endadresse gesperrt), 'network', 'timeout', 'aborted'.
      const fail = (kind, msg, code) => {
        if (done) return;
        done = true; chunks.length = 0; size = 0;
        const r = { status: 0, readyState: 4, finalUrl: o.url, responseText: '', response: null, responseHeaders: '', error: msg || '',
          kadriError: code || (kind === 'timeout' ? 'timeout' : 'protection') };
        call(kind === 'timeout' ? (o.ontimeout || o.onerror) : o.onerror, r);
        try { port && port.disconnect(); } catch (e) {}
      };
      try { port = api.runtime.connect({ name: 'kadri-xhr' }); } catch (e) { setTimeout(() => fail('error', 'keine Verbindung', 'protection'), 0); return { abort() {} }; }
      port.onMessage.addListener((m) => {
        if (!m || done) return;
        if (m.t === 'head') {
          call(o.onreadystatechange, { readyState: 2, status: m.status, statusText: m.statusText, finalUrl: m.finalUrl, responseHeaders: m.headers });
        } else if (m.t === 'prog') {
          call(o.onprogress, { loaded: m.loaded, total: m.total, lengthComputable: m.total > 0 });
        } else if (m.t === 'chunk') {
          const u8 = fromB64(m.b); chunks.push(u8); size += u8.length;
        } else if (m.t === 'done') {
          done = true;
          const r = { status: m.status, statusText: m.statusText, readyState: 4, finalUrl: m.finalUrl, responseHeaders: m.headers };
          const rt = o.responseType || '';
          if (rt === 'blob') {
            r.response = new Blob(chunks, { type: m.type || '' });   // direkt aus den Stücken: keine zweite Kopie im Speicher
            chunks.length = 0;
            r.responseText = '';
          } else if (rt === 'arraybuffer') {
            const all = new Uint8Array(size);
            let at = 0;
            chunks.forEach((c) => { all.set(c, at); at += c.length; });
            chunks.length = 0;
            r.response = all.buffer;
            r.responseText = '';
          } else {
            r.responseText = m.text || '';
            if (rt === 'json') { try { r.response = JSON.parse(r.responseText); } catch (e) { r.response = null; } }
            else r.response = r.responseText;
          }
          call(o.onreadystatechange, r);
          call(o.onload, r);
          call(o.onloadend, r);
          try { port.disconnect(); } catch (e) {}
        } else if (m.t === 'error') {
          fail(m.timeout ? 'timeout' : 'error', m.msg, typeof m.code === 'string' ? m.code : '');
        }
      });
      port.onDisconnect.addListener(() => { if (!done && !aborted) fail('error', 'getrennt', 'protection'); });
      try {
        const bin = o.data == null ? null : binOf(o.data);
        port.postMessage({ t: 'req', method: o.method || 'GET', url: String(o.url || ''), headers: o.headers || {},
          data: o.data == null || bin ? null : String(o.data), dataB64: bin ? toB64(bin) : null,
          purpose: PURPOSES.includes(o.kadriPurpose) ? o.kadriPurpose : '', timeout: +o.timeout || 0,
          // H1-Vertragsabschluss: Absicht unverändert – nur true (anonym) oder false (Sitzungswunsch); alles andere bleibt
          // unklar (null) und wird im Hintergrund abgelehnt. Kein !!: fehlend/0 würden sonst zum Sitzungswunsch, 'false' zu anonym.
          anonymous: o.anonymous === true || o.anonymous === false ? o.anonymous : null, responseType: o.responseType || '' });
      } catch (e) { setTimeout(() => fail('error', 'senden', 'protection'), 0); }
      return {
        abort() {
          if (done) return;
          aborted = true; done = true; chunks.length = 0; size = 0;
          try { port.postMessage({ t: 'abort' }); } catch (e) {}
          try { port.disconnect(); } catch (e) {}
          call(o.onabort, { status: 0, readyState: 4 });
        },
      };
    }
    // ---------- Meldungen des Hintergrunds an das Skript (ohne die Seite) ----------
    // hls.js erst bei Bedarf (der Hintergrund lädt es in dieses Fenster nach) – einmal, alle warten auf dasselbe
    let hlsP = null;
    const loadHls = () => {
      if (typeof Hls !== 'undefined') return Promise.resolve();
      if (!hlsP) hlsP = api.runtime.sendMessage({ t: 'kadri-hls' }).then((r) => { if (!(r && r.ok) || typeof Hls === 'undefined') throw new Error((r && r.e) || 'hls.js nicht geladen'); }).catch((e) => { hlsP = null; throw e; });
      return hlsP;
    };
    // Medienleser (src/040 bgMedia): ein Bereich (a–b) oder eine kleine ganze Ressource (whole) einer Medienadresse, die das
    // Dokument selbst nicht lesen darf (keine CORS-Freigabe). Anonym, begrenzt, fester Vertrag im Hintergrund. Ergebnis:
    // { status, url, redirected, h: Kopfzeilen, bytes } – sonst Fehler mit .code ('timeout', 'network', 'aborted', …).
    const mediaRange = (o, signal) => new Promise((resolve, reject) => {
      let port = null, done = false, head = null, size = 0;
      const chunks = [];
      const fin = (f, x) => { if (done) return; done = true; if (signal) signal.removeEventListener('abort', cut); try { port && port.disconnect(); } catch (e) {} f(x); };
      const bad = (code, msg) => fin(reject, Object.assign(new Error(msg || code), { code: code }));
      const cut = () => bad('aborted', 'abgebrochen');
      if (signal && signal.aborted) { cut(); return; }
      if (signal) signal.addEventListener('abort', cut, { once: true });
      try { port = api.runtime.connect({ name: 'kadri-xhr' }); } catch (e) { bad('protection', 'keine Verbindung'); return; }
      port.onMessage.addListener((m) => {
        if (!m || done) return;
        if (m.t === 'range') head = m;
        else if (m.t === 'chunk' && head) { const u8 = m.d; chunks.push(u8); size += u8.length; }
        else if (m.t === 'done' && head) {
          const all = new Uint8Array(size); let at = 0;
          chunks.forEach((c) => { all.set(c, at); at += c.length; });
          fin(resolve, { status: head.status, url: head.finalUrl, redirected: !!head.redirected, h: head.h || {}, bytes: all });
        } else if (m.t === 'error') bad(m.timeout ? 'timeout' : typeof m.code === 'string' ? m.code : 'network', m.msg);
      });
      port.onDisconnect.addListener(() => bad('protection', 'getrennt'));
      try { port.postMessage({ t: 'req', purpose: 'media-range', url: String(o.url || ''), a: o.a, b: o.b, whole: o.whole === true, pin: o.pin === true, noref: o.noref === true }); } catch (e) { bad('protection', 'senden'); }
    });
    // Als Datei laden (src/095 browserFile): Der Hintergrund lässt den Browser genau diese Adresse herunterladen, statt sie zu
    // öffnen → { ok: aufgerufen, taken: der Browser hat den Download übernommen }
    const asFile = (o) => api.runtime.sendMessage({ t: 'kadri-file', url: String(o.url || ''), name: String(o.name || ''), noref: o.noref === true })
      .then((r) => ({ ok: !!(r && r.ok), taken: !!(r && r.taken) }), () => ({ ok: false, taken: false }));
    const KADRI_HOOKS = { onSrc: null, pageFetch: pageFetch, loadHls: loadHls, mediaRange: mediaRange, asFile: asFile, saveState: null,
      privateTab: (() => { try { return !!(api.extension && api.extension.inIncognitoContext); } catch (e) { return true; } })() };
    try {
      api.runtime.onMessage.addListener((m) => {
        if (m && m.t === 'kadri-src' && typeof KADRI_HOOKS.onSrc === 'function') { try { KADRI_HOOKS.onSrc(m.u, m.k); } catch (e) {} }
      });
    } catch (e) {}
    // Der Browser konnte die Datei nicht laden (src/095 browserFile) und ist zu dieser Seite zurückgekehrt
    try {
      api.runtime.onMessage.addListener((m, sender) => {
        if (m && m.t === 'kadri-file-no' && window.top === window && sender && sender.id === api.runtime.id && typeof KADRI_HOOKS.fileNo === 'function') { try { KADRI_HOOKS.fileNo(typeof m.url === 'string' ? m.url : ''); } catch (e) {} }
      });
    } catch (e) {}
    // Erweiterungsmenü: Stand von „Im Browser speichern“ auf dieser Seite (src/095), Abbrechen. Nachrichten kommen nur aus der Erweiterung.
    try {
      api.runtime.onMessage.addListener((m, sender, reply) => {
        if (!m || m.t !== 'kadri-save' || window.top !== window || !sender || sender.id !== api.runtime.id) return;
        let r = null;
        try { r = typeof KADRI_HOOKS.saveState === 'function' ? KADRI_HOOKS.saveState(m.op === 'cancel' ? 'cancel' : '') : null; } catch (e) {}
        reply(r);
      });
    } catch (e) {}
    // ---------- Menü ----------
    const menu = [];
    function GM_registerMenuCommand(name, fn) { menu.push({ name, fn }); return menu.length; }
    try {
      api.runtime.onMessage.addListener((m) => {
        if (m && m.t === 'kadri-menu' && window.top === window && menu.length) { try { menu[0].fn(); } catch (e) {} }
      });
    } catch (e) {}
    const GM = { xmlHttpRequest: GM_xmlhttpRequest, registerMenuCommand: GM_registerMenuCommand, getValue: (k, d) => Promise.resolve(GM_getValue(k, d)), setValue: (k, v) => Promise.resolve(GM_setValue(k, v)) };
    const GM_info = { injectInto: 'content', scriptHandler: 'Kadri', script: { name: 'Kadri', version: KADRI_VERSION } };
    const __KADRI__ = true;
    // ===== ab hier: das Skript aus src/ (unverändert bis auf wenige, im Bau-Skript benannte Stellen) =====
