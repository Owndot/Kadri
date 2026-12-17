// H2 P2-1 – Medienabruf-Eingrenzung im Hintergrund (chrome/background.js, Abschnitt „2b.“) als Komponente.
// Der Abschnitt läuft unverändert in einer VM mit einer nachgebildeten declarativeNetRequest-Sitzungsregelmenge (jede
// Änderung ist ein atomarer Schritt wie im Browser; doppelte Kennungen werden wie dort abgelehnt) und nachgebildeten Ports.
// Nach JEDEM Schritt wird festgehalten, ob der Tab eine Sperrregel hat: Eine Übernahme nach einem Neustart des
// Hintergrunds darf keinen Zwischenzustand ohne Sperre erzeugen. Ein Neustart = neue VM über derselben Regelmenge
// (Sitzungsregeln überleben den Service Worker, Ports nicht). Positivkontrollen stehen neben den Negativfällen.
// Aufruf: node tests/h2_scope_bg_check.js [Pfad zu background.js]
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const { check, summary } = require('./channel/lib.js');

const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'background.js');
const src = fs.readFileSync(file, 'utf8');
const a = src.indexOf('// ---------- 2b. Medienabruf-Eingrenzung'), b = src.indexOf('// ---------- 3. Nachladen bei Bedarf');
if (a < 0 || b < a) throw new Error('Abschnitt 2b nicht gefunden');
const SECTION = src.slice(a, b);
const ca = src.indexOf('const canonical = '), cb = src.indexOf('let stripChain');
const CANON = src.slice(ca, cb);

// gemeinsame Sitzungsregelmenge (überlebt den Neustart des Hintergrunds)
function makeDnr() {
  const rules = new Map();
  const log = [];   // Zustand nach jedem Schritt: Tabs mit Sperrregel
  const fault = { update: false };
  const blockedTabs = () => new Set(Array.from(rules.values()).filter((r) => r.action.type === 'block').map((r) => r.condition.tabIds[0]));
  const dnr = {
    getSessionRules: async () => Array.from(rules.values()).map((r) => structuredClone(r)),
    updateSessionRules: async (o) => {
      await new Promise((r) => setTimeout(r, 2));
      if (fault.update) throw new Error('update');
      const next = new Map(rules);
      (o.removeRuleIds || []).forEach((id) => next.delete(id));
      for (const r of o.addRules || []) { if (next.has(r.id)) throw new Error('doppelte Kennung ' + r.id); next.set(r.id, structuredClone(r)); }
      rules.clear(); next.forEach((v, k) => rules.set(k, v));
      log.push(blockedTabs());
    },
  };
  return { dnr, rules, log, fault, blockedTabs };
}
// ein Hintergrund (eine VM) über der gegebenen Regelmenge
function makeBg(D) {
  const timers = [];
  let onConnect = null;
  let listener = null;   // (frühere Fassung mit eigenem onConnect-Listener: für die Gegenprobe ebenfalls ladbar)
  const api = { runtime: { id: 'kadri', onConnect: { addListener: (f) => { listener = f; } } }, declarativeNetRequest: D.dnr };
  const ctx = vm.createContext({ api, URL, Promise, Array, Set, Map, Object, JSON, Error,
    setTimeout: (f, ms) => { timers.push({ f, ms }); return timers.length; }, noHash: (u) => String(u).split('#')[0],
    esc: (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') });
  vm.runInContext(CANON + SECTION + "\n;globalThis.__p = typeof scopePort === 'function' ? scopePort : null;", ctx);
  onConnect = ctx.__p || listener;
  // Port nachbilden
  const connect = (tab, opts = {}) => {
    const L = { msg: null, disc: [] }, out = [];
    let closed = false;
    const port = {
      name: 'kadri-scope',
      sender: opts.sender || { id: 'kadri', tab: { id: tab } },
      postMessage: (m) => { if (!closed) out.push(m); },
      disconnect: () => { closed = true; },
      onMessage: { addListener: (f) => { L.msg = f; } },
      onDisconnect: { addListener: (f) => { L.disc.push(f); } },
    };
    onConnect(port);
    return {
      out, get closed() { return closed; },
      send: async (m) => { if (L.msg) await L.msg(m); await new Promise((r) => setTimeout(r, 20)); return out[out.length - 1]; },
      drop: async () => { closed = true; L.disc.forEach((f) => f()); await new Promise((r) => setTimeout(r, 30)); },
    };
  };
  const runTimers = async (minMs) => { for (const t of timers.splice(0)) if (t.ms >= minMs) t.f(); await new Promise((r) => setTimeout(r, 30)); };
  return { connect, timers, runTimers };
}
const U = (n) => 'http://cdn.kadri-a.test/v/' + n + '.mp4';
const ofTab = (D, tab) => Array.from(D.rules.values()).filter((r) => r.condition.tabIds[0] === tab);
const shape = (D, tab) => ofTab(D, tab).map((r) => r.action.type + (r.condition.regexFilter ? ':' + r.condition.regexFilter : '')).sort();

(async () => {
  // 1 Setzen: genau 1 Sperre + genau EINE Freigabe (H2-Korrektur), exakt, nur Medien, nur dieser Tab
  let D = makeDnr(), bg = makeBg(D);
  let p = bg.connect(7);
  const r2 = await bg.connect(7).send({ t: 'set', q: 1, urls: [U(1), U(2)] });
  check('H2-Korrektur: zwei Adressen in einem set – fail, keine Regel (je Port genau eine Adresse)', r2 && r2.t === 'fail' && ofTab(D, 7).length === 0, shape(D, 7));
  let r = await p.send({ t: 'set', q: 1, urls: [U(1)] });
  const rs = ofTab(D, 7);
  check('Positivkontrolle: set bestätigt (ok) – 1 Sperre, 1 exakte Freigabe, nur Medien, nur Tab 7',
    r && r.t === 'ok' && rs.length === 2 && rs.filter((x) => x.action.type === 'block').length === 1 &&
    rs.every((x) => x.condition.resourceTypes.join() === 'media' && x.condition.tabIds.join() === '7') &&
    rs.filter((x) => x.action.type === 'allow').every((x) => /^\^.*\$$/.test(x.condition.regexFilter) && x.condition.isUrlFilterCaseSensitive === true && x.priority > 2), shape(D, 7));
  // 2 Port endet → Regeln weg
  await p.drop();
  check('Port getrennt: Regeln des Ports entfernt', ofTab(D, 7).length === 0, shape(D, 7));

  // 3 Ungültige Adressen → fail, keine Regeln (der Port bleibt: der Player entlädt zuerst und schließt dann selbst)
  p = bg.connect(8);
  r = await p.send({ t: 'set', q: 1, urls: ['http://u:p@cdn.kadri-a.test/x.mp4'] });
  const r5 = await bg.connect(8).send({ t: 'set', q: 1, urls: [U(1), U(2), U(3), U(4), U(5)] });
  const rh = await bg.connect(8).send({ t: 'set', q: 1, urls: ['HTTP://CDN.Kadri-a.test/v/1.mp4'] });
  const r0 = await bg.connect(8).send({ t: 'set', q: 1, urls: [] });
  check('Zugangsdaten, mehrere Adressen, nicht kanonisch, leer: fail, keine Regel, Port nicht vom Hintergrund getrennt',
    r.t === 'fail' && !p.closed && r5.t === 'fail' && rh.t === 'fail' && r0.t === 'fail' && ofTab(D, 8).length === 0, JSON.stringify([r, r5, rh, r0, p.closed]));

  // 4 Absender: fremde Erweiterung bzw. ohne Tab → sofort getrennt, keine Regel
  const pf = bg.connect(9, { sender: { id: 'fremd', tab: { id: 9 } } });
  const pn = bg.connect(9, { sender: { id: 'kadri' } });
  check('Absender nicht Kadri bzw. ohne Tab: Port sofort getrennt, keine Regel', pf.closed && pn.closed && ofTab(D, 9).length === 0);

  // 5 Neustart des Hintergrunds während der Wiedergabe; Übernahme durch den neu verbundenen Player
  D = makeDnr(); bg = makeBg(D);
  p = bg.connect(5);
  await p.send({ t: 'set', q: 1, urls: [U(1)] });
  const before = shape(D, 5), idsBefore = ofTab(D, 5).map((x) => x.id);
  const bg2 = makeBg(D);   // neuer Service Worker, alte Ports tot, Sitzungsregeln bestehen
  check('Neustart: Sitzungsregeln des Tabs bestehen weiter (Eingrenzung wirkt ohne Port fort)', shape(D, 5).join() === before.join(), shape(D, 5));
  D.log.length = 0;
  const p2 = bg2.connect(5);
  r = await p2.send({ t: 'set', q: 1, urls: [U(1)], resume: true });
  check('Übernahme: set bestätigt, genau 1 Sperre + 1 Freigabe, neue Kennungen (verwaiste ersetzt)', r.t === 'ok' && shape(D, 5).join() === before.join() &&
    ofTab(D, 5).every((x) => !idsBefore.includes(x.id)), { shape: shape(D, 5), idsBefore, ids: ofTab(D, 5).map((x) => x.id) });
  check('Übernahme in EINEM Schritt: kein Zwischenzustand ohne Sperre für den Tab', D.log.length === 1 && D.log.every((s) => s.has(5)), D.log.map((s) => Array.from(s)));
  await bg2.runTimers(15000);
  check('Frist nach dem Start: übernommene Regeln bleiben', shape(D, 5).join() === before.join(), shape(D, 5));
  await p2.drop();
  check('danach Port getrennt: alles entfernt', ofTab(D, 5).length === 0, shape(D, 5));

  // 6 Neustart ohne Übernahme: bis zur Frist gesperrt (fail closed), danach bereinigt
  D = makeDnr(); bg = makeBg(D);
  p = bg.connect(6);
  await p.send({ t: 'set', q: 1, urls: [U(1)] });
  const bg3 = makeBg(D);
  const pOther = bg3.connect(4);   // ein anderer Tab setzt neu: berührt die verwaisten Regeln von Tab 6 nicht
  await pOther.send({ t: 'set', q: 1, urls: [U(9)] });
  const still = shape(D, 6).length;
  await bg3.runTimers(15000);
  check('ohne Übernahme: verwaiste Regeln bis zur Frist bestehend (kein anderer Tab entfernt sie), danach entfernt; lebende Regeln anderer Tabs bleiben',
    still === 2 && ofTab(D, 6).length === 0 && shape(D, 4).length === 2, { still, after: shape(D, 6), other: shape(D, 4) });
  check('Frist-Timer ist SCOPE_GRACE_MS = 15 s (keine sofortige Bereinigung beim Start)', bg3.timers.length === 0 && /SCOPE_GRACE_MS = 15000/.test(SECTION));

  // 7 Kennungen: belegte Kennungen (verwaiste Regeln anderer Tabs) werden nie doppelt vergeben
  D = makeDnr(); bg = makeBg(D);
  const pa = bg.connect(1); await pa.send({ t: 'set', q: 1, urls: [U(1)] });
  const bg4 = makeBg(D);   // neuer Hintergrund beginnt wieder bei der ersten Kennung
  const pb = bg4.connect(2);
  r = await pb.send({ t: 'set', q: 1, urls: [U(2)] });
  check('neuer Hintergrund: belegte Kennungen verwaister Regeln übersprungen (kein Fehler „doppelte Kennung“)', r.t === 'ok' && shape(D, 1).length === 2 && shape(D, 2).length === 2,
    { r, t1: shape(D, 1), t2: shape(D, 2) });

  // 8 Wechsel innerhalb eines Ports (andere Quelle bzw. Vorschau übernimmt): ein Schritt, Sperre durchgehend, nie zwei Adressen
  D = makeDnr(); bg = makeBg(D);
  p = bg.connect(3);
  await p.send({ t: 'set', q: 1, urls: [U(1)] });
  D.log.length = 0;
  r = await p.send({ t: 'set', q: 2, urls: [U(2)] });
  check('Wechsel: ok, alte Freigabe in EINEM Schritt ersetzt, Sperre durchgehend, danach genau U2',
    r.t === 'ok' && D.log.length === 1 && D.log[0].has(3) && shape(D, 3).join() === ['allow:^' + U(2).replace(/[.]/g, '\\.') + '$', 'block'].join(), shape(D, 3));

  // 9 Regelfehler → fail; bisherige Regeln (Sperre + alte Freigabe) bleiben unverändert, Port nicht getrennt; erst das
  //   Schließen durch den Player entfernt sie (H2-Korrektur: nie Regeln weg, bevor der Player entladen hat)
  D = makeDnr(); bg = makeBg(D);
  p = bg.connect(11);
  await p.send({ t: 'set', q: 1, urls: [U(1)] });
  const keep = shape(D, 11).join();
  D.fault.update = true;
  r = await p.send({ t: 'set', q: 2, urls: [U(2)] });
  D.fault.update = false;
  await new Promise((res) => setTimeout(res, 30));
  const kept = shape(D, 11).join();
  await p.drop();
  check('Regelfehler: fail, Regeln unverändert (Sperre bleibt), Port offen; nach dem Schließen keine Regeln',
    r.t === 'fail' && kept === keep && !!keep && ofTab(D, 11).length === 0, { r, keep, kept });

  // 11 H2-Korrektur: eine Adresse je Tab über alle Ports (keine Vereinigung von Freigaben zweier Player desselben Tabs)
  D = makeDnr(); bg = makeBg(D);
  const t1 = bg.connect(20), t2 = bg.connect(20);
  const a1 = await t1.send({ t: 'set', q: 1, urls: [U(1)] });
  const a2 = await t2.send({ t: 'set', q: 1, urls: [U(2)] });
  const allowsOf = (tab) => ofTab(D, tab).filter((x) => x.action.type === 'allow').map((x) => x.condition.regexFilter);
  const oneAfterRefusal = Array.from(new Set(allowsOf(20)));
  const a3 = await t2.send({ t: 'set', q: 2, urls: [U(1)] });
  const a4 = await t1.send({ t: 'set', q: 2, urls: [U(3)] });   // Wechsel, während ein anderer Port des Tabs U1 hält
  const other = await bg.connect(21).send({ t: 'set', q: 1, urls: [U(2)] });
  check('zweiter Port desselben Tabs mit anderer Adresse: fail, Tab behält genau eine Adresse; dieselbe Adresse: ok; Wechsel gegen einen anderen Halter: fail; anderer Tab unabhängig',
    a1.t === 'ok' && a2.t === 'fail' && oneAfterRefusal.length === 1 && a3.t === 'ok' && a4.t === 'fail' && Array.from(new Set(allowsOf(20))).length === 1 && other.t === 'ok',
    { a1: a1.t, a2: a2.t, a3: a3.t, a4: a4.t, other: other.t, allows: allowsOf(20) });
  await t1.drop();
  const t3 = bg.connect(20);
  const b1 = await t3.send({ t: 'set', q: 1, urls: [U(4)] });
  await t2.drop();
  const b2 = await t3.send({ t: 'set', q: 2, urls: [U(4)] });
  const b3 = await t3.send({ t: 'set', q: 3, urls: [U(5)] });
  check('nach Ende des Halters ist die Adresse des Tabs wieder frei (ein Halter bleibt maßgeblich, solange er lebt)',
    b1.t === 'fail' && b2.t === 'ok' && b3.t === 'ok' && Array.from(new Set(allowsOf(20))).length === 1, { b1: b1.t, b2: b2.t, b3: b3.t, allows: allowsOf(20) })

  // 10 Gegenkontrolle Prüfer: ohne Übernahme-Ersatz entstünden doppelte Sperren (zwei Sätze für Tab 5)
  D = makeDnr(); bg = makeBg(D);
  p = bg.connect(5); await p.send({ t: 'set', q: 1, urls: [U(1)] });
  const bg5 = makeBg(D);
  await bg5.connect(5).send({ t: 'set', q: 1, urls: [U(1)], resume: true });
  check('Übernahme lässt keine zweite Regelmenge desselben Tabs zurück', ofTab(D, 5).length === 2, shape(D, 5));

  summary('h2_scope_bg');
})().catch((e) => { console.error('ABBRUCH', e); process.exitCode = 1; });
