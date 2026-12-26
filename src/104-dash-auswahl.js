  // ---------- DASH: Auswahl in zwei Schritten (Qualität, dann Ton) mit verständlichen Namen ----------
  // Viele Streams nennen ihre Tonspuren nur „xx0“ … „xx9“; die richtigen Namen stehen dann im Tonmenü der Seite. Woher ein Name kommt:
  //  1. Name im Manifest (Label), 2. echte Sprache im Manifest,
  //  3. sonst das Tonmenü der Seite im Fenster des Videos – nur wenn genau eines da ist und es genau so viele Einträge hat wie das Manifest
  //     Tonspuren. Läuft nachweislich eine andere Spur, als dort gewählt ist, stimmt die Reihenfolge nicht: dann keine Namen von dort.
  //     Solche Namen tragen immer den Zusatz „laut Seite“ und die Nummer der Spur.
  //  4. „Tonspur n“.
  // Namen sind nur Text für die Auswahl. Was gespeichert wird, bestimmt allein die Nummer der Darstellung im geprüften Plan.
  const dashClean = (s) => String(s == null ? '' : s).replace(/[\u0000-\u001f\u007f-\u009f\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 60).trim();
  // sagt nichts aus: „audio 3“, „Track_1“, „xx0“, „default“, nur Ziffern
  const dashSay = (s) => { const t = dashClean(s); return /^(?:audio|ton|tonspur|track|sound|stream|spur|und|default|main|stereo|undefined|null|none)?[\s_#.:-]*\d*$/i.test(t) || /^[a-z]{2,3}[_-]?\d*$/i.test(t) ? '' : t; };
  function dashLangName(code) {
    let n = '';
    try { n = code && typeof Intl !== 'undefined' && Intl.DisplayNames ? new Intl.DisplayNames([UI_EN() ? 'en' : 'de'], { type: 'language' }).of(code) || '' : ''; } catch (e) { return ''; }
    return n.toLowerCase() === String(code).toLowerCase() || /^(?:und|mul|mis|zxx)\b/i.test(code) ? '' : n;   // (unbekannte Kennungen gibt der Browser unverändert zurück)
  }
  // Tonmenü der Seite mit genau n Einträgen → { names, cur } (cur: dort gewählter Eintrag oder −1) oder null
  function dashPageSounds(v, n) {
    if (!v || !v.ownerDocument || n < 2) return null;
    const doc = v.ownerDocument, found = new Map();
    // nennt sich selbst Tonmenü; „Sprache“ allein genügt nur am Video – das kann auch die Sprache der Webseite sein
    const KEY = /audio|sound|voice|dub(?:b|s|\b)|translation|translator|synchron|tonspur|озвуч|перевод|звук|дубл/i;
    const said = (el) => { for (let e = el, i = 0; e && e !== doc.body && i < 4; e = e.parentElement, i++) if (KEY.test([e.id, e.getAttribute('class'), e.getAttribute('name'), e.getAttribute('aria-label'), e.getAttribute('title')].join(' '))) return true; return false; };
    // gehört zum Player: eingebettetes Fenster (das ist der Player), liegt über oder dicht am Video oder steckt (ausgeblendet) im selben Rahmen
    const framed = doc.defaultView && doc.defaultView.parent !== doc.defaultView;
    const near = (el) => {
      if (framed) return true;
      const a = el.getBoundingClientRect(), b = v.getBoundingClientRect();
      if (a.width > 0 && a.height > 0) return a.right > b.left - 40 && a.left < b.right + 40 && a.bottom > b.top - 80 && a.top < b.bottom + 80;
      let e = v.parentElement; for (let i = 0; e && i < 4 && !e.contains(el); i++) e = e.parentElement;
      return !!e && e.contains(el) && e !== doc.body && e !== doc.documentElement;
    };
    const add = (el, items, text, on, needSaid) => {
      if (items.length !== n) return;
      const names = items.map((x) => dashClean(text(x))), hint = said(el);
      // keine Qualitäts-, Tempo- oder Folgenliste („1080p“, „1.5×“, „Auto“, „Folge 1 … Folge 10“), keine leeren oder doppelten Namen
      if (names.some((x) => !x || /^(?:auto\w*|авто)$/i.test(x) || /^[\d.,]+\s*(?:[x×]|[pkк]\b.*)?$/i.test(x)) || new Set(names).size !== n || new Set(names.map((x) => x.replace(/\d+/g, ''))).size === 1) return;
      if (!hint && (needSaid || !near(el))) return;
      const sel = items.map((x, i) => (on(x) ? i : -1)).filter((i) => i >= 0), key = names.join('\n'), old = found.get(key), cur = sel.length === 1 ? sel[0] : -1;
      if (!old) found.set(key, { names: names, cur: cur, hint: hint });
      else { old.hint = old.hint || hint; if (old.cur !== cur) old.cur = old.cur < 0 ? cur : cur < 0 ? old.cur : -1; }   // (dasselbe Menü doppelt, z. B. für Handy und Rechner)
    };
    try {
      Array.from(doc.querySelectorAll('select')).slice(0, 60).forEach((el) => add(el, Array.from(el.options).filter((o) => !(o.disabled && !o.value)), (o) => o.label || o.textContent, (o) => o.selected, false));
      Array.from(doc.querySelectorAll('[role="listbox"],[role="menu"],[role="radiogroup"],ul,ol')).slice(0, 400).forEach((el) => {
        const aria = Array.from(el.querySelectorAll('[role="option"],[role="menuitemradio"],[role="radio"]')), kids = aria.length ? aria : Array.from(el.children).filter((c) => c.tagName === 'LI');
        add(el, kids, (x) => x.textContent, (x) => x.getAttribute('aria-checked') === 'true' || x.getAttribute('aria-selected') === 'true' || /(?:^|[\s_-])(?:active|selected|current|checked)(?:$|[\s_-])/i.test(x.getAttribute('class') || ''), true);
      });
    } catch (e) { return null; }
    let l = Array.from(found.values());
    if (l.length > 1) l = l.filter((x) => x.hint);
    return l.length === 1 ? l[0] : null;
  }
  // Je Tonspur der Vorprüfung: n Nummer im Manifest, name ('' = keiner), page Name stammt von der Seite, now läuft nachweislich, picked dort gewählt.
  // played: Nummern der Darstellungen, deren Stücke dieses Video geladen hat (leer, wenn die Seite die Adressen umschreibt)
  function dashSounds(v, gate, played) {
    const audio = gate.audio, sets = gate.sounds && gate.sounds.length ? gate.sounds : null, run = new Set();
    const at = (a) => (sets && Number.isInteger(a.set) ? sets.indexOf(a.set) : audio.indexOf(a)), own = new Map(), n = sets ? sets.length : audio.length;
    audio.forEach((a) => {
      const say = dashSay(a.label), lang = dashLangName(a.lang);
      own.set(at(a), say ? (lang && say.toLowerCase().indexOf(lang.toLowerCase()) < 0 ? say + ' (' + lang + ')' : say) : lang);
      if ((played || []).indexOf(a.index) >= 0) run.add(at(a));
    });
    const vals = Array.from(own.values()), now = run.size === 1 ? Array.from(run)[0] : -1;
    let pg = vals.every(Boolean) && new Set(vals).size === vals.length ? null : dashPageSounds(v, n);
    if (pg && now >= 0 && pg.cur >= 0 && pg.cur !== now) pg = null;
    return audio.map((a) => { const k = at(a); return { n: k + 1, name: pg ? pg.names[k] : own.get(k) || '', page: !!pg, now: k === now, picked: !!pg && now < 0 && pg.cur === k }; });
  }
  // Übliche Bezeichnung der Bildgröße wie auf den Seiten (1920×800 → 1080p, 1280×530 → 720p); passt keine, stehen die Pixel da
  function dashQ(x) {
    const w = x.width || 0, hh = x.height || 0, n = w ? dlSeen({ videoWidth: w, videoHeight: hh }) : hh, px = w && hh ? w + ' × ' + hh : '';
    if (!hh) return { q: tr('Qualität unbekannt'), px: '' };
    const u = DLS_USUAL.find((k) => Math.abs(k - n) <= k * 0.02);
    return u || !px ? { q: (u || hh) + 'p', px: px && Math.min(w, hh) !== u ? px : '' } : { q: px, px: '' };
  }
  const dashSize = (bw, dur) => { const n = bw * dur / 8; return !(n > 0) ? '' : tr('bis ca.') + ' ' + (n >= 1e9 ? (n / 1e9).toFixed(1).replace('.', UI_EN() ? '.' : ',') + ' GB' : Math.max(1, Math.round(n / 1e6)) + ' MB'); };
  // Erst die Qualität, dann der Ton (ein Schritt entfällt, wenn es dort nichts zu wählen gibt), dann pick(eintrag) → Rückfrage.
  // show(titel, zeilen, zurueck) zeigt eine Liste; zurueck führt vom Ton zur Qualität
  function dashChoose(items, v, played, dur, show, pick) {
    const uniq = (l) => l.filter((x, i) => l.indexOf(x) === i), vs = uniq(items.map((it) => it.v)).sort((a, b) => b.width * b.height - a.width * a.height || b.height - a.height || b.bandwidth - a.bandwidth);
    // läuft gerade: die Größe, die das Video jetzt zeigt; sonst die einzige, deren Stücke geladen wurden
    const one = (l) => (l.length === 1 ? l[0] : null), now = one(vs.filter((x) => v && x.width > 0 && x.width === v.videoWidth && x.height === v.videoHeight)) || one(vs.filter((x) => (played || []).indexOf(x.index) >= 0));
    const of = (x) => items.filter((it) => it.v === x);
    const sound = (x, back) => {
      const l = of(x), top = (it) => (it.snd.now || it.snd.picked ? 0 : 1), twice = (it) => l.some((o) => o !== it && o.snd.n === it.snd.n);
      show('Ton wählen', l.slice().sort((p, q) => top(p) - top(q) || p.snd.n - q.snd.n || q.a.bandwidth - p.a.bandwidth).map((it) => ({
        label: it.say, sub: [it.snd.now ? tr('läuft gerade') : it.snd.picked ? tr('auf der Seite gewählt') : '', it.snd.page && !it.snd.picked ? tr('laut Seite') : '',
          it.say.indexOf(tr('Tonspur') + ' ' + it.snd.n) < 0 ? tr('Tonspur') + ' ' + it.snd.n : '', twice(it) ? Math.round(it.a.bandwidth / 1000) + ' kbit/s' : ''].filter(Boolean).join(' · '),
        fn: () => pick(it) })), back);
    };
    const quality = () => show('Qualität wählen', vs.map((x) => {
      const l = of(x), q = dashQ(x), it = l[0];
      return { label: q.q, sub: [x === now ? tr('läuft gerade') : '', q.px, dashSize(x.bandwidth + Math.max.apply(null, l.map((y) => y.a.bandwidth)), dur), l.length === 1 ? tr('Ton') + ': ' + it.say : '', dashFormat(it.o)].filter(Boolean).join(' · '),
        fn: () => (l.length > 1 ? sound(x, quality) : pick(it)) };
    }), null);
    if (vs.length === 1 && items.length > 1) sound(vs[0], null); else quality();
  }
