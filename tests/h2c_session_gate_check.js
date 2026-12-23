// H2-C R1-Lebenszyklus – Modellprüfer der gemeinsamen Sitzungsentscheidung je Öffnungsvorgang (src/127 m4session) und
// ihrer Anbindung an die eigene Typprobe (src/040 mediaProbe), ohne Browser. Lädt die Funktionen unverändert.
//
// Teil E (Ereignisfolgen): ALLE Folgen bis Länge 6 aus 9 Ereignissen (≈ 600 000 Folgen), darunter jede Kombination aus
// zwei und mehr Fehlern. Ereignisse: S angemeldeter Abruf mit Weiterleitung (offen), N ohne Weiterleitung, A anonymer
// Abruf an W, X Abruf an fremde Origin B, ok Antwort in W (basic), cr Antwort nach Kette über fremde Origin (cors), fr
// Endadresse fremd, er kein Antwortkopf (CORS-Sperre, Netzfehler, Abbruch, Zeitüberschreitung), lt verspätete Antwort auf
// einen schon abgeschlossenen Abruf. Regel, unabhängig von der Implementierung formuliert:
//   R1 Sicherheit: Ein Abruf erhält 'same-origin' nur, wenn vorher kein anonymer Versand (A, X), kein unklarer oder
//      grenzüberschreitender Ausgang (cr, fr, er) und keine abgelehnte Sitzung stattfand und kein angemeldeter Verlauf offen ist.
//   R2 Erhalt: Sonst erhält ein angemeldeter Abruf an W 'same-origin' (keine unnötige Einbuße).
//   R3 Nur sinkend; verspätete Antworten (lt) ändern nichts; Zähler offener Verläufe stimmt.
// Teil P (Typprobe): Anmeldedaten aus der Entscheidung unmittelbar vor dem Versand; Ausgang (Weiterleitung über fremde
// Origin, Fehler, Zeitüberschreitung, verspätete Antwort) wirkt auf die Entscheidung; Zwischenspeicher nach Modus getrennt.
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.join(__dirname, '..');
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else fail++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (info !== undefined && !ok ? ' — ' + JSON.stringify(info) : '')); };
const src = (f) => fs.readFileSync(path.join(ROOT, 'src', f), 'utf8');
function slice(text, from, to) { const a = text.indexOf(from), b = text.indexOf(to, a + 1); if (a < 0 || b < 0) throw Error('nicht gefunden: ' + from); return text.slice(a, b); }
const GATE = slice(src('127-player-mp4.js'), '  function m4sameOrigin(', '  // hooks:');
const W = 'https://site.test', B = 'https://cdn.other.test';

function loadGate() {
  const ctx = { location: { origin: W }, URL };
  vm.createContext(ctx);
  vm.runInContext(GATE + '\nthis.m4session = m4session;', ctx);
  return ctx.m4session;
}

// ---------- Teil E ----------
function partE() {
  const m4session = loadGate();
  const EV = ['S', 'N', 'A', 'X', 'ok', 'cr', 'fr', 'er', 'lt'];
  const FAULT = new Set(['A', 'X', 'cr', 'fr', 'er', 'lt']);
  let seqs = 0, doubles = 0, takes = 0, bad = null;
  const seq = [];
  function run() {
    const g = m4session(), open = [], closed = [];
    let tainted = false, prev = 'same-origin';
    for (let i = 0; i < seq.length; i++) {
      const e = seq[i];
      if (e === 'S' || e === 'N' || e === 'A' || e === 'X') {
        const t = e === 'X' ? g.take(B + '/v.mp4', true, true) : g.take(W + '/v.mp4', e !== 'A', e !== 'N');
        takes++;
        const mayHave = !tainted && open.length === 0 && (e === 'S' || e === 'N');
        if (t.cred === 'same-origin' && !mayHave) return 'R1 ' + e + '@' + i;
        if (t.cred !== 'same-origin' && mayHave) return 'R2 ' + e + '@' + i;
        // nach der Regel selbst (nicht nach der Implementierung): was ab jetzt als „anonym gelaufen“ zählt
        if (e === 'A' || e === 'X' || t.cred !== 'same-origin') tainted = true;
        if (t.open) open.push(t);
      } else if (e === 'lt') {
        const t = closed[0];
        if (!t) continue;
        const before = g.cred;
        g.settle(t, W + '/v.mp4', { type: 'basic', redirected: false });
        if (g.cred !== before) return 'R3 lt@' + i;
      } else {
        const t = open.shift();
        if (!t) continue;
        if (e === 'ok') g.settle(t, W + '/end.mp4', { type: 'basic', redirected: true });
        if (e === 'cr') { g.settle(t, W + '/end.mp4', { type: 'cors', redirected: true }); tainted = true; }
        if (e === 'fr') { g.settle(t, B + '/end.mp4', { type: 'cors', redirected: true }); tainted = true; }
        if (e === 'er') { g.settle(t, '', null); tainted = true; }
        closed.push(t);
      }
      if (prev === 'omit' && g.cred !== 'omit') return 'R3 steigt@' + i;
      prev = g.cred;
      if (g.open !== open.length) return 'R3 offen@' + i;
    }
    return '';
  }
  function rec(n) {
    if (seq.length) {
      seqs++;
      if (seq.filter((e) => FAULT.has(e)).length >= 2) doubles++;
      const r = run();
      if (r && !bad) bad = { at: r, seq: seq.slice() };
    }
    if (n === 0) return;
    for (const e of EV) { seq.push(e); rec(n - 1); seq.pop(); }
  }
  rec(6);
  check('E1 alle ' + seqs + ' Ereignisfolgen (Länge 1–6; ' + doubles + ' mit zwei oder mehr Fehlern; ' + takes + ' Abrufentscheidungen): R1 Sicherheit, R2 Erhalt, R3 nur sinkend/verspätete Antwort wirkungslos/offene Verläufe',
    !bad, bad);
  // gezielte Doppelfehler, lesbar
  const g = m4session();
  const t1 = g.take(W + '/start.mp4', true, true);          // angemeldet, offen
  const t2 = g.take(W + '/end.mp4', true, true);            // gleichzeitig (z. B. Ladetimer) → unklar
  g.settle(t1, '', null);                                   // Abbruch
  g.settle(t1, W + '/start.mp4', { type: 'basic' });        // verspätete Antwort
  const t3 = g.take(W + '/end.mp4', true, true);
  check('E2 Doppelfehler offen + gleichzeitig + Abbruch + verspätete Antwort: zweiter und dritter Abruf anonym, nichts offen',
    t1.cred === 'same-origin' && t2.cred === 'omit' && t3.cred === 'omit' && g.cred === 'omit' && g.open === 0, [t1, t2, t3, g.cred, g.open]);
}

// ---------- Teil P: Typprobe ----------
async function partP() {
  const s040 = src('040-quellen-netzwerk.js');
  const PROBE = slice(s040, '  const mediaProbes = new Map();', '  // ---------- Angemeldete Typprobe');
  const log = [];
  let reply = null;
  const ctx = {
    bgMediaHook: () => null, bgFirst: () => false,
    location: { origin: W }, URL, Promise, Date, Map, Uint8Array, String, Array, AbortController, setTimeout, clearTimeout,
    DASH_ROOT_RE: /^<\?xml[^>]*>\s*<MPD|^<MPD/, mediaEvidenceKey: (u) => u, noteMediaType: () => {}, mediaTypeOf: () => '',
    rawFetch: async (url, init) => {
      log.push({ url, cred: init.credentials });
      const r = reply ? reply(url, init) : null;
      if (r && r.wait) await new Promise((res, rej) => { const t = setTimeout(res, r.wait); init.signal.addEventListener('abort', () => { clearTimeout(t); const e = Error('abort'); e.name = 'AbortError'; rej(e); }); });
      if (r && r.throw) throw new TypeError('Failed to fetch');
      const body = new Uint8Array(4096); body.set([0, 0, 0, 24, 102, 116, 121, 112], 0);   // ftyp
      let done = false;
      return { status: (r && r.status) || 206, ok: true, url: (r && r.url) || url, redirected: !!(r && r.url), type: (r && r.type) || 'basic',
        body: { getReader: () => ({ read: async () => (done ? { done: true } : (done = true, { done: false, value: body })), cancel() {} }) } };
    },
  };
  vm.createContext(ctx);
  vm.runInContext(GATE + PROBE.replace('const PROBE_TIMEOUT_MS = 10000;', 'const PROBE_TIMEOUT_MS = 200;') +
    '\nthis.x = { m4session, mediaProbe, mediaProbeNoRange };', ctx);
  const { m4session, mediaProbe, mediaProbeNoRange } = ctx.x;
  // P1 Weiterleitung schon in der Typprobe über fremde Origin (B → W): der Öffnungsvorgang ist danach anonym, der
  // nachfolgende Controller übernimmt das; die nächste Probe an W geht anonym
  let g = m4session();
  reply = (u) => (u.startsWith(B) ? { url: W + '/end.mp4', type: 'cors' } : null);
  await mediaProbe(B + '/film.mp4', g);
  const p1 = log.length;
  await mediaProbe(W + '/end.mp4', g);
  check('P1 Probe an B (anonymer Versand) → Öffnungsvorgang anonym; nächste Probe an W ohne Sitzung',
    log[p1 - 1].cred === 'omit' && g.cred === 'omit' && log[p1].cred === 'omit', log);
  // P2 Probe an W mit Sitzung, Kette über fremde Origin (Antwort 'cors'): danach anonym
  g = m4session(); log.length = 0;
  reply = (u) => (u === W + '/a.mp4' ? { url: W + '/end.mp4', type: 'cors' } : null);
  await mediaProbe(W + '/a.mp4', g);
  check('P2 Probe an W, Kette W → B → W: Probe mit Sitzung gesendet, danach Öffnungsvorgang anonym, nichts offen',
    log[0].cred === 'same-origin' && g.cred === 'omit' && g.open === 0, [log, g.cred, g.open]);
  // P3 Probe ohne Antwortkopf (CORS-Sperre): unklar → anonym
  g = m4session(); log.length = 0;
  reply = () => ({ throw: true });
  await mediaProbe(W + '/x.mp4', g);
  check('P3 Probe ohne Antwort (CORS-Sperre/Netzfehler): Öffnungsvorgang anonym, nichts offen', g.cred === 'omit' && g.open === 0, [g.cred, g.open]);
  // P4 Zeitüberschreitung, danach verspätete Antwort: anonym, verspätete Antwort ohne Wirkung
  g = m4session(); log.length = 0;
  reply = () => ({ wait: 500 });
  const t = await mediaProbe(W + '/slow.mp4', g);
  await new Promise((r) => setTimeout(r, 600));
  check('P4 Zeitüberschreitung (Abbruch) und verspätete Antwort: Ergebnis leer, Öffnungsvorgang anonym, nichts offen', t === '' && g.cred === 'omit' && g.open === 0, [t, g.cred, g.open]);
  // P5 direkte Probe an W in W: Sitzung bleibt (Gegenprobe)
  g = m4session(); log.length = 0; reply = null;
  const t5 = await mediaProbe(W + '/direct.mp4', g);
  check('P5 direkte Probe in W (basic): mit Sitzung, Typ file, Öffnungsvorgang bleibt same-origin', t5 === 'file' && log[0].cred === 'same-origin' && g.cred === 'same-origin' && g.open === 0, [t5, log, g.cred]);
  // P6 Zwischenspeicher nach Modus getrennt: anonymer Befund einer älteren Öffnung gilt nicht für eine neue (angemeldete)
  // Auswahl und umgekehrt; ein Treffer im eigenen Modus sendet nichts
  log.length = 0; reply = () => ({ throw: true });
  const ga = m4session(); ga.lower('test');
  const a1 = await mediaProbe(W + '/k.mp4', ga);            // anonym, leer (30 s gemerkt)
  reply = null;
  const gs = m4session();
  const s1 = await mediaProbe(W + '/k.mp4', gs);            // neue Auswahl, angemeldet: eigener Abruf
  const n = log.length;
  const s2 = await mediaProbe(W + '/k.mp4', gs);            // Treffer: kein Versand
  check('P6 Befund nach Modus getrennt: anonymer Leerbefund sperrt die neue angemeldete Auswahl nicht; Treffer sendet nichts',
    a1 === '' && s1 === 'file' && log.map((x) => x.cred).join() === 'omit,same-origin' && log.length === n && s2 === 'file', log);
  // P7 ohne Öffnungsvorgang (Fortsetzen nach dem Schließen, src/260): bisheriges Verhalten
  log.length = 0;
  await mediaProbe(W + '/resume.mp4');
  check('P7 ohne Öffnungsvorgang: same-origin wie bisher', log[0] && log[0].cred === 'same-origin', log);
  // P8 (Audit 97a9dd2, Fall full) fremde Origin ignoriert Range (200): der Befund liegt unter dem tatsächlich gesendeten
  // (anonymen) Modus – mediaProbeNoRange findet ihn im selben Vorgang, der Controller fragt kein zweites Mal ab
  log.length = 0; reply = (u) => (u.startsWith(B) ? { status: 200 } : null);
  const g8 = m4session();
  await mediaProbe(B + '/full.mp4', g8);
  check('P8 fremde Origin ohne Range (200): Probe anonym, Befund „Range ignoriert“ im selben Vorgang gefunden',
    log.length === 1 && log[0].cred === 'omit' && g8.cred === 'omit' && mediaProbeNoRange(B + '/full.mp4', g8) === true, [log, g8.cred]);
  // P9 W-Probe, während ein anderer angemeldeter Verlauf offen ist: take senkt, die Probe geht anonym; ihr Befund liegt
  // unter dem anonymen Schlüssel (nie als angemeldeter Befund) und wird im nun anonymen Vorgang gefunden
  log.length = 0; reply = (u) => (u.endsWith('/w200.mp4') ? { status: 200 } : null);
  const g9 = m4session();
  const other = g9.take(W + '/other.mp4', true, true);
  await mediaProbe(W + '/w200.mp4', g9);
  g9.settle(other, W + '/other.mp4', { type: 'basic' });
  const g9b = m4session();
  check('P9 gleichzeitiger offener Verlauf: Probe anonym, Befund unter anonym abgelegt (gefunden), nicht unter angemeldet',
    log[0].cred === 'omit' && g9.cred === 'omit' && mediaProbeNoRange(W + '/w200.mp4', g9) === true && mediaProbeNoRange(W + '/w200.mp4', g9b) === false,
    [log, g9.cred]);
}

(async () => {
  partE();
  await partP();
  console.log('RESULT h2c_session_gate ' + (fail ? 'FAIL' : 'PASS') + ' ' + pass + '/' + (pass + fail));
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.log('FAIL Ausnahme ' + (e && e.stack)); process.exit(1); });
