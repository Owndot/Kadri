// H2 P3-3 / Wiederöffnen – Drosselung der angemeldeten Typprobe (chrome/background.js) als Komponente.
// Der Abschnitt von „const TYPE_PROBE_TTL_MS“ bis „const typeProbeRequest“ läuft unverändert in einer VM mit echtem
// WebCrypto, steuerbarer Uhr und einem nachgebildeten chrome.storage.session (strukturierte Kopie wie im Browser).
// Positivkontrollen (erster Versuch, andere Site, nach Ablauf) und Negativfälle stehen nebeneinander; ein Fall ohne
// erreichte Positivkontrolle zählt nicht als bestanden. Aufruf: node tests/h2_probe_throttle_check.js [Pfad zu background.js]
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const { webcrypto } = require('crypto');
const { check, summary } = require('./channel/lib.js');

const file = process.argv[2] || path.join(__dirname, '..', 'chrome', 'background.js');
const src = fs.readFileSync(file, 'utf8');
const a = src.indexOf('const TYPE_PROBE_TTL_MS'), b = src.indexOf('const typeProbeRequest');
if (a < 0 || b < a) throw new Error('Drosselabschnitt nicht gefunden');
const SECTION = src.slice(a, b);
const T0 = 1800000000000;

function make() {
  const clock = { now: T0 };
  const data = {};
  const fault = { get: false, set: false };
  const store = {
    get: async (keys) => {
      if (fault.get) throw new Error('get');
      const out = {};
      (Array.isArray(keys) ? keys : [keys]).forEach((k) => { if (k in data) out[k] = structuredClone(data[k]); });
      return out;
    },
    set: async (o) => { if (fault.set) throw new Error('set'); Object.keys(o).forEach((k) => { data[k] = structuredClone(o[k]); }); },
  };
  class FakeDate extends Date { static now() { return clock.now; } }
  const ctx = vm.createContext({ noHash: (u) => String(u).split('#')[0], api: { storage: { session: store } }, crypto: webcrypto, TextEncoder, URL, Date: FakeDate, Promise, Object, Array, Uint8Array, isFinite, Error });
  vm.runInContext(SECTION + '\n;globalThis.__t = { reserve: (u, s) => typeProbeReserve(u, s), note: typeProbeNote };', ctx);
  const t = ctx.__t;
  return { clock, data, fault, reserve: (u, s = 'kadri-a.test') => t.reserve(u, s), note: (k, ty) => t.note(k, ty) };
}
const U = (n) => 'http://cdn.kadri-a.test/v/' + n + '.mp4?tok=geheim' + n;

(async () => {
  // 1 Grundfall + Positivkontrolle
  let m = make();
  let r1 = await m.reserve(U(1)), r2 = await m.reserve(U(1));
  check('Positivkontrolle: erster Versuch reserviert', r1.ok === true && typeof r1.key === 'string', r1);
  check('zweiter Versuch derselben Adresse gesperrt (unknown, kein Abruf)', r2.ok === false && r2.type === 'unknown', r2);

  // 2 Kanonische Adresse: Fragment und leeres „?“ belegen keinen neuen Platz
  m = make();
  const base = 'http://cdn.kadri-a.test/v/c.mp4';
  const rc = await m.reserve(base);
  const variants = [base + '#x', base + '?', base + '?#y'];
  const vr = [];
  for (const v of variants) vr.push(await m.reserve(v));
  const other = await m.reserve(base + '?a=1');
  check('kanonisch: „#…“, „?“ und „?#…“ teilen den Platz der Adresse (gesperrt)', rc.ok && vr.every((x) => !x.ok), vr);
  check('Gegenkontrolle: andere Query ist eine andere Adresse (reserviert)', other.ok === true, other);

  // 3 Wiederöffnen nach bestätigter Datei: frühestens nach 30 s, Merkmal danach verbraucht
  m = make();
  let r = await m.reserve(U(3));
  await m.note(r.key, 'file');
  m.clock.now += 29000;
  const early = await m.reserve(U(3));
  m.clock.now += 1000;
  const late = await m.reserve(U(3));
  const again = await m.reserve(U(3));
  check('Wiederöffnen: nach bestätigter Datei vor 30 s gesperrt', r.ok && early.ok === false && early.type === 'unknown', early);
  check('Wiederöffnen: nach 30 s ein neuer Versuch (Positivkontrolle)', late.ok === true, late);
  check('Wiederöffnen: danach sofort wieder gesperrt (Merkmal verbraucht, kein früheres file als Ergebnis)', again.ok === false && again.type === 'unknown', again);
  const stored = JSON.stringify(m.data);
  check('gespeichert wird nie ein Typ „file“ (nur das interne Merkmal ok)', !/"t":"file"/.test(stored) && !/file/.test(stored), stored.slice(0, 200));

  // 4 Einschränkendes Ergebnis bleibt einschränkend (auch nach 30 s), kein neuer Abruf
  m = make();
  r = await m.reserve(U(4));
  await m.note(r.key, 'hls');
  m.clock.now += 60000;
  const h = await m.reserve(U(4));
  check('HLS-Befund: nach 60 s weiterhin kein Abruf, Ergebnis hls', h.ok === false && h.type === 'hls', h);

  // 5 Fehler/unbekannt: volle 10 Minuten gesperrt, danach Positivkontrolle
  m = make();
  r = await m.reserve(U(5));
  m.clock.now += 30000;
  const f1 = await m.reserve(U(5));
  m.clock.now = T0 + 600000;
  const f2 = await m.reserve(U(5));
  m.clock.now = T0 + 600001;
  const f3 = await m.reserve(U(5));
  check('ohne bestätigte Datei: nach 30 s und genau 10 min gesperrt', r.ok && !f1.ok && !f2.ok, [f1, f2]);
  check('ohne bestätigte Datei: nach Ablauf der 10 min neuer Versuch (Positivkontrolle)', f3.ok === true, f3);

  // 6 Plätze je Site
  m = make();
  const site = [];
  for (let i = 0; i < 33; i++) site.push(await m.reserve(U('s' + i), 'kadri-a.test'));
  const otherSite = await m.reserve('http://cdn.kadri-b.test/v/1.mp4', 'kadri-b.test');
  check('je Site höchstens 32 Plätze: 32 reserviert, der 33. gesperrt', site.slice(0, 32).every((x) => x.ok) && site[32].ok === false, site[32]);
  check('Gegenkontrolle: eine andere Site erhält weiter einen Platz', otherSite.ok === true, otherSite);

  // 7 Gesamtgrenze 256
  m = make();
  let okN = 0;
  for (let s = 0; s < 8; s++) for (let i = 0; i < 32; i++) if ((await m.reserve(U(s + '-' + i), 'site' + s + '.test')).ok) okN++;
  const full = await m.reserve(U('voll'), 'site9.test');
  check('Gesamtgrenze: 256 Plätze belegt, ein weiterer (neue Site) gesperrt', okN === 256 && full.ok === false, { okN, full });

  // 8 Beschädigter Speicher → kein Abruf
  for (const [label, bad] of [['Tabelle kein Objekt', 'x'], ['Tabelle Feld', [1, 2]], ['Eintrag ohne Zeit', { ['a'.repeat(40)]: { s: 'x' } }],
    ['Eintrag mit Text-Zeit', { ['a'.repeat(40)]: { at: 'gestern', s: 'x' } }], ['fremder Schlüssel', { 'kein-hash': { at: T0, s: 'x' } }],
    ['Eintrag ohne Site', { ['b'.repeat(40)]: { at: T0 } }]]) {
    m = make();
    const ok0 = await m.reserve(U('vor'));   // legt Salz und Tabelle an (Positivkontrolle)
    m.data.kadriTypeProbeThrottle = bad;
    const rb = await m.reserve(U('nach'));
    check('beschädigt (' + label + '): kein Abruf', ok0.ok === true && rb.ok === false && rb.type === 'unknown', rb);
  }
  m = make();
  await m.reserve(U('salz'));
  delete m.data.kadriTypeProbeSalt;
  const ns = await m.reserve(U('salz2'));
  m.data.kadriTypeProbeSalt = 'zu-kurz';
  const bs = await m.reserve(U('salz3'));
  check('Salz fehlt bei vorhandenen Einträgen bzw. ist beschädigt: kein Abruf (kein neues Salz, das alte Sperren entwerten würde)', ns.ok === false && bs.ok === false, [ns, bs]);

  // 9 Uhr zurückgestellt: zukünftige Einträge sind frisch gesperrt, nie abgelaufen
  m = make();
  r = await m.reserve(U(9));
  m.clock.now = T0 - 3600000;   // eine Stunde zurück
  const back1 = await m.reserve(U(9));
  m.clock.now = T0 - 3600000 + 599000;
  const back2 = await m.reserve(U(9));
  m.clock.now = T0 - 3600000 + 600001;
  const back3 = await m.reserve(U(9));
  check('Uhr zurückgestellt: Eintrag aus der Zukunft sperrt sofort und die volle Sperrzeit ab jetzt', r.ok && !back1.ok && !back2.ok, [back1, back2]);
  check('Uhr zurückgestellt: nach der vollen Sperrzeit ab Erkennung wieder ein Versuch (Positivkontrolle)', back3.ok === true, back3);

  // 10 Salz je Browsersitzung: derselbe Schlüssel ist in zwei Sitzungen verschieden; kein Klartext gespeichert
  const s1 = make(), s2 = make();
  const k1 = (await s1.reserve(U(10))).key, k2 = (await s2.reserve(U(10))).key;
  check('Salz je Browsersitzung: dieselbe Adresse ergibt in zwei Sitzungen verschiedene Schlüssel', k1 && k2 && k1 !== k2, [k1, k2]);
  const dump = JSON.stringify(s1.data.kadriTypeProbeThrottle);
  check('gespeichert: weder Adresse, Pfad, Query noch Host (nur gesalzene Schlüssel, Zeit, Site-Kürzel)', !/kadri|cdn|geheim|tok|\/v\/|mp4|http/.test(dump), dump.slice(0, 160));

  // 11 Speicherfehler
  m = make();
  m.fault.get = true;
  const g = await m.reserve(U(11));
  m = make();
  m.fault.set = true;
  const st = await m.reserve(U(12));
  check('Speicherfehler (lesen bzw. schreiben): kein Abruf', g.ok === false && st.ok === false, [g, st]);
  m = make();
  const nosite = await m.reserve(U(13), '');
  check('ohne Site des Dokuments: kein Abruf', nosite.ok === false, nosite);
  summary('h2_probe_throttle');
})().catch((e) => { console.error(e); process.exitCode = 1; });
