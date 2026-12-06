'use strict';
// P0-B B2: Frische des eigenen DASH-Kandidaten – isolierte Modulprüfung mit den ECHTEN Quelltexten aus src/105
// (dashOfferFor, dashOfferStill, Ablaufkennung, pageDlDashPlan, pageDlDashGo) und src/180 (dashPlanMenu, dashGo).
//
// Im Produkt ist jedes DASH-Angebot durch P0-A gesperrt (selectDashStreams liefert nie „attemptable“, siehe A2). Damit
// diese globale Sperre Fehler der unterlagerten Einzelentscheidungen nicht verdeckt, setzt dieser Prüfer TESTSEITIG eine
// gültige Anfangsentscheidung (Registry-Stub: attemptable; Bindungs-Stub: eigenes MPD „bound“) und verändert dann gezielt
// einzelne Bestandteile der Frische. Das ist KEIN Produktbeweis; der Produkt-E2E-Pfad bleibt 0 Plan / 0 Start
// (tests/test_dash_wrong_video.py). Gezählt werden helperDl-Aufrufe je Zweck (dashplan, dashstart).
//   node tests/dash_fresh_check.js [ROOT]
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
const out = [];
function ok(name, value, info) { out.push(!!value); console.log((value ? 'OK   ' : 'FAIL ') + name + (value || info === undefined ? '' : '  – ' + JSON.stringify(info))); }
function cut(s, a, b) {
  const i = s.indexOf(a), j = s.indexOf(b, i + 1);
  if (i < 0 || j < 0) throw new Error('Abschnitt nicht gefunden: ' + a.trim().slice(0, 50));
  return s.slice(i, j);
}
const s105 = fs.readFileSync(path.join(root, 'src/105-download-knopf.js'), 'utf8');
const s180 = fs.readFileSync(path.join(root, 'src/180-player-bedienung.js'), 'utf8');
const PART105 = cut(s105, '  const pageDlActive = ', '\n', 0) + '\n' +
  cut(s105, '  function dashOfferFor(', '  // Auswählbare MP4') +
  cut(s105, '  const pageDlFlow = ', '  // Folge-Auswahl bzw. Hinweis') +
  cut(s105, '  async function pageDlDashPlan(d) {', '  async function pageDlGo(');
const PART180 = cut(s180, '    function dashPlanMenu(d) {', '    function hdlCancel() {');

// ---------- Welt mit Stubs ----------
function world() {
  const document = { id: 'doc' };
  const W = {
    calls: [], menus: [], toasts: [], pending: [], started: [],
    reg: { ok: true, sourceId: 's1', revision: 1, bind: { player: 'p1', gen: 1, rev: 1 } },
    own: { state: 'bound', reason: 'stueckfolge', alt: '' },   // aktuelle Entscheidung für das eigene MPD
    foreign: null,                                              // { state, reason } eines zweiten MPD oder null
    offerAlt: '',                                               // Alternative laut dashOfferOf
    epoch: { at: 1000, from: 1000, by: 'loadstart', gen: 1, safe: true },
    answer: null,                                               // (purpose) => Antwort des Helfers
    hold: false,                                                // dashplan-Antwort zurückhalten (Wechsel während des Plans)
  };
  const OWN = 'https://cdn.example/a.mpd', FOREIGN = 'https://cdn.example/b.mpd';
  const pOwn = { tag: 'own' }, pForeign = { tag: 'foreign' };
  const video = { tagName: 'VIDEO', isConnected: true, ownerDocument: document };
  const gate = { ok: true, video: [{ index: 0, height: 360, width: 640, bandwidth: 800, codecs: 'avc1', lang: '' }],
    audio: [{ index: 1, height: 0, width: 0, bandwidth: 128, codecs: 'mp4a.40.2', lang: 'de' }] };
  const ctx = {
    console, Date, Math, Number, JSON, Promise, Object, Array, Set, Map, URL, Intl, String, isFinite, setTimeout,
    document, IN_FRAME: false, fui: { n: 0, local: true, rid: '' }, crypto: { getRandomValues: (a) => { for (let i = 0; i < a.length; i++) a[i] = (Math.random() * 256) | 0; return a; } },
    tr: (x) => x, fmtTime: (x) => String(x), pageTitle: () => 'T', pageDlName: () => 'T',
    fuiLog: () => {}, fuiTopCancel: () => {}, hdlSourceInfo: () => ({}), hdlDiagInfo: () => ({}), hdlDiagFailure: () => {}, hdlDiagNew: () => {}, hdlDiagCode: (x) => String(x || ''),
    pageDlToastR: (m) => W.toasts.push(m), pageDlMenuR: (t, items) => W.menus.push(items), pageDlStarted: (r) => W.started.push(r),
    pageDl: { busy: false, job: null, url: '', rid: '' }, pageDlText: () => '',
    dashObserveFor: () => {},
    mediaRegistry: {
      snapshot: () => ({}),
      resolveDash: () => (W.reg.ok ? { ok: true, url: OWN, bind: Object.assign({}, W.reg.bind) } : { ok: false }),
    },
    // testseitig gültige Anfangsentscheidung (im Produkt unter P0-A nie „attemptable“)
    selectDashStreams: () => (W.reg.ok ? [{ state: 'attemptable', reason: '', sourceId: W.reg.sourceId, revision: W.reg.revision }] : []),
    dashOfferOf: (u) => ({ url: OWN, fp: 'f'.repeat(64), gate: gate, played: [0], urlq: false, alt: W.offerAlt || undefined, multi: !!W.offerAlt }),
    dashInfo: new Map([[OWN, pOwn], [FOREIGN, pForeign]]),
    dashUrlKey: (u) => u,
    dashBindingFor: () => {
      const list = [{ key: OWN, p: pOwn }], res = {};
      res[OWN] = Object.assign({ hits: 9, run: 5 }, W.own);
      if (W.foreign) { list.push({ key: FOREIGN, p: pForeign }); res[FOREIGN] = Object.assign({ hits: 9, run: 5 }, W.foreign); }
      return { list, res };
    },
    dashEpochOf: () => Object.assign({}, W.epoch),
    dashFromOf: () => W.epoch.from,
    helperDl: (purpose, arg) => {
      W.calls.push(purpose);
      const a = W.answer ? W.answer(purpose, arg) : null;
      if (purpose === 'dashplan' && W.hold) return new Promise((r) => W.pending.push(() => r(a)));
      return Promise.resolve(a);
    },
    // Player (src/180)
    toast: (m) => W.toasts.push(m), openMenu: (t, items) => W.menus.push(items),
    hdlActive: (j) => !!j && ['starting', 'running'].indexOf(j.state) >= 0, hdlSet: (j) => { W.hdlJob = j; }, hdlText: () => '',
  };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(PART105 + '\nglobalThis.K = { dashOfferFor, dashOfferStill, pageDlDashPlan, pageDlDashGo, pageDlFlowStart, pageDlFlow, ' +
    'pageDlFlowCancel, pageDlRid, pin: typeof dashOfferPin === "function" ? dashOfferPin : null };', ctx);
  // Player-Teil: in einer Funktion mit st/vp wie im Produkt (dort innerhalb des Players)
  vm.runInContext('globalThis.P = (function () { const st = { hdl: { busy: false, ok: true }, orig: null }; globalThis.vp = st;\n' + PART180 +
    '\nreturn { st, dashPlanMenu, dashGo }; })();', ctx);
  ctx.P.st.orig = video;
  W.ctx = ctx; W.video = video; W.OWN = OWN;
  W.plan = () => ({ ok: true, value: { planId: 'pl1', duration: 10, options: [{ id: 'o1', height: 360, width: 640, lang: 'de', bandwidth: 928, played: true }] } });
  W.answer = (purpose) => (purpose === 'dashplan' ? W.plan() : purpose === 'dashstart' ? { ok: true, value: { job: { id: 'j', state: 'running' } } } : null);
  // Angebot wie beim Tipp: dashOfferFor mit der aktuellen Liste, an das Element gehängt (Produktweg: dashOfferPin, falls vorhanden)
  W.offer = () => {
    const list = ctx.selectDashStreams().map((o) => Object.assign({ ctx: {} }, o));
    const d = ctx.K.dashOfferFor(list, W.epoch.from, { reachable: true, dash: true, dashAlt: true, dashUrlq: true });
    if (!d || !d.offer) return null;
    if (ctx.K.pin) ctx.K.pin(d, video); else d.v = video;
    return d;
  };
  W.count = (p) => W.calls.filter((x) => x === p).length;
  return W;
}
const tick = () => new Promise((r) => setTimeout(r, 0));
const flush = async () => { for (let i = 0; i < 5; i++) await tick(); };

(async () => {
  // ---------- Komparator (dashOfferStill) ----------
  const still = (mut, label, want) => {
    const W = world(), d = W.offer();
    const bind = W.ctx.mediaRegistry.resolveDash().bind;
    const before = W.ctx.K.dashOfferStill(d, bind, () => true);
    mut(W);
    const after = W.ctx.K.dashOfferStill(d, bind, () => true);
    ok('B2 Komparator: ' + label, before === true && after === want, { before, after });
  };
  still(() => {}, 'durchgehend gültig – Frischevergleich positiv (Gegenkontrolle)', true);
  still((W) => { W.own = { state: 'ambiguous', reason: 'nicht-aktiv' }; W.foreign = { state: 'ambiguous', reason: 'zu-wenig-folge' }; },
    'eigener Kandidat veraltet (nicht mehr gebunden), Fremd-MPD frisch, aber ungebunden – nicht mehr frisch', false);
  still((W) => { W.own = { state: 'ambiguous', reason: 'nicht-aktiv' }; }, 'eigener Kandidat nicht mehr gebunden (nicht-aktiv) – nicht mehr frisch', false);
  still((W) => { W.own = { state: 'ambiguous', reason: 'nicht-aktiv' }; W.foreign = { state: 'bound', reason: 'stueckfolge' }; },
    'Fremd-MPD inzwischen gebunden, eigener Kandidat veraltet – fremde Frische ersetzt die eigene nicht', false);
  still((W) => { W.foreign = { state: 'ambiguous', reason: 'konkurrenz' }; W.own = { state: 'ambiguous', reason: 'konkurrenz' }; }, 'konkurrierende MPDs – nicht mehr frisch', false);
  still((W) => { W.video.isConnected = false; }, 'Elementersatz (Originalelement nicht mehr im Dokument) – nicht mehr frisch', false);
  still((W) => { W.video.ownerDocument = { id: 'other' }; }, 'anderes Dokument – nicht mehr frisch', false);
  still((W) => { W.epoch = { at: 5000, from: 5000, by: 'loadstart' }; }, 'Quellenwechsel (neue Medienepoche am selben Element) – nicht mehr frisch', false);
  still((W) => { W.own = Object.assign({}, W.own, { alt: 'm:1' }); }, 'Alternative der aktuellen Bindung weicht vom Angebot ab – nicht mehr frisch', false);
  still((W) => { W.reg.revision = 2; }, 'Registry-Revision geändert – nicht mehr frisch', false);
  still((W) => { W.reg.bind = { player: 'p1', gen: 2, rev: 1 }; }, 'Player-Generation geändert – nicht mehr frisch', false);

  // P0-B NO-GO F-B2-1/F-B2-2: neue Epochenidentität (Generation statt at/by) und fail-closed Scope
  still((W) => { W.epoch = { at: 1000, from: 1000, by: 'loadstart', gen: 2, safe: true }; },
    'neue Medienepoche mit IDENTISCHEM at/by, aber neuer Generation (z. B. zwei Wechsel in derselben ms) – nicht mehr frisch', false);
  still((W) => { W.epoch = { at: 1000, from: Infinity, by: 'loadstart', gen: 1, safe: false }; },
    'Epoche inzwischen unsicher (z. B. Uhrbruch) – nicht mehr frisch', false);
  {
    const scopes = [['fehlt (undefined)', undefined], ['null', null], ['false (kein Funktionswert)', false], ['true (kein Funktionswert)', true],
      ['Zeichenkette', 'ja'], ['wirft', () => { throw new Error('x'); }], ['liefert false', () => false], ['liefert 1 (nicht true)', () => 1],
      ['liefert undefined', () => undefined]];
    const W = world(), d = W.offer(), bind = W.ctx.mediaRegistry.resolveDash().bind;
    const ctl = W.ctx.K.dashOfferStill(d, bind, () => true);
    const bad = scopes.filter(([, f]) => W.ctx.K.dashOfferStill(d, bind, f) !== false).map(([n]) => n);
    ok('B2 Komparator: scopeOk fehlend/fehlerhaft/werfend/falsch – immer abgelehnt (Kontrolle mit gültigem Scope: frisch)', ctl === true && bad.length === 0, { ctl, bad });
  }
  // ---------- Webseitenknopf (pageDlDashPlan / pageDlDashGo) ----------
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    W.own = { state: 'ambiguous', reason: 'nicht-aktiv' };   // Verfall vor dem Plan
    await W.ctx.K.pageDlDashPlan(d); await flush();
    ok('B2 Knopf: Verfall vor dem Plan – 0 dashplan, 0 dashstart', W.count('dashplan') === 0 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    W.hold = true;
    const pr = W.ctx.K.pageDlDashPlan(d); await flush();
    W.epoch = { at: 7000, from: 7000, by: 'loadstart' };   // Medienwechsel während der Planantwort
    W.pending.forEach((f) => f()); await pr; await flush();
    ok('B2 Knopf: Wechsel während der Planantwort – 1 dashplan, 0 dashstart, keine Auswahl', W.count('dashplan') === 1 && W.count('dashstart') === 0 && W.menus.length === 0,
      { calls: W.calls, menus: W.menus.length });
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    W.hold = true;
    W.plan = () => ({ ok: true, value: { planId: 'pl1', options: [], job: { id: 'old', state: 'running' } } });
    const pr = W.ctx.K.pageDlDashPlan(d); await flush();
    W.own = { state: 'ambiguous', reason: 'nicht-aktiv' };
    W.pending.forEach((f) => f()); await pr; await flush();
    ok('B2 Knopf: „läuft schon“ nach Verfall während der Planantwort – laufender Auftrag wird nicht übernommen', W.ctx.pageDl.job === null,
      { job: W.ctx.pageDl.job, toasts: W.toasts });
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    W.own = { state: 'ambiguous', reason: 'nicht-aktiv' };   // Verfall bei offener Qualitätsauswahl
    if (items[0]) { await items[0].fn(); await flush(); }
    ok('B2 Knopf: Verfall bei offener Qualitätsauswahl – 1 dashplan, 0 dashstart', items.length === 1 && W.count('dashplan') === 1 && W.count('dashstart') === 0, { calls: W.calls, items: items.length });
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    W.ctx.K.pageDlFlowStart();   // neuer Ablauf (neue Frame-rid) – die alte Auswahl ist abgelöst
    if (items[0]) { await items[0].fn(); await flush(); }
    ok('B2 Knopf: veraltete Ablaufkennung (rid) bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    if (items[0]) { await items[0].fn(); await flush(); }
    ok('B2 Knopf: durchgehend gültig (Gegenkontrolle) – 1 dashplan, 1 dashstart', W.count('dashplan') === 1 && W.count('dashstart') === 1, W.calls);
  }

  {
    // OM2: Ablaufkontext bei offener Qualitätsauswahl abgebrochen (z. B. Blatt geschlossen) – kein dashstart
    const W = world(), d = W.offer();
    const rid = W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    W.ctx.K.pageDlFlowCancel(rid, 'test');
    if (items[0]) { await items[0].fn(); await flush(); }
    ok('B2 Knopf: Ablauf abgebrochen bei offener Auswahl (OM2) – 1 dashplan, 0 dashstart', items.length === 1 && W.count('dashplan') === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    W.epoch = Object.assign({}, W.epoch, { gen: 2 });   // neues Medium mit identischem at/by bei offener Auswahl
    if (items[0]) { await items[0].fn(); await flush(); }
    ok('B2 Knopf: neue Generation (identische Zeitstempel) bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    W.hold = true;
    const pr = W.ctx.K.pageDlDashPlan(d); await flush();
    const d2 = W.offer(); W.ctx.K.pageDlFlowStart();   // konkurrierender zweiter Plan (neuer Ablauf) während der ersten Antwort
    const pr2 = W.ctx.K.pageDlDashPlan(d2); await flush();
    W.pending.forEach((f) => f()); await pr; await pr2; await flush();
    const first = W.menus.length > 1 ? W.menus[0] : null;
    if (first && first[0]) { await first[0].fn(); await flush(); }
    ok('B2 Knopf: konkurrierende Pläne – die verspätete Antwort des abgelösten Ablaufs startet nichts (höchstens eine Auswahl, 0 dashstart aus der alten)',
      W.count('dashplan') === 2 && W.menus.length <= 1 && W.count('dashstart') === 0, { calls: W.calls, menus: W.menus.length });
  }
  {
    // Relais (eingebettetes Fenster, Hauptfenster entscheidet): der Scope gilt lokal, die Frische muss trotzdem greifen
    const W = world(); W.ctx.IN_FRAME = true; W.ctx.fui.n = 1; W.ctx.fui.local = false; W.ctx.fui.rid = 'r1aaaaaa';
    const d = W.offer();
    W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    W.epoch = Object.assign({}, W.epoch, { gen: 3 });
    if (items[0]) { await items[0].fn(); await flush(); }
    ok('B2 Knopf (Relais): neue Generation bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  // ---------- Player (dashPlanMenu / dashGo) ----------
  {
    const W = world(), d = W.offer();
    W.own = { state: 'ambiguous', reason: 'nicht-aktiv' };
    W.ctx.P.dashPlanMenu(d); await flush();
    ok('B2 Player: Verfall vor dem Plan – 0 dashplan, 0 dashstart', W.count('dashplan') === 0 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.hold = true;
    W.ctx.P.dashPlanMenu(d); await flush();
    W.epoch = { at: 7000, from: 7000, by: 'loadstart' };
    W.pending.forEach((f) => f()); await flush();
    ok('B2 Player: Wechsel während der Planantwort – 1 dashplan, 0 dashstart, keine Auswahl', W.count('dashplan') === 1 && W.count('dashstart') === 0 && W.menus.length === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.hold = true;
    W.plan = () => ({ ok: true, value: { planId: 'pl1', options: [], job: { id: 'old', state: 'running' } } });
    W.ctx.P.dashPlanMenu(d); await flush();
    W.own = { state: 'ambiguous', reason: 'nicht-aktiv' };
    W.pending.forEach((f) => f()); await flush();
    ok('B2 Player: „läuft schon“ nach Verfall während der Planantwort – laufender Auftrag wird nicht übernommen', !W.hdlJob, { job: W.hdlJob });
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    W.own = { state: 'ambiguous', reason: 'nicht-aktiv' };
    if (items[0]) { items[0].fn(); await flush(); }
    ok('B2 Player: Verfall bei offener Qualitätsauswahl – 1 dashplan, 0 dashstart', items.length === 1 && W.count('dashplan') === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    W.ctx.P.st.orig = { tagName: 'VIDEO', isConnected: true, ownerDocument: W.ctx.document };   // anderes Originalelement im Player
    if (items[0]) { items[0].fn(); await flush(); }
    ok('B2 Player: anderes Originalelement im Player bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    W.ctx.vp = { other: true };   // anderer aktiver Player
    if (items[0]) { items[0].fn(); await flush(); }
    ok('B2 Player: anderer aktiver Player bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    W.epoch = Object.assign({}, W.epoch, { gen: 2 });
    if (items[0]) { items[0].fn(); await flush(); }
    ok('B2 Player: neue Generation (identische Zeitstempel) bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    if (items[0]) { items[0].fn(); await flush(); }
    ok('B2 Player: durchgehend gültig (Gegenkontrolle) – 1 dashplan, 1 dashstart', W.count('dashplan') === 1 && W.count('dashstart') === 1, W.calls);
  }

  const pass = out.filter(Boolean).length;
  console.log('ERGEBNIS: %d von %d', pass, out.length);
  process.exit(out.length && pass === out.length ? 0 : 1);
})().catch((e) => { console.error('ABBRUCH (kein Ergebnis): ' + (e && e.stack || e)); process.exit(2); });
