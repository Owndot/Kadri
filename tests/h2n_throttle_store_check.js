// H2-Korrektur – Drossel der angemeldeten Typprobe bei beschädigtem Sitzungsspeicher (chrome/background.js).
// Der unveränderte Abschnitt „const TYPE_PROBE_TTL_MS“ … „const typeProbeRequest“ läuft in getrennten VM-Kontexten
// (= Neustarts des Service Workers) mit echtem WebCrypto, steuerbarer Uhr und EINEM gemeinsamen, asynchronen
// chrome.storage.session-Nachbau (strukturierte Kopie, Antwort erst in einer späteren Runde der Ereignisschleife).
// Jeder Negativfall steht neben seiner Positivkontrolle; ohne erreichte Kontrolle zählt ein Fall als INVALID, nicht als PASS.
// Derselbe Prüfer läuft unverändert gegen den Ausgangsstand (rote Fälle) und die Behebung:
//   node tests/h2n_throttle_store_check.js [Pfad zu background.js]
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const { webcrypto } = require('crypto');
const { check: check0, summary } = require('./channel/lib.js');
const check = (n, ok, info) => check0(n, ok, typeof info === 'string' ? info : JSON.stringify(info));

const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'background.js');
const src = fs.readFileSync(file, 'utf8');
const a = src.indexOf('const TYPE_PROBE_TTL_MS'), b = src.indexOf('const typeProbeRequest');
if (a < 0 || b < a) throw new Error('Drosselabschnitt nicht gefunden');
const SECTION = src.slice(a, b);
const T0 = 1800000000000;
const KEY = 'kadriTypeProbeThrottle', SALT = 'kadriTypeProbeSalt';
let invalid = 0;
function guarded(name, ok, pre, info) {
  if (!pre) { invalid++; console.log('INVALID ' + name + ' — Positivkontrolle nicht erreicht'); return; }
  check(name, ok, info);
}

function storage() {
  const data = {};
  const later = () => new Promise((r) => setImmediate(r));
  return {
    data,
    get: async (keys) => {
      await later();
      const out = {};
      (Array.isArray(keys) ? keys : [keys]).forEach((k) => { if (k in data) out[k] = structuredClone(data[k]); });
      await later();
      return out;
    },
    set: async (o) => { await later(); Object.keys(o).forEach((k) => { data[k] = structuredClone(o[k]); }); await later(); },
  };
}
// Ein Service-Worker-Leben: eigener Kontext, eigene Warteschlange, gemeinsamer Speicher und gemeinsame Uhr
function worker(store, clock) {
  class FakeDate extends Date { static now() { return clock.now; } }
  const ctx = vm.createContext({ noHash: (u) => String(u).split('#')[0], api: { storage: { session: store } }, crypto: webcrypto,
    TextEncoder, URL, Date: FakeDate, Promise, Object, Array, Uint8Array, Number, isFinite, Error, Map, Set });
  vm.runInContext(SECTION + '\n;globalThis.__t = { reserve: (u, s) => typeProbeReserve(u, s), note: typeProbeNote };', ctx);
  return ctx.__t;
}
const U = (site, n) => 'https://media.' + site + '/v/' + n + '.mp4';
async function fill(w, site, n, from = 0) {
  const keys = [];
  for (let i = from; i < from + n; i++) { const r = await w.reserve(U(site, i), site); if (!r.ok) return null; keys.push(r.key); }
  return keys;
}
// Grundzustand: Site A mit 32 belegten Plätzen (31 + der 32.), 33. abgelehnt
async function full32() {
  const store = storage(), clock = { now: T0 };
  const w = worker(store, clock);
  const keys = await fill(w, 'site-a.test', 31);
  const p32 = keys ? await w.reserve(U('site-a.test', 31), 'site-a.test') : { ok: false };
  const p33 = await w.reserve(U('site-a.test', 32), 'site-a.test');
  return { store, clock, w, ok31: !!keys, p32, p33 };
}

(async () => {
  // ---------- 1 Positivkontrollen: 32. Platz frei, 33. abgelehnt; zweite Site frei; Speicher nach Ablehnung unverändert ----------
  const base = await full32();
  check('Kontrolle: Site A – Plätze 1..31 und der 32. reserviert, der 33. abgelehnt', base.ok31 && base.p32.ok === true && base.p33.ok === false,
        { p32: base.p32.ok, p33: base.p33.ok });
  const snap = JSON.stringify(base.store.data);
  const second = await base.w.reserve(U('site-b.test', 0), 'site-b.test');
  check('Kontrolle: intakte zweite Site erhält bei voller Site A einen Platz', second.ok === true, second);
  check('Kontrolle: die Ablehnung des 33. Versuchs schreibt nichts (Speicher unverändert bis zur zweiten Site)',
        JSON.parse(snap)[KEY] && Object.keys(JSON.parse(snap)[KEY]).length === 32, Object.keys(JSON.parse(snap)[KEY] || {}).length);
  const CONTROL = base.p32.ok === true && base.p33.ok === false && second.ok === true;

  // ---------- 2 Beschädigte Zeile in einer vollen Site (32 belegt): kein weiterer Versuch, auch nicht für eine intakte Site ----------
  // Formatfehler (erkennbar) – je Fall frischer Zustand, eine von 32 Zeilen verändert, danach Neustart des Hintergrunds
  const rowCases = [
    ['leeres Site-Kürzel', (e) => { e.s = ''; }],
    ['gekürztes Site-Kürzel (15 Hex)', (e) => { e.s = e.s.slice(0, 15); }],
    ['ungültiges Site-Kürzel (Nicht-Hex)', (e) => { e.s = 'zzzzzzzzzzzzzzzz'; }],
    ['Site-Kürzel in Großbuchstaben', (e) => { e.s = e.s.toUpperCase().replace(/^[0-9]/, 'A'); }],
    ['überlanges Site-Kürzel (17 Hex)', (e) => { e.s = e.s + 'a'; }],
    ['Site-Kürzel null', (e) => { e.s = null; }],
    ['Site-Kürzel fehlt', (e) => { delete e.s; }],
    ['Site-Kürzel als Zahl', (e) => { e.s = 12345; }],
    ['Zeit als Text', (e) => { e.at = String(e.at); }],
    ['Zeit gebrochen', (e) => { e.at = e.at + 0.5; }],
    ['Zeit negativ', (e) => { e.at = -1; }],
    ['Zeit fehlt', (e) => { delete e.at; }],
    ['Ergebnis t unbekannt („file“)', (e) => { e.t = 'file'; }],
    ['Merkmal ok = true statt 1', (e) => { e.ok = true; }],
    ['Merkmal ok = 2', (e) => { e.ok = 2; }],
    ['widersprüchlich: ok = 1 und t = hls', (e) => { e.ok = 1; e.t = 'hls'; }],
    ['unbekanntes Feld', (e) => { e.x = 1; }],
  ];
  for (const [label, mut] of rowCases) {
    const s = await full32();
    const k = Object.keys(s.store.data[KEY])[0];
    mut(s.store.data[KEY][k]);
    const before = JSON.stringify(s.store.data);
    const w2 = worker(s.store, s.clock);   // Neustart
    const rA = await w2.reserve(U('site-a.test', 40), 'site-a.test');
    const rB = await w2.reserve(U('site-b.test', 0), 'site-b.test');
    const same = JSON.stringify(s.store.data) === before;
    guarded('Formatfehler „' + label + '“ in 1 von 32: kein weiterer Versuch (Site A und intakte Site B), Speicher unverändert',
            !rA.ok && !rB.ok && same, CONTROL && s.p32.ok && !s.p33.ok, { siteA: rA.ok, siteB: rB.ok, unchanged: same });
  }
  // Zeilenschlüssel und Tabellenform
  const tableCases = [
    ['Zeilenschlüssel 39 Hex', (d) => { const k = Object.keys(d[KEY])[0]; d[KEY][k.slice(0, 39)] = d[KEY][k]; delete d[KEY][k]; }],
    ['Zeilenschlüssel in Großbuchstaben', (d) => { const k = Object.keys(d[KEY]).find((x) => /[a-f]/.test(x)); d[KEY][k.toUpperCase()] = d[KEY][k]; delete d[KEY][k]; }],
    ['Zeile null', (d) => { const k = Object.keys(d[KEY])[0]; d[KEY][k] = null; }],
    ['Zeile als Array', (d) => { const k = Object.keys(d[KEY])[0]; d[KEY][k] = [d[KEY][k].at, d[KEY][k].s]; }],
    ['Tabelle als Array', (d) => { d[KEY] = Object.values(d[KEY]); }],
    ['Tabelle null', (d) => { d[KEY] = null; }],
    ['Salz fehlt bei vorhandenen Einträgen', (d) => { delete d[SALT]; }],
    ['Salz gekürzt (31 Hex)', (d) => { d[SALT] = d[SALT].slice(0, 31); }],
    ['33 Einträge mit demselben gültigen Kürzel (Widerspruch zur Platzzahl)', (d) => { const k = Object.keys(d[KEY])[0]; d[KEY]['f'.repeat(40)] = Object.assign({}, d[KEY][k]); }],
  ];
  for (const [label, mut] of tableCases) {
    const s = await full32();
    mut(s.store.data);
    const before = JSON.stringify(s.store.data);
    const w2 = worker(s.store, s.clock);
    const rA = await w2.reserve(U('site-a.test', 40), 'site-a.test');
    const rB = await w2.reserve(U('site-b.test', 0), 'site-b.test');
    const same = JSON.stringify(s.store.data) === before;
    guarded('Formatfehler „' + label + '“: kein weiterer Versuch (Site A und intakte Site B), Speicher unverändert',
            !rA.ok && !rB.ok && same, CONTROL && s.p32.ok && !s.p33.ok, { siteA: rA.ok, siteB: rB.ok, unchanged: same });
  }
  // Global mehr als 256 Einträge (gültige Zeilen, 9 Sites): Widerspruch zur Platzzahl
  {
    const store = storage(), clock = { now: T0 };
    let w = worker(store, clock);
    let ok = true;
    for (let i = 0; i < 8 && ok; i++) ok = !!(await fill(w, 'g' + i + '.test', 32));
    const r257 = await w.reserve(U('g8.test', 0), 'g8.test');
    guarded('Kontrolle global: 8 Sites × 32 = 256 belegt, der 257. (neunte Site) abgelehnt', r257.ok === false, ok, r257);
    const k = Object.keys(store.data[KEY])[0];
    store.data[KEY]['e'.repeat(40)] = Object.assign({}, store.data[KEY][k], { s: '0123456789abcdef' });
    const before = JSON.stringify(store.data);
    w = worker(store, clock);
    clock.now += 1000;
    const r = await w.reserve(U('g9.test', 0), 'g9.test');
    guarded('257 gültige Zeilen im Speicher (Widerspruch zur Obergrenze): kein weiterer Versuch, Speicher unverändert',
            !r.ok && JSON.stringify(store.data) === before, ok && r257.ok === false, { r: r.ok });
    // dieselben 257 Zeilen, zwei davon abgelaufen: Die Bereinigung darf einen widersprüchlichen Bestand nicht „heilen“
    const ks = Object.keys(store.data[KEY]).filter((x) => x !== 'e'.repeat(40)).slice(0, 2);
    ks.forEach((x) => { store.data[KEY][x].at = T0 - 700000; });
    const before2 = JSON.stringify(store.data);
    w = worker(store, clock);
    const r2 = await w.reserve(U('g9.test', 1), 'g9.test');
    guarded('257 Zeilen, davon 2 abgelaufen: kein weiterer Versuch, keine Bereinigung (Speicher unverändert)',
            !r2.ok && JSON.stringify(store.data) === before2, ok && r257.ok === false, { r: r2.ok });
  }

  // ---------- 3 Abgelaufene Sperren und Grenzen der Sperrdauer (gültiger Zustand) ----------
  {
    const s = await full32();
    s.clock.now = T0 + 600000;   // genau 10 min nach dem ersten Eintrag: noch gesperrt (<= TTL)
    let w2 = worker(s.store, s.clock);
    const still = await w2.reserve(U('site-a.test', 50), 'site-a.test');
    s.clock.now = T0 + 600001;
    w2 = worker(s.store, s.clock);
    const after = await w2.reserve(U('site-a.test', 51), 'site-a.test');
    const n = Object.keys(s.store.data[KEY]).length;
    check('Ablauf: nach 600000 ms weiter voll (33. abgelehnt); nach 600001 ms abgelaufen → neuer Versuch, abgelaufene Einträge bereinigt',
          !still.ok && after.ok === true && n === 1, { still: still.ok, after: after.ok, rows: n });
  }
  {
    // Zukunftseintrag: gilt ab jetzt als frisch gesperrt (volle Sperrdauer), Merkmal ok verfällt
    const store = storage(), clock = { now: T0 };
    let w = worker(store, clock);
    const r = await w.reserve(U('site-c.test', 0), 'site-c.test');
    await w.note(r.key, 'file');
    store.data[KEY][r.key].at = T0 + 3600000;
    clock.now = T0 + 31000;
    w = worker(store, clock);
    const r1 = await w.reserve(U('site-c.test', 0), 'site-c.test');
    clock.now = T0 + 31000 + 600001;
    const r2 = await w.reserve(U('site-c.test', 0), 'site-c.test');
    check('Zukunftszeit: kein Wiederöffnen nach 31 s (Merkmal verfällt), erst nach voller Sperrdauer ab Erkennung',
          r.ok && !r1.ok && r2.ok === true, { r1: r1.ok, r2: r2.ok });
  }

  // ---------- 4 Bedeutung 30 s / 10 min, Wiederöffnen nur mit neuem Versuch ----------
  {
    const store = storage(), clock = { now: T0 };
    let w = worker(store, clock);
    const f = await w.reserve(U('site-d.test', 0), 'site-d.test');
    await w.note(f.key, 'file');
    const u = await w.reserve(U('site-d.test', 1), 'site-d.test');   // ohne Ergebnis (unbekannt)
    const h = await w.reserve(U('site-d.test', 2), 'site-d.test');
    await w.note(h.key, 'hls');
    clock.now = T0 + 29999; w = worker(store, clock);
    const f1 = await w.reserve(U('site-d.test', 0), 'site-d.test');
    clock.now = T0 + 30000; w = worker(store, clock);
    const f2 = await w.reserve(U('site-d.test', 0), 'site-d.test');
    const f3 = await w.reserve(U('site-d.test', 0), 'site-d.test');
    const u1 = await w.reserve(U('site-d.test', 1), 'site-d.test');
    const h1 = await w.reserve(U('site-d.test', 2), 'site-d.test');
    clock.now = T0 + 600001; w = worker(store, clock);
    const u2 = await w.reserve(U('site-d.test', 1), 'site-d.test');
    check('Datei bestätigt: 29999 ms gesperrt, ab 30000 ms genau ein neuer Versuch (danach wieder gesperrt), nie ein Typ „file“',
          f.ok && !f1.ok && f2.ok === true && !f3.ok && f1.type !== 'file' && f3.type !== 'file', { f1, f2: f2.ok, f3 });
    check('ohne bestätigte Datei: 10 min gesperrt (30 s reichen nicht), danach neuer Versuch; HLS-Befund bleibt einschränkend',
          u.ok && !u1.ok && u2.ok === true && h1.ok === false && h1.type === 'hls', { u1: u1.ok, u2: u2.ok, h1 });
  }
  {
    // Wiederöffnen von einer anderen, vollen Site aus: belegt deren Platz – auch dann höchstens 32 je Site
    const store = storage(), clock = { now: T0 };
    let w = worker(store, clock);
    const shared = 'https://shared.cdn.test/v/x.mp4';
    const f = await w.reserve(shared, 'site-e.test');
    await w.note(f.key, 'file');
    const keys = await fill(w, 'site-f.test', 32);
    clock.now = T0 + 30000; w = worker(store, clock);
    const r = await w.reserve(shared, 'site-f.test');
    const r2 = await w.reserve(shared, 'site-e.test');
    guarded('Wiederöffnen derselben Adresse von einer vollen Site F aus: abgelehnt (F bleibt bei 32); von der eigenen Site E: erlaubt',
            !r.ok && r2.ok === true, f.ok && !!keys, { fromF: r.ok, fromE: r2.ok });
  }
  {
    // Kein widersprüchlicher Zustand durch Ergebnismeldungen (Datei nach HLS, HLS nach Datei)
    const store = storage(), clock = { now: T0 };
    const w = worker(store, clock);
    const x = await w.reserve(U('site-g.test', 0), 'site-g.test');
    await w.note(x.key, 'hls'); await w.note(x.key, 'file');
    const y = await w.reserve(U('site-g.test', 1), 'site-g.test');
    await w.note(y.key, 'file'); await w.note(y.key, 'dash');
    const ex = store.data[KEY][x.key], ey = store.data[KEY][y.key];
    const z = await w.reserve(U('site-g.test', 2), 'site-g.test');
    check('Ergebnismeldungen erzeugen nie ok und t zugleich (einschränkender Typ gewinnt); Tabelle bleibt nutzbar',
          ex.t === 'hls' && !('ok' in ex) && ey.t === 'dash' && !('ok' in ey) && z.ok === true, { ex, ey, z: z.ok });
  }

  // ---------- 5 Parallele Reservierungen mit asynchronem Speicher, Neustart ----------
  {
    const store = storage(), clock = { now: T0 };
    let w = worker(store, clock);
    const keys = await fill(w, 'site-h.test', 31);
    const par = await Promise.all(Array.from({ length: 20 }, (_, i) => w.reserve(U('site-h.test', 100 + i), 'site-h.test')));
    const same = await Promise.all(Array.from({ length: 12 }, () => w.reserve(U('site-i.test', 0), 'site-i.test')));
    w = worker(store, clock);   // Neustart
    const after = await w.reserve(U('site-h.test', 200), 'site-h.test');
    const again = await w.reserve(U('site-i.test', 0), 'site-i.test');
    guarded('parallel: 20 gleichzeitige Versuche bei 31 belegten Plätzen → genau einer; 12 gleichzeitige derselben Adresse → genau einer',
            par.filter((r) => r.ok).length === 1 && same.filter((r) => r.ok).length === 1, !!keys,
            { par: par.filter((r) => r.ok).length, same: same.filter((r) => r.ok).length });
    check('nach Neustart: Site voll (32), dieselbe Adresse weiter gesperrt', !after.ok && !again.ok, { after: after.ok, again: again.ok });
  }
  {
    // beschädigt bleibt beschädigt – auch nach weiteren Neustarts und nach Ablauf aller Zeiten (kein Selbstzurücksetzen)
    const s = await full32();
    const k = Object.keys(s.store.data[KEY])[0];
    s.store.data[KEY][k].s = '';
    const before = JSON.stringify(s.store.data);
    let any = false;
    for (const dt of [0, 30000, 600001, 3600000]) {
      s.clock.now = T0 + dt;
      const w = worker(s.store, s.clock);
      const r = await w.reserve(U('site-z.test', dt), 'site-z.test');
      any = any || r.ok;
    }
    guarded('beschädigter Zustand: auch nach Neustarts und 1 h kein Versuch, nichts bereinigt/zurückgesetzt (alle 32 Sperren behalten ihren Platz)',
            !any && JSON.stringify(s.store.data) === before, CONTROL, { any });
  }

  summary('h2n_throttle_store');
  if (invalid) { console.log('INVALID-Fälle: ' + invalid); process.exitCode = process.exitCode || 2; }
})().catch((e) => { console.error('ABBRUCH', e && e.stack || e); process.exitCode = 3; });

