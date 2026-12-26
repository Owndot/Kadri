'use strict';
// P0-B B2: Frische des eigenen DASH-Kandidaten – isolierte Modulprüfung mit den ECHTEN Quelltexten aus src/105
// (dashOfferFor, dashOfferStill, Ablaufkennung, pageDlDashPlan, pageDlDashGo) und src/180 (dashPlanMenu, dashGo).
//
// Angeboten wird DASH nur mit dem Beleg am Videoelement (src/062, eigene Prüfung: tests/dash_proof_check.js). Hier ist die
// Anfangsentscheidung TESTSEITIG gültig (Registry-Stub: attemptable; Bindungs-Stub: eigenes MPD „bound“ mit Beleg); dann werden
// gezielt einzelne Bestandteile verändert – an jedem Zeitpunkt bis zum Absenden. Im echten Browser: tests/test_dash_proof.py und
// tests/test_dash_wrong_video.py. Gezählt werden helperDl-Aufrufe je Zweck (dashplan, dashstart).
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
const read = (f) => fs.readFileSync(path.join(root, 'src/' + f), 'utf8');
const PART105 = read('096-speichern-blatt.js') + '\n' + read('104-dash-auswahl.js') + '\n' + cut(s105, '  const pageDlActive = ', '\n', 0) + '\n' +
  cut(s105, '  function dashProvenNow(', '  // Auswählbare MP4') +
  cut(s105, '  const pageDlFlow = ', '  // Folge-Auswahl bzw. Hinweis') +
  cut(s105, '  async function pageDlDashPlan(d) {', '  async function pageDlGo(');
const PART180 = cut(s180, '    function dashPlanMenu(d) {', '    function hdlCancel() {');

// ---------- Welt mit Stubs ----------
function world() {
  const document = { id: 'doc' };
  const W = {
    calls: [], args: [], menus: [], titles: [], toasts: [], pending: [], started: [],
    reg: { ok: true, sourceId: 's1', revision: 1, bind: { player: 'p1', gen: 1, rev: 1 } },
    own: { state: 'bound', reason: 'stueckfolge', alt: '', proof: { ok: true, reason: 'puffer-passt', n: 4, off: 0 } },   // aktuelle Entscheidung für das eigene MPD
    foreign: null,                                              // { state, reason } eines zweiten MPD oder null
    offerAlt: '',                                               // Alternative laut dashOfferOf
    epoch: { at: 1000, from: 1000, by: 'loadstart', gen: 1, safe: true },
    answer: null,                                               // (purpose) => Antwort des Helfers
    hold: false,                                                // dashplan-Antwort zurückhalten (Wechsel während des Plans)
  };
  const OWN = 'https://cdn.example/a.mpd', FOREIGN = 'https://cdn.example/b.mpd';
  const pOwn = { tag: 'own', dashText: '<MPD/>', dashFp: { url: OWN, fp: 'f'.repeat(64) } }, pForeign = { tag: 'foreign' };
  const video = { tagName: 'VIDEO', duration: 10, isConnected: true, ownerDocument: document };
  const gate = { ok: true, video: [{ index: 0, height: 360, width: 640, bandwidth: 800, codecs: 'avc1', lang: '' }],
    audio: [{ index: 1, height: 0, width: 0, bandwidth: 128, codecs: 'mp4a.40.2', lang: 'de' }] };
  const ctx = {
    console, Date, Math, Number, JSON, Promise, Object, Array, Set, Map, URL, Intl, String, isFinite, setTimeout,
    document, IN_FRAME: false, fui: { n: 0, local: true, rid: '' }, crypto: { getRandomValues: (a) => { for (let i = 0; i < a.length; i++) a[i] = (Math.random() * 256) | 0; return a; } },
    tr: (x) => x, UI_EN: () => false, fmtTime: (x) => String(x), pageTitle: () => 'T', pageDlName: () => 'T',
    fuiLog: () => {}, fuiTopCancel: () => {}, hdlSourceInfo: () => ({}), hdlDiagInfo: () => ({}), hdlDiagFailure: () => {}, hdlDiagNew: () => {}, hdlDiagCode: (x) => String(x || ''), hdlVia: (r) => (r && r.value && r.value.via) || '', hdlViaText: () => '',
    pageDlToastR: (m) => W.toasts.push(m), pageDlMenuR: (t, items, rid) => { if (W.ctx.K.pageDlFlowOk(rid)) { W.titles.push(t); W.menus.push(items); } }, pageDlStarted: (r) => W.started.push(r),
    pageDl: { busy: false, job: null, url: '', rid: '' }, pageDlText: () => '',
    dashObserveFor: () => {},
    mediaRegistry: {
      snapshot: () => ({}),
      resolveDash: () => (W.reg.ok ? { ok: true, url: OWN, bind: Object.assign({}, W.reg.bind) } : { ok: false }),
    },
    KADRI_HOOKS: {},
    // testseitig gültige Anfangsentscheidung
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
      W.calls.push(purpose); W.args.push(arg);
      const a = W.answer ? W.answer(purpose, arg) : null;
      if (purpose === 'dashplan' && W.hold) return new Promise((r) => W.pending.push(() => r(a)));
      return Promise.resolve(a);
    },
    // Player (src/180)
    toast: (m) => W.toasts.push(m), openMenu: (t, items) => { W.titles.push(t); W.menus.push(items); },
    hdlActive: (j) => !!j && ['starting', 'running'].indexOf(j.state) >= 0, hdlSet: (j) => { W.hdlJob = j; }, hdlText: () => '',
  };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(PART105 + '\nglobalThis.K = { dashPlanArgs: typeof dashPlanArgs === "function" ? dashPlanArgs : null, dashOfferFor, dashOfferStill, pageDlDashPlan, pageDlDashGo, pageDlFlowStart, pageDlFlow, ' +
    'pageDlFlowCancel, pageDlFlowOk, pageDlRid, pin: typeof dashOfferPin === "function" ? dashOfferPin : null };', ctx);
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
    const d = ctx.K.dashOfferFor(list, W.epoch.from, { reachable: true, dash: true, dashAlt: true, dashUrlq: true }, video);
    if (!d || !d.offer) return null;
    if (ctx.K.pin) ctx.K.pin(d, video); else d.v = video;
    return d;
  };
  W.count = (p) => W.calls.filter((x) => x === p).length;
  return W;
}
const tick = () => new Promise((r) => setTimeout(r, 0));
const flush = async () => { for (let i = 0; i < 5; i++) await tick(); };
// Tipp auf die erste Qualität; danach die Rückfrage „Video speichern?“ mit „Ja, speichern“ bestätigen
const yesOf = (W) => (W.titles[W.titles.length - 1] === 'Video speichern?' ? W.menus[W.menus.length - 1].find((x) => x.label === 'Ja, speichern') : null);
async function choose(W, items, change) {
  if (!items || !items[0]) return;
  await items[0].fn(); await flush();
  if (change) change(W);
  const y = yesOf(W);
  if (y) { await y.fn(); await flush(); }
}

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
  still((W) => { W.own = { state: 'ambiguous', reason: 'nicht-aktiv' }; W.foreign = { state: 'bound', reason: 'stueckfolge', proof: { ok: true } }; },
    'Fremd-MPD inzwischen gebunden, eigener Kandidat veraltet – fremde Frische ersetzt die eigene nicht', false);
  still((W) => { W.foreign = { state: 'ambiguous', reason: 'konkurrenz' }; W.own = { state: 'ambiguous', reason: 'konkurrenz' }; }, 'konkurrierende MPDs – nicht mehr frisch', false);
  still((W) => { W.video.isConnected = false; }, 'Elementersatz (Originalelement nicht mehr im Dokument) – nicht mehr frisch', false);
  still((W) => { W.video.ownerDocument = { id: 'other' }; }, 'anderes Dokument – nicht mehr frisch', false);
  still((W) => { W.epoch = { at: 5000, from: 5000, by: 'loadstart' }; }, 'Quellenwechsel (neue Medienepoche am selben Element) – nicht mehr frisch', false);
  still((W) => { W.own = Object.assign({}, W.own, { alt: 'm:1' }); }, 'Alternative der aktuellen Bindung weicht vom Angebot ab – nicht mehr frisch', false);
  still((W) => { W.own = Object.assign({}, W.own, { proof: { ok: false, reason: 'puffer' } }); }, 'Beleg am Element verloren (Netzfolge weiter gebunden) – nicht mehr frisch', false);
  still((W) => { W.own = { state: 'bound', reason: 'stueckfolge', alt: '' }; }, 'gebunden, aber ganz ohne Beleg am Element – nicht frisch', false);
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
    await choose(W, items);
    ok('B2 Knopf: Verfall bei offener Qualitätsauswahl – 1 dashplan, 0 dashstart', items.length === 1 && W.count('dashplan') === 1 && W.count('dashstart') === 0, { calls: W.calls, items: items.length });
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    W.ctx.K.pageDlFlowStart();   // neuer Ablauf (neue Frame-rid) – die alte Auswahl ist abgelöst
    await choose(W, items);
    ok('B2 Knopf: veraltete Ablaufkennung (rid) bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    await choose(W, items);
    ok('B2 Knopf: durchgehend gültig (Gegenkontrolle) – 1 dashplan, 1 dashstart', W.count('dashplan') === 1 && W.count('dashstart') === 1, W.calls);
  }

  {
    // OM2: Ablaufkontext bei offener Qualitätsauswahl abgebrochen (z. B. Blatt geschlossen) – kein dashstart
    const W = world(), d = W.offer();
    const rid = W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    W.ctx.K.pageDlFlowCancel(rid, 'test');
    await choose(W, items);
    ok('B2 Knopf: Ablauf abgebrochen bei offener Auswahl (OM2) – 1 dashplan, 0 dashstart', items.length === 1 && W.count('dashplan') === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.K.pageDlFlowStart();
    await W.ctx.K.pageDlDashPlan(d); await flush();
    const items = W.menus[0] || [];
    W.epoch = Object.assign({}, W.epoch, { gen: 2 });   // neues Medium mit identischem at/by bei offener Auswahl
    await choose(W, items);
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
    await choose(W, first);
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
    await choose(W, items);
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
    await choose(W, items);
    ok('B2 Player: Verfall bei offener Qualitätsauswahl – 1 dashplan, 0 dashstart', items.length === 1 && W.count('dashplan') === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    W.ctx.P.st.orig = { tagName: 'VIDEO', isConnected: true, ownerDocument: W.ctx.document };   // anderes Originalelement im Player
    await choose(W, items);
    ok('B2 Player: anderes Originalelement im Player bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    W.ctx.vp = { other: true };   // anderer aktiver Player
    await choose(W, items);
    ok('B2 Player: anderer aktiver Player bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    W.epoch = Object.assign({}, W.epoch, { gen: 2 });
    await choose(W, items);
    ok('B2 Player: neue Generation (identische Zeitstempel) bei offener Auswahl – 0 dashstart', items.length === 1 && W.count('dashstart') === 0, W.calls);
  }
  {
    const W = world(), d = W.offer();
    W.ctx.P.dashPlanMenu(d); await flush();
    const items = W.menus[0] || [];
    await choose(W, items);
    ok('B2 Player: durchgehend gültig (Gegenkontrolle) – 1 dashplan, 1 dashstart', W.count('dashplan') === 1 && W.count('dashstart') === 1, W.calls);
  }

  // ---------- Rückfrage vor dem Speichern und Wächter des Versands ----------
  for (const [where, open] of [['Knopf', async (W, d) => { W.ctx.K.pageDlFlowStart(); await W.ctx.K.pageDlDashPlan(d); await flush(); }], ['Player', async (W, d) => { W.ctx.P.dashPlanMenu(d); await flush(); }]]) {
    {
      const W = world(), d = W.offer();
      await open(W, d);
      await W.menus[0][0].fn(); await flush();
      const m = W.menus[1] || [], text = JSON.stringify(m);
      ok(where + ': nach der Qualitätswahl nur die Rückfrage – mit Titel, Länge, Qualität, Ton, Format – und noch 0 dashstart', W.titles[1] === 'Video speichern?' && m[0].label === 'T'
        && /Länge 10 /.test(m[0].sub) && /360p/.test(m[0].sub) && /Ton: DE/i.test(m[0].sub) && /H\.264 \+ AAC \(MP4\)/.test(m[0].sub) && W.count('dashstart') === 0, { t: W.titles, m: text, calls: W.calls });
      await m[0].fn(); await m[1].fn(); await flush();
      ok(where + ': Hinweiszeilen der Rückfrage starten nichts', W.count('dashstart') === 0, W.calls);
      const y = yesOf(W);
      await y.fn(); await flush();
      const a = W.args[W.calls.indexOf('dashstart')] || {};
      ok(where + ': erst „Ja, speichern“ startet genau einmal, mit Wächterkennung', W.count('dashstart') === 1 && /^[0-9a-f]{32}$/.test(a.guard || ''), a);
    }
    for (const [what, mut] of [['Beleg verloren', (W) => { W.own = Object.assign({}, W.own, { proof: { ok: false } }); }], ['neues Medium', (W) => { W.epoch = Object.assign({}, W.epoch, { gen: 9 }); }],
      ['zweites passendes Manifest', (W) => { W.foreign = { state: 'ambiguous', reason: 'konkurrenz' }; }]]) {
      const W = world(), d = W.offer();
      await open(W, d);
      await choose(W, W.menus[0], mut);
      ok(where + ': ' + what + ' bei offener Rückfrage – 0 dashstart trotz „Ja“', W.count('dashplan') === 1 && W.count('dashstart') === 0, W.calls);
    }
    {
      // Wächter: der Hintergrund fragt unmittelbar vor dem Absenden (hier: nach helperDl)
      const W = world(), d = W.offer();
      await open(W, d);
      const g = (W.args[0] || {}).guard, H = W.ctx.KADRI_HOOKS.dashStill;
      const now = H(g), other = H('0'.repeat(32));
      W.own = Object.assign({}, W.own, { proof: { ok: false } });
      ok(where + ': Wächter „ja“ nur für die eigene Kennung und nur solange alles gilt', now === true && other === false && H(g) === false, { now, other });
    }
  }
  {
    // Text des belegten Manifests für den Helfer (dashPlanArgs)
    const args = async (mut) => { const W = world(); W.own = Object.assign({}, W.own); const d = W.offer(); if (mut) mut(W, d); const a = W.ctx.K.dashPlanArgs(d, W.reg.bind, () => true); return a; };
    let a = await args();
    ok('Über die Abrufe belegt: Text mit „abruf“, Adresse und Abdruck unverändert', a.mpd === '<MPD/>' && a.proof === 'abruf' && a.url === 'https://cdn.example/a.mpd' && a.fp === 'f'.repeat(64) && a.played === '0' && !('alt' in a) && /^[0-9a-f]{32}$/.test(a.guard), a);
    a = await args((W) => { W.own.reason = 'bildvergleich'; });
    ok('Nach dem Bildvergleich: „bild“', a.mpd === '<MPD/>' && a.proof === 'bild', a);
    for (const [what, f] of [['anderer Abdruck', (p) => { p.dashFp = Object.assign({}, p.dashFp, { fp: 'e'.repeat(64) }); }], ['andere Adresse', (p) => { p.dashFp = Object.assign({}, p.dashFp, { url: 'https://cdn.example/x.mpd' }); }],
      ['kein Text', (p) => { p.dashText = ''; }], ['kein Abdruck', (p) => { p.dashFp = null; }]]) {
      a = await args((W) => f(W.ctx.dashInfo.get(W.OWN)));
      ok('Gelesenes Manifest gehört nicht (mehr) zum Angebot (' + what + '): kein Text', !('mpd' in a) && !('proof' in a) && a.fp === 'f'.repeat(64), a);
    }
  }
  {
    const W = world();
    W.own = { state: 'bound', reason: 'stueckfolge', alt: '' };
    ok('Ohne Beleg am Element kein Angebot – auch bei gebundener Netzfolge und „attemptable“ in der Registry', W.offer() === null);
  }

  const pass = out.filter(Boolean).length;
  console.log('ERGEBNIS: %d von %d', pass, out.length);
  process.exit(out.length && pass === out.length ? 0 : 1);
})().catch((e) => { console.error('ABBRUCH (kein Ergebnis): ' + (e && e.stack || e)); process.exit(2); });
