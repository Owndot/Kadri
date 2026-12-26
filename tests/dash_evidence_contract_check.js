'use strict';
// P0-B NO-GO (F-B3-3, F-T-1/OM3b): EIN Evidenzvertrag für alle Verbraucher der DASH-Stückevidenz. Ein Abruf zählt für die
// aktuelle Medienepoche nur mit bekanntem Anfragebeginn STRENG NACH der Grenze, Antwortende nicht vor dem Anfragebeginn und
// nicht in der Zukunft, auf EINER Achse (Dokumentzeit). Geprüft werden mit den ECHTEN Quelltexten:
//  - src/046 dashLevelsFor (Diagnoseklassifikation / E2-Meldung, OM3b-Stelle)
//  - src/040 dashOfferOf (played-Hinweis, BaseURL-Auswahl aus der Bindung)
//  - statisch: src/280 (Diagnosezeilen), src/046, src/040, src/060 vergleichen keine Zeit direkt mit „from“ und nutzen keine
//    Wanduhr (Date.now) für die Evidenz, sondern den gemeinsamen Vertrag dashHitAdmit/dashNow (src/038)
// Ohne Bindung an ein Video gilt KEIN Abruf (keine Grenze 0).
//   node tests/dash_evidence_contract_check.js [ROOT]
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
const lib = require('./channel/lib.js');
const ok = (name, value, info) => lib.check(name, !!value, value || info === undefined ? '' : JSON.stringify(info).slice(0, 600));
const rd = (f) => fs.readFileSync(path.join(root, 'src', f), 'utf8');
const s038 = rd('038-dash-manifest.js'), s040 = rd('040-quellen-netzwerk.js'), s046 = rd('046-dash-ebenen.js'), s060 = rd('060-quellen-zuordnung.js'), s280 = rd('280-diagnose.js');
function body(s, name) {
  const i = s.indexOf('function ' + name + '(');
  if (i < 0) return '';
  const j = s.indexOf('{', s.indexOf(')', i));
  for (let k = j, d = 0; k < s.length; k++) { if (s[k] === '{') d++; else if (s[k] === '}' && --d === 0) return s.slice(i, k + 1); }
  return '';
}
const da = s038.indexOf('  const DASH_RUN = 3'), db = s038.indexOf('  // =====', da);
const CONTRACT = s038.slice(da, db);
const ORIGIN = 1.7e12;

// ---------- src/046 dashLevelsFor: Grenze und Zukunft in der Diagnoseklassifikation ----------
function levels(entries, from, opt) {
  opt = opt || {};
  const clock = { p: 50000 };
  const v = { tagName: 'VIDEO', currentSrc: 'blob:x', srcObject: null, duration: 10 };
  const ctx = {
    console, Math, Number, Array, Object, String, Set, Map, JSON, isFinite, Date,
    performance: { timeOrigin: ORIGIN, now: () => clock.p },
    recentRes: entries,
    resAt: (x) => (x && typeof x.s === 'number' && isFinite(x.s) && x.s > 0 ? x.s : null),
    dashBindingFor: () => ({ list: [{ key: 'M', p: { dashIdx: { reps: [1] }, dashFp: null, dashFmt: null } }], res: { M: { state: 'ambiguous', reason: 'keine-treffer', hits: 0 } } }),
    dashFromOf: () => from, dashEpochOf: () => ({ from, by: 'loadstart', at: from, gen: 1, safe: isFinite(from) }),
    dashDiagClassify: () => 'host', dashOfferOf: () => null, hdlDiags: [], dashRejected: {},
  };
  vm.createContext(ctx);
  vm.runInContext(CONTRACT + '\n' + s046 + '\nglobalThis.R = dashLevelsFor;', ctx);
  return ctx.R(v, [[{ kind: 'dash', role: 'manifest' }]], { known: false }, null);
}
{
  const F = ORIGIN + 40000;
  const at = levels([{ k: 'a', t: F + 10, s: F, it: 'fetch' }], F);
  const after = levels([{ k: 'a', t: F + 10, s: F + 0.001, it: 'fetch' }], F);
  ok('046 Diagnose: Anfragebeginn exakt auf der Grenze zählt nicht (E2 nicht „anderer Server“, Medienabruf unsichtbar) – Kontrolle knapp danach zählt',
    at.e2.code !== 'host' && after.e2.code === 'host', { at: at.e2, after: after.e2 });
  const fut = levels([{ k: 'a', t: ORIGIN + 50000 + 5, s: F + 5, it: 'fetch' }], F);
  ok('046 Diagnose: Antwortende in der Zukunft zählt nicht', fut.e2.code !== 'host', fut.e2);
  const back = levels([{ k: 'a', t: F + 5, s: F + 6, it: 'fetch' }], F);
  ok('046 Diagnose: Anfragebeginn nach dem Antwortende zählt nicht', back.e2.code !== 'host', back.e2);
  const unsafe = levels([{ k: 'a', t: F + 10, s: F + 5, it: 'fetch' }], Infinity);
  ok('046 Diagnose: unsichere Epoche (from = Infinity) – nichts zählt', unsafe.e2.code !== 'host', unsafe.e2);
}

// ---------- src/040 dashOfferOf: played und Auswahl aus der Bindung ----------
function offerOf(hits, from, multi) {
  const clock = { p: 60000 };
  const p = { dash: { type: 'static' }, dashFp: { url: 'https://c/a.mpd', fp: 'f'.repeat(64), gate: { ok: true }, multi: !!multi }, dashHits: hits,
    dashSrc: { text: '', parsed: {}, doc: null } };
  const ctx = {
    console, Math, Number, Array, Object, String, Set, Map, JSON, isFinite, URL, Date,
    performance: { timeOrigin: ORIGIN, now: () => clock.p }, location: { href: 'https://site/' },
    dashUrlKey: (u) => u, dashInfo: new Map([['https://c/a.mpd', p]]), dashGateFor: () => ({ ok: true }),
  };
  vm.createContext(ctx);
  vm.runInContext(CONTRACT + '\nconst resAt = (x) => (x && typeof x.s === "number" && isFinite(x.s) && x.s > 0 ? x.s : null);\n' + body(s040, 'dashOfferOf') + body(s040, 'dashAltGate') +
    '\nglobalThis.R = dashOfferOf;', ctx);
  return ctx.R('https://c/a.mpd', from);
}
{
  const F = ORIGIN + 50000, H = (rep, idx, s, t, alt) => ({ rep, idx, s, t, alt: alt || '' });
  const r = offerOf([H(1, 0, F, F + 5), H(2, 0, F + 1, F + 6)], F);
  ok('040 played: Stück exakt auf der Grenze zählt nicht, knapp danach zählt', r && JSON.stringify(r.played) === '[2]', r && r.played);
  const f = offerOf([H(1, 0, F + 1, ORIGIN + 60000 + 1), H(2, 0, F + 1, F + 6)], F);
  ok('040 played: Antwortende in der Zukunft zählt nicht', f && JSON.stringify(f.played) === '[2]', f && f.played);
  const n = offerOf([H(1, 0, F + 1, F + 5)], undefined);
  ok('040 played: ohne Grenze (kein Video) zählt nichts – keine Grenze 0', n && n.played.length === 0, n && n.played);
  const m = offerOf([H(0, 0, F + 1, F + 5, 'm:1'), H(0, 1, F + 2, F + 6, 'm:1'), H(0, 2, F + 3, F + 7, 'm:1')], undefined, true);
  ok('040 Auswahl (mehrere BaseURL): ohne Grenze keine Alternative aus Stücken', m && !m.alt, m);
  const m2 = offerOf([H(0, 0, F + 1, F + 5, 'm:1'), H(0, 1, F + 2, F + 6, 'm:1'), H(0, 2, F + 3, F + 7, 'm:1')], F, true);
  ok('040 Auswahl (mehrere BaseURL): Kontrolle mit gültiger Grenze ergibt die Alternative', m2 && m2.alt === 'm:1', m2);
}

// ---------- statisch: keine direkten Zeitvergleiche mit der Grenze, keine Wanduhr in der Evidenz ----------
const RAW = /(?:<=?|>=?)\s*\(?\s*from\b|\bfrom\s*\|\|\s*0|\bfrom\s*(?:<=?|>=?)/;
const dashBlock280 = (() => { const i = s280.indexOf("const b = dashBindingFor(v), ep = dashEpochOf(v);"), j = s280.indexOf('function anonSnapLines', 0);
  const k = s280.indexOf("} else L.push('Video-Element: keines');", i); return i > 0 && k > i ? s280.slice(i, k) : ''; })();
const obs280 = (() => { const i = s280.indexOf('const st = v ? startAt.get(v) : 0, from = v ? dashFromOf(v)'); return i > 0 ? s280.slice(i, s280.indexOf('L.push(', i)) : ''; })();
const sites = [
  ['src/280 DASH-Stückprüfung/Abgleich', dashBlock280], ['src/280 Beobachter seit Videostart', obs280],
  ['src/046 dashLevelsFor', body(s046, 'dashLevelsFor')], ['src/040 dashOfferOf', body(s040, 'dashOfferOf')],
  ['src/060 dashBindingFor', body(s060, 'dashBindingFor')], ['src/038 dashBindDecision', body(s038, 'dashBindDecision')]];
ok('statisch: alle Verbraucher gefunden', sites.every(([, t]) => t.length > 0), sites.filter(([, t]) => !t).map(([n]) => n));
sites.forEach(([n, t]) => {
  const raw = t.split('\n').filter((l) => RAW.test(l.replace(/\/\/.*$/, '')));
  ok('statisch: ' + n + ' vergleicht nicht direkt mit „from“ (gemeinsamer Vertrag)', t && raw.length === 0, raw.map((l) => l.trim().slice(0, 140)));
});
[['src/280 DASH-Stückprüfung/Abgleich', dashBlock280], ['src/280 Beobachter seit Videostart', obs280]].forEach(([n, t]) =>
  ok('statisch: ' + n + ' nutzt dashHitAdmit', /dashHitAdmit\(/.test(t)));
[['src/046 dashLevelsFor', body(s046, 'dashLevelsFor')], ['src/040 dashOfferOf', body(s040, 'dashOfferOf')], ['src/060 dashBindingFor', body(s060, 'dashBindingFor')],
 ['src/040 dashSee', body(s040, 'dashSee')], ['src/280 DASH-Epochenzeile', dashBlock280]].forEach(([n, t]) =>
  ok('statisch: ' + n + ' ohne Date.now (Dokumentachse dashNow)', t && !/Date\.now\(\)/.test(t)));
lib.summary('Evidenzvertrag (Verbraucher)');
