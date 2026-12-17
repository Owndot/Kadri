// H2-Korrektur – Medienabruf-Eingrenzung im Player (src/170 Abschnitt „H2 P2-1“, nativer Start in tryNext) als Komponente.
// Die echten Abschnitte laufen unverändert in einer VM; Element, Vorschau, Hook (Port zum Hintergrund) und Belege sind
// nachgebildet und schreiben jeden Schritt in ein gemeinsames Ereignisprotokoll. Zusagen:
//   E1 genau eine Adresse je Freigabe; nach einer Weiterleitung lädt das Element direkt die beobachtete Endadresse
//   E2 die Vorschau erweitert die Freigabe nie (andere Adresse bei nativ ladendem Hauptelement: abgelehnt, kein set)
//   E3 vor jedem Wechsel und jedem Ende der Freigabe sind beide Elemente entladen (Protokoll: unload vor set/close)
//   E4 Eingrenzung, sobald der Hintergrund sie anbietet – auch wenn canPlayType kein HLS meldet
//   E5 Endadresse außerhalb der zulässigen Ziele (playbackAllowed): kein nativer Start
// Aufruf: node tests/h2n_scope_model_check.js [Wurzel des Repos]
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const { check: check0, summary } = require('./channel/lib.js');
const check = (n, ok, info) => check0(n, ok, typeof info === 'string' ? info : JSON.stringify(info));

const root = process.argv[2] || path.join(__dirname, '..');
const read = (f) => fs.readFileSync(path.join(root, f), 'utf8');
function part(file, start, end) {
  const s = read(file), a = s.indexOf(start), b = s.indexOf(end, a + 1);
  if (a < 0 || b <= a) throw new Error('Abschnitt fehlt: ' + file + ' ' + start);
  return s.slice(a, b);
}
const SCOPE = part('src/170-player-laden.js', 'const nativeHls =', '// ----- Laden: Quellen');
const START = part('src/170-player-laden.js', 'const viaSession = authFileTake', '\n    }\n');
const RECEIPT = part('src/040-quellen-netzwerk.js', 'function mediaTypeFor', 'function admitMediaIdentity');
const A = 'https://cdn.example.test/v/a.mp4', B = 'https://cdn2.example.test/v/b.mp4', P = 'https://cdn.example.test/v/low.mp4';

function model(o = {}) {
  const ev = [];
  const st = { cleanup: [], mode: 'own', sourceRevision: 1, cur: A, idx: 1 };
  const files = new Set([A, B, P]);
  let attr = '';
  const vid = {
    canPlayType: () => (o.hls === undefined ? 'maybe' : o.hls),
    play: async () => { ev.push('play'); },
    load: () => { ev.push('load-main'); },
    removeAttribute: (n) => { if (n === 'src') { attr = ''; ev.push('rm-src-main'); } },
    set src(u) { attr = u; ev.push('src:' + u.split('/').pop()); },
    get src() { return attr; },
  };
  const hook = o.noHook ? undefined : () => {
    ev.push('connect');
    let lost = null;
    return { set: async (urls) => { ev.push('set:' + urls.map((u) => u.split('/').pop()).join('+')); await null; return o.refuse ? false : true; },
      close: () => ev.push('close'), onLost: (f) => { lost = f; }, lose: () => lost && lost() };
  };
  const ctx = { st, vp: st, IS_KADRI: true, URL, location: { href: A }, navigator: {}, vid, Promise, Set, Array,
    mediaEvidenceKey: (u) => u, mediaTypeOf: (u) => (files.has(u) ? 'file' : 'claimed-file'),
    mediaProbeFinal: (u) => (o.final && u === A ? o.final : ''),
    KADRI_HOOKS: { mediaScope: hook },
    playbackAllowed: (u) => !(o.deny || []).includes(u),
    tryNext: () => ev.push('next'), commitOwnLoad: () => ev.push('commit') };
  vm.createContext(ctx);
  const api = vm.runInContext(RECEIPT + SCOPE + '\n;({ scopeSet, scopeRelease, scopeLost, scopeNeeded })', ctx);
  st.prevScopeLost = () => { ev.push('unload-prev'); };
  const start = vm.runInContext('((u) => {' + START + '})', ctx);
  return { st, ev, api, start, vid, settle: () => new Promise((r) => setImmediate(r)) };
}

// (Vorschau-Anfrage: in der früheren Fassung hieß sie nativeScopeAdd – für die Gegenprobe ebenfalls aufrufbar)
const claim = (m, u) => (m.st.nativeScopeClaim || m.st.nativeScopeAdd)(u);
(async () => {
  // E1 ohne Weiterleitung: genau eine Adresse, Element lädt sie
  let m = model();
  m.start(A); await m.settle();
  check('E1 Positivkontrolle: nativer Start ohne Weiterleitung – set genau [a.mp4], danach src = a.mp4 und Wiedergabe',
    m.ev.join() === 'connect,set:a.mp4,commit,src:a.mp4,play' && m.st.nativeOn === true, m.ev);
  // E1 Weiterleitung A → B: eine Adresse (B), das Element lädt B direkt (nie A zusätzlich)
  m = model({ final: B });
  m.start(A); await m.settle();
  check('E1 Weiterleitung A → B: set genau [b.mp4] (Start nicht zusätzlich), Element lädt b.mp4 direkt',
    m.ev.join() === 'connect,set:b.mp4,commit,src:b.mp4,play' && m.st.nativeScopeHas(A) && !m.st.nativeScopeHas(P), m.ev);

  // E2 Vorschau bei nativ ladendem Hauptelement: nur dieselbe Adresse, nie eine zweite
  m = model();
  m.start(A); await m.settle();
  const n0 = m.ev.length;
  const same = await claim(m, A);
  const other = await claim(m, P);
  check('E2 Vorschau: dieselbe Adresse wie das Hauptelement → ja ohne neues set; andere Adresse → nein, kein set (Freigabe wächst nie)',
    same === true && other === false && m.ev.length === n0, m.ev.slice(n0));
  // E2/E3 Hauptelement lädt nicht nativ (z. B. gespiegelt): Vorschau übernimmt die eine Freigabe; Wechsel erst nach Entladen
  m = model();
  m.st.mode = 'capture';
  const c1 = await claim(m, P);
  const k1 = m.ev.length;
  const c2 = await claim(m, A);
  const tail = m.ev.slice(k1);
  check('E2/E3 Vorschau ohne natives Hauptelement: übernimmt genau eine Adresse; Wechsel = Vorschau entladen VOR dem neuen set',
    c1 === true && c2 === true && tail.indexOf('unload-prev') >= 0 && tail.indexOf('unload-prev') < tail.indexOf('set:a.mp4') &&
    m.ev.filter((e) => e.startsWith('set:')).every((e) => !e.includes('+')), m.ev);

  // E3 Ende der Freigabe (Quellenwechsel/Schließen/Übergabe): beide Elemente entladen, DANN schließen
  m = model();
  m.start(A); await m.settle();
  let k = m.ev.length;
  m.api.scopeRelease();
  let t = m.ev.slice(k);
  check('E3 Freigabe endet (Quellenwechsel, Schließen, Übergabe): Vorschau und Hauptelement entladen, erst danach close',
    t.join() === 'unload-prev,rm-src-main,load-main,close' && m.st.nativeOn === false, t);
  // E3 Eingrenzung verloren (Port getrennt, Service Worker der Seite): erst entladen, dann close, dann nächste Quelle
  m = model();
  m.start(A); await m.settle();
  k = m.ev.length;
  m.api.scopeLost('getrennt');
  t = m.ev.slice(k);
  check('E3 Eingrenzung verloren: entladen → close → nächste sichere Quelle', t.join() === 'unload-prev,rm-src-main,load-main,close,next', t);
  // E3 Ablehnung durch den Hintergrund: kein src, Port erst nach dem Entladen geschlossen
  m = model({ refuse: true });
  m.start(A); await m.settle();
  check('E3 Ablehnung (fail): kein src gesetzt, Port geschlossen, nächste Quelle', !m.ev.some((e) => e.startsWith('src:')) &&
    m.ev.indexOf('close') > m.ev.indexOf('set:a.mp4') && m.ev[m.ev.length - 1] === 'next', m.ev);

  // E4 canPlayType meldet kein HLS, der Hintergrund bietet die Eingrenzung aber an: trotzdem eingegrenzt
  m = model({ hls: '' });
  m.start(A); await m.settle();
  check('E4 kein HLS gemeldet, Hook vorhanden: Start trotzdem nur unter Eingrenzung (set vor src)',
    m.api.scopeNeeded === true && m.ev.indexOf('set:a.mp4') >= 0 && m.ev.indexOf('set:a.mp4') < m.ev.indexOf('src:a.mp4'), m.ev);
  m = model({ hls: '', noHook: true });
  m.start(A); await m.settle();
  check('E4 Gegenkontrolle: weder HLS gemeldet noch Hook (anderer Bau) – unverändert ohne Eingrenzung', m.api.scopeNeeded === false &&
    m.ev.join() === 'commit,src:a.mp4,play', m.ev);
  m = model({ hls: 'maybe', noHook: true });
  m.start(A); await m.settle();
  check('E4 Gegenkontrolle: HLS gemeldet, aber kein Hook – kein nativer Start (fail closed)', !m.ev.some((e) => e.startsWith('src:')) && m.ev.includes('next'), m.ev);

  // E5 Endadresse unzulässig
  m = model({ final: B, deny: [B] });
  m.start(A); await m.settle();
  check('E5 Endadresse unzulässig (playbackAllowed): kein set, kein src, nächste Quelle', m.ev.join() === 'next', m.ev);

  summary('h2n_scope_model');
})().catch((e) => { console.error('ABBRUCH', e && e.stack || e); process.exitCode = 3; });
