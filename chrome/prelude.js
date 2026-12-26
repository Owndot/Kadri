// Kadri – Inhaltsskript (wird um das eigentliche Skript aus src/ gelegt, siehe tools/build.js).
// Stellt dem Skript dieselben Werkzeuge bereit wie ein Userscript-Manager (GM_…), aber mit Mitteln der Erweiterung:
//   GM_xmlhttpRequest → Anfrage im Hintergrund (background.js), Antwort kommt zurück
//   GM_getValue/GM_setValue → Speicher der Erweiterung (vor dem Start einmal geladen, danach sofort lesbar)
//   GM_registerMenuCommand → Tipp auf das Kadri-Symbol bei den Erweiterungen
(function () {
  'use strict';
  const api = globalThis.browser || globalThis.chrome;
  if (!api || !api.runtime || !api.runtime.id) return;

  function start(cache) {
    // ---------- Speicher ----------
    const GM_getValue = (k, d) => (Object.prototype.hasOwnProperty.call(cache, 'gm:' + k) ? cache['gm:' + k] : d);
    const GM_setValue = (k, v) => {
      cache['gm:' + k] = v;
      try { const p = api.storage.local.set({ ['gm:' + k]: v }); if (p && p.catch) p.catch(() => {}); } catch (e) {}
    };
    // ---------- Kadri Helper: nur Steuerbefehle über den sicheren Kanal im Hintergrund ----------
    // helper() im Skript gibt nur den Pfad weiter. Erlaubt sind /ping (= status), /status, /beat, /end, /bright?v=…,
    // /vol?v=…; alles andere (alte /download-Pfade, Laden über den Browser) gibt es über den Kanal nicht → null.
    // Der Hintergrund prüft die Befehle noch einmal streng; keine URLs, Cookies oder Medien gehen dorthin.
    const KADRI_HELPER = async (path) => {
      const m = /^\/(ping|status|beat|end|bright|vol)(?:\?v=(\d{1,3}(?:\.\d{1,8})?))?$/.exec(path);
      if (!m) return null;
      const msg = { t: 'kadri-helper', op: m[1] === 'ping' ? 'status' : m[1] };
      if (m[2] !== undefined) msg.v = Number(m[2]);
      const r = await api.runtime.sendMessage(msg);
      return r && r.ok && r.value && typeof r.value === 'object' ? r.value : null;
    };
    // ---------- Kadri Helper: direkte MP4-Downloads über denselben Kanal (Phase C3) ----------
    // Nur nach einem Tipp des Nutzers im Player (start); dazu Abfragen (find/status/caps) und Abbruch. Übergeben werden
    // nur URL der Datei und Name bzw. die Kennung – keine Cookies, Header oder Referer. Der Hintergrund prüft streng.
    // P4b: hlsplan/hlsstart/hlsresume (Stream speichern) – dieselben Grenzen, dazu Plan-/Optionskennung und die
    // Bindung an Player/Medien-Epoche/Revision der Quelle (nur Kennungen und Zahlen).
    const KADRI_DOWNLOAD = async (op, a) => {
      // S3c: dashplan/dashstart (DASH speichern) – dazu der Fingerabdruck des gebundenen MPD und die gespielten Darstellungen
      if (!['start', 'find', 'status', 'cancel', 'caps', 'hlsplan', 'hlsstart', 'hlsresume', 'dashplan', 'dashstart'].includes(op)) return null;
      const msg = { t: 'kadri-download', op };
      for (const k of ['url', 'name', 'id', 'planId', 'option', 'fp', 'played', 'alt', 'guard', 'mpd', 'proof']) if (a && typeof a[k] === 'string') msg[k] = a[k];   // (S4b-6: alt)
      if (a && a.bind && typeof a.bind === 'object' && typeof a.bind.player === 'string') msg.bind = { player: a.bind.player, gen: a.bind.gen, rev: a.bind.rev };
      const r = await api.runtime.sendMessage(msg);
      return r && typeof r === 'object' ? r : null;
    };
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
    // Zweck der Anfrage (H1): nur diese festen Werte gehen an den Hintergrund, alles andere als '' (= nie mit Sitzung).
    // Der Zweck allein erlaubt nichts – der Hintergrund prüft zusätzlich Absender, Dokument, Hauptfenster und Site.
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
      if (!hlsP) {
        hlsP = new Promise((res, rej) => {
          try {
            api.runtime.sendMessage({ t: 'kadri-hls' }, (r) => {
              const err = api.runtime.lastError;
              if (!err && r && r.ok && typeof Hls !== 'undefined') res(); else { hlsP = null; rej(new Error((err && err.message) || (r && r.e) || 'hls.js nicht geladen')); }
            });
          } catch (e) { hlsP = null; rej(e); }
        });
      }
      return hlsP;
    };
    // Angemeldete Typprobe (src/040 mediaAuthProbe): eigener Port, fester Zweck; der Hintergrund prüft Absender, Site,
    // Schema und Bytegrenze selbst und antwortet nur mit dem Typ. Ergebnis 'file' | 'hls' | 'dash' | '' (alles andere).
    const typeProbe = (url) => new Promise((resolve) => {
      let port = null, done = false, timer = 0;
      const fin = (t) => { if (done) return; done = true; clearTimeout(timer); try { port && port.disconnect(); } catch (e) {} resolve(t); };
      timer = setTimeout(() => fin(''), 12000);
      try { port = api.runtime.connect({ name: 'kadri-xhr' }); } catch (e) { fin(''); return; }
      port.onMessage.addListener((m) => {
        if (m && m.t === 'type') fin(m.type === 'file' || m.type === 'hls' || m.type === 'dash' ? m.type : '');
        else if (m && m.t === 'error') fin('');
      });
      port.onDisconnect.addListener(() => fin(''));
      try { port.postMessage({ t: 'req', purpose: 'media-type-probe', url: String(url || '') }); } catch (e) { fin(''); }
    });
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
        else if (m.t === 'chunk' && head) { const u8 = fromB64(m.b); chunks.push(u8); size += u8.length; }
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
    const asFile = (o) => new Promise((resolve) => {
      try {
        api.runtime.sendMessage({ t: 'kadri-file', url: String(o.url || ''), name: String(o.name || ''), noref: o.noref === true }, (r) => {
          const e = api.runtime.lastError; resolve({ ok: !e && !!(r && r.ok), taken: !e && !!(r && r.taken) });
        });
      } catch (e) { resolve({ ok: false, taken: false }); }
    });
    // H2 P2-1: Medienabruf-Eingrenzung eines Players (src/170). Eigener Port „kadri-scope“; der Hintergrund setzt für
    // den Tab des Absenders Medienabrufe nur auf die gemeldeten Adressen frei und entfernt die Regeln, sobald der Port
    // endet. set(urls) → Promise<bool> (true erst nach bestätigten Regeln); close(); onLost(f): Eingrenzung endgültig
    // beendet – der Player stoppt dann jedes native Laden. Ein Lebenszeichen alle 20 s hält den Hintergrund wach.
    // Unerwartet getrennt (Neustart des Hintergrunds): Die Sitzungsregeln bestehen im Browser weiter. Genau ein neuer
    // Port meldet die zuletzt bestätigten Adressen; der Hintergrund ersetzt die verwaisten Regeln dieses Tabs in einem
    // Schritt. Scheitert das (keine Verbindung, keine Bestätigung binnen 5 s, erneutes Trennen), endet die Eingrenzung.
    const mediaScope = () => {
      let port = null, dead = false, q = 0, hb = 0, lost = null, last = null, refused = false, resuming = false;
      const wait = new Map();
      const failAll = () => { wait.forEach((f) => f(false)); wait.clear(); };
      const end = () => {
        if (dead) return false;
        dead = true; clearInterval(hb); failAll();
        return true;
      };
      const cut = () => { const p = port; port = null; try { if (p) p.disconnect(); } catch (e) {} };
      // H2-Korrektur: erst der Player (lost → Elemente entladen), dann den Port trennen (der Hintergrund entfernt daraufhin
      // die Regeln) – nie umgekehrt, sonst könnte ein noch ladendes Element kurz ohne Sperre weiterladen.
      const gone = () => {
        if (!end()) return;
        if (lost) { try { lost(); } catch (e) {} }
        cut();
        // Hintergrund wecken: sein Start entfernt nicht übernommene Eingrenzungsregeln nach einer Frist
        try { api.runtime.connect({ name: 'kadri-scope-wake' }).disconnect(); } catch (e) {}
      };
      const ask = (urls, resume) => new Promise((resolve) => {
        if (dead || !port) { resolve(false); return; }
        const n = ++q;
        wait.set(n, (ok) => { if (ok) last = urls; else refused = true; resolve(ok); });
        setTimeout(() => { if (wait.has(n)) { wait.delete(n); resolve(false); } }, 5000);
        try { port.postMessage({ t: 'set', q: n, urls: urls, resume: !!resume }); } catch (e) { wait.delete(n); resolve(false); }
      });
      const open = () => {
        const p = api.runtime.connect({ name: 'kadri-scope' });
        port = p;
        p.onMessage.addListener((m) => {
          if (p !== port || !m || (m.t !== 'ok' && m.t !== 'fail') || !wait.has(m.q)) return;
          const f = wait.get(m.q); wait.delete(m.q); f(m.t === 'ok');
        });
        p.onDisconnect.addListener(() => {
          if (p !== port || dead) return;
          port = null; failAll();
          const urls = last;
          // abgelehnt, nie bestätigt oder schon ein Wiederaufbau getrennt: Eingrenzung beendet
          if (refused || !urls || resuming) { gone(); return; }
          resuming = true;
          try { open(); } catch (e) { gone(); return; }
          ask(urls, true).then((ok) => { if (dead) return; if (ok) resuming = false; else gone(); });
        });
      };
      try { open(); } catch (e) { return null; }
      // Lebendprüfung je Sekunde: Wird die Erweiterung neu geladen oder entfernt, verwaist dieses Skript (runtime.id fehlt)
      // – nicht jede Fassung meldet das dem Port. Dann endet die Eingrenzung sofort (kein Wiederaufbau möglich). Alle 20 s
      // ein Lebenszeichen an den Hintergrund; scheitert es, gilt der Port als getrennt.
      let beat = 0;
      hb = setInterval(() => {
        if (dead) return;
        let alive = false;
        try { alive = !!(api.runtime && api.runtime.id); } catch (e) { alive = false; }
        if (!alive) { gone(); return; }
        if (++beat % 20 === 0) { try { if (port) port.postMessage({ t: 'ping' }); } catch (e) { gone(); } }
      }, 1000);
      return {
        set: (urls) => (resuming ? Promise.resolve(false) : ask(Array.isArray(urls) ? urls.map(String) : [], false)),
        close: () => { end(); cut(); },
        onLost: (f) => { lost = f; },
      };
    };
    const KADRI_HOOKS = { onSrc: null, loadHls: loadHls, typeProbe: typeProbe, mediaRange: mediaRange, asFile: asFile, mediaScope: mediaScope, saveState: null,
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
    // DASH: unmittelbar vor dem Versand fragt der Hintergrund, ob das Video noch dasselbe ist (src/105 dashGuard)
    try {
      api.runtime.onMessage.addListener((m, sender, reply) => {
        if (!m || m.t !== 'kadri-dash-still' || !sender || sender.id !== api.runtime.id || sender.tab) return;
        let ok = false;
        try { ok = typeof KADRI_HOOKS.dashStill === 'function' && typeof m.guard === 'string' && KADRI_HOOKS.dashStill(m.guard) === true; } catch (e) {}
        reply({ ok });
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
