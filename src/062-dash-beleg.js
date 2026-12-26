  // ---------- DASH: Beleg am Videoelement ----------
  // Eine passende Stückfolge (src/038 dashBindDecision) belegt nur Abrufe im Fenster, nicht die Wiedergabe in GENAU diesem Video.
  // Dieser Beleg kommt vom Element selbst: Kadri liest mit den eigenen (von der Seite nicht erreichbaren) Zugriffen des
  // Inhaltsskripts Länge und Puffer. Der Puffer einer MediaSource wächst mit jedem eingebrachten Stück genau bis zu dessen Ende –
  // diese Kanten müssen auf den Stückgrenzen DIESES Manifests liegen, und zwar auf Stücken, die vorher abgerufen wurden.
  // Ein Angebot (src/105) verlangt ALLES davon, bei jeder Prüfung neu:
  //  1. sichere Medienepoche, genau ein passendes Manifest, mindestens drei Stücke in Folge seit dem Start (src/038)
  //  2. darunter drei Bildstücke in Folge (eine gemeinsame Tonspur mehrerer Manifeste genügt nie)
  //  3. Länge des Videos = Länge des Manifests (± 0,5 s)
  //  4. mindestens drei verschiedene Pufferkanten auf Enden abgerufener Stücke, nahezu keine daneben; eine davon liegt noch im
  //     jetzigen Puffer
  //  5. kein anderes laufendes Video der Seite, kein DRM am Element
  // Nicht erkennbar bleibt ein fremdes Video mit gleicher Länge UND gleichem Raster, dessen Stücke im selben Takt laden; darum
  // fragt Kadri vor dem Speichern nach. (Seiten, die jede Adresse umschreiben: statt 1 und 2 der Bildvergleich, src/129.) Keine Abrufe, keine Eingriffe in die Seite, nichts verlässt das Fenster.
  const DASH_PROOF = Object.freeze({ EDGES: 3, RUN: 3, TOL: 0.07, TOL_NOMINAL: 0.15, TOL_LAST: 0.25, DUR: 0.5, SETTLE: 20, KEEP: 160, TICK: 25, FAST: 60000, ENOUGH: 24, CHANCE: 1e-3 });
  const dashProofRec = new WeakMap();   // Video → { gen, prev: [[Beginn, Ende, seit]], edges: [{ e, t }] }
  const dashProofEl = new WeakSet();
  const dashRanges = (v) => { const out = []; try { const b = v.buffered; for (let i = 0; i < b.length && i < 32; i++) out.push([b.start(i), b.end(i)]); } catch (e) {} return out; };
  // Pufferstand festhalten: Eine Kante zählt, wenn ein Bereich bis zu ihr GEWACHSEN ist und dort kurz stehen blieb
  function dashProofSample(v) {
    let ep = null;
    try { if (!/^blob:/i.test(v.currentSrc || '') && !v.srcObject) return null; ep = dashEpochOf(v); } catch (e) { return null; }
    if (!ep || !ep.safe) { dashProofRec.delete(v); return null; }
    let r = dashProofRec.get(v);
    if (!r || r.gen !== ep.gen) dashProofRec.set(v, r = { gen: ep.gen, prev: [], edges: [] });
    const now = dashNow();
    dashProofFast(v, r, now);
    r.prev = dashRanges(v).map(([s, e]) => {
      const old = r.prev.find((x) => x[0] <= e && x[1] >= s);   // derselbe Bereich beim letzten Blick
      if (old && Math.abs(old[1] - e) < 0.002) {
        if (old[3] && now - old[2] >= DASH_PROOF.SETTLE) { r.edges.push({ e: e, t: old[2] }); if (r.edges.length > DASH_PROOF.KEEP) r.edges.shift(); return [s, e, old[2], false]; }
        return [s, e, old[2], old[3]];
      }
      return [s, e, now, !old || e > old[1]];   // gewachsen oder neu (nach einem Sprung) – ein Kürzen ist keine Kante
    });
    return r;
  }
  // Zu Beginn lädt ein Player mehrere Stücke schnell hintereinander – die Pufferereignisse des Browsers (alle 250–350 ms) sehen
  // dann nur jede zweite Kante. Darum in der ersten Minute eines Mediums öfter hinsehen, aber nur, wenn die Seite überhaupt ein
  // DASH-Manifest geladen hat, und nur, bis genug Kanten da sind (reines Ablesen, kein Abruf).
  function dashProofFast(v, r, now) {
    if (r.timer || r.edges.length >= DASH_PROOF.ENOUGH || (r.since !== undefined && now - r.since > DASH_PROOF.FAST)) return;
    if (typeof dashInfo === 'undefined' || !dashInfo.size) return;
    if (r.since === undefined) r.since = now;
    r.timer = setTimeout(() => { r.timer = 0; try { if (v.isConnected && dashProofRec.get(v) === r) dashProofSample(v); } catch (e) {} }, DASH_PROOF.TICK);
  }
  function dashProofWatch(v) {
    if (!v || dashProofEl.has(v)) return;
    dashProofEl.add(v);
    const see = (e) => { try { dashProofSample(v); if (e && e.type === 'timeupdate' && typeof dashPicNote === 'function') dashPicNote(v); } catch (x) {} };   // (Bilder für den Vergleich: src/129)
    try { ['progress', 'timeupdate', 'durationchange', 'canplay', 'playing', 'pause'].forEach((ty) => v.addEventListener(ty, see, false)); } catch (e) {}
  }
  // Läuft neben diesem Video noch eines der Seite? (Kadris eigene Videos zählen nicht)
  function dashProofOthers(v) {
    return allVideos().some((x) => {
      if (x === v || x.paused || x.ended || (vp && x === vp.vid)) return false;
      try { if (typeof root !== 'undefined' && root && x.getRootNode() === root) return false; } catch (e) {}
      return !!(x.currentSrc || x.srcObject);
    });
  }
  // Reine Entscheidung. c: { edges: [{ e, t }], ranges: [[s, e]], dur, times (src/039 dfpTimes), hits: zulässige Abrufe
  // [{ rep, idx, s, t }] der Epoche, early: gesehene Abrufe DAVOR (Vorladen: weder Beleg noch Gegenbeleg), others, drm } → { ok, reason, n (Kanten auf Stücken), off (daneben) }
  function dashProofDecide(c) {
    const T = c.times, no = (reason, n, off) => ({ ok: false, reason: reason, n: n || 0, off: off || 0 });
    if (!T || !Array.isArray(T.reps)) return no('zeiten');
    if (c.drm) return no('drm');
    if (c.others) return no('mehrere-videos');
    const end = T.from + T.duration;
    if (!(c.dur > 0) || !isFinite(c.dur) || !(Math.abs(c.dur - end) <= DASH_PROOF.DUR)) return no('laenge');
    // abgerufene Stücke mit ihren Zeiten; Bild und Ton getrennt
    const segs = new Map(), video = new Set(), before = [];
    const tol = (r, i) => (i === r.count - 1 ? DASH_PROOF.TOL_LAST : r.nominal ? DASH_PROOF.TOL_NOMINAL : DASH_PROOF.TOL);
    (c.early || []).forEach((h) => { const r = T.reps[h.rep], i = r ? h.idx - r.first : -1; if (r && i >= 0 && i < r.count) before.push({ e: r.ends[i], t: h.t, tol: tol(r, i) }); });
    (c.hits || []).forEach((h) => {
      const r = T.reps[h.rep], i = r ? h.idx - r.first : -1;
      if (!r || i < 0 || i >= r.count) return;
      const k = r.kind + i + '|' + r.ends[i].toFixed(3), x = segs.get(k);
      if (r.kind === 'video') video.add(h.idx);
      if (!x) segs.set(k, { s: r.starts[i], e: r.ends[i], tol: tol(r, i), from: h.s, t: h.t });
      else { x.from = Math.max(x.from, h.s); x.t = Math.min(x.t, h.t); }
    });
    let run = 0, best = 0, prev = -2;
    Array.from(video).sort((a, b) => a - b).forEach((i) => { run = i === prev + 1 ? run + 1 : 1; prev = i; best = Math.max(best, run); });
    if (best < DASH_PROOF.RUN) return no('zu-wenig');
    const list = Array.from(segs.values()), good = new Set();
    let off = 0, here = false;
    (c.edges || []).forEach((g) => {
      let hit = null;
      list.forEach((x) => { if (x.t <= g.t && Math.abs(x.e - g.e) <= x.tol && (!hit || Math.abs(x.e - g.e) < Math.abs(hit.e - g.e))) hit = x; });
      if (hit) {
        good.add(hit.e.toFixed(1));
        if ((c.ranges || []).some((q) => q[0] <= g.e && g.e <= q[1] + 0.002)) here = true;
        return;
      }
      // Stück noch unterwegs und stückweise eingebracht: weder Beleg noch Gegenbeleg
      if (list.some((x) => g.e > x.s && g.e < x.e && x.from <= g.t && g.t < x.t)) return;
      if (before.some((x) => x.t <= g.t && Math.abs(x.e - g.e) <= x.tol)) return;
      off++;
    });
    const n = good.size;
    if (off > Math.floor(n / 5)) return no('puffer', n, off);
    // Schon alles geladen: weiteres Abspielen bringt keine neuen Kanten – der Nutzer muss das Video neu laden
    if (n < DASH_PROOF.EDGES) return no((c.ranges || []).some((q) => q[0] <= 0.5 && q[1] >= c.dur - 0.5) ? 'alles-geladen' : 'zu-wenig', n, off);
    if (!here) return no('zu-wenig', n, off);
    return { ok: true, reason: 'puffer-passt', n: n, off: off };
  }
  // Länge und Pufferkanten ganz ohne wiedererkannte Abrufe betrachtet: Manche Player schreiben jede Stückadresse um – dann gibt es nie
  // einen Treffer. chance: Anteil der Zeitachse, auf dem eine Kante rein zufällig läge (0…1). Reine Rechnung.
  function dashProofFit(edges, dur, ranges, T) {
      const ends = { video: new Map(), audio: new Map() }, out = { dur: dur - (T.from + T.duration), edges: 0, video: 0, audio: 0, hit: 0, here: false, chance: 0 };
      T.reps.forEach((x) => { if (x) for (let i = 0; i < x.count; i++) ends[x.kind].set(x.ends[i].toFixed(3), [x.ends[i], i === x.count - 1 ? DASH_PROOF.TOL_LAST : x.nominal ? DASH_PROOF.TOL_NOMINAL : DASH_PROOF.TOL]); });
      const V = Array.from(ends.video.values()), A = Array.from(ends.audio.values()), on = (L, e) => L.some((x) => Math.abs(x[0] - e) <= x[1]), seen = new Set();
      edges.forEach((g) => {
        const k = g.e.toFixed(1), a = on(V, g.e), b = on(A, g.e);
        if ((a || b) && ranges.some((q) => q[0] <= g.e && g.e <= q[1] + 0.002)) out.here = true;
        if (seen.has(k)) return;
        seen.add(k); out.edges++;
        if (a) out.video++;
        if (b) out.audio++;
        if (a || b) out.hit++;
      });
      let sum = 0, to = -1;
      V.concat(A).sort((a, b) => a[0] - b[0]).forEach((x) => { const s = Math.max(to, x[0] - x[1]), e = x[0] + x[1]; if (e > s) { sum += e - s; to = e; } });
      out.chance = Math.min(1, sum / T.duration);
      return out;
  }
  // Nur für die Diagnose (src/280): dieselben Zahlen, entscheidet selbst nichts. chance in Prozent
  function dashProofView(v, info) {
    try {
      const r = dashProofRec.get(v), T = info && info.dashTimes;
      if (!r || !T || !Array.isArray(T.reps) || !(v.duration > 0) || !isFinite(v.duration)) return null;
      const f = dashProofFit(r.edges, v.duration, dashRanges(v), T);
      return { dur: f.dur, edges: f.edges, video: f.video, audio: f.audio, chance: Math.round(100 * f.chance) };
    } catch (e) { return null; }
  }
  // Ein Teil des Belegs für Seiten, die jede Adresse umschreiben (src/129, dazu der Bildvergleich): Länge ± 0,5 s, mindestens drei
  // verschiedene Kanten auf Stückenden, höchstens jede fünfte daneben, durch Zufall nicht erklärbar, eine davon noch im Puffer
  function dashProofEdges(v, info) {
    const no = (reason, f) => ({ ok: false, reason: reason, n: f ? f.hit : 0, off: f ? f.edges - f.hit : 0 });
    try {
      const T = info && info.dashTimes;
      dashProofWatch(v);
      const r = dashProofSample(v);
      if (!r || !T || !Array.isArray(T.reps)) return no('unbekannt');
      if (!(v.duration > 0) || !isFinite(v.duration) || !(Math.abs(v.duration - (T.from + T.duration)) <= DASH_PROOF.DUR)) return no('laenge');
      const q = dashRanges(v), f = dashProofFit(r.edges, v.duration, q, T);
      if (f.edges - f.hit > Math.floor(f.hit / 5)) return no('puffer', f);
      if (f.hit < DASH_PROOF.EDGES) return no(q.some((x) => x[0] <= 0.5 && x[1] >= v.duration - 0.5) ? 'alles-geladen' : 'zu-wenig', f);
      if (Math.pow(f.chance, f.hit - (f.edges - f.hit)) > DASH_PROOF.CHANCE) return no('raster', f);
      if (!f.here) return no('zu-wenig', f);
      return { ok: true, reason: 'puffer-passt', n: f.hit, off: f.edges - f.hit };
    } catch (e) { return no('unbekannt'); }
  }
  // Beleg für ein gelesenes Manifest (dashInfo-Eintrag) an diesem Video, jetzt
  function dashProofFor(v, info) {
    const no = { ok: false, reason: 'unbekannt', n: 0, off: 0 };
    try {
      if (!v || !info || !info.dashTimes || !info.dash || info.dash.type !== 'static') return no;
      dashProofWatch(v);
      const r = dashProofSample(v), from = dashFromOf(v), now = dashNow(), all = (info.dashHits || []).filter((h) => Number.isInteger(h.idx));
      if (!r) return no;
      return dashProofDecide({ edges: r.edges, ranges: dashRanges(v), dur: v.duration, times: info.dashTimes, others: dashProofOthers(v), drm: !!v.mediaKeys,
        hits: all.filter((h) => dashHitAdmit(h, from, now)), early: all.filter((h) => typeof h.s === 'number' && h.s > 0 && h.s <= from && h.t >= h.s && h.t <= now) });
    } catch (e) { return no; }
  }
