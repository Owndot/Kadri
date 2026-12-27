  // ---------- DASH: Bildvergleich ----------
  // Manche Seiten schreiben jede Stückadresse um. Dann gibt es nie einen Abruf, der zu einer Adresse im Manifest passt, und die
  // Stückfolge (src/038) kann nichts belegen. Hier belegt der Inhalt selbst: Kadri merkt sich vom laufenden Video ab und zu ein
  // winziges Bild (64 × 36, nur Helligkeit), liest von der kleinsten Stufe des Manifests ein paar Stücke und vergleicht die Bilder
  // zur selben Filmzeit. Ein Angebot (src/105) verlangt ALLES davon, bei jeder Prüfung neu:
  //  1. sichere Medienepoche, genau ein Manifest, das nach Länge (± 0,5 s) und Pufferkanten passt; kein anderes laufendes Video,
  //     kein DRM am Element (src/062)
  //  2. mindestens drei verschiedene Pufferkanten auf Stückenden dieses Manifests, höchstens jede fünfte daneben, und nicht durch
  //     Zufall erklärbar; eine davon liegt noch im jetzigen Puffer
  //  3. die Bilder stimmen an mindestens sechs Stellen aus mindestens zwei Stücken und zehn Filmsekunden, drei davon außerhalb der
  //     ersten und letzten zehn Sekunden (gleicher Vor- oder Abspann genügt nicht). Gezählt wird nur, was sich deutlich vom
  //     Durchschnitt aller Stellen abhebt – gleiches Studio oder stehendes Bild belegt nichts
  // Nennt das Manifest mehrere Server (BaseURL, S4b-6), wird immer nur EINE vollständige Auswahl verglichen, und nur sie gilt danach für
  // Vorschau und Download (Feld alt). Die nächste kommt erst an die Reihe, wenn die vorige gar nichts herausgibt; Belege werden nie gemischt.
  // Gelesen wird ohne Cookies und Anmeldung, jede Adresse muss zulässig sein wie beim Abspielen, höchstens zehn Stücke/16 MB je
  // Medium. Antwortet der Server nicht oder geht das Dekodieren nicht, bleibt der Download gesperrt. Die Bilder verlassen das
  // Fenster nie und werden mit der Medienepoche vergessen.
  // Firefox auf dem Handy: Verglichen wird nur, wenn der Bildtest (src/061) zeigt, dass Firefox die Bilder dieses Videos herausgibt; die
  // Bilder des Streams kommen dort aus einem eigenen stummen Element (src/128 PeekClip). Für die VORSCHAU genügt dort außerdem der Beleg, der
  // beim Download für unveränderte Adressen gilt (dashPicProof); für den Download ändert sich dadurch nichts.
  const DASH_PIC = Object.freeze({ W: 64, H: 36, GAP: 1, WIDE: 4, FIRST: 20, KEEP: 48, EDGE: 10, SPAN: 10, HITS: 6, CORE: 3, SEGS: 2, LOOK: 7, MOVE: 0.12, NCC: 0.88, REST: 0.7,
    WIN: 0.12, CLEAR: 0.97, SEGB: 3 << 20, BYTES: 16e6, READS: 10, ALTS: 4 });
  // Vorschau und Bildvergleich lesen die Stücke des Manifests mit demselben Leser wie die HLS-Stufen (src/128)
  class DashPeek extends HlsPeek {}

  // Stückliste einer Bild-Darstellung, wie das gelesene Manifest sie beschreibt: [{ url, start, duration, initSegment, webm, shift }].
  // Jede Adresse muss umgekehrt wieder genau als dieses Stück erkannt werden (src/038 dashMatchOne). null: hier nicht möglich
  // alt: Auswahl unter mehreren Servern (dashPicAlts), '' = das Manifest nennt nur einen
  function dashPicFrags(info, index, alt) {
    const of = (alt || '').split(';'), T = info && info.dashTimes, r = T && Array.isArray(T.reps) && T.reps[index];
    const L = info && info.dashIdx && info.dashIdx.reps.filter((x) => x.i === index && (x.alt ? x.alt.split(';').every((k) => of.includes(k)) : !alt)) || [];
    if (!r || r.kind !== 'video' || L.length !== 1 || !L[0].init || r.count > 20000) return null;
    const x = L[0], url = new Array(r.count);
    if (x.mode === 'list') x.list.forEach((n, u) => { url[n - r.first] = u; });
    else {
      const at = (v) => (Number.isSafeInteger(v) && v >= 0 ? x.prefix + String(v).padStart(x.width || 0, '0') + x.suffix : '');
      if (x.times) x.times.forEach((n, t) => { if (n >= r.first && n < r.first + r.count) url[n - r.first] = at(Number(t)); });
      else for (let j = 0; j < r.count; j++) url[j] = at(x.mode === 'number' ? x.start + r.first + j : (r.first + j) * x.dur);
    }
    const init = { url: x.init, byteRange: [] }, webm = x.webm === true, out = [];
    for (let j = 0; j < r.count; j++) {
      const m = url[j] && dashMatchOne(x, url[j]);
      if (!m || m.idx !== r.first + j || m.init) return null;
      out.push({ url: url[j], start: r.starts[j], duration: r.ends[j] - r.starts[j], byteRange: [], initSegment: init, webm: webm, shift: r.shift });
    }
    return out.length ? out : null;
  }
  // Leser für die Bilder dieses Manifests: smallest – kleinste Stufe; sonst die kleinste ab 144 Zeilen bis 900 kbit/s
  function dashPicSource(info, allowed, smallest, skip, alt) {
    const g = alt ? dashAltGate(info, alt) : info.dashFp.multi ? null : info.dashFp.gate;
    if (!g || !g.ok) return null;
    const V = g.video.filter((x) => !(skip || []).includes(x.index)).sort((a, b) => a.bandwidth - b.bandwidth);
    const fit = smallest ? null : V.find((x) => Math.min(x.width, x.height) >= 144 && x.bandwidth <= 9e5);
    for (const x of fit ? [fit].concat(V) : V) {
      const f = dashPicFrags(info, x.index, alt);
      if (f) return Object.assign(new DashPeek({ frags: f, rate: x.bandwidth, session: null, allowed: allowed }), { index: x.index });
    }
    return null;
  }
  // Auswahlen unter mehreren Servern, die der Helfer annähme (src/039 dfpPlanAdmit), in der Reihenfolge des Manifests; [''] = nur ein Server
  function dashPicAlts(info) {
    const F = info.dashFp, C = info.dashIdx && info.dashIdx.combos;
    if (!F.multi) return F.gate && F.gate.ok ? [''] : [];
    return info.dashSrc && Array.isArray(C) ? C.filter((c) => c.pick.size && c.reps.size).slice(0, DASH_PIC.ALTS).map((c) => Array.from(c.pick, (x) => x.join(':')).join(';')) : [];
  }
  // Warum dieses Manifest nicht verglichen werden kann ('' = es kann)
  const dashPicBar = (p) => (!p.dashFp || p.dashFp.error ? 'abdruck' : dashPicAlts(p).length ? '' : p.dashFp.multi ? 'server-auswahl' : 'vorpruefung');
  // Manifeste der Seite, die nach Länge zu diesem Video passen. readable: und die Kadri lesen und die App speichern könnte
  function dashPicCands(v, readable) {
    const out = new Map();
    dashInfo.forEach((p) => {
      const T = p.dashTimes, F = p.dashFp;
      if (!p.dash || p.dash.error || p.dash.type !== 'static' || !T || !(Math.abs(v.duration - (T.from + T.duration)) <= DASH_PROOF.DUR)) return;
      if (readable && dashPicBar(p)) return;
      out.set((F && F.fp) || p, p);   // (dasselbe Manifest zweimal geladen: das jüngere)
    });
    return Array.from(out.values());
  }

  // ----- Bilder des laufenden Videos merken -----
  const dashPicRec = new WeakMap(), dashPicWait = new WeakSet();   // Video → { gen, notes: [{ t, y }], res: Map(Manifest → Ergebnis), work: Map(Manifest → Stand), job, on }
  let dashPicCtx = null;
  function dashPicGray(src) {   // Bild → Helligkeit 64 × 36
    if (!dashPicCtx) { const c = document.createElement('canvas'); c.width = DASH_PIC.W; c.height = DASH_PIC.H; dashPicCtx = c.getContext('2d', { willReadFrequently: true }); dashPicCtx.imageSmoothingQuality = 'medium'; }
    vidDraw(dashPicCtx, src, 0, 0, DASH_PIC.W, DASH_PIC.H);
    const d = dashPicCtx.getImageData(0, 0, DASH_PIC.W, DASH_PIC.H).data, y = new Uint8Array(DASH_PIC.W * DASH_PIC.H);
    for (let i = 0, j = 0; j < y.length; i += 4, j++) y[j] = (d[i] * 77 + d[i + 1] * 150 + d[i + 2] * 29) >> 8;
    return y;
  }
  function dashPicOf(v) {   // Stand dieses Mediums (null: keine sichere Epoche)
    const ep = dashEpochOf(v);
    if (!ep.safe) { dashPicRec.delete(v); return null; }
    let r = dashPicRec.get(v);
    if (!r || r.gen !== ep.gen) { if (r && r.job) r.job.stop(); dashPicRec.set(v, r = { gen: ep.gen, notes: [], res: new Map(), work: new Map(), job: null, on: new Set(), read: 0, segs: 0, made: 0 }); }
    return r;
  }
  function dashPicNote(v) {
    try {
      if (!dashInfo.size || dashPicWait.has(v) || document.hidden || v.mediaKeys || v.readyState < 2 || v.seeking || !v.videoWidth || !/^blob:/i.test(v.currentSrc || '') && !v.srcObject) return;
      const r = dashPicOf(v);
      if (!r || r.notes.length >= DASH_PIC.KEEP) return;
      const gap = r.notes.length < DASH_PIC.FIRST || r.job ? DASH_PIC.GAP : DASH_PIC.WIDE, far = (t) => !r.notes.some((n) => Math.abs(n.t - t) < gap * 0.95);
      if (!far(v.currentTime) || !dashPicCands(v, true).length || !ffPicHow(v)) return;
      const take = (t) => { if (dashPicRec.get(v) !== r || v.seeking || !far(t)) return; try { r.notes.push({ t: t, y: dashPicGray(v) }); r.on.forEach((f) => f()); } catch (e) {} };
      if (typeof v.requestVideoFrameCallback === 'function' && !v.paused) {   // genau das Bild, das gerade gezeigt wird, mit seiner Filmzeit
        dashPicWait.add(v);
        const id = v.requestVideoFrameCallback((now, m) => { clearTimeout(tm); dashPicWait.delete(v); take(m.mediaTime); });
        const tm = setTimeout(() => { dashPicWait.delete(v); try { v.cancelVideoFrameCallback(id); } catch (e) {} }, 1500);
      } else take(v.currentTime);
    } catch (e) {}
  }

  // ----- Entscheidung (reine Rechnung) -----
  // Bild ohne Helligkeit und Kontrast: Mittel 0, Streuung 1; look: Kontrast in Graustufen
  function dashPicNorm(y) {
    const n = y.length, o = new Float32Array(n);
    let m = 0, s = 0;
    for (let i = 0; i < n; i++) m += y[i];
    m /= n;
    for (let i = 0; i < n; i++) s += (y[i] - m) * (y[i] - m);
    s = Math.sqrt(s / n);
    if (s > 0) for (let i = 0; i < n; i++) o[i] = (y[i] - m) / s;
    return { o: o, look: s };
  }
  const dashPicDot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s / a.length; };
  // list: [{ t, seg, a: Bild des Videos, b: [Bilder des Streams zur selben Zeit] }] → { ok, reason, hits, bad, calm }
  // reason: bild-passt · bild-wenig (weitersehen) · bild-ruhig (zu wenig Unterschied) · bild-anders (anderes Video)
  function dashPicDecide(list, dur) {
    const L = [];
    let bad = 0, calm = 0;
    (list || []).forEach((x) => {
      const a = dashPicNorm(x.a);
      if (a.look < DASH_PIC.LOOK || !x.b || !x.b.length) { calm++; return; }   // schwarz/einfarbig oder kein Bild zur selben Zeit: sagt nichts
      let best = null, at = -2;
      x.b.forEach((y) => { const b = dashPicNorm(y), c = dashPicDot(a.o, b.o); if (c > at) { at = c; best = b.o; } });
      if (at < DASH_PIC.NCC) { bad++; return; }
      L.push({ t: x.t, seg: x.seg, a: a.o, b: best });
    });
    const n = DASH_PIC.W * DASH_PIC.H, ma = new Float32Array(n), mb = new Float32Array(n), good = [];
    L.forEach((x) => { for (let i = 0; i < n; i++) { ma[i] += x.a[i] / L.length; mb[i] += x.b[i] / L.length; } });
    L.forEach((x) => {
      const ra = x.a.map((q, i) => q - ma[i]), rb = x.b.map((q, i) => q - mb[i]), ea = Math.sqrt(dashPicDot(ra, ra)), eb = Math.sqrt(dashPicDot(rb, rb));
      if (ea < DASH_PIC.MOVE && eb < DASH_PIC.MOVE) { calm++; return; }
      if (dashPicDot(ra, rb) / (ea * eb || 1) >= DASH_PIC.REST) good.push(x); else bad++;
    });
    const edge = Math.min(DASH_PIC.EDGE, dur / 4), hits = good.length, out = { ok: false, reason: 'bild-wenig', hits: hits, bad: bad, calm: calm };
    if (bad > Math.floor(hits / 6)) { out.reason = bad >= 3 && hits + bad >= 4 ? 'bild-anders' : 'bild-wenig'; return out; }
    const ts = good.map((x) => x.t), core = ts.filter((t) => t >= edge && t <= dur - edge).length;
    if (hits >= DASH_PIC.HITS && core >= DASH_PIC.CORE && new Set(good.map((x) => x.seg)).size >= DASH_PIC.SEGS && Math.max(...ts) - Math.min(...ts) >= Math.min(DASH_PIC.SPAN, dur / 3)) { out.ok = true; out.reason = 'bild-passt'; }
    else if (calm >= 8 && calm > 2 * hits) out.reason = 'bild-ruhig';
    return out;
  }

  // Stand für dieses Video und Manifest, jetzt: Länge, Pufferkanten, Umfeld (src/062) und das Ergebnis des Bildvergleichs → wie dashProofFor
  // (reason dazu: laeuft, server, dekoder, konkurrenz)
  function dashPicFor(v, info) {
    const no = (reason, n, off) => ({ ok: false, reason: reason, n: n || 0, off: off || 0, pics: true });
    try {
      if (!v || v.mediaKeys) return no('drm');
      const C = dashPicCands(v, false), r = dashPicOf(v);
      if (!r) return no('unbekannt');
      if (!C.includes(info)) return no('laenge');
      if (dashPicBar(info)) return no(dashPicBar(info));
      if (!dashPicCands(v, true).includes(info)) return no('unbekannt');
      const e = dashProofEdges(v, info);
      if (!e.ok) return no(e.reason, e.n, e.off);
      if (C.some((p) => p !== info && dashProofEdges(v, p).ok)) return no('konkurrenz', e.n, e.off);
      if (dashProofOthers(v)) return no('mehrere-videos', e.n, e.off);
      const x = r.res.get(info);
      return Object.assign(no(x ? x.reason : 'bild-wenig', e.n, e.off), x ? { ok: x.ok === true, hits: x.hits, bad: x.bad, calm: x.calm, alt: x.alt } : {}, r.job && !(x && x.ok) && !(x && x.reason === 'bild-wenig') ? { reason: 'laeuft' } : {});
    } catch (e) { return no('unbekannt'); }
  }

  // Firefox auf dem Handy, nur für die Vorschau: genau der Beleg, der beim Download für unveränderte Adressen gilt (src/060
  // dashBindingFor: Abrufe genau dieser Adressen, mehrere Stücke in Folge, Länge ± 0,5 s, Pufferkanten auf den Stückenden, kein anderes
  // laufendes Video, kein zweiter passender Stream, kein DRM). had: war schon belegt – dann genügt es, dass seither nichts dagegen
  // spricht (nach einem Sprung liegt kurz keine belegte Kante im Puffer)
  const DASH_PIC_SOFT = ['zu-wenig', 'alles-geladen', 'zu-wenig-folge', 'nicht-aktiv', 'keine-treffer'];
  function dashPicProof(v, info, had) {
    const no = { ok: false, alt: '', proof: true };
    try {
      if (!v || v.mediaKeys || !dashPicCands(v, true).includes(info)) return no;
      const b = dashBindingFor(v), e = b.list.find((x) => x.p === info), r = e && b.res[e.key];
      if (!r || r.reason === 'bildvergleich') return no;
      const p = r.proof || { ok: false, reason: 'zu-wenig' };
      if (r.state === 'bound' && p.ok === true) return { ok: true, alt: r.alt || '', proof: true };
      const calm = r.state === 'bound' || DASH_PIC_SOFT.includes(r.reason);
      return had && calm && (p.ok || DASH_PIC_SOFT.includes(p.reason)) && !dashProofOthers(v) ? { ok: true, alt: had.alt, proof: true } : no;
    } catch (e) { return no; }
  }

  // ----- Vergleichen -----
  const dashPicCan = (v) => (FF_MOBILE ? !!ffPicHow(v) && (PeekRun.can() || PeekClip.can()) : PeekRun.can());
  // Ohne direkten Dekodierer: das Stück in ein eigenes stummes Element legen und dort zu jeder gemerkten Zeit das Bild ansehen.
  // Ein gemerktes Bild kann um eins daneben liegen: passt das erste nicht deutlich (fit), auch seine beiden Nachbarn. (Mit direktem
  // Dekodierer werden alle Bilder in ± WIN angesehen.)
  // see(n, bild, zeit) · job.run: abbrechbar → true, wenn wenigstens ein Bild kam; false: dieses Element gibt keine Bilder heraus
  async function dashPicEl(p, g, notes, job, see, fit) {
    const v = document.createElement('video'), c = job.run = new PeekClip(v);
    v.muted = true; v.preload = 'auto'; v.disablePictureInPicture = true; v.setAttribute('playsinline', ''); v.setAttribute('aria-hidden', 'true');
    v.style.cssText = 'position:fixed;left:0;top:0;width:64px;height:36px;opacity:.01;pointer-events:none;z-index:-1';
    (root || document.documentElement).append(v);
    let n = 0, dark = 0;
    try {
      if (!(await c.add(g, p, g.a, Infinity, () => {}))) return false;
      for (const x of notes.slice().sort((a, b) => a.t - b.t)) {
        const f = PeekClip.frame(c.G[0].T, x.t);
        for (const t of [f.t, f.t + f.gap, f.t - f.gap]) {
          if (c.dead || job.dead || t !== f.t && fit(x)) break;
          await c.go(t, (el, at) => { if (ffPicHow(el, !n)) { see(x, el, at); n++; } else if (ffPicDark(el)) dark++; });
        }
      }
      return n + dark > 0;   // (nur Schwarz sagt nichts über das Video, spricht aber auch nicht gegen das Element)
    } finally { c.close(); v.remove(); }
  }
  // Läuft, bis es feststeht oder die Zeit (ms) um ist: liest Stücke, zu denen schon Bilder gemerkt sind, die weit auseinander liegen zuerst.
  // Immer nur ein Lauf je Video; ein zweiter Aufruf verlängert ihn. → Versprechen mit dem Stand (dashPicFor) oder null (nichts zu vergleichen)
  function dashPicRun(v, ms) {
    let r = null, info = null;
    try { r = dashPicOf(v); const C = dashPicCands(v, true); info = C.length === 1 ? C[0] : C.find((p) => dashProofEdges(v, p).ok) || null; } catch (e) {}
    if (!r || !info || v.mediaKeys || !dashPicCan(v)) return Promise.resolve(null);
    const old = r.res.get(info), until = performance.now() + ms;
    if (old && (old.ok || old.reason === 'bild-anders')) return Promise.resolve(dashPicFor(v, info));
    if (r.job) { r.job.until = Math.max(r.job.until, until); return r.job.done; }
    if (old && (old.reason === 'server' || old.reason === 'dekoder') && (old.tries >= 3 || performance.now() - old.at < 5000)) return Promise.resolve(dashPicFor(v, info));
    const job = r.job = { until: until, dead: false, stop: () => { job.dead = true; if (job.rd) job.rd.halt(); if (job.run) job.run.close(); job.wake(); }, wake: () => {}, rd: null, run: null, done: null };
    job.done = dashPicWork(v, r, info, job, old ? old.tries || 0 : 0).catch(() => {}).then(() => { if (r.job === job) r.job = null; const s = dashPicRec.get(v) === r ? dashPicFor(v, info) : null; r.on.forEach((f) => f()); return s; });
    return job.done;
  }
  async function dashPicWork(v, r, info, job, tries) {
    const live = () => !job.dead && dashPicRec.get(v) === r && dashEpochOf(v).gen === r.gen && v.isConnected && !v.mediaKeys;
    const ctx = mediaRegistry.contextFor(v), allowed = (u) => live() && !!ctx && mediaRegistry.playbackAllowed(ctx, u);
    // Der Stand bleibt über mehrere Läufe (erneutes Tippen): nichts wird zweimal gelesen. list: Vergleiche, done: gelesene Stücke – beides nur zu
    // der Auswahl alts[at]
    let w = r.work.get(info), src = null;
    if (!w) r.work.set(info, w = { alts: dashPicAlts(info), at: 0, skip: [], list: [], done: new Set() });
    const take = (at, skip) => { w.at = at; w.skip = skip; w.list = []; w.done = new Set(); return open(); };
    const open = () => (src = dashPicSource(info, allowed, true, w.skip, w.alts[w.at]));
    const say = (reason, more) => r.res.set(info, Object.assign({ ok: false, reason: reason, hits: 0, bad: 0, calm: 0, tries: tries, at: performance.now(), alt: w.alts[w.at] || '' }, more));
    if (!open()) { say('dekoder', { tries: 3 }); return; }
    while (live() && performance.now() < job.until) {
      // Gemerkte Bilder je Stück; gelesen wird erst, wenn genug davon da sind oder der Film das Stück verlassen hat
      const by = new Map();
      r.notes.forEach((n) => { const g = src.group(n.t, DASH_PIC.SEGB); if (g && !w.done.has(g.i)) { if (!by.has(g.i)) by.set(g.i, { g: g, n: [] }); by.get(g.i).n.push(n); } });
      const t = v.currentTime, have = w.list.map((x) => x.t), near = (x) => (have.length ? Math.min(...have.map((y) => Math.abs(y - x.g.a))) : -Math.abs(x.g.a - t));
      const L = Array.from(by.values()).filter((x) => x.n.length >= 4 || t < x.g.a || t > x.g.b).sort((a, b) => Math.min(4, b.n.length) - Math.min(4, a.n.length) || near(b) - near(a));
      if (!L.length || r.segs >= DASH_PIC.READS || r.read >= DASH_PIC.BYTES) {
        if (r.segs >= DASH_PIC.READS || r.read >= DASH_PIC.BYTES || r.notes.length >= DASH_PIC.KEEP) break;
        await new Promise((res) => { const f = () => { r.on.delete(f); clearTimeout(tm); res(); }, tm = setTimeout(f, 700); r.on.add(f); job.wake = f; });
        continue;
      }
      const x = L[0], rd = job.rd = src.reader(), got = new Map(x.n.map((n) => [n, []]));
      w.done.add(x.g.i); r.segs++;
      let ok = false, kind = '';
      try {
        const p = await src.pics(x.g, rd);
        const see = (n, f, ft) => { if (Math.abs(ft - n.t) <= DASH_PIC.WIN) { const a = got.get(n); if (!a.length || a.at !== ft) { a.push(dashPicGray(f)); a.at = ft; } } };
        const fit = (n) => { const a = dashPicNorm(n.y).o; return got.get(n).some((y) => dashPicDot(a, dashPicNorm(y).o) >= DASH_PIC.CLEAR); };
        if (FF_MOBILE && !PeekRun.can()) ok = await dashPicEl(p, x.g, x.n, job, see, fit);
        else { const run = job.run = new PeekRun(); ok = await run.run(p, (f, ft) => { x.n.forEach((n) => see(n, f, ft)); }); }
      } catch (e) { kind = (e && e.kind) || 'x'; }
      r.read += rd.read; job.rd = job.run = null;
      if (!live() || kind === 'abort') return;
      if (!ok) {   // Server gibt das Stück nicht her (dann der nächste) bzw. diese Stufe lässt sich nicht dekodieren (dann einmal die nächstgrößere)
        const net = /^(access|transient|range|stale)$/.test(kind);
        if (net ? !w.list.length && w.at + 1 < w.alts.length && take(w.at + 1, []) : !w.skip.length && take(w.at, [src.index])) continue;
        say(net ? 'server' : 'dekoder', { tries: tries + 1 });
        if (!w.list.length) r.work.delete(info);   // der nächste Versuch beginnt wieder beim ersten Server
        return;
      }
      got.forEach((b, n) => w.list.push({ t: n.t, seg: x.g.i, a: n.y, b: b }));
      const d = dashPicDecide(w.list, v.duration);
      say(d.reason, d);
      if (d.ok || d.reason === 'bild-anders') return;
    }
  }
