  // ---------- Speichern-Blatt: eine Ansicht für Seite, eingebettete Fenster und Player ----------
  // Oben, WELCHES Video gespeichert wird (Bild, Titel, Qualität, Länge), darunter ein Knopf „Herunterladen“ mit dem besten Weg und
  // höchstens drei kleine Ziele. „Mehr“ ist eine eigene Ansicht mit zwei Gruppen: andere Dateien der Seite, andere Wege für dieses Video.
  // Jeder Eintrag nennt seinen Platz (slot); was er tut und wann er gilt, entscheiden weiter die Menüs (src/105, src/180):
  //   go Kadri Helper · wait sie wird noch geprüft · stop laufenden Auftrag abbrechen · web über den Browser · share · open neuer Tab ·
  //   try trotz Abweisung mit der App · here mit Anmeldung hier speichern · ytdl YTDLnis · file andere Datei der Seite
  // label ist der volle Name (Vorlesen, Fenster-Relay), sichtbar steht bei Knopf und Zielen die kurze Fassung.
  const DLS_ICON = {
    go: 'M5 20h14v-2H5v2zM19 9h-4V3H9v6H5l7 7 7-7z',
    web: 'M11.99 2C6.47 2 2 6.48 2 12s4.47 10 9.99 10C17.52 22 22 17.52 22 12S17.52 2 11.99 2zm6.93 6h-2.95c-.32-1.25-.78-2.45-1.38-3.56 1.84.63 3.37 1.91 4.33 3.56zM12 4.04c.83 1.2 1.48 2.53 1.91 3.96h-3.82c.43-1.43 1.08-2.76 1.91-3.96zM4.26 14C4.1 13.36 4 12.69 4 12s.1-1.36.26-2h3.38c-.08.66-.14 1.32-.14 2s.06 1.34.14 2H4.26zm.82 2h2.95c.32 1.25.78 2.45 1.38 3.56-1.84-.63-3.37-1.9-4.33-3.56zm2.95-8H5.08c.96-1.66 2.49-2.93 4.33-3.56C8.81 5.55 8.35 6.75 8.03 8zM12 19.96c-.83-1.2-1.48-2.53-1.91-3.96h3.82c-.43 1.43-1.08 2.76-1.91 3.96zM14.34 14H9.66c-.09-.66-.16-1.32-.16-2s.07-1.35.16-2h4.68c.09.65.16 1.32.16 2s-.07 1.34-.16 2zm.25 5.56c.6-1.11 1.06-2.31 1.38-3.56h2.95c-.96 1.65-2.49 2.93-4.33 3.56zM16.36 14c.08-.66.14-1.32.14-2s-.06-1.34-.14-2h3.38c.16.64.26 1.31.26 2s-.1 1.36-.26 2h-3.38z',
    share: 'M18 16.08c-.76 0-1.44.3-1.96.77L8.91 12.7c.05-.23.09-.46.09-.7s-.04-.47-.09-.7l7.05-4.11c.54.5 1.25.81 2.04.81 1.66 0 3-1.34 3-3s-1.34-3-3-3-3 1.34-3 3c0 .24.04.47.09.7L8.04 9.81C7.5 9.31 6.79 9 6 9c-1.66 0-3 1.34-3 3s1.34 3 3 3c.79 0 1.5-.31 2.04-.81l7.12 4.16c-.05.21-.08.43-.08.65 0 1.61 1.31 2.92 2.92 2.92s2.92-1.31 2.92-2.92-1.31-2.92-2.92-2.92z',
    open: 'M19 19H5V5h7V3H5c-1.11 0-2 .9-2 2v14c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2v-7h-2v7zM14 3v2h3.59l-9.83 9.83 1.41 1.41L19 6.41V10h2V3h-7z',
    file: 'M4 6H2v14c0 1.1.9 2 2 2h14v-2H4V6zm16-4H8c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm-8 12.5v-9l6 4.5-6 4.5z',
    more: 'M6 10c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm12 0c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm-6 0c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2z',
    back: 'M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z',
    close: 'M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z',
  };
  const DLS_SHORT = { web: 'Im Browser', share: 'Teilen', open: 'Öffnen', ytdl: 'YTDLnis' };
  const DLS_SLOTS = ['go', 'wait', 'stop', 'web', 'share', 'open', 'try', 'here', 'ytdl', 'file'];
  // Einträge auf ihre Plätze verteilen → { notes Hinweise, go großer Knopf, stop, tiles kleine Ziele, files, ways }
  function dlArrange(items) {
    const one = (s) => items.find((it) => it.slot === s) || null, stop = one('stop');
    // ohne Helfer-Angebot der beste andere Weg; läuft schon ein Auftrag, steht dort Abbrechen
    const go = stop ? null : one('go') || one('wait') || one('web') || one('ytdl') || one('here');
    const rest = (l) => l.map(one).filter((it) => it && it !== go);
    const files = items.filter((it) => it.slot === 'file' || (it.slot === 'go' && it !== go)), ways = rest(['open', 'try', 'here', 'ytdl']);
    const solo = !files.length && ways.length === 1 && !!DLS_SHORT[ways[0].slot];   // nur ein Weg übrig („Öffnen“, „YTDLnis“): gleich zeigen statt „Mehr“ für einen Eintrag
    // try gibt es nur, wenn der Knopf selbst schon über den Browser geht (src/080 dlMp4Item): dann kein zweites „Im Browser“
    return { notes: items.filter((it) => !it.slot), go: go, stop: stop, tiles: rest(one('try') ? ['share'] : ['web', 'share']).concat(solo ? ways : []), files: files, ways: solo ? [] : ways };
  }
  // Übliche Bezeichnung der Bildgröße, die das Element zeigt: 1920×800 und 1080×1920 sind beide „1080p“
  const dlSeen = (v) => { const a = (v && v.videoWidth) || 0, b = (v && v.videoHeight) || 0; return Math.max(Math.min(a, b), Math.round(Math.max(a, b) * 9 / 16)); };
  // Kopf des Blatts: v nur für das Bild (bleibt in diesem Fenster), der Rest sind Name der Datei, Länge in s und Qualität. Manche Seiten nennen
  // die lange Kante („1440p“ für 1440×810). Hat das gezeigte Bild keine übliche Größe, stehen deshalb seine Pixel da (w, h) statt „810p“.
  const DLS_USUAL = [144, 240, 360, 480, 540, 576, 720, 1080, 1440, 2160, 4320];
  function dlHead(v, items) {
    const go = dlArrange(items).go, dur = v ? v.duration : 0, w = (v && v.videoWidth) || 0, hh = (v && v.videoHeight) || 0, q = (go && go.q) || 0;
    const shown = q > 0 && !go.named && (q === Math.min(w, hh) || q === dlSeen(v)), px = shown && DLS_USUAL.indexOf(dlSeen(v)) < 0;   // Angabe stammt vom gezeigten Bild
    return { v: v || null, t: pageDlName(), d: dur > 0 && isFinite(dur) ? dur : 0, q: shown ? dlSeen(v) : q, named: !!(q && go.named), w: px ? w : 0, h: px ? hh : 0 };
  }
  // Standbild des laufenden Videos, nur zur Anzeige gezeichnet (nie ausgelesen); ohne Bild bleibt der Titel allein
  function dlPic(v) {
    try {
      if (!v || v.readyState < 2 || !v.videoWidth || !v.videoHeight) return null;
      const ar = Math.max(.56, Math.min(1.78, v.videoWidth / v.videoHeight)), c = h('canvas', { class: 'dpic', 'aria-hidden': 'true' });
      c.height = 120; c.width = Math.round(120 * ar);
      const k = Math.max(c.width / v.videoWidth, c.height / v.videoHeight), w = v.videoWidth * k, hh = v.videoHeight * k;
      c.getContext('2d').drawImage(v, (c.width - w) / 2, (c.height - hh) / 2, w, hh);
      return c;
    } catch (e) { return null; }
  }
  // Blatt bauen. o: cls Klasse der Einträge, hit(knopf, eintrag) bindet die Aktion, close (optional) Schließen-Knopf,
  // more „Mehr“ gleich offen, moved(offen) nach dem Wechsel der Ansicht → Element mit .back() (true: war offen und ist jetzt zu)
  function dlSheet(items, head, o) {
    const a = dlArrange(items), box = h('div', { class: 'dls' }), main = h('div', { class: 'dsm' });
    // name: vorgelesen wird der volle Name statt der kurzen Beschriftung
    const entry = (it, cls, name, ...kids) => { const b = h('button', Object.assign({ class: o.cls + ' dsb ' + cls, role: 'menuitem' }, name ? { 'aria-label': it.label } : {}), ...kids); o.hit(b, it); return b; };
    const facts = [head.w && head.h ? head.w + ' × ' + head.h : head.q ? head.q + 'p' + (head.named ? ' (' + tr('laut Dateiname') + ')' : '') : '', head.d ? fmtTime(head.d) : ''].filter(Boolean).join(' · ');
    main.append(h('div', { class: 'dhd' }, dlPic(head.v), h('div', { class: 'dht' }, h('b', { dir: 'auto' }, document.createTextNode(head.t)), facts ? h('span', null, facts) : null)));
    a.notes.forEach((it) => main.append(h('div', { class: o.cls + ' info dnote', role: 'note' }, h('span', null, it.label), it.sub ? h('small', null, it.sub) : null)));
    if (a.go && a.go.slot === 'wait') main.append(h('button', { class: o.cls + ' dsb dgo', disabled: '' }, icon(DLS_ICON.go), h('span', null, 'Herunterladen')), h('div', { class: 'dhow', role: 'status' }, a.go.label));
    else if (a.go) main.append(entry(a.go, 'dgo', true, icon(DLS_ICON.go), h('span', null, 'Herunterladen')), h('div', { class: 'dhow' }, a.go.sub || ''));
    if (a.stop) main.append(entry(a.stop, 'dstop', true, h('span', null, 'Abbrechen')));
    const tiles = h('div', { class: 'dts' }), tile = (b, k, label) => { b.append(h('i', null, icon(DLS_ICON[k] || DLS_ICON.go)), h('span', null, label)); tiles.append(b); return b; };
    a.tiles.forEach((it) => tile(entry(it, 'dti', true), it.slot, DLS_SHORT[it.slot]));
    box.append(main);
    box.back = () => false;
    if (a.files.length || a.ways.length) {
      const rows = h('div', { class: 'dsr' }), bk = h('button', { class: o.cls + ' dsb dbk', 'aria-label': 'Zurück' }, icon(DLS_ICON.back), h('span', null, 'Mehr'));
      const open = tile(h('button', { class: o.cls + ' dsb dti dlmore', role: 'menuitem', 'aria-haspopup': 'true', 'aria-label': 'Mehr' }), 'more', 'Mehr');
      const group = (title, hint) => rows.append(h('div', { class: 'dgr', role: 'presentation' }, h('b', null, title), hint ? h('small', null, hint) : null));
      const row = (it, k, label, end) => rows.append(entry(it, 'dro', false, icon(DLS_ICON[k]), h('span', null, h('span', null, label), it.sub && it.slot !== 'ytdl' ? h('small', null, it.sub) : null), end ? icon(DLS_ICON.go) : null));
      rows.append(bk);
      if (a.files.length) {
        group('Andere Dateien dieser Seite', a.files.some((it) => !it.sub) ? 'Kann ein anderes Video sein' : '');
        a.files.forEach((it) => row(it, 'file', it.label, true));
      }
      if (a.ways.length) { group('Andere Wege für dieses Video', ''); a.ways.forEach((it) => row(it, it.slot === 'open' ? 'open' : 'go', it.label, false)); }
      const show = (on, key) => { box.classList.toggle('m', on); if (key) (on ? bk : open).focus(); if (o.moved) o.moved(on); };   // key: Tastatur
      open.addEventListener('click', (e) => { e.stopPropagation(); show(true, e.detail === 0); });
      bk.addEventListener('click', (e) => { e.stopPropagation(); show(false, e.detail === 0); });
      box.back = (key) => { if (!box.classList.contains('m')) return false; show(false, key); return true; };
      box.append(rows);
      if (o.more) box.classList.add('m');
    }
    if (tiles.childNodes.length) main.append(tiles);
    if (o.close) { const x = h('button', { class: o.cls + ' dsb dlx', 'aria-label': 'Schließen' }, icon(DLS_ICON.close)); x.addEventListener('click', (e) => { e.stopPropagation(); o.close(); }); box.append(x); }
    return box;
  }
