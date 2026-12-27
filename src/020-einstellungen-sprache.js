  // ================= Einstellungen =================
  const CONFIG = {
    // '' = Android fragt nach dem Player (einmal "Immer" wählen).
    // Oder fest: 'org.videolan.vlc' (VLC), 'is.xyz.mpv' (mpv),
    // 'com.mxtech.videoplayer.ad' (MX Player), 'com.brouken.player' (Just Player)
    player: '',
    minWidth: 160,      // kleinere Videos ignorieren
    bottomOffset: 64,   // Abstand des Buttons vom unteren Videorand (über der Steuerleiste)
    rightOffset: 12,    // Abstand vom rechten Videorand
    // Was "Player" öffnet: 'browser' = eingebauter Vollbild-Player (klappt auf praktisch allen Seiten),
    // 'external' = sofort die externe App (VLC, Just Player …). Im eingebauten Player gibt es dafür auch einen Knopf.
    defaultPlayer: 'browser',
    // true = eingebauter Player startet im Vollbild (in der Ausrichtung, wie du das Handy hältst; gedreht wird nur per Knopf).
    // false = als Fenster ohne Vollbild-Hinweis des Browsers; Vollbild/Querformat dann nur über den Drehen-Knopf.
    startFullscreen: true,
    // Facebook: Bild direkt von Facebooks eigenem Player spiegeln (immer das richtige Video, gleiche Qualität wie im
    // Browser). false = selbst nach der Videodatei suchen.
    fbMirror: true,
    // Lupen-Glas wie bei iOS 26 / macOS: das Bild hinter Knöpfen und Reglern wird am Rand gebogen und leicht vergrößert.
    // false = einfaches Milchglas (spart etwas Rechenleistung)
    lensGlass: false,
    progressLine: true,   // dünne Fortschrittslinie ganz unten, wenn die Leisten ausgeblendet sind (im Format-Menü umschaltbar)
    ambient: true,   // Ambient-Modus: Farben des Bildes leuchten weich in die schwarzen Ränder (im Format-Menü umschaltbar)
    autoRotate: false,  // true = Querformat-Videos im Vollbild automatisch drehen
    resumeAfterClose: true,   // nach dem Schließen des Players läuft das Video auf der Seite weiter
    holdSpeed: 2,             // lange ins Video drücken = so viel schneller, solange du hältst
    topGuard: 0.15,           // oberer Rand (Anteil der Höhe): hier starten keine Helligkeits-/Lautstärke-Gesten (Schnelleinstellungen)
    bottomGuard: 0.15,        // unterer Rand: ebenso (Home-Wischgeste von Android)
    skipSeconds: 10,          // Doppeltipp links/rechts und die Sprung-Knöpfe: so viele Sekunden
    subSize: 'm',             // Untertitel: 's' klein, 'm' mittel, 'l' groß
    subHigh: false,           // Untertitel oben im Bild statt unten (z. B. wenn das Video eigene Texte unten hat)
    language: 'auto',         // Sprache der Oberfläche: 'auto' (wie der Browser), 'de' oder 'en'
    dialogBoost: false,       // Dialog-Verstärker (Stimmen deutlicher) – im ⋮-Menü umschaltbar
    // Spul-Vorschau: 'thumb' = kleines Vorschaubild über der Leiste (Standard), 'live' = das Video selbst springt beim
    // Ziehen mit (geht überall, auch beim Spiegeln)
    seekPreview: 'thumb',
    openUi: 'quiet',          // Beim Öffnen: 'quiet' = nur das Bild (Bedienung nach dem ersten Antippen), 'controls' = gleich mit Bedienung
    seekZoom: true,           // Lupe beim Spulen: Finger unter die Leiste = feiner (Ausschnitt ~1 min)
    seekBuzz: true,           // kurzes Vibrieren beim Spulen (Wechsel der Lupen-Stufe)
    leaveAction: 'play',      // in eine andere App wechseln: 'play' = weiterlaufen lassen (wie der Browser es erlaubt), 'pause' = anhalten
    // Kadri Helper "Video-Assistent Helfer" (eigene APK): Läuft sie, steuern die Wischgesten die ECHTE Helligkeit und
    // Medienlautstärke des Handys. Läuft sie nicht, regelt der Player wie bisher nur das Video. false = nie fragen.
    systemHelper: true,
    // Wo der Button sitzt: 'below' = direkt unter dem Video, 'video' = am Rand im Video, 'top' = oben am Bildschirmrand
    buttonAt: 'below',
    // Button nur zeigen, wenn das Video mit Ton läuft (stumme Feed-Videos lösen ihn nicht aus) – wie Samsung Internet
    onlyWithSound: true,
    topOffset: 12,      // Abstand vom oberen Rand bei buttonAt: 'top'
    // Seiten, die YTDLnis (yt-dlp) herunterladen kann – nur hier erscheint der Download-Button ⬇.
    // Nach der offiziellen Liste von yt-dlp. Eigene Seiten einfach ergänzen, z. B. 'beispiel.de'.
    ytdlpSites: [
      'youtube.com', 'youtu.be', 'youtube-nocookie.com', 'facebook.com', 'fb.watch', 'instagram.com',
      'x.com', 'twitter.com', 'tiktok.com', 'reddit.com', 'redd.it', 'vimeo.com', 'dailymotion.com', 'dai.ly',
      'twitch.tv', 'kick.com', 'pinterest.com', 'pinterest.de', 'pin.it', 'linkedin.com', 'snapchat.com',
      't.me', 'bilibili.com', 'b23.tv', 'streamable.com', 'imgur.com', 'tumblr.com', '9gag.com', 'rumble.com',
      'bitchute.com', 'odysee.com', 'vk.com', 'vkvideo.ru', 'ok.ru', 'ardmediathek.de', 'zdf.de', 'arte.tv',
      '3sat.de', 'bandcamp.com', 'soundcloud.com', 'weibo.com', 'douyin.com', 'likee.video', 'coub.com',
      'loom.com', 'mixcloud.com', 'naver.com', 'nicovideo.jp', 'vidio.com', 'bsky.app',
      'xvideos.com', 'xhamster.com',
    ],
    // Wohin "Herunterladen" auf Seiten geht, die yt-dlp kennt: 'ytdlnis' = direkt in YTDLnis öffnen (ohne Teilen-Menü),
    // 'share' = Teilen-Menü (z. B. für Seal oder andere Apps). Lange auf ⬇ drücken zeigt immer alle Wege.
    downloader: 'ytdlnis',
    // true = Download-Button auf allen Seiten zeigen (yt-dlp versucht es dann mit seinem allgemeinen Modus)
    downloadEverywhere: false,
    // Seiten, auf denen nur der Download-Button (YTDLnis) erscheint – externer Player klappt dort nicht
    downloadOnlySites: ['youtube.com', 'youtu.be', 'youtube-nocookie.com', 'twitch.tv'],
    // Seiten, auf denen das Skript ganz aus ist (Kopierschutz/DRM – weder Player noch Download möglich)
    disabledSites: ['netflix.com', 'disneyplus.com', 'primevideo.com', 'amazon.de', 'amazon.com',
      'max.com', 'hbomax.com', 'hulu.com', 'paramountplus.com', 'tv.apple.com', 'wowtv.de', 'sky.de',
      'skyshowtime.com', 'joyn.de', 'plus.rtl.de', 'rtlplus.de', 'crunchyroll.com', 'dazn.com',
      'magentatv.de', 'waipu.tv', 'zattoo.com', 'spotify.com'],
  };

  // ----- Dauerhafter Speicher (Violentmonkey; ohne GM-Rechte ersatzweise der Speicher der Seite) -----
  const store = {
    get(k, d) {
      try { if (typeof GM_getValue === 'function') { const v = GM_getValue(k, undefined); if (v !== undefined) return v; } } catch (e) {}
      try { const v = localStorage.getItem('evp-s-' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; }
    },
    set(k, v) {
      try { if (typeof GM_setValue === 'function') { GM_setValue(k, v); return; } } catch (e) {}
      try { localStorage.setItem('evp-s-' + k, JSON.stringify(v)); } catch (e) {}
    },
  };
  // Eigene Einstellungen (im Player: ⋯ → Einstellungen) gelten vor den Werten oben und überstehen Updates des Skripts
  const SETTING_KEYS = ['startFullscreen', 'lensGlass', 'ambient', 'progressLine', 'holdSpeed', 'topGuard', 'bottomGuard',
    'skipSeconds', 'systemHelper', 'downloader', 'autoRotate', 'subSize', 'subHigh', 'language', 'leaveAction', 'dialogBoost', 'seekPreview',
    'seekZoom', 'seekBuzz', 'openUi',
    // Seitenlisten (in Kadri über die Einstellungsseite änderbar; ein eigener Wert ersetzt die Liste oben)
    'ytdlpSites', 'downloadOnlySites', 'disabledSites'];
  const CONFIG_DEFAULT = {};
  SETTING_KEYS.forEach((k) => { CONFIG_DEFAULT[k] = CONFIG[k]; });
  const userSettings = () => { const o = store.get('settings', {}); return o && typeof o === 'object' ? o : {}; };
  (() => { const o = userSettings(); SETTING_KEYS.forEach((k) => {
    if (!(k in o) || o[k] === null) return;
    if (Array.isArray(CONFIG[k]) && !(Array.isArray(o[k]) && o[k].every((x) => typeof x === 'string'))) return;   // Seitenliste kaputt → Standard
    CONFIG[k] = o[k];
  }); })();
  function setSetting(k, v) {
    CONFIG[k] = v;
    const o = userSettings(); o[k] = v; store.set('settings', o);
  }
  function resetSettings() { store.set('settings', {}); SETTING_KEYS.forEach((k) => { CONFIG[k] = CONFIG_DEFAULT[k]; }); }

  // ----- Sprache: Deutsch / English (Einstellungen → Sprache; „Auto“ = Sprache des Browsers) -----
  // Alle Texte stehen im Skript auf Deutsch; tr() übersetzt sie an den Stellen, durch die alles läuft (Hinweise,
  // Anzeigen, Menüs, Beschriftungen). Zusammengesetzte Texte über Muster bzw. Teil für Teil (getrennt durch „ – “).
  const UI_EN = () => (CONFIG.language === 'en' ? true : CONFIG.language === 'de' ? false : !/^de\b/i.test(navigator.language || ''));
  const EN = {
    // S4b: DASH-Ebenen (src/046), Warteblatt (src/105), Diagnose
    'Kadri sieht dieses Video erst seit kurzem – einige Sekunden weiterlaufen lassen und erneut tippen': 'Kadri has only been watching this video for a short time – let it play a few more seconds and tap again',
    'DASH vermutet – Manifest nicht lesbar': 'Probably DASH – manifest not readable',
    'Manifest wurde nicht mitgelesen – Seite neu laden und das Video starten': 'The manifest was not captured – reload the page and start the video',
    'Die Seite lädt den Stream verdeckt (Hintergrund-Thread oder eingebettetes Dokument) – kein sicherer Nachweis möglich': 'The page loads the stream out of sight (background thread or embedded document) – no reliable proof possible',
    'DASH vermutet – Manifest nicht auswertbar': 'Probably DASH – manifest cannot be evaluated',
    'Inhalt ist kein gültiges, lesbares MPD': 'The content is not a valid, readable MPD',
    'DASH-Stream erkannt – Manifest nicht mehr verfügbar': 'DASH stream detected – manifest no longer available',
    'Video kurz abspielen und erneut tippen': 'Play the video briefly and tap again',
    'DASH-Stream erkannt – Zuordnung zum Video nicht nachgewiesen': 'DASH stream detected – not proven to belong to this video',
    'Stücke kommen von einem anderen Server als im Manifest angegeben': 'Segments come from a different server than the manifest states',
    'Stück-Adressen tragen Zusatzparameter, die das Manifest nicht nennt': 'Segment addresses carry extra parameters the manifest does not declare',
    'Geladene Stücke passen nicht zur Zeitleiste des Manifests': 'Loaded segments do not match the manifest timeline',
    'Ladevorgänge der Seite sind nicht sichtbar (Hintergrund-Thread) – kein sicherer Nachweis möglich': 'The page loads out of sight (background thread) – no reliable proof possible',
    'Noch keine Stücke dieses Manifests gesehen – Video einige Sekunden abspielen und erneut tippen': 'No segments of this manifest seen yet – play the video for a few seconds and tap again',
    'Erst wenige Stücke gesehen – Video einige Sekunden weiterlaufen lassen und erneut tippen': 'Only a few segments seen – let the video play a few more seconds and tap again',
    'Stücke zuletzt vor über 20 s geladen – Video kurz abspielen und erneut tippen': 'Segments last loaded over 20 s ago – play the video briefly and tap again',
    'Mehrere Videos spielen gleichzeitig – die anderen anhalten und erneut tippen': 'Several videos are playing – pause the others and tap again',
    'Mehrere Streams passen (z. B. Werbung) – nach der Werbung erneut tippen': 'Several streams match (e.g. an ad) – tap again after the ad',
    'Länge des Streams passt nicht zum Video': 'Stream length does not match the video',
    'DASH-Stream erkannt – Zuordnung hier nicht möglich': 'DASH stream detected – cannot be matched here',
    'Stream-Form (Byte-Bereiche einer Datei) erlaubt keinen sicheren Nachweis': 'Stream form (byte ranges of one file) allows no reliable proof',
    'DASH-Stream erkannt – Quelle hat sich geändert': 'DASH stream detected – source has changed',
    'Erneut tippen': 'Tap again',
    'DASH-Stream zugeordnet – Format wird noch nicht gespeichert': 'DASH stream matched – format cannot be saved yet',
    'DASH-Stream zugeordnet – Tonformat wird noch nicht gespeichert': 'DASH stream matched – audio format cannot be saved yet',
    'DASH-Stream zugeordnet – Tonformat HE-AAC wird noch nicht gespeichert': 'DASH stream matched – HE-AAC audio cannot be saved yet',
    'Ton HE-AAC – gespeichert wird bisher nur AAC-LC': 'Audio HE-AAC – only AAC-LC can be saved so far',
    'DASH-Stream zugeordnet – nicht speicherbar': 'DASH stream matched – cannot be saved',
    'DASH-Stream – nicht speicherbar': 'DASH stream – cannot be saved',
    'Live-Stream': 'Live stream',
    'Geschützt (DRM)': 'Protected (DRM)',
    'Mehrere Abschnitte (Perioden) – noch nicht unterstützt': 'Several sections (periods) – not supported yet',
    'Länge unbekannt': 'Length unknown',
    'Länge': 'Length',
    'Zu lang (über 48 h)': 'Too long (over 48 h)',
    'Ohne Ton (gespeichert wird nur mit Tonspur)': 'No audio (only saved with an audio track)',
    'Kein Video': 'No video',
    'DASH-Stream zugeordnet – Stream-Form wird noch nicht gespeichert': 'DASH stream matched – stream form cannot be saved yet',
    'Adressierung der Stücke nicht unterstützt': 'Segment addressing not supported',
    'Aufbau des Manifests nicht unterstützt': 'Manifest structure not supported',
    'DASH-Stream zugeordnet – Manifest nicht prüfbar': 'DASH stream matched – manifest cannot be checked',
    'Aufbau nicht eindeutig (z. B. mehrere Server-Alternativen)': 'Structure ambiguous (e.g. several server alternatives)',
    // S4b-5: Vorprüfung im Gleichlauf mit dem Helfer
    'Ladebeginn der Stücke nicht feststellbar – kein sicherer Nachweis möglich': 'Segment request start cannot be determined – no reliable proof possible',
    'Stücke kamen von verschiedenen Server-Alternativen (CDN-Wechsel) – Video weiterlaufen lassen und erneut tippen': 'Segments came from different server alternatives (CDN switch) – let the video play and tap again',
    'Stücke passen zu verschiedenen Server-Alternativen – keine eindeutige Auswahl': 'Segments match different server alternatives – no unique choice',
    'Server-Alternative für diesen Stream nicht eindeutig bestimmbar': 'The server alternative for this stream cannot be determined uniquely',
    'Diese Version von Kadri Helper kennt keine Server-Alternativen (mehrere BaseURL)': 'This version of Kadri Helper does not support server alternatives (several BaseURL)',
    'Manifest verlangt Adressparameter (UrlQueryInfo) in einer nicht unterstützten Form': 'The manifest requires address parameters (UrlQueryInfo) in an unsupported form',
    'Diese Version von Kadri Helper kennt keine Adressparameter aus dem Manifest (UrlQueryInfo)': 'This version of Kadri Helper does not support address parameters from the manifest (UrlQueryInfo)',
    'Adressparameter des Manifests (UrlQueryInfo) in dieser Form nicht unterstützt': 'Address parameters of the manifest (UrlQueryInfo) are not supported in this form',
    'diese Version von Kadri Helper kennt keine Adressparameter aus dem Manifest': 'this version of Kadri Helper does not support address parameters from the manifest',
    'DASH-Stream erkannt – nicht speicherbar': 'DASH stream detected – cannot be saved',
    'Manifest nennt mehrere Server-Alternativen (BaseURL) – noch nicht unterstützt': 'The manifest lists several server alternatives (BaseURL) – not supported yet',
    'Manifest widersprüchlich': 'Manifest contradicts itself',
    'Tonspur': 'audio track',
    'Videospur': 'video track',
    'statt': 'instead of',
    'Länge der Spuren passt nicht zur Dauer': 'track lengths do not match the duration',
    'Manifest widersprüchlich: Zeitleiste der Stücke mit Lücken oder Überschneidungen': 'Manifest contradicts itself: segment timeline has gaps or overlaps',
    'Zu viele Stücke oder zu groß für einen Download': 'Too many segments or too large for one download',
    'DASH-Stream zugeordnet – Kadri Helper nicht gekoppelt': 'DASH stream matched – Kadri Helper not paired',
    'In den Kadri-Einstellungen „Kadri Helper koppeln“': 'In the Kadri settings, “Pair Kadri Helper”',
    'DASH-Stream zugeordnet – Kadri Helper erkennt die Kopplung nicht mehr': 'DASH stream matched – Kadri Helper no longer accepts this pairing',
    'Neu koppeln': 'Pair again',
    'DASH-Stream zugeordnet – Kadri Helper nicht erreichbar': 'DASH stream matched – Kadri Helper not reachable',
    'App öffnen und erneut tippen': 'Open the app and tap again',
    'DASH-Stream zugeordnet – Kadri Helper kann ihn nicht speichern': 'DASH stream matched – Kadri Helper cannot save it',
    'Diese Version von Kadri Helper speichert kein DASH': 'This version of Kadri Helper does not save DASH',
    'Diese Version von Kadri Helper speichert dieses Format noch nicht – App aktualisieren': 'This version of Kadri Helper does not save this format yet – update the app',
    'gespeichert wird bisher nur H.264 mit AAC-LC (MP4) oder VP9 mit Opus (WebM)': 'only H.264 with AAC-LC (MP4) or VP9 with Opus (WebM) can be saved so far',
    'gespeichert wird bisher nur AAC-LC (MP4) oder Opus (WebM)': 'only AAC-LC (MP4) or Opus (WebM) can be saved so far',
    'Video': 'Video',
    'Ton': 'Audio',
    'Kadri Helper prüft … – Auswahl erscheint gleich hier': 'Kadri Helper is checking … – the choice will appear here',
    'Keine Antwort von Kadri Helper – nichts gestartet. Bitte erneut tippen': 'No answer from Kadri Helper – nothing started. Please tap again',
    'Anonymisierte Diagnose kopiert': 'Anonymised diagnostics copied',
    'Vollständige Diagnose kopieren (mit Adressen)': 'Copy full diagnostics (with addresses)',
    'Vollständige Diagnose kopiert – enthält Adressen, nur bewusst weitergeben': 'Full diagnostics copied – contains addresses, share deliberately only',
    'Diagnosebericht': 'Diagnostic report',
    'Die Vollfassung enthält Hosts, Pfade und ggf. IDs. Vor dem Teilen prüfen.': 'Full diagnostics include hosts, paths and possibly IDs. Review before sharing.',
    'Seite oder Video gewechselt. Bitte neu auswählen.': 'Page or video changed. Select again.',
    'Kopie läuft. Schließen bricht sie nicht ab.': 'Copy in progress. Closing will not cancel it.',
    'Vorheriger Kopiervorgang beendet.': 'Previous copy operation finished.',
    'Bitte manuell kopieren. In der Zwischenablage kann noch die Vollfassung stehen.': 'Please copy manually. The clipboard may still contain the full report.',
    'Noch nicht kopiert. Die anonyme Kopie folgt nach der laufenden Kopie, solange der Bericht offen bleibt.': 'Not copied yet. The anonymous copy follows the current copy if this report stays open.',
    'Kopieren nicht möglich': 'Cannot copy',
    'Kopieren blockiert. Bitte laufende Kopie abwarten.': 'Copy blocked. Wait for the current copy to finish.',
    'Kopieren blockiert. Bitte zuerst den Dialog schließen.': 'Copy blocked. Close the dialog first.',
    'Vorherige Kopie fehlgeschlagen.': 'Previous copy failed.',
    'Link manuell kopieren': 'Copy link manually',
    'Anonyme Diagnose manuell kopieren': 'Copy anonymous diagnostics manually',
    'Nicht automatisch kopiert. Markierung lange drücken oder Strg+C verwenden.': 'Not copied automatically. Touch and hold the selection or press Ctrl+C.',
    'Diagnose konnte nicht erstellt werden': 'Could not create diagnostics',
    // Knöpfe & Bedienung
    'Im Videoplayer öffnen': 'Open in video player', 'Herunterladen (z. B. mit YTDLnis)': 'Download (e.g. with YTDLnis)',
    'Video speichern': 'Save video', 'Speichern': 'Save', 'Im Video-Fenster bestätigen': 'Confirm in the video frame',
    'Bitte im Video-Fenster bestätigen': 'Please confirm in the video frame',
    'Nichts geteilt oder geöffnet – bitte direkt im Video-Fenster bestätigen': 'Nothing shared or opened – please confirm directly in the video frame', 'Mit YTDLnis': 'With YTDLnis', 'Link teilen': 'Share link',
    'Teilen-Menü': 'Share menu', 'Kadri Helper · direkt aufs Handy': 'Kadri Helper · straight to the phone',
    'Kadri Helper lädt – du kannst die Seite verlassen; Fortschritt in der Benachrichtigung': 'Kadri Helper is downloading – you can leave the page; progress in the notification',
    'Kadri Helper nicht gekoppelt – in den Kadri-Einstellungen „Kadri Helper koppeln“': 'Kadri Helper not paired – Kadri settings, “Pair Kadri Helper”',
    'Kadri Helper nicht erreichbar – App öffnen und erneut tippen': 'Kadri Helper not reachable – open the app and tap again',
    'Kadri Helper erkennt diese Kopplung nicht mehr – neu koppeln': 'Kadri Helper no longer accepts this pairing – pair again',
    'Keine speicherbare Videodatei erkannt – Video abspielen und erneut tippen': 'No savable video file found – play the video and tap again',
    'Quelle nicht sicher diesem Video zugeordnet – Video kurz abspielen und erneut tippen': 'Source not reliably linked to this video – play it briefly and tap again',
    'Nur Teilstücke eines Streams erkannt – Video abspielen und erneut tippen': 'Only stream fragments found – play the video and tap again',
    'DASH-Stream erkannt – derzeit nicht unterstützt': 'DASH stream detected – not supported yet',
    'Vermutlich DASH-Stream – nicht sicher zugeordnet und derzeit nicht unterstützt': 'Probably a DASH stream – not reliably matched to this video and not supported yet',
    'Stream erkannt – diese Version von Kadri Helper speichert keine Streams': 'Stream found – this version of Kadri Helper does not save streams',
    'Video geschützt (DRM/verschlüsselt) – nicht speicherbar': 'Video protected (DRM/encrypted) – cannot be saved',
    'Die Quelle hat sich geändert – bitte erneut tippen': 'The source changed – please tap again',
    'Wartet auf Internet – setzt automatisch fort': 'Waiting for internet – resumes automatically', 'Verbindung gestört – neuer Versuch in Kürze': 'Connection problem – retrying shortly',
    'In externer App öffnen': 'Open in external app', 'Schließen': 'Close', 'Wiedergabe': 'Play',
    'Geschwindigkeit': 'Speed', 'Bild-in-Bild': 'Picture-in-picture', 'Qualität': 'Quality', 'Bildformat': 'Aspect ratio',
    'Drehen': 'Rotate', 'Sperren': 'Lock', 'Bedienung sperren': 'Lock controls', 'Entsperren': 'Unlock', 'Mehr': 'More',
    'Untertitel': 'Subtitles', 'Position': 'Position', 'Format': 'Format', 'Auto': 'Auto', 'Stufe': 'Level',
    // Menüs
    'Einstellungen': 'Settings', 'Tonspur': 'Audio track', 'Standbild speichern': 'Save snapshot', 'Aus': 'Off', 'An': 'On',
    'aus': 'off', 'an': 'on', 'Datei laden …': 'Load file …', '.srt, .vtt oder .ttml vom Handy': '.srt, .vtt or .ttml from your phone',
    'Größe': 'Size', 'klein': 'small', 'mittel': 'medium', 'groß': 'large', 'Lage': 'Position', 'unten im Bild': 'bottom of picture',
    'oben im Bild': 'top of picture', 'Früher zeigen': 'Show earlier', 'Später zeigen': 'Show later', 'eigene Datei': 'own file',
    'von der Seite': 'from the page', 'Suche Untertitel der Seite …': 'Looking for subtitles on the page …',
    'Automatisch': 'Automatic', 'passt sich der Verbindung an': 'adapts to your connection', 'Original': 'Original',
    'Füllen': 'Fill', 'Strecken': 'Stretch',
    // Einstellungen (kurz)
    'Design': 'Design', 'Glas': 'Glass', 'Schlicht': 'Plain', 'Vollbild': 'Full screen', 'Ambient': 'Ambient',
    'Fortschrittslinie': 'Progress line', 'Sprungweite': 'Skip', 'Abbrechen': 'Cancel', 'Halten': 'Hold', 'Lupe': 'Zoom', 'Spul-Lupe': 'Seek zoom', 'Beim Öffnen': 'On open', 'Nur Bild': 'Picture only', 'Mit Bedienung': 'With controls', 'Vibration': 'Vibration', 'LIVE': 'LIVE', 'Video hat gewechselt – Spulen abgebrochen': 'Video changed – seeking cancelled', 'Spul-Vorschau': 'Seek preview', 'Im Bild': 'In video', 'Kleines Bild': 'Thumbnail', 'Wischsperre oben': 'Swipe guard top', 'Wischsperre unten': 'Swipe guard bottom', 'Schmal': 'Narrow', 'Mittel': 'Medium', 'Breit': 'Wide', 'Sehr breit': 'Extra wide',
    'Link teilen': 'Share link', 'Zurück': 'Back', 'Wiederholen': 'Repeat', 'Wiederholen aus': 'Repeat off', 'Wiederholen: endlos': 'Repeat: endless', 'Sleep-Timer': 'Sleep timer', 'Ende des Videos': 'End of video', 'Läuft': 'Running', 'Sleep-Timer aus': 'Sleep timer off', 'Sleep-Timer: angehalten': 'Sleep timer: paused', 'Sleep-Timer: Ende des Videos': 'Sleep timer: end of video', 'Dialog-Verstärker': 'Dialogue boost', 'Dialog-Verstärker an': 'Dialogue boost on', 'Dialog-Verstärker aus': 'Dialogue boost off', 'Dialog-Verstärker: hier nicht möglich (die Seite gibt den Ton nicht frei)': 'Dialogue boost: not possible here (the site doesn’t release the sound)', 'In App öffnen': 'Open in app', 'Beim Verlassen': 'When leaving', 'Weiter': 'Keep playing', 'Anhalten': 'Pause', 'Antippen für Vollbild': 'Tap for full screen', 'z. B. VLC': 'e.g. VLC', 'Link kopiert': 'Link copied', 'Kein Link zu diesem Video gefunden': 'No link to this video found',
    'Oben: Wischen bis ganz an den Rand': 'Top: swiping works right up to the edge', 'Unten: Wischen bis ganz an den Rand': 'Bottom: swiping works right down to the edge',
    '✓ Verbunden. Ab jetzt kann nur noch dieses Skript Kadri Helper benutzen. Du kannst diese Seite schließen.': '✓ Connected. From now on only this script can use Kadri Helper. You can close this page.',
    'Verbinden hat nicht geklappt – läuft Kadri Helper? In der App nochmal auf „Verbinden“ tippen.': 'Connecting failed – is Kadri Helper running? Tap “Connect” in the app again.',
    'Auto-Drehen': 'Auto-rotate', 'Kadri Helper': 'Kadri Helper', 'Download': 'Download', 'Teilen': 'Share', 'Sprache': 'Language',
    'Zurücksetzen': 'Reset', 'Deutsch': 'Deutsch', 'English': 'English',
    // Hinweise
    'Einstellungen zurückgesetzt': 'Settings reset', 'Gilt ab dem nächsten Öffnen des Players': 'Applies the next time the player opens',
    'Untertitel werden geladen …': 'Loading subtitles …', 'Diese Untertitel lassen sich nicht laden': 'These subtitles can’t be loaded',
    'Keine Untertitel in dieser Datei gefunden': 'No subtitles found in this file', 'Noch kein Bild da': 'No picture yet',
    'Diese Seite erlaubt kein Standbild': 'This site doesn’t allow snapshots',
    'Diese Seite erlaubt kein Standbild (Videoserver sperrt es)': 'This site doesn’t allow snapshots (video server blocks it)',
    'Firefox gibt das Bild dieses Videos auf dem Handy nicht heraus': 'Firefox on mobile doesn’t hand out this video’s picture', 'Kein Bild bekommen': 'Couldn’t get a picture',
    'Standbild gespeichert (Downloads)': 'Snapshot saved (Downloads)', 'Bild-in-Bild ist hier nicht möglich': 'Picture-in-picture isn’t possible here',
    'Drehen ist hier nicht möglich – dreh das Handy mit aktivierter Auto-Drehung': 'Rotating isn’t possible here – turn your phone with auto-rotate on',
    'Diese Qualität gehörte zu einem anderen Video': 'This quality belonged to another video',
    'Dieses Video lässt sich hier nicht im eigenen Player zeigen': 'This video can’t be shown in the player here',
    'Gespiegelt': 'Mirrored', 'Kadri steuert dieses Seitenvideo nicht': 'Kadri doesn’t control this page video',
    'MP4 nicht kontrolliert abspielbar': 'MP4 can’t be played in controlled mode', 'fremde Quelle ohne Freigabe: weder lesbar noch spiegelbar': 'other site’s video without permission: neither readable nor mirrorable',
    'Dieses Video gibt es hier nur mit getrennter Bild- und Tonspur': 'This video only exists with separate video and audio here',
    'Videoadresse konnte nicht bestätigt werden. App wurde nicht geöffnet.': 'Could not verify the video address. App was not opened.',
    'Bereite Video vor …': 'Preparing video …', 'Erkenne Video …': 'Detecting video …', 'Bereite Download vor …': 'Preparing download …',
    'Download wird vorbereitet …': 'Preparing download …', 'Suche die Videodatei …': 'Looking for the video file …',
    'Suche MP4 mit Ton …': 'Looking for MP4 with sound …', 'Suche HD-Version …': 'Looking for HD version …',
    'Wird im Videoplayer geöffnet (Weiterleitung aufgelöst) …': 'Opening in video player (redirect resolved) …',
    'Die Seite sperrt den Download': 'The site blocks the download', 'Download des Browsers': 'Browser download',
    'Download an Browser übergeben': 'Download handed to the browser',
    'Download läuft – siehe Benachrichtigung': 'Downloading – see notification', 'Der Server lehnt Kadri Helper ab': 'The server rejects Kadri Helper',
    'Für Streams wird Kadri Helper gebraucht': 'Streams need Kadri Helper', 'Für dieses Video gibt es keine Datei zum Herunterladen': 'There’s no file to download for this video',
    'Für dieses Video gibt es keine Datei-Adresse': 'There’s no file address for this video', 'Kadri Helper konnte den Download nicht starten': 'Kadri Helper couldn’t start the download',
    'Kadri Helper lädt den Stream – Fortschritt in der Benachrichtigung': 'Kadri Helper is downloading the stream – progress in the notification',
    'Server verlangt die Browser-Sitzung': 'The server needs the browser session',
    'Kein Link zu diesem Video gefunden – Beitrag öffnen und nochmal versuchen': 'No link to this video found – open the post and try again',
    'Kein passendes Video gefunden – kurz laufen lassen und nochmal tippen': 'No matching video found – let it play briefly and tap again',
    'Link kopiert – in YTDLnis einfügen': 'Link copied – paste it into YTDLnis', 'Link kopiert': 'Link copied', 'Link wird geteilt': 'sharing the link',
    'klappt nicht? Nochmal tippen': 'not working? Tap again', 'Neuer Tab wurde blockiert – Pop-ups für diese Seite erlauben': 'New tab was blocked – allow pop-ups for this site',
    'Videodatei gefunden': 'Video file found', 'Loslassen, um die Diagnose zu kopieren': 'Release to copy the diagnostics', 'Diagnose kopiert': 'Diagnostics copied', 'Anonymisiert kopieren': 'Copy anonymized', 'Anonymisierte Diagnose kopiert': 'Anonymized diagnostics copied',
    // Kadri Helper: direkte MP4-Downloads (Texte kommen fest aus dem Hintergrund, channel/channel-downloads.js)
    'Startet …': 'Starting …',
    'Verbindung unterbrochen – Stand wird geprüft': 'Connection interrupted – checking status',
    'Lädt …': 'Downloading …',
    'Wird abgebrochen …': 'Cancelling …',
    'Gespeichert in Download/Video-Assistent': 'Saved to Download/Video-Assistent',
    'Abgebrochen': 'Cancelled',
    'Unterbrochen (Kadri Helper neu gestartet) – erneut starten': 'Interrupted (Kadri Helper restarted) – start again',
    'Server verlangt Anmeldung – direkter Download nicht möglich': 'The server requires a login – direct download not possible',
    'Datei nicht gefunden': 'File not found',
    'Weiterleitung nicht erlaubt': 'Redirect not allowed',
    'Adresse nicht erlaubt': 'Address not allowed',
    'Server antwortet nicht': 'The server is not responding',
    'Adresse nicht erlaubt (eigenes oder privates Netz)': 'Address not allowed (local or private network)',
    'Server nennt keine Dateigröße – direkter Download nicht möglich': 'The server gives no file size – direct download not possible',
    'Datei zu groß': 'File too large',
    'Keine MP4-Datei': 'Not an MP4 file',
    'Server liefert die Datei nur komprimiert': 'The server only sends the file compressed',
    'Die Videoquelle hat sich geändert. Bitte öffne das Video erneut.': 'The video source changed. Please reopen the video.',
    'Das Video wurde von der Seite entfernt.': 'The page removed this video.',
    'Geladen bis': 'Loaded to', 'Bis zum Ende geladen': 'Loaded to the end',
    'Keine Verbindung. Das Video geht von selbst weiter.': 'No connection. The video will continue by itself.',
    'Zu wenig Speicher auf dem Handy': 'Not enough storage on the phone',
    'Kadri Helper: Speicherzugriff fehlt – in der App erlauben': 'Kadri Helper: storage access missing – allow it in the app',
    'Speichern auf dem Handy fehlgeschlagen': 'Saving on the phone failed',
    'Verbindung zum Server unterbrochen': 'Connection to the server lost',
    'Datei hat sich beim Laden geändert': 'The file changed while downloading',
    'Fortsetzen nicht möglich': 'Cannot resume',
    'Start nicht bestätigt – bitte erneut starten': 'Start not confirmed – please start again',
    'Kadri Helper lädt schon zwei Dateien – später erneut': 'Kadri Helper is already downloading two files – try again later',
    'Kadri Helper beendet': 'Kadri Helper stopped',
    'Fehlerhafte Antwort des Servers': 'Invalid response from the server',
    'Download fehlgeschlagen': 'Download failed',
    'Unbekannt': 'Unknown',
    'Kadri Helper nicht gekoppelt – in den Einstellungen koppeln': 'Kadri Helper not paired – pair it in the settings',
    'Kadri Helper nicht erreichbar': 'Kadri Helper not reachable',
    'Kadri Helper antwortet nicht': 'Kadri Helper is not responding',
    'Kadri Helper erkennt diese Kopplung nicht mehr an – neu koppeln': 'Kadri Helper no longer accepts this pairing – pair again',
    'Antwort nicht vom gekoppelten Kadri Helper – nichts übertragen': 'Reply not from the paired Kadri Helper – nothing sent',
    'Diese Version von Kadri Helper kann keine direkten Downloads': 'This version of Kadri Helper cannot do direct downloads',
    'Diese Adresse lässt sich nicht direkt laden': 'This address cannot be downloaded directly',
    'Kadri Helper: Verbindung fehlgeschlagen': 'Kadri Helper: connection failed',
    'Mit Kadri Helper speichern': 'Save with Kadri Helper',
    'Stream speichern …': 'Save stream …', 'Stream speichern': 'Save stream', 'Stream fortsetzen': 'Resume stream',
    'Kadri Helper · Qualität und Ton wählen': 'Kadri Helper · choose quality and audio', 'Qualität unbekannt': 'quality unknown',
    'Ton im Stream': 'audio in the stream', 'Ton': 'Audio', 'eigene Spur': 'own track', 'Fortsetzen': 'Resume',
    'Format wird beim Laden geprüft': 'format checked while loading', 'Kadri Helper prüft den Stream …': 'Kadri Helper checks the stream …',
    'Kadri Helper setzt den Download fort …': 'Kadri Helper resumes the download …',
    'Kadri Helper lädt den Stream – Fortschritt hier im Menü und in der Benachrichtigung': 'Kadri Helper is downloading the stream – progress here in the menu and in the notification',
    'Stream lässt sich nicht speichern': 'This stream cannot be saved', 'Kadri Helper: Stream erkannt': 'Kadri Helper: stream detected',
    'Diese Version von Kadri Helper speichert keine Streams': 'This version of Kadri Helper cannot save streams',
    'Kadri Helper: Stream nicht sicher zugeordnet': 'Kadri Helper: stream not reliably matched', 'Kadri Helper: Stream geschützt': 'Kadri Helper: stream protected',
    'verschlüsselt (DRM/AES) – nicht speicherbar': 'encrypted (DRM/AES) – cannot be saved',
    'direkt aufs Handy · ohne Anmeldung der Seite': 'straight to the phone · without the site login',
    'diese Wiedergabe': 'this playback',
    'laut Seite, Länge/Inhalt ungeprüft': 'per page, length/content unverified',
    'Video wird erkannt …': 'Identifying the video …',
    'Format nicht unterstützt – Kadri Helper speichert MP4 und HLS': 'Format not supported – Kadri Helper saves MP4 and HLS',
    'Für dieses Video gibt es keine fertige Datei mit Ton – mit YTDLnis versuchen': 'There is no complete file with sound for this video – try YTDLnis',
    'Download abbrechen': 'Cancel download',
    'Kadri Helper hört sofort auf und löscht die Teil-Datei': 'Kadri Helper stops at once and deletes the partial file',
    'Stand wird abgefragt': 'checking status',
    'Läuft schon': 'Already running',
    'Kadri Helper startet den Download …': 'Kadri Helper is starting the download …',
    'Kadri Helper lädt – Fortschritt hier im Menü und in der Benachrichtigung': 'Kadri Helper is downloading – progress here in the menu and in the notification',
    'Kadri Helper nicht erreichbar – Abbruch wird nachgeholt': 'Kadri Helper not reachable – cancellation will be sent later',
    // Download-Menü
    'Mit Kadri Helper': 'With Kadri Helper', 'Download-Manager': 'Download manager', 'Stream → MP4': 'Stream → MP4',
    'Über den Browser laden': 'Load via the browser', 'für geschützte Seiten · Seite offen lassen': 'for protected sites · keep the page open',
    'Mit YTDLnis': 'With YTDLnis',
    'dort ⋮ → Herunterladen': 'then ⋮ → Download', 'Hier speichern': 'Save here',
    'Mit Kadri Helper herunterladen': 'Download with Kadri Helper', 'Stream mit Kadri Helper herunterladen …': 'Download stream with Kadri Helper …',
    'Video wird im Browser gespeichert': 'Saving the video in the browser', 'Video gespeichert': 'Video saved', 'noch etwa': 'about',
    'Der Server lässt Kadri Helper nicht zu. Die Fehlermeldung der App kannst du ignorieren. Seite bitte offen lassen.': 'The server refuses Kadri Helper. You can ignore its error message. Please keep this page open.',
    'Seite bitte offen lassen, bis es fertig ist.': 'Please keep this page open until it is done.', 'Es wurde keine Datei gespeichert.': 'No file was saved.',
    'Zu finden in den Downloads des Browsers (Ordner „Download“).': 'You will find it in the browser’s downloads (folder “Download”).',
    'Trotzdem mit Kadri Helper versuchen': 'Try Kadri Helper anyway', 'Wird sie wieder abgewiesen, speichert Kadri im Browser': 'If it is refused again, Kadri saves in the browser',
    'Server lässt Kadri Helper nicht zu': 'The server refuses Kadri Helper',
    'Wird im Browser gespeichert': 'Saving in the browser', 'Speichern abbrechen': 'Cancel saving', 'die Teile werden verworfen': 'the parts are discarded',
    'Wird schon im Browser gespeichert': 'Already being saved in the browser', 'Es wird schon ein Video im Browser gespeichert': 'Another video is already being saved in the browser',
    'Wird im Browser gespeichert – diese Seite bitte offen lassen': 'Saving in the browser – please keep this page open',
    'Dieser Server lässt Kadri Helper nicht zu – Kadri speichert im Browser weiter, Seite bitte offen lassen': 'This server refuses Kadri Helper – Kadri continues saving in the browser, please keep the page open',
    'Dieser Server lässt Kadri Helper nicht zu – Kadri speichert im Browser, Seite bitte offen lassen': 'This server refuses Kadri Helper – Kadri is saving in the browser, please keep the page open',
    'Gespeichert in den Downloads des Browsers': 'Saved to the browser’s downloads', 'Speichern abgebrochen': 'Saving cancelled',
    'Speichern im Browser fehlgeschlagen': 'Saving in the browser failed', 'Server liefert falsche Teile': 'the server sends wrong parts', 'Datei zu groß': 'file too large',
    'Adresse nicht zulässig': 'address not allowed', 'nicht zulässig': 'not allowed', 'Datei hat sich geändert': 'the file has changed', 'Netzfehler': 'network error',
    'keine Videodatei': 'not a video file', 'keine vollständige Videodatei': 'not a complete video file', 'unvollständig': 'incomplete', 'nicht möglich': 'not possible', 'Zeitüberschreitung': 'timed out',
    'Vom Browser laden lassen': 'Let the browser download it',
    'Browser-Download wird vorbereitet …': 'Preparing the browser download …', 'Browser-Download nicht möglich': 'Browser download not possible',
    'Der Browser lädt die Datei – Stand in seinen Downloads, diese Seite darf zu': 'The browser is downloading the file – see its downloads, you may close this page',
    'Server lehnt ab': 'the server refuses it',
    'der Browser hat ihn nicht übernommen': 'the browser did not take it over', 'Quelle hat sich geändert': 'the source has changed',
    'Der Server ließ Kadri Helper nicht zu – zweiter Versuch läuft …': 'The server refused Kadri Helper – trying a second way …',
    'Kadri Helper lädt – Fortschritt in der Benachrichtigung': 'Kadri Helper is downloading – see its notification',
    // Speichern-Blatt (src/096)
    'Herunterladen': 'Download', 'Im Browser': 'In browser', 'Teilen': 'Share', 'Öffnen': 'Open', 'Mehr': 'More', 'Datei': 'File', 'Stream': 'Stream', 'DASH-Stream': 'DASH stream',
    'mit Kadri Helper': 'with Kadri Helper', 'über den Browser': 'in the browser', 'mit YTDLnis': 'with YTDLnis', 'Qualität wählbar': 'choose the quality next', 'laut Seite, nicht geprüft': 'per the page, not verified',
    'über den Browser · die App lässt dieser Server nicht zu': 'in the browser · this server refuses Kadri Helper', 'laut Dateiname': 'per file name',
    'Andere Dateien dieser Seite': 'Other files on this page', 'Kann ein anderes Video sein': 'May be a different video', 'dasselbe Video': 'same video',
    'Andere Wege für dieses Video': 'Other ways for this video', 'In neuem Tab öffnen': 'Open in new tab', 'nur ansehen, kein Download': 'just to watch, no download',
    'Mit deiner Anmeldung speichern': 'Save with your login', 'bitte noch einmal „Im Browser“ wählen': 'please choose “In browser” again',
    'Der Browser bekam die Datei nicht – Kadri speichert sie hier, Seite bitte offen lassen': 'The browser did not get the file – Kadri is saving it here, please keep the page open',
    'Im Browser herunterladen': 'Download in the browser',
    'Kadri Helper wird geprüft …': 'Checking Kadri Helper …',
    'App öffnen und ⬇ erneut tippen': 'open the app and tap ⬇ again',
    'Kadri Helper: diese Version kann keine direkten Downloads': 'Kadri Helper: this version cannot download directly', 'Kadri Helper aktualisieren': 'update Kadri Helper',
    'Kadri Helper: keine speicherbare Quelle erkannt': 'Kadri Helper: no savable source found',
    'Video noch nicht geladen – kurz abspielen und ⬇ erneut tippen': 'video not loaded yet – play it briefly and tap ⬇ again',
    'keine MP4-Datei oder kein Stream nachweislich zu diesem Video': 'no MP4 file or stream verifiably belongs to this video',
    'Kadri Helper: Video lässt sich nicht abspielen': 'Kadri Helper: the video cannot be played', 'nur nachweislich abspielbare Dateien werden angeboten': 'only verifiably playable files are offered',
    'Kadri Helper: Format nicht unterstützt': 'Kadri Helper: format not supported', 'Kadri Helper speichert MP4 und HLS (kein WebM/MOV)': 'Kadri Helper saves MP4 and HLS (no WebM/MOV)',
    'Player bis zum Ende offen lassen': 'keep the player open until it’s done', 'Teilen …': 'Share …', 'an eine andere App': 'to another app',
    'lädt über den Browser, Seite offen lassen': 'loading via the browser, keep the page open',
    'Im Player öffnen': 'Open in player', 'Im Player öffnen (HD)': 'Open in player (HD)', 'Im Player öffnen (Full HD)': 'Open in player (Full HD)',
    'Player · HD': 'Player · HD', 'Player · Full HD': 'Player · Full HD', 'Diagnose anzeigen': 'Show diagnostics',
    'links': 'left', 'rechts': 'right',
  };
  Object.assign(EN, {
    'das Video ist verschlüsselt': 'the video is encrypted',
    'dieses Bild- oder Tonformat kann der Browser nicht einzeln abspielen': 'the browser can’t play this video or audio format on its own',
    'der Server verweigert den Zugriff': 'the server denies access',
    'der Server gibt das Video nur für die Seite frei': 'the server only allows this website to load the video',
    'der Server liefert das Video nicht abschnittsweise': 'the server doesn’t deliver the video in parts',
    'der Server antwortet nicht zuverlässig': 'the server isn’t responding reliably',
    'die Adresse liefert einen Stream statt einer Datei': 'the address returns a stream instead of a file',
    'die Quelle hat sich geändert': 'the source has changed',
    'der Browser erlaubt kein Spiegeln dieses Videos': 'the browser doesn’t allow mirroring this video',
    'der Aufbau der Videodatei wird nicht unterstützt': 'the structure of the video file isn’t supported',
    'Video der Seite: Spulen nur im geladenen Teil': 'Playing the page’s own video: seeking only within the loaded part',
    'Spulen geht bei diesem Video nur im schon geladenen Teil': 'This video can only be seeked within the part already loaded',
    'Der Server dieses Videos erlaubt kein freies Spulen': 'This video’s server doesn’t support seeking',
    'Video im eingebetteten Fenster nicht mehr erreichbar': 'The embedded video is no longer reachable',
    'Auswahl nicht mehr aktuell – nichts gestartet. Bitte erneut auf ⬇ tippen': 'Selection is out of date – nothing was started. Please tap ⬇ again',
    'Video im eingebetteten Fenster gerade nicht bereit – nichts gestartet. Bitte erneut tippen, sobald der Knopf wieder erscheint': 'The embedded video isn’t ready – nothing was started. Please tap again once the button reappears',
    'Aktion im eingebetteten Fenster nicht ausgeführt – bitte erneut tippen': 'The action in the embedded video didn’t run – please tap again',
    'Keine Videodatei gefunden': 'No video file found',
    'Keine Quelle für dieses Video gefunden': 'No source found for this video',
    'Wird im Videoplayer geöffnet …': 'Opening in the video player …',
    'Player hat sich nicht geöffnet – lange auf „Player" drücken und Diagnose schicken': 'The player didn’t open – press and hold “Player” and send the diagnostics',
    'Download läuft schon …': 'Download already running …',
    'Auswahl nicht eindeutig zuordenbar – nicht angeboten': 'The selection can’t be matched with certainty – not offered',
    'Sprache nicht angegeben': 'language not specified',
    'Bilder an mehreren Stellen, Länge und Stückgrenzen passen. Ganz ausschließen lässt sich eine Verwechslung nicht.': 'Pictures at several points, length and segment boundaries match. A mix-up cannot be ruled out completely.',
    'Video wird verglichen …': 'Comparing the video …',
    'DASH-Stream erkannt – Bilder werden verglichen': 'DASH stream found – comparing pictures',
    'Kadri vergleicht den Stream mit deinem Video – Video weiterlaufen lassen': 'Kadri is comparing the stream with your video – keep it playing',
    'DASH-Stream erkannt – noch zu wenig gesehen': 'DASH stream found – not enough seen yet',
    'Video etwa 15 Sekunden laufen lassen und erneut tippen – Kadri vergleicht dabei die Bilder': 'Let the video play for about 15 seconds and tap again – Kadri compares the pictures meanwhile',
    'DASH-Stream erkannt – Bild zu ruhig zum Vergleichen': 'DASH stream found – picture too still to compare',
    'An einer Stelle mit mehr Bewegung kurz weiterlaufen lassen und erneut tippen': 'Let it play briefly at a point with more motion and tap again',
    'DASH-Stream erkannt – gehört nicht zu diesem Video': 'DASH stream found – does not belong to this video',
    'Der Stream zeigt andere Bilder als dein Video – Download gesperrt': 'The stream shows different pictures than your video – download locked',
    'DASH-Stream erkannt – Server gibt ihn nicht heraus': 'DASH stream found – the server does not hand it out',
    'Ohne deine Anmeldung liefert der Server keine Stücke – Kadri kann ihn nicht prüfen und die App nicht laden': 'Without your login the server delivers no segments – Kadri cannot check it and the app cannot load it',
    'Dieser Browser kann die Bilder des Streams hier nicht vergleichen': 'This browser cannot compare the stream’s pictures here',
    'Das Video ist schon ganz geladen: Seite neu laden, Video starten und nach 15 Sekunden erneut tippen': 'The video is already fully loaded: reload the page, start the video and tap again after 15 seconds',
    'Video speichern?': 'Save video?', 'Ist das dein Video?': 'Is this your video?', 'Ja, speichern': 'Yes, save',
    'Länge und geladene Stücke passen. Ganz ausschließen lässt sich eine Verwechslung nicht.': 'Length and loaded segments match. A mix-up can’t be ruled out completely.',
    'Kadri Helper lädt das Video direkt · ohne deine Anmeldung': 'Kadri Helper loads the video directly · without your login',
    'Passende Stücke im Netzwerk gesehen': 'Matching segments seen on the network',
    'Video noch einige Sekunden weiterlaufen lassen und erneut tippen': 'let the video play a few more seconds and tap again',
    'das Video ist aber schon ganz geladen: Seite neu laden, Video starten und nach einigen Sekunden erneut tippen': 'but the video is already fully loaded: reload the page, start the video and tap again after a few seconds',
    'die Länge passt aber nicht zu diesem Video': 'but the length doesn’t match this video',
    'sie kommen aber nicht in diesem Video an': 'but they don’t arrive in this video',
    'die anderen Videos anhalten und erneut tippen': 'pause the other videos and tap again',
    'das Video ist geschützt (DRM)': 'the video is protected (DRM)',
    'Video hat sich geändert – nichts gestartet, bitte erneut auswählen': 'The video has changed – nothing was started, please select again',
    'läuft gerade': 'playing now', 'laut Seite': 'from the page', 'auf der Seite gewählt': 'selected on the page', 'bis ca.': 'up to approx.',
    'Qualität wählen': 'Choose quality', 'Ton wählen': 'Choose audio', 'Andere Qualität wählen': 'Choose another quality',
    'Die Quelle hat sich geändert – bitte erneut auswählen': 'The source has changed – please select again',
    'Zum Startbildschirm wischen – das Video läuft im kleinen Fenster weiter (Bild-in-Bild für den Browser in den Android-Einstellungen erlauben)': 'Swipe to the home screen – the video continues in a small window (allow picture-in-picture for the browser in Android settings)',
    'Gespiegelt – Kadri steuert dieses Seitenvideo nicht': 'Mirrored – Kadri doesn’t control this page video',
    'DASH-Stream mit Kadri Helper herunterladen …': 'Download DASH stream with Kadri Helper …',
    'gehört nicht nachweislich zu diesem Video – nicht angeboten': 'can’t be proven to belong to this video – not offered',
    'Kadri Helper: MP4 nicht sicher zugeordnet': 'Kadri Helper: MP4 not matched with certainty',
    'Diese Seite lässt ihr Video nicht im Player anzeigen': 'This page doesn’t let its video be shown in the player',
    'Die Seite kann dieses Video nicht laden': 'The page can’t load this video',
    'Dieses Video bitte zuerst auf der Seite starten': 'Please start this video on the page first',
    'Das geht nur im eigenen Player, nicht am Video der Seite': 'Only available in Kadri’s own player, not on the page’s video',
  });
  const EN_RX = [
    [/^(Oben|Unten): Wischen bis ganz an den Rand$/, (m) => (m[1] === 'Oben' ? 'Top edge' : 'Bottom edge') + ': swiping works right up to the edge'],
    [/^Sleep-Timer: (\d+) min$/, (m) => 'Sleep timer: ' + m[1] + ' min'],
    [/^noch (\d+) min$/, (m) => m[1] + ' min left'],
    [/^(\d+) min$/, (m) => m[1] + ' min'],
    [/^Wiederholen: (\d+)×$/, (m) => 'Repeat: ' + m[1] + '×'],
    [/^Oberste (\d+) %: kein Wischen für Helligkeit\/Lautstärke$/, (m) => 'Top ' + m[1] + ' %: no brightness/volume swipe'],
    [/^Unterste (\d+) %: kein Wischen für Helligkeit\/Lautstärke$/, (m) => 'Bottom ' + m[1] + ' %: no brightness/volume swipe'],
    [/^Untertitel: (.+)$/, (m) => 'Subtitles: ' + m[1]], [/^Tonspur: (.+)$/, (m) => 'Audio: ' + m[1]],
    [/^(\d+) s zurück$/, (m) => m[1] + ' s back'], [/^(\d+) s vor$/, (m) => m[1] + ' s forward'],
    [/^([\d,.]+)× schneller$/, (m) => m[1].replace(',', '.') + '× faster'], [/^Verschiebung (.+)$/, (m) => 'Offset ' + m[1].replace(',', '.')],
    [/^Position gespeichert \((links|rechts)\)$/, (m) => 'Position saved (' + (m[1] === 'links' ? 'left' : 'right') + ')'],
    [/^Kadri macht beim nächsten Öffnen bei ([\d:]+) weiter$/, (m) => 'Kadri will continue at ' + m[1] + ' next time you open it'],
    [/^Spur (\d+)$/, (m) => 'Track ' + m[1]], [/^Seite (\d+)$/, (m) => 'Page ' + m[1]], [/^Stufe (\d+)$/, (m) => 'Level ' + m[1]],
    [/^Quelle (\d+)\/(\d+)$/, (m) => 'Source ' + m[1] + '/' + m[2]], [/^(Lautstärke|Helligkeit) (\d+) %$/, (m) => (m[1] === 'Lautstärke' ? 'Volume ' : 'Brightness ') + m[2] + ' %'],
    [/^Länge passt nicht \((.+) s statt (.+) s\)$/, (m) => 'length doesn’t match (' + m[1] + ' s instead of ' + m[2] + ' s)'],
    [/^Keine Videodatei( mit Ton)? gefunden \((.*)\)$/, (m) => 'No video file' + (m[1] ? ' with sound' : '') + ' found (' + tr(m[2]) + ')'],
  ];
  // Technischer Ablehnungsgrund (src/127, src/170) → verständlicher Satz für die Oberfläche. Der genaue Grund steht in der Diagnose.
  const WHY_RX = [
    [/^(?:$|Dieses|Der |Die |Das )/, null],   // schon ein Satz
    [/^verschlüsselt/, 'das Video ist verschlüsselt'],
    [/Codec|codiert|nicht unterstützte Spuren|Tonformat|Tonbeschreibung|lehnt das Format/, 'dieses Bild- oder Tonformat kann der Browser nicht einzeln abspielen'],
    [/Zugriff abgelehnt|HTTP 40[13]/, 'der Server verweigert den Zugriff'],
    [/fremde Quelle|CORS|nicht zulässig|kein Abruf|nicht mehr zulässig|andere[nr]? Adresse/, 'der Server gibt das Video nur für die Seite frei'],
    [/Teilbereich|Content-Range|Content-Length|Gesamtgröße|Range ignoriert|Antwort länger/, 'der Server liefert das Video nicht abschnittsweise'],
    [/Zeitüberschreitung|Netzfehler|Verbindung|Serverfehler|unvollständig|nicht lesbar|HTTP \d/, 'der Server antwortet nicht zuverlässig'],
    [/HLS-Liste|DASH-Manifest/, 'die Adresse liefert einen Stream statt einer Datei'],
    [/geändert/, 'die Quelle hat sich geändert'],
    [/spiegel/i, 'der Browser erlaubt kein Spiegeln dieses Videos'],
  ];
  function plainWhy(w) {
    const x = String(w || '');
    for (const [re, t] of WHY_RX) if (re.test(x)) return t === null ? x : t;
    return 'der Aufbau der Videodatei wird nicht unterstützt';
  }
  function tr(x) {
    if (typeof x !== 'string' || !x || !UI_EN()) return x;
    if (Object.prototype.hasOwnProperty.call(EN, x)) return EN[x];
    for (let i = 0; i < EN_RX.length; i++) { const m = EN_RX[i][0].exec(x); if (m) return EN_RX[i][1](m); }
    if (x.indexOf(' – ') > 0) return x.split(' – ').map(tr).join(' – ');
    return x;
  }
  const SKIP = () => ([5, 10, 15, 30].indexOf(+CONFIG.skipSeconds) >= 0 ? +CONFIG.skipSeconds : 10);
  // =================================================

