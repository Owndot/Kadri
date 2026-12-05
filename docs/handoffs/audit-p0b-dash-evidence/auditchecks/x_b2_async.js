'use strict';
// Audit P0-B B2 (unabhängig): eigene Gegenprobe der Frischeprüfung mit den ECHTEN Quelltexten eines Arbeitsbaums
// (src/105: dashOfferFor … dashPlayedArg, Ablaufkennung inkl. pageDlFlowCancel, pageDlDashPlan, pageDlDashGo;
//  src/180: dashPlanMenu, dashGo). Eigene Welt, eigene Stubs, eigene Fälle (nicht aus tests/dash_fresh_check.js übernommen).
// Wie beim Entwicklerprüfer muss die globale P0-A-Sperre testseitig ersetzt werden (selectDashStreams -> attemptable);
// das ist KEIN Produktbeweis. Produktpfad 0/0 wird separat im E2E (x_b1_e2e.py) gezählt.
// Zähler je Fall: dashplan/dashstart (helperDl-Aufrufe), Menüs, übernommene Aufträge.
//   node x_b2_async.js <kadri-arbeitsbaum>
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.resolve(process.argv[2]);
const res = [];
const ok = (n, v, info) => { res.push(!!v); console.log((v ? 'OK   ' : 'FAIL ') + n + (v ? '' : '  - ' + JSON.stringify(info))); };
const info = (n, v) => console.log('INFO ' + n + ': ' + JSON.stringify(v));
const cut = (s, a, b) => { const i = s.indexOf(a), j = s.indexOf(b, i + 1); if (i < 0 || j < 0) throw new Error('fehlt: ' + a); return s.slice(i, j); };
const s105 = fs.readFileSync(path.join(root, 'src/105-download-knopf.js'), 'utf8');
const s180 = fs.readFileSync(path.join(root, 'src/180-player-bedienung.js'), 'utf8');
const P105 = cut(s105, '  function dashOfferFor(', '  // Auswählbare MP4') +
  cut(s105, '  const pageDlFlow = ', '  // Folge-Auswahl bzw. Hinweis') +
  cut(s105, '  async function pageDlDashPlan(d) {', '  async function pageDlGo(');
const P180 = cut(s180, '    function dashPlanMenu(d) {', '    function hdlCancel() {');
const hasPin = /function dashOfferPin\(/.test(P105);

function mk(opts) {
  opts = opts || {};
  const doc = { name: 'doc' };
  const S = { log: [], menus: [], toasts: [], job: null, waits: [], hold: !!opts.hold };
  const MPD = 'https://cdn.t/x/a.mpd', MPD2 = 'https://cdn.t/y/b.mpd';
  const recs = { a: { id: 'a' }, b: { id: 'b' } };
  S.st = {
    url: MPD, sid: 'S1', rev: 4, bind: { player: 'P', gen: 2, rev: 4 },
    epoch: { at: 500, by: 'loadstart', from: 500 },
    dec: { a: { state: 'bound', reason: 'stueckfolge', alt: '' } }, infoA: recs.a,
    throwEpoch: false,
  };
  const el = { isConnected: true, ownerDocument: doc };
  const gate = { ok: true, video: [{ height: 720, width: 1280, bandwidth: 2000, lang: '' }], audio: [{ height: 0, width: 0, bandwidth: 96, lang: 'en' }] };
  const c = {
    console, Date, Math, Number, JSON, Promise, Object, Array, URL, String, Intl, Set, Map, isFinite, setTimeout,
    document: doc, IN_FRAME: !!opts.frame, fui: { n: opts.frame ? 'ff' : '', local: false, rid: opts.frame ? 'r1aaaaaa' : '' },
    crypto: { getRandomValues: (a) => { for (let i = 0; i < a.length; i++) a[i] = (Math.random() * 256) | 0; return a; } },
    tr: (x) => x, fmtTime: String, pageTitle: () => 'v', pageDlName: () => 'v', fuiLog: () => {}, fuiTopCancel: () => {},
    hdlSourceInfo: () => ({}), hdlDiagInfo: () => ({}), hdlDiagFailure: () => {}, hdlDiagNew: () => {}, hdlDiagCode: String,
    pageDlToastR: (m) => S.toasts.push(m), pageDlMenuR: (t, it, rid) => S.menus.push({ it, rid }), pageDlStarted: () => {},
    pageDl: { job: null }, pageDlText: () => '', pageDlActive: (j) => !!j && j.state === 'running',
    dashObserveFor: () => {},
    mediaRegistry: {
      snapshot: () => ({}),
      resolveDash: (ctx, sid, rev) => (sid === S.st.sid && rev === S.st.rev ? { ok: true, url: S.st.url, bind: Object.assign({}, S.st.bind) } : { ok: false }),
    },
    selectDashStreams: () => [{ state: 'attemptable', reason: '', sourceId: S.st.sid, revision: S.st.rev }],
    dashOfferOf: (u) => ({ url: u, fp: (u === MPD ? 'a' : 'b').repeat(64), gate, played: [0], urlq: false }),
    dashInfo: { get: (k) => (k === MPD ? S.st.infoA : k === MPD2 ? recs.b : undefined) },
    dashUrlKey: (u) => u,
    dashBindingFor: () => {
      const list = [], r = {};
      if (S.st.dec.a) { list.push({ key: MPD, p: recs.a }); r[MPD] = S.st.dec.a; }
      if (S.st.dec.b) { list.push({ key: MPD2, p: recs.b }); r[MPD2] = S.st.dec.b; }
      return { list, res: r };
    },
    dashEpochOf: () => { if (S.st.throwEpoch) throw new Error('x'); return Object.assign({}, S.st.epoch); },
    helperDl: (op, arg) => {
      S.log.push(op);
      const a = op === 'dashplan' ? (S.planAnswer ? S.planAnswer(arg) : { ok: true, value: { planId: 'p' + S.log.length, duration: 9, options: [{ id: 'o1', height: 720, width: 1280, lang: 'en', bandwidth: 2096, played: true }] } })
        : { ok: true, value: { job: { id: 'j', state: 'running' } } };
      if (op === 'dashplan' && S.hold) return new Promise((r) => S.waits.push(() => r(a)));
      return Promise.resolve(a);
    },
    toast: (m) => S.toasts.push(m), openMenu: (t, it) => S.menus.push({ it }),
    hdlActive: (j) => !!j && j.state === 'running', hdlSet: (j) => { S.job = j; }, hdlText: () => '',
  };
  c.globalThis = c;
  vm.createContext(c);
  vm.runInContext(P105 + '\nglobalThis.A = { dashOfferFor, dashOfferStill, pageDlDashPlan, pageDlDashGo, pageDlFlowStart, pageDlFlowCancel, pageDlFlow, pageDlRid,' +
    ' pin: typeof dashOfferPin === "function" ? dashOfferPin : null };', c);
  vm.runInContext('globalThis.PL = (function () { const st = { hdl: { busy: false, ok: true }, orig: null }; globalThis.vp = st;\n' + P180 +
    '\nreturn { st, dashPlanMenu, dashGo }; })();', c);
  c.PL.st.orig = el;
  S.c = c; S.el = el; S.MPD = MPD; S.MPD2 = MPD2; S.recs = recs;
  S.offer = () => {
    const d = c.A.dashOfferFor([{ state: 'attemptable', reason: '', sourceId: S.st.sid, revision: S.st.rev, ctx: {} }], S.st.epoch.from, { reachable: true, dash: true, dashAlt: true, dashUrlq: true });
    if (c.A.pin) c.A.pin(d, el); else d.v = el;
    return d;
  };
  S.bind = () => Object.assign({}, S.st.bind);
  S.n = (op) => S.log.filter((x) => x === op).length;
  S.release = async () => { const w = S.waits.splice(0); w.forEach((f) => f()); await flush(); };
  return S;
}
const flush = async () => { for (let i = 0; i < 8; i++) await new Promise((r) => setTimeout(r, 0)); };
const tap = async (S, k) => { const m = S.menus[k === undefined ? S.menus.length - 1 : k]; if (m && m.it[0]) { await m.it[0].fn(); await flush(); } return !!(m && m.it[0]); };

(async () => {
  console.log('INFO dashOfferPin vorhanden: ' + hasPin);
  // ---- Komparator direkt ----
  {
    const S = mk(), d = S.offer(), b = S.bind();
    ok('K1 Gegenkontrolle: frisch -> true', S.c.A.dashOfferStill(d, b, () => true) === true);
    S.st.url = 'https://cdn.t/x/a.mpd?v=2';   // Registry-Eintrag gleicher Revision zeigt jetzt auf eine andere Adresse
    ok('K2 gleiche Quelle/Revision, andere Manifestadresse -> false', S.c.A.dashOfferStill(d, b, () => true) === false);
  }
  {
    const S = mk(), d = S.offer(), b = S.bind();
    S.st.infoA = { id: 'a-neu' };   // MPD neu eingelesen: alter Registry-/Info-Eintrag ersetzt, Bindungsliste kennt nur den alten
    ok('K3 veralteter Info-Eintrag (eigener Kandidat ersetzt) -> false', S.c.A.dashOfferStill(d, b, () => true) === false);
  }
  {
    const S = mk(), d = S.offer(), b = S.bind();
    S.st.dec.b = { state: 'bound', reason: 'stueckfolge' };
    ok('K4 eigener gebunden UND Fremd-MPD gebunden -> false', S.c.A.dashOfferStill(d, b, () => true) === false);
    S.st.dec.b = { state: 'ambiguous', reason: 'zu-wenig-folge' };
    info('K4b eigener gebunden, Fremd-MPD ungebunden (zu-wenig-folge) – Ergebnis', S.c.A.dashOfferStill(d, b, () => true));
  }
  {
    const S = mk(), d = S.offer(), b = S.bind();
    S.st.epoch = { at: 500, by: 'emptied', from: 500 };
    ok('K5 gleiche Epochenzeit, anderer Auslöser (at gleich, by anders) -> false', S.c.A.dashOfferStill(d, b, () => true) === false);
    S.st.epoch = { at: 500, by: 'loadstart', from: 500 };
    info('K5b neue Medienepoche mit IDENTISCHEM at/by (z. B. Uhrensprung, B3-Fall 7) – Ergebnis (true = blind)', S.c.A.dashOfferStill(d, b, () => true));
  }
  {
    const S = mk(); S.st.throwEpoch = true; const d = S.offer(); S.st.throwEpoch = false;
    ok('K6 Epoche beim Anheften nicht lesbar (NaN) -> nie frisch', S.c.A.dashOfferStill(d, S.bind(), () => true) === false, { epoch: d.epoch });
  }
  {
    const S = mk(), d = S.offer(), b = S.bind();
    ok('K7 scopeOk wirft -> false', S.c.A.dashOfferStill(d, b, () => { throw new Error('x'); }) === false);
    ok('K8 scopeOk false -> false', S.c.A.dashOfferStill(d, b, () => false) === false);
    // Robustheit: fehlender oder nicht-funktionaler scopeOk wird übergangen (fail-open); kein heutiger Aufrufer tut das
    info('K9 scopeOk fehlt (undefined) – Ergebnis (true = fail-open)', S.c.A.dashOfferStill(d, b));
    info('K9b scopeOk = false (kein Funktionswert) – Ergebnis (true = fail-open)', S.c.A.dashOfferStill(d, b, false));
  }
  {
    const S = mk(), d = S.offer();
    d.offer.alt = 'm:1';
    ok('K10 Angebot mit Alternative, Entscheidung ohne -> false', S.c.A.dashOfferStill(d, S.bind(), () => true) === false);
  }
  // ---- Webseitenknopf: Ablauf/Abbruch/konkurrierende Antworten ----
  {
    const S = mk({ hold: true }), d = S.offer();
    const rid = S.c.A.pageDlFlowStart();
    const pr = S.c.A.pageDlDashPlan(d); await flush();
    S.c.A.pageDlFlowCancel(rid, 'test');   // Warteblatt geschlossen während der Planantwort
    await S.release(); await pr;
    ok('W1 Ablauf abgebrochen während Planantwort -> 1/0, kein Menü', S.n('dashplan') === 1 && S.n('dashstart') === 0 && S.menus.length === 0, { log: S.log, m: S.menus.length });
  }
  {
    const S = mk(), d = S.offer();
    const rid = S.c.A.pageDlFlowStart();
    await S.c.A.pageDlDashPlan(d); await flush();
    S.c.A.pageDlFlowCancel(rid, 'test');
    await tap(S);
    ok('W2 Ablauf abgebrochen bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    // zwei Abläufe, Antworten in umgekehrter Reihenfolge: nur der aktuelle Ablauf darf ein Menü und einen Start erzeugen
    const S = mk({ hold: true }), d1 = S.offer(), d2 = S.offer();
    S.c.A.pageDlFlowStart(); const p1 = S.c.A.pageDlDashPlan(d1); await flush();
    S.c.A.pageDlFlowStart(); const p2 = S.c.A.pageDlDashPlan(d2); await flush();
    const w = S.waits.splice(0); w[1](); await flush(); w[0](); await flush(); await p1; await p2;
    const menus = S.menus.length;
    await tap(S, 0);
    ok('W3 konkurrierende Planantworten (neuere zuerst) -> 2 Pläne, genau 1 Menü, Tipp darauf 1 Start', S.n('dashplan') === 2 && menus === 1 && S.n('dashstart') === 1, { log: S.log, menus });
  }
  {
    const S = mk({ hold: true }), d1 = S.offer(), d2 = S.offer();
    S.c.A.pageDlFlowStart(); const p1 = S.c.A.pageDlDashPlan(d1); await flush();
    const w1 = S.waits.splice(0); w1[0](); await p1; await flush();        // Menü des ersten Ablaufs offen
    S.c.A.pageDlFlowStart();                                              // zweiter Tipp startet neuen Ablauf
    const before = S.n('dashstart'); await tap(S, 0);
    ok('W4 Menü eines abgelösten Ablaufs (neuer Ablauf gestartet) -> 0 Start', S.n('dashstart') === before && before === 0, S.log);
  }
  {
    const S = mk(), d = S.offer();
    S.c.A.pageDlFlowStart();
    await S.c.A.pageDlDashGo(d.offer.url, 'p', { id: 'o1' }, d.x, d, S.bind(), undefined); await flush();
    ok('W5 pageDlDashGo ohne Plan-Ablaufkennung -> 0 Start', S.n('dashstart') === 0, S.log);
  }
  {
    const S = mk({ hold: true }), d = S.offer();
    S.planAnswer = () => ({ ok: true, value: { planId: 'p', options: [], job: { id: 'old', state: 'running' } } });
    S.c.A.pageDlFlowStart(); const pr = S.c.A.pageDlDashPlan(d); await flush();
    S.st.dec.b = { state: 'ambiguous', reason: 'konkurrenz' }; S.st.dec.a = { state: 'ambiguous', reason: 'konkurrenz' };
    await S.release(); await pr;
    ok('W6 „läuft schon“ nach Konkurrenz während Planantwort -> nicht übernommen', S.c.pageDl.job === null, S.c.pageDl.job);
  }
  {
    const S = mk({ hold: true }), d = S.offer();
    S.planAnswer = () => ({ ok: true, value: { planId: 'p', options: [], job: { id: 'old', state: 'running' } } });
    S.c.A.pageDlFlowStart(); const pr = S.c.A.pageDlDashPlan(d); await flush();
    await S.release(); await pr;
    ok('W7 Gegenkontrolle „läuft schon“ bei gültigem Kandidaten -> übernommen', S.c.pageDl.job && S.c.pageDl.job.id === 'old', S.c.pageDl.job);
  }
  {
    const S = mk(), d = S.offer();
    S.c.A.pageDlFlowStart();
    await S.c.A.pageDlDashPlan(d); await flush();
    S.el.isConnected = false;   // Element ersetzt, bevor getippt wird
    await tap(S);
    ok('W8 Elementersatz bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mk(), d = S.offer();
    S.c.A.pageDlFlowStart();
    await S.c.A.pageDlDashPlan(d); await flush();
    S.st.bind = { player: 'P', gen: 3, rev: 4 };
    await tap(S);
    ok('W9 Bindung (gen) geändert bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mk(), d = S.offer();
    S.c.A.pageDlFlowStart();
    await S.c.A.pageDlDashPlan(d); await flush(); await tap(S);
    ok('W10 Gegenkontrolle Webseitenknopf -> 1/1', S.n('dashplan') === 1 && S.n('dashstart') === 1, S.log);
  }
  // ---- eingebettetes Fenster (Relais) ----
  {
    const S = mk({ frame: true }), d = S.offer();
    await S.c.A.pageDlDashPlan(d); await flush();
    const n = S.menus.length;
    S.c.fui.rid = 'r2bbbbbb';   // das Hauptfenster hat einen neuen Ablauf begonnen
    await tap(S);
    ok('F1 Relais: neue Ablaufkennung vom Hauptfenster bei offener Auswahl -> 1/0', n === 1 && S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mk({ frame: true }), d = S.offer();
    await S.c.A.pageDlDashPlan(d); await flush(); await tap(S);
    ok('F2 Relais Gegenkontrolle (gleiche Kennung) -> 1/1', S.n('dashplan') === 1 && S.n('dashstart') === 1, S.log);
    info('F3 Relais: Abbruch im Eingebetteten lokal nicht sichtbar (pageDlFlowOk immer true) – Hauptfenster entscheidet', true);
  }
  // ---- Player ----
  {
    const S = mk(), d = S.offer();
    S.c.PL.dashPlanMenu(d); await flush();
    S.c.PL.dashPlanMenu(d); await flush();   // zweiter Tipp
    const n = S.menus.length;
    S.st.epoch = { at: 900, by: 'loadstart', from: 900 };
    await tap(S, 0); await tap(S, n - 1);
    ok('P1 zwei Planmenüs, dann Medienwechsel, beide Menüs angetippt -> 0 Start', S.n('dashstart') === 0, { log: S.log, n });
  }
  {
    const S = mk({ hold: true }), d = S.offer();
    S.c.PL.dashPlanMenu(d); await flush();
    S.c.PL.dashPlanMenu(d); await flush();   // während busy: muss ignoriert werden
    ok('P2 zweiter Plan während laufendem Plan ignoriert (busy) -> 1 dashplan', S.n('dashplan') === 1, S.log);
    S.c.vp = { other: 1 }; await S.release();
    ok('P3 Player geschlossen/gewechselt während Planantwort -> kein Menü', S.menus.length === 0, S.menus.length);
  }
  {
    const S = mk(), d = S.offer();
    S.c.PL.dashPlanMenu(d); await flush();
    S.st.dec.a = { state: 'bound', reason: 'stueckfolge', alt: 'm:1' };
    await tap(S);
    ok('P4 Alternative der Bindung wechselt bei offener Auswahl -> 0 Start', S.n('dashstart') === 0, S.log);
  }
  {
    const S = mk(), d = S.offer();
    S.c.PL.dashPlanMenu(d); await flush(); await tap(S);
    ok('P5 Gegenkontrolle Player -> 1/1', S.n('dashplan') === 1 && S.n('dashstart') === 1, S.log);
  }
  const p = res.filter(Boolean).length;
  console.log('ERGEBNIS: %d von %d', p, res.length);
  process.exit(p === res.length ? 0 : 1);
})().catch((e) => { console.error('ABBRUCH ' + (e && e.stack)); process.exit(2); });
