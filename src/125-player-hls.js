  // hls.js 1.7.3: Level.uri ist die aktive URI, Level.url enthält die Adressen des Levels.
  function hlsLevelAllowed(level, allowed) {
    return !!level && allowed(level.uri) && level.url.every((url) => allowed(url));
  }
  function pruneHlsLevels(hls, allowed, rejected) {
    const remove = hls.levels.map((level, index) => ({ level, index }))
      .filter(({ level }) => level === rejected || !hlsLevelAllowed(level, allowed));
    if (remove.length === hls.levels.length) return false;
    remove.reverse().forEach(({ index }) => hls.removeLevel(index));
    return true;
  }
  // ---------- R1/HLS: Sitzungsgrenze für JEDEN Abruf von hls.js ----------
  // hls.js 1.7.3 lädt alles über drei Konfigurationsklassen: pLoader||loader (Master, Level, Audio- und Untertitel-
  // Playlists samt Aktualisierungen), fLoader||loader (Segmente, Teilsegmente, Initialisierungsdaten, auch für Audio
  // und Untertitel) und loader (AES-Schlüssel, Content-Steering-Liste, Interstitial-Assetliste). EME-Lizenzen
  // (emeEnabled) und CMCD-Berichte (cmcd) haben eigene Netzwege und bleiben aus (hlsSafeConfig). Kadri setzt alle drei
  // Klassen auf denselben geprüften Loader. Er baut auf dem fetch-Loader der Bibliothek auf (nicht auf XHR: XHR schickt
  // an dieselbe Origin immer Cookies und verfolgt Weiterleitungen unsichtbar) und fragt im fetchSetup – synchron
  // unmittelbar vor fetch() – die Sitzungsentscheidung des Öffnungsvorgangs (src/127 m4session, gemeinsam mit Typprobe
  // und MP4-Controller):
  //  - Sitzung nur, solange der Vorgang angemeldet ist, an dieselbe Origin, und OHNE Weiterleitung (redirect 'error'):
  //    eine angemeldete Anfrage kann so nie über eine fremde Origin laufen, kein offener, unklarer Verlauf.
  //  - Einzige Ausnahme, wie beim ersten Abruf des MP4-Controllers: das Manifest des Hauptplayers (erster Abruf der
  //    Instanz, nichts anderes von ihr unterwegs) darf angemeldet Weiterleitungen folgen – mit OFFENEM Ticket: solange
  //    es unterwegs ist, erhält kein anderer Abruf die Sitzung (take senkt), und unmittelbar mit den Antwortköpfen
  //    entscheidet settle: nur Endadresse derselben Origin mit Kette in ihr (Typ 'basic') behält die Sitzung; über
  //    eine fremde Origin (Typ 'cors'), Fehler, Abbruch oder Zeitüberschreitung → Absenken. hls.js nimmt dafür vom
  //    fetchSetup ein Thenable an (request.then(self.fetch)); so liegt settle genau an den Antwortköpfen.
  //    Die Vorschau folgt nie (ihr Manifest liefe parallel zur Wiedergabe und würde die Sitzung sonst senken).
  //  - Alles andere ausdrücklich anonym (credentials 'omit', jede Weiterleitung ohne Cookies). Ein anonymer Versand
  //    (fremde Origin oder Vorgang bereits anonym) senkt die Entscheidung sofort – auch für spätere MP4-Abrufe.
  //  - Ohne Entscheidungsobjekt: anonym. Ohne fetch-Loader in dieser Umgebung: kein HLS (Ende vor jedem Versand).
  // Die Bibliothek exportiert ihren fetch-Loader nicht; sie setzt ihn selbst im Streaming-Modus (progressive) als
  // config.loader. Eine einmalige Instanz liefert die Klasse: nie angehängt (attachMedia), nie gestartet (loadSource),
  // kein Netz, keine Medien, keine Zeitgeber – sie hält nichts und wird nur verworfen (kein destroy: es gäbe nichts
  // abzubauen, und die Lebensdauer-Zählung angehängter Instanzen bleibt unberührt).
  let hlsFetchCls = null;
  function hlsFetchLoader() {
    if (hlsFetchCls !== null) return hlsFetchCls;
    hlsFetchCls = false;
    // Firefox: Die Bibliothek prüft vorher mit „new self.ReadableStream({})“, ob es Datenströme gibt. Aus der abgetrennten Umgebung
    // scheitert genau dieser Aufruf (das leere Objekt gehört nicht der Seite). Nur für diese Prüfung steht ein Platzhalter da –
    // sichtbar allein hier, nie für die Seite; der Loader selbst braucht ihn nicht.
    const probe = GECKO_OWN && typeof self.ReadableStream === 'function';
    try {
      if (probe) Object.defineProperty(self, 'ReadableStream', { value: function () {}, configurable: true });
      const L = new Hls({ progressive: true, enableWorker: false, autoStartLoad: false }).config.loader;
      if (typeof L === 'function' && L !== Hls.DefaultConfig.loader && L.prototype &&
          typeof L.prototype.loadInternal === 'function' && 'fetchSetup' in new L({})) hlsFetchCls = L;
    } catch (e) { hlsFetchCls = false; }
    if (probe) { try { delete self.ReadableStream; } catch (e) {} }
    return hlsFetchCls;
  }
  // Konfiguration jeder Kadri-Instanz: keine Netzwege außerhalb des geprüften Loaders
  function hlsSafeConfig(cfg, loader) {
    return Object.assign(cfg, { loader, pLoader: loader, fLoader: loader, emeEnabled: false, cmcd: undefined,
      enableInterstitialPlayback: false, xhrSetup: undefined, fetchSetup: undefined, progressive: false });
  }
  function ownHlsRequest(url, init) {
    const req = new Request(url, init);
    ownHlsRequests.add(req);
    return req;
  }
  // Fremde Listen und Stücke ohne CORS-Freigabe (ein natives HLS-Video der Seite braucht keine): dieselbe Adresse anonym
  // über den Hintergrund (src/040 bgMedia) – als fertige Antwort an denselben geprüften Loader. Nicht für Schlüssel
  // (bgOk false): Kadri beschafft keinen Schlüssel, den das Dokument nicht selbst lesen darf.
  function hlsBytesAnswer(r, bytes) {
    const status = r.status === 206 ? 206 : r.status >= 200 && r.status <= 599 ? r.status : 502;
    let used = false;
    const all = () => { used = true; return bytes; };
    const reader = () => { let rest = all(); return { cancel: () => Promise.resolve(),
      read: () => { const v = rest; rest = null; return Promise.resolve(v && v.length ? { done: false, value: v } : { done: true, value: undefined }); } }; };
    return { status: status, ok: status < 300, statusText: '', url: r.url, redirected: false, type: 'default', headers: r.headers,
      body: { getReader: reader, cancel: () => Promise.resolve() }, get bodyUsed() { return used; },
      text: () => Promise.resolve(new TextDecoder().decode(all())), arrayBuffer: () => Promise.resolve(all().slice().buffer) };
  }
  async function hlsBg(url, init) {
    const m = /^bytes=(\d+)-(\d+)$/.exec((init && init.headers && new Headers(init.headers).get('Range')) || '');
    const signal = init && init.signal, step = MP4C.range, z = m ? +m[2] : 0;
    const r = await bgMedia(url, m ? { a: +m[1], b: Math.min(z, +m[1] + step - 1) } : { whole: true }, signal);
    let bytes = r.bytes;
    if (m && r.status === 206) {   // Teilstück über 2 MiB: in Bereichen derselben Endadresse
      const parts = [bytes];
      for (let a = +m[1] + step; a <= z && a - +m[1] < MP4C.frag; a += step) {
        const x = await bgMedia(r.url, { a: a, b: Math.min(z, a + step - 1), pin: true }, signal);
        if (x.status !== 206) throw new Error('Teilbereich fehlt');
        parts.push(x.bytes);
      }
      if (parts.length > 1) { bytes = m4concat(parts); r.headers.delete('content-range'); r.headers.delete('content-length'); }
    }
    // Firefox: Response gehört dort der Seitenumgebung – hls.js erkennt deren ArrayBuffer nicht. Dieselbe Antwort von Hand
    if (GECKO_OWN) return hlsBytesAnswer(r, bytes);
    const res = new Response(bytes, { status: r.status === 206 ? 206 : r.status >= 200 && r.status <= 599 ? r.status : 502, headers: r.headers });
    Object.defineProperty(res, 'url', { value: r.url });
    return res;
  }
  function hlsRequest(session, url, init, follow, bgOk) {
    const tk = session ? session.take(url, m4sameOrigin(url), !!follow) : { cred: 'omit', open: false };
    if (tk.cred !== 'same-origin') {
      const anon = () => ownHlsRequest(url, Object.assign({}, init, { credentials: 'omit', redirect: 'follow' }));
      if (!bgOk || m4sameOrigin(url) || !bgMediaHook()) return anon();
      if (bgFirst(url)) return { then: () => hlsBg(url, init) };
      return { then: (send) => Promise.resolve(send(anon())).catch((e) => {
        if (init && init.signal && init.signal.aborted) throw e;
        return hlsBg(url, init).then((r) => { noteBgOrigin(url); return r; }, () => { throw e; });
      }) };
    }
    if (!tk.open) return ownHlsRequest(url, Object.assign({}, init, { credentials: 'same-origin', redirect: 'error' }));
    const req = ownHlsRequest(url, Object.assign({}, init, { credentials: 'same-origin', redirect: 'follow' }));
    let done = false;
    const settle = (fin, r) => { if (!done) { done = true; session.settle(tk, fin, r); } };
    return { then(send) {
      let p;
      try { p = Promise.resolve(send(req)); } catch (e) { settle('', null); return Promise.reject(e); }
      return p.then((r) => { settle(r ? (r.url || url) : '', r || null); return r; }, (e) => { settle('', null); throw e; });
    } };
  }
  // hls.js ruft selbst self.fetch auf. In Firefox hätte das Sonderrechte (Cookies an fremde Server, kein CORS): dort bekommt
  // die Bibliothek statt der Anfrage immer schon deren Ergebnis über Kadris Abruf im Seitenkontext (src/040 ownFetch).
  function hlsSend(q) {
    if (!GECKO_OWN) return q;
    return { then: () => Promise.resolve(typeof q.then === 'function' ? q.then(ownFetch) : ownFetch(q)) };   // (Aufruf: request.then(self.fetch))
  }
  // follow: nur der Hauptplayer (src/170); dort folgt allein das Manifest angemeldet Weiterleitungen (s. o.)
  function guardedHlsLoader(allowed, rejected, onManifest, session, follow) {
    // Wie bisher: Zulässigkeit je Adresse und Playlist (allowed); BaseLoader ruft loadInternal auch bei Retries auf.
    // Neu: dieselbe Klasse für alle Abrufarten (hlsSafeConfig), Versand nur über hlsRequest.
    return class extends hlsFetchLoader() {
      constructor(config) {
        super(config);
        this.fetchSetup = (context, init) => hlsSend(hlsRequest(session, context.url, init, !!follow && context.type === 'manifest', !context.keyInfo));
      }
      // Dokumentierte Loader-Schnittstelle: der empfangene Mastertext geht zusätzlich an die Masteranalyse (src/170).
      load(context, config, callbacks) {
        if (onManifest && context && context.type === 'manifest' && callbacks && typeof callbacks.onSuccess === 'function') {
          const success = callbacks.onSuccess;
          callbacks = Object.assign({}, callbacks, { onSuccess: (response, stats, ctx, details) => {
            try { onManifest(response, ctx || context); } catch (e) {}
            return success(response, stats, ctx, details);
          } });
        }
        return super.load(context, config, callbacks);
      }
      abort() {
        this.denial = null;
        super.abort();
      }
      loadInternal() {
        const { context, callbacks, stats } = this;
        if (!context || !callbacks) return;
        const track = context.levelOrTrack;
        const sourceAllowed = !track || (Array.isArray(track.url) ? hlsLevelAllowed(track, allowed) : allowed(track.url));
        if (sourceAllowed && allowed(context.url)) { super.loadInternal(); return; }
        // Erst nach Rückkehr zum Playlist-Controller abrechnen. Beim Abbruch ist der Vorgang bereits erledigt.
        const denial = this.denial = {};
        queueMicrotask(() => {
          if (this.context !== context || this.callbacks !== callbacks || this.denial !== denial) return;
          if (!rejected(context)) callbacks.onError({ code: 403, text: 'Playlist gesperrt' }, context, null, stats);
        });
      }
    };
  }
  function recoverHlsLevel(hls, context, allowed, media, preview = false) {
    // Eine späte Klassifikation kann auch bei automatischer Auswahl eintreffen. Der abgewiesene Level muss
    // aus der Instanz verschwinden, damit er nach Ablauf der Bibliotheks-Fehlerstrafe nicht erneut gewählt wird.
    const rejected = context.levelOrTrack;
    if (context.type !== 'level' || !hls.levels.includes(rejected) ||
        !hls.levels.some((level) => level !== rejected && hlsLevelAllowed(level, allowed))) return false;
    hls.stopLoad();
    pruneHlsLevels(hls, allowed, rejected);
    hls.startLevel = preview ? 0 : hls.levels.length - 1;
    hls.loadLevel = preview ? 0 : -1;
    hls.nextLoadLevel = hls.startLevel;
    hls.startLoad(media.currentTime || -1);
    return true;
  }
  // ---------- Natives HLS-Original: Start durch Kadri nur mit vollständiger, gültiger Masterentscheidung ----------
  // Ein natives Seitenvideo lädt die Varianten seiner Hauptliste ohne Kadris Prüfung. Je Playerinstanz und exakter
  // Hauptlistenadresse (Herkunft, Pfad, Query) gilt deshalb ein kleiner, nachvollziehbarer Zustand:
  //   (kein Eintrag) Analyse nicht begonnen            pending   Analyse läuft (ab loadSource)
  //   complete       Hauptliste vollständig gelesen    failed    Abruf/Parsen fehlgeschlagen oder abgebrochen
  //   denied         eine Adresse dieser Hauptliste wurde abgelehnt (bleibt bestehen)
  //   incomplete     nicht jede Adresse erfasst: Budget erschöpft, dynamische Pfade (Content Steering, Variablen)
  //                  oder nicht auswertbare Angabe (bleibt bestehen)
  // Vollständig heißt: jede URI-Zeile und jedes URI-Attribut des tatsächlich empfangenen Mastertexts (auch I-Frame-,
  // Session- und Mediengruppen, die hls.js nicht als Level führt) sowie die Level-/Alias-/Spuradressen von hls.js.
  // Eine neue Analyse derselben Hauptliste setzt pending und überholt die vorige; Rückmeldungen eines alten Laufs
  // zählen nicht. Innerhalb derselben Playerinstanz und Hauptlistenadresse ist das Wissen monoton: erfasste Adressen,
  // denied und incomplete werden nie zurückgenommen. Eine andere Adresse (auch nur andere Query) oder ein neuer Player
  // beginnt mit eigenem Eintrag. Freigabe nur bei complete ohne pending/failed/denied und wenn jede erfasste Adresse heute zulässig
  // ist. Fehlender Eintrag, laufende oder gescheiterte Analyse: keine Freigabe – unbekannt ist nicht erlaubt.
  // Budget: höchstens 512 eindeutige Adressen (Herkunft, Pfad, Query) je Hauptliste und 8 Hauptlisten je Player.
  // Duplikate zählen nicht; die 513. eindeutige Adresse wird nicht gespeichert, sondern macht den Eintrag unvollständig.
  const HLS_MASTER_RECS = 8, HLS_MASTER_URLS = 512;
  // Form und Länge vor jeder Aufnahme: vollständige Eingabe samt Fragment höchstens MEDIA_LIMITS.urlLen Zeichen,
  // http(s) ohne Zugangsdaten (mediaUrlOk); das Fragment fällt erst danach aus dem Schlüssel. Dieselbe Entscheidung
  // wie für positive Typbelege und die Probe (src/040 mediaEvidenceKey).
  const hlsUrlOk = (u) => typeof u === 'string' && u.length <= MEDIA_LIMITS.urlLen && !!mediaEvidenceKey(u);
  function hlsMasterRec(st, master, create) {
    if (!hlsUrlOk(master)) return null;   // keine Aufnahme, also keine Freigabe für diese Hauptliste
    const key = dashUrlKey(master);
    if (!key) return null;
    if (!st.hlsMasters) st.hlsMasters = new Map();
    let rec = st.hlsMasters.get(key) || null;
    if (!rec && create && st.hlsMasters.size < HLS_MASTER_RECS) {
      rec = { urls: [], keys: new Set(), pending: false, complete: false, failed: false, denied: false, incomplete: false, run: null };
      st.hlsMasters.set(key, rec);
    }
    return rec;
  }
  function hlsMasterBegin(st, master) {
    const rec = hlsMasterRec(st, master, true);
    if (!rec) return null;
    // Erneute Analyse: pending, failed und complete gelten je Lauf. Adressen werden nur vereinigt (gemeinsames
    // Budget), denied und incomplete bleiben – eine kürzere oder ältere Liste nimmt kein früheres Wissen zurück.
    const run = {};
    rec.run = run; rec.pending = true; rec.failed = false; rec.complete = false;
    return run;
  }
  function hlsMasterAdd(rec, u) {
    const key = hlsUrlOk(u) ? dashUrlKey(u) : '';
    if (!key) { rec.incomplete = true; return; }   // überlang, nicht http(s) oder mit Zugangsdaten: nicht gespeichert
    if (rec.keys.has(key)) return;
    if (rec.keys.size >= HLS_MASTER_URLS) { rec.incomplete = true; return; }
    rec.keys.add(key); rec.urls.push(u);
  }
  // Empfangener Mastertext (Basis: tatsächliche Antwortadresse wie bei hls.js)
  const HLS_URI_ATTR = /\bURI="([^"]*)"/g;
  function hlsMasterText(st, master, run, base, text) {
    const rec = hlsMasterRec(st, master, false);
    if (!rec || rec.run !== run || !rec.pending) return;
    if (typeof text !== 'string' || !/^\uFEFF?#EXTM3U/.test(text)) { rec.failed = true; return; }
    run.text = true;
    noteMediaType(master, 'hls'); if (base) noteMediaType(base, 'hls');
    // Weitergeleitete Endadresse: Teil derselben Entscheidung (Länge, Form, Zulässigkeit) – ist sie nicht erfassbar,
    // fehlt ihr Typbeleg, und der Datensatz ist unvollständig (keine native Freigabe).
    if (base && dashUrlKey(base) !== dashUrlKey(master)) hlsMasterAdd(rec, base);
    // Medienplaylist: Stücke, Init und Schlüssel sind keine Playlists (wie beim Playlist-Guard); als weitere Playlist
    // verweist dort nur RENDITION-REPORT. Dynamische Angaben (Variablen, Content Steering) gelten in beiden Arten.
    const media = /^#EXT(?:INF|-X-TARGETDURATION):/m.test(text);
    for (const raw of text.split(/\r\n|\r|\n/)) {
      const line = raw.trim();
      if (!line) continue;
      if (line.indexOf('{$') >= 0 || /^#EXT-X-(?:CONTENT-STEERING|DEFINE)\b/.test(line)) rec.incomplete = true;
      if (media && !/^#EXT-X-RENDITION-REPORT:/.test(line)) continue;
      const refs = [];
      if (line[0] === '#') {
        HLS_URI_ATTR.lastIndex = 0;
        for (let m = HLS_URI_ATTR.exec(line); m; m = HLS_URI_ATTR.exec(line)) refs.push(m[1]);
      } else refs.push(line);
      for (const ref of refs) {
        let abs = '';
        if (ref.indexOf('{$') < 0) { try { abs = new URL(ref, base).href; } catch (e) {} }
        if (abs) hlsMasterAdd(rec, abs); else rec.incomplete = true;
      }
    }
  }
  function hlsMasterParsed(st, master, run, data) {
    const rec = hlsMasterRec(st, master, false);
    if (!rec || rec.run !== run || !rec.pending) return rec;
    ((data && data.levels) || []).forEach((l) => { hlsMasterAdd(rec, l.uri); (Array.isArray(l.url) ? l.url : [l.url]).forEach((u) => hlsMasterAdd(rec, u)); });
    ((data && data.audioTracks) || []).concat((data && data.subtitleTracks) || []).forEach((t) => hlsMasterAdd(rec, t.url));
    rec.pending = false;
    if (run.text && !rec.failed) { rec.complete = true; } else { rec.complete = false; rec.failed = true; }
    return rec;
  }
  function hlsMasterFailed(st, master, run) {
    const rec = hlsMasterRec(st, master, false);
    if (rec && rec.run === run && rec.pending) { rec.pending = false; rec.failed = true; }
  }
  function noteHlsDenial(st, master) {
    const rec = hlsMasterRec(st, master, true);
    if (rec) rec.denied = true;   // ohne Platz für einen Eintrag bleibt die Hauptliste unbekannt: keine Freigabe
  }
  // Darf Kadri das native Original mit dieser Adresse starten oder verstellen? Typ nach Belegen (src/040 mediaTypeOf):
  // HLS (auch endungslos, .m3u, irreführendes .mp4) nur mit positiver Masterentscheidung; DASH nie; eine Datei nur mit
  // eigenem lesbarem Dateibeleg. Dateiendung, Seitenangaben, unlesbare oder ausstehende Probe: nicht.
  function hlsNativeStartAllowed(st, url) {
    if (!url) return true;   // keine prüfbare Adresse (MediaSource/Blob der Seite): keine Typentscheidung möglich
    const rec = st.hlsMasters ? st.hlsMasters.get(dashUrlKey(url)) : null;
    const type = mediaTypeFor(st, url);   // dokumentweite Belege plus der angemeldete Dateibeleg nur dieses Vorgangs
    if (type === 'dash') return false;
    if (!rec && type !== 'hls') return type === 'file';
    if (st.noNativeHlsStart || !rec) return false;
    return rec.complete && !rec.pending && !rec.failed && !rec.denied && !rec.incomplete &&
      rec.urls.every((u) => mediaSourceAllowed(u));
  }
