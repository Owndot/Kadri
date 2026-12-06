'use strict';
// Re-Audit P0-B (NO-GO-Korrekturen) B2 – harte Ports der früher nur protokollierten Messwerte (K5b, K9, K9b) und eigene
// asynchrone Gegenproben zur Generation/Frische. Nutzt die unveränderte Welt mk() aus x_b2_async.js (82ffe8c, echte
// Abschnitte aus src/105 und src/180 des Arbeitsbaums); die Epoche der Welt trägt hier zusätzlich gen/safe wie dashEpochOf
// am Endstand. Die P0-A-Sperre ist (wie in x_b2_async.js) testseitig ersetzt – kein Produktbeweis.
//   node y_b2_fresh.js <kadri-arbeitsbaum> <pfad zu x_b2_async.js>
const fs = require('fs'), path = require('path');
const root = path.resolve(process.argv[2]);
const xsrc = fs.readFileSync(path.resolve(process.argv[3]), 'utf8');
const head = xsrc.slice(0, xsrc.indexOf('(async () => {'));
const mod = { exports: {} };
// mk, flush, tap aus dem unveränderten Auditprüfer; process.argv[2] = Arbeitsbaum wie dort
new Function('require', 'process', 'module', head + '\nmodule.exports = { mk, flush, tap, res, hasPin };')(require, { argv: [0, 0, root] }, mod);
const { mk, flush, tap } = mod.exports;
const res = [];
const ok = (n, v, info) => { res.push(!!v); console.log((v ? 'OK   ' : 'FAIL ') + n + (v ? '' : '  - ' + JSON.stringify(info))); };
const info = (n, v) => console.log('INFO ' + n + ': ' + JSON.stringify(v));
const E0 = () => ({ at: 500, by: 'loadstart', from: 500, gen: 7, safe: true });
const mkg = (o) => { const S = mk(o); S.st.epoch = E0(); return S; };

(async () => {
  // ---- Komparator: harte Ports ----
  {
    const S = mkg(), d = S.offer(), b = S.bind();
    ok('G0 Gegenkontrolle: Epoche mit gen/safe, frisch -> true', S.c.A.dashOfferStill(d, b, () => true) === true, d.epochGen);
    S.st.epoch = Object.assign(E0(), { gen: 8 });
    ok('K5b-hart neue Generation bei IDENTISCHEM at/by -> false', S.c.A.dashOfferStill(d, b, () => true) === false);
    S.st.epoch = Object.assign(E0(), { safe: false });
    ok('G1 gleiche Generation, Epoche unsicher (synthetisches Ereignis/Achsenbruch) -> false', S.c.A.dashOfferStill(d, b, () => true) === false);
    S.st.epoch = E0();
    const vals = [['undefined', undefined], ['false', false], ['null', null], ['Objekt', {}]];
    vals.forEach(([n, v]) => ok('K9-hart scopeOk = ' + n + ' (kein Funktionswert) -> false', S.c.A.dashOfferStill(d, b, v) === false));
    const fns = [['liefert 1', () => 1], ['liefert "true"', () => 'true'], ['liefert {}', () => ({})], ['liefert undefined', () => undefined], ['wirft', () => { throw new Error('x'); }], ['liefert false', () => false]];
    fns.forEach(([n, f]) => ok('K9b-hart scopeOk ' + n + ' -> false', S.c.A.dashOfferStill(d, b, f) === false));
    ok('G2 Gegenkontrolle danach: scopeOk liefert true -> true', S.c.A.dashOfferStill(d, b, () => true) === true);
  }
  // ---- fehlende Felder (nur künstliche Objekte: dashEpochOf liefert am Endstand immer gen und safe) ----
  {
    const S = mk(), d = S.offer(), b = S.bind();   // Epoche OHNE gen/safe (Welt aus 82ffe8c)
    const r1 = S.c.A.dashOfferStill(d, b, () => true);
    info('G3 künstliche Epoche ohne gen und ohne safe an Angebot und Prüfung (undefined === undefined) – Ergebnis', r1);
    const S2 = mkg(), d2 = S2.offer(), b2 = S2.bind();
    S2.st.epoch = { at: 500, by: 'loadstart', from: 500, gen: 7 };   // safe fehlt
    info('G4 künstliche Epoche ohne safe-Feld – Ergebnis', S2.c.A.dashOfferStill(d2, b2, () => true));
    const S3 = mkg(), d3 = S3.offer(), b3 = S3.bind();
    d3.epochGen = undefined;
    ok('G5 Angebot ohne angeheftete Generation (epochGen fehlt), Epoche mit gen -> false', S3.c.A.dashOfferStill(d3, b3, () => true) === false);
    const S4 = mkg(); S4.st.throwEpoch = true; const d4 = S4.offer(); S4.st.throwEpoch = false;
    ok('G6 dashEpochOf warf beim Anheften (epochGen NaN) -> nie frisch', S4.c.A.dashOfferStill(d4, S4.bind(), () => true) === false, { gen: d4.epochGen });
  }
  // ---- Abläufe Webseitenknopf ----
  {
    const S = mkg(), d = S.offer();
    S.c.A.pageDlFlowStart(); await S.c.A.pageDlDashPlan(d); await flush();
    S.st.epoch = Object.assign(E0(), { gen: 8 });   // neue Epoche bei gleichem Zeitstempel, Auswahl offen
    await tap(S);
    ok('A1 neue Generation (gleiches at/by) bei offener Auswahl -> 1 dashplan, 0 dashstart', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mkg({ hold: true }), d = S.offer();
    S.c.A.pageDlFlowStart(); const pr = S.c.A.pageDlDashPlan(d); await flush();
    S.st.epoch = Object.assign(E0(), { gen: 8 });   // während der Planantwort
    await S.release(); await pr;
    ok('A2 neue Generation während der Planantwort -> 1/0, keine Auswahl', S.n('dashplan') === 1 && S.n('dashstart') === 0 && S.menus.length === 0, { log: S.log, m: S.menus.length });
  }
  {
    const S = mkg({ hold: true }), d = S.offer();
    S.planAnswer = () => ({ ok: true, value: { planId: 'p', options: [], job: { id: 'old', state: 'running' } } });
    S.c.A.pageDlFlowStart(); const pr = S.c.A.pageDlDashPlan(d); await flush();
    S.st.epoch = Object.assign(E0(), { gen: 8 });
    await S.release(); await pr;
    ok('A3 „läuft schon“ nach Generationswechsel während der Planantwort -> nicht übernommen', S.c.pageDl.job === null, S.c.pageDl.job);
  }
  {
    const S = mkg(), d = S.offer();
    const rid = S.c.A.pageDlFlowStart(); await S.c.A.pageDlDashPlan(d); await flush();
    S.c.A.pageDlFlowCancel(rid, 'test');
    await tap(S);
    ok('A4 (OM2) Ablauf abgebrochen bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mkg(), d = S.offer();
    S.c.A.pageDlFlowStart(); await S.c.A.pageDlDashPlan(d); await flush();
    S.st.rev = 5;   // Registry-Revision veraltet
    await tap(S);
    ok('A5 Registry-Revision geändert bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mkg(), d = S.offer();
    S.c.A.pageDlFlowStart(); await S.c.A.pageDlDashPlan(d); await flush();
    S.st.dec.a = { state: 'bound', reason: 'stueckfolge', alt: 'm:1' };   // andere Alternative
    await tap(S);
    ok('A6 Alternative geändert bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mkg(), d = S.offer();
    S.c.A.pageDlFlowStart(); await S.c.A.pageDlDashPlan(d); await flush();
    S.st.dec.a = { state: 'ambiguous', reason: 'nicht-aktiv' }; S.st.dec.b = { state: 'bound', reason: 'stueckfolge' };   // Fremdkandidat frisch
    await tap(S);
    ok('A7 eigener Kandidat veraltet, Fremdkandidat mit frischer Folge -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mkg(), d = S.offer();
    S.c.A.pageDlFlowStart(); await S.c.A.pageDlDashPlan(d); await flush(); await tap(S);
    ok('A8 Positivkontrolle (isoliert, testseitig gültige Anfangsentscheidung) -> 1/1', S.n('dashplan') === 1 && S.n('dashstart') === 1, S.log);
  }
  {
    const S = mkg(), d = S.offer();
    S.st.epoch = Object.assign(E0(), { gen: 8 });   // vor dem Plan
    S.c.A.pageDlFlowStart(); await S.c.A.pageDlDashPlan(d); await flush();
    ok('A9 neue Generation vor dem Plan -> 0/0', S.n('dashplan') === 0 && S.n('dashstart') === 0, S.log);
  }
  // ---- Relais (eingebettetes Fenster) ----
  {
    const S = mkg({ frame: true }), d = S.offer();
    S.c.A.pageDlFlowStart(); await S.c.A.pageDlDashPlan(d); await flush();
    S.st.epoch = Object.assign(E0(), { gen: 8 });
    await tap(S);
    ok('R1 Relais: neue Generation bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  // ---- Player ----
  {
    const S = mkg(), d = S.offer();
    await S.c.PL.dashPlanMenu(d); await flush();
    S.st.epoch = Object.assign(E0(), { gen: 8 });
    await tap(S);
    ok('L1 Player: neue Generation bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mkg(), d = S.offer();
    await S.c.PL.dashPlanMenu(d); await flush();
    S.c.PL.st.orig = { isConnected: true, ownerDocument: S.el.ownerDocument };   // anderes Original im Player
    await tap(S);
    ok('L2 Player: Originalelement gewechselt bei offener Auswahl -> 1/0', S.n('dashplan') === 1 && S.n('dashstart') === 0, S.log);
  }
  {
    const S = mkg(), d = S.offer();
    await S.c.PL.dashPlanMenu(d); await flush(); await tap(S);
    ok('L3 Player Positivkontrolle (isoliert) -> 1/1', S.n('dashplan') === 1 && S.n('dashstart') === 1, S.log);
  }
  console.log('ERGEBNIS: ' + res.filter(Boolean).length + ' von ' + res.length);
  process.exit(res.every(Boolean) ? 0 : 1);
})();
