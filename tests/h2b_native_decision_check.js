// H2 (Produktentscheidung b) – Modell- und Bestandsprüfer der Sicherheitsgrenze „kein von Kadri ausgelöster nativer Netzabruf“.
// Ersetzt tests/h2n_scope_model_check.js (prüfte die nun entfernte Ein-Adress-Eingrenzung im Inhaltsskript).
// Teil A: Entscheidungsfunktionen aus src/260 (origPageDriven/origDriveOk) mit Attrappen-Elementen, für Erweiterung und Userscript.
// Teil B: Bestand aller Stellen in src/, an denen Kadri einem Medienelement eine Quelle gibt oder ein Seitenelement startet/
//         verstellt – jede Stelle muss bekannt sein und ihre Wache tragen; eine neue, unbekannte Stelle ist ein FAIL.
// Teil C: gebaute Fassungen (dist/chrome, dist/firefox, dist/test): Prelude setzt __KADRI__ = true vor dem Inhaltsskript,
//         Inhaltsskript leitet NATIVE_NET_START = !IS_KADRI ab (also gesperrt).
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const ROOT = path.join(__dirname, '..');
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) pass++; else fail++; console.log((ok ? 'PASS ' : 'FAIL ') + name + (info !== undefined ? ' — ' + JSON.stringify(info) : '')); };
const src = (f) => fs.readFileSync(path.join(ROOT, 'src', f), 'utf8');

// ---------- Teil A ----------
const s260 = src('260-player-schliessen.js');
const a = s260.indexOf('  function origPageDriven('), b = s260.indexOf('  function origStartGuard(');
check('A0 Entscheidungsfunktionen in src/260 auffindbar', a > 0 && b > a, { a, b });
const code = s260.slice(a, b);
function decide(native, el) {
  const ctx = { NATIVE_NET_START: native, out: null, el };
  vm.runInNewContext(code + '\nout = { driven: origPageDriven(el), drive: origDriveOk(el) };', ctx);
  return ctx.out;
}
const E = (o) => Object.assign({ readyState: 4, srcObject: null, currentSrc: '', src: '' }, o);
const thrower = { get readyState() { throw Error('x'); }, get srcObject() { throw Error('x'); }, get currentSrc() { throw Error('x'); } };
const cases = [
  ['Netzadresse http, geladen', E({ currentSrc: 'http://cdn.example/v.mp4' }), false],
  ['Netzadresse https, geladen', E({ currentSrc: 'https://cdn.example/v.m3u8' }), false],
  ['Netzadresse mit .mp4 und geladen (Endung/Typ allein kein Beleg)', E({ currentSrc: 'https://cdn.example/v.mp4', src: 'https://cdn.example/v.mp4' }), false],
  ['nur src gesetzt (Netz), currentSrc leer', E({ src: 'https://cdn.example/v.mp4', readyState: 1 }), false],
  ['data:-Adresse (kein Seiten-Datenstrom)', E({ currentSrc: 'data:video/mp4;base64,AAAA' }), false],
  ['blob: (MediaSource der Seite), geladen', E({ currentSrc: 'blob:https://site.example/1' }), true],
  ['srcObject (Datenstrom der Seite), Metadaten', E({ srcObject: {}, readyState: 1 }), true],
  ['blob:, aber noch nichts geladen (readyState 0)', E({ currentSrc: 'blob:https://site.example/1', readyState: 0 }), false],
  ['srcObject, readyState 0', E({ srcObject: {}, readyState: 0 }), false],
  ['Element wirft beim Lesen', thrower, false],
  ['kein Element', null, false],
];
for (const [name, el, want] of cases) {
  let got;
  try { got = decide(false, el).drive; } catch (e) { got = 'Fehler ' + e.message; }
  check('A Erweiterung: ' + name + ' → ' + (want ? 'steuerbar' : 'nicht steuerbar'), got === want, got);
}
for (const [name, el] of cases.slice(0, 3)) check('A Userscript (NATIVE_NET_START): ' + name + ' → unverändert steuerbar', decide(true, el).drive === true);

// ---------- Teil B ----------
// [Datei, Muster der Stelle, Wache (Text, der in derselben Zeile oder höchstens `back` Zeilen davor stehen muss), back]
const SITES = [
  ['170-player-laden.js', /\bvid\.src\s*=\s*u;/, "if (!NATIVE_NET_START) {", 6, 'Hauptelement lädt Dateibeleg'],
  ['230-player-vorschau.js', /\bpv\.src\s*=\s*u;/, 'if (!prevDirectOk(u)) {', 6, 'Vorschau lädt Quelle'],
  ['230-player-vorschau.js', /pvs\.src = st\.cur; pv\.src = st\.cur; pvs\.key = key; return;/, 'prevDirectOk(st.cur)', 1, 'Vorschau wechselt auf laufende Datei (Länge)'],
  ['230-player-vorschau.js', /pvs\.loadAt = Date\.now\(\); pv\.src = s;/, 'prevDirectOk(s)', 3, 'Vorschau lädt einmal neu'],
  ['230-player-vorschau.js', /pvs\.src = st\.cur; pv\.src = st\.cur; pvs\.key = k; return;/, 'prevDirectOk(st.cur)', 0, 'Vorschau folgt dem Quellwechsel'],
  // Spulen, solange die eigene Kopie lädt: das Seitenbild springt nur in derselben Grenze wie im Direktmodus
  ['170-player-laden.js', /try \{ orig\.currentTime = to; \} catch/, 'if (earlyLive(to)) {', 3, 'Sprung beim Laden'],
  // Firefox: geparktes Original wieder laden lassen, damit es im Player übernimmt (dieselbe nachgewiesene Datei wie beim Parken)
  ['170-player-laden.js', /try \{ orig\.currentTime = t; \} catch/, 'if (!origBackOk(orig)) return false;', 1, 'Firefox: Video der Seite übernimmt (Stelle vor dem Laden)'],
  ['170-player-laden.js', /orig\.paused && !st\.userHold && origDriveOk\(orig\)\) orig\.play\(\)/, 'origDriveOk(orig)', 0, 'Spiegeln startet Original'],
  ['170-player-laden.js', /try \{ orig\.play\(\)\.catch/, 'if (earlyLive())', 0, 'Weiter nach dem Ziehen beim Laden'],
  // H2-C: einzige Quellzuweisung des kontrollierten MP4-Wegs – blob: der eigenen MediaSource, nie eine Netzadresse
  ['127-player-mp4.js', /this\.v\.src = url;/, 'const url = this.blob = URL.createObjectURL(ms);', 16, 'kontrollierte MP4: blob: der eigenen MediaSource'],
  ['128-vorschaubilder.js', /this\.v\.src = this\.blob;/, 'const ms = this.ms = new MediaSource();', 3, 'Vorschaubild: blob: der eigenen MediaSource'],
  // Direktmodus: Start und Sprung am Original nur über den Griff drive – volle Bedienung nur mit Beleg (origFullDrive), sonst
  // ausschließlich im geladenen Teil bzw. Fortsetzen dessen, was die Seite schon gespielt hat
  ['165-player-original.js', /if \(reachable\(t\)\) orig\.currentTime = t; else limitNote/, 'if (origFullDrive()) {', 2, 'Direktmodus: Sprung bei belegter Einzeldatei'],
  ['165-player-original.js', /if \(loadedRange\(t\)\) \{ orig\.currentTime = t; return; \}/, 'if (loadedRange(t))', 0, 'Direktmodus: Sprung im geladenen Teil'],
  ['165-player-original.js', /if \(Math\.abs\(to - c\) > 0\.5\) orig\.currentTime = to;/, 'const to = clamp(t, r[0], Math.max(r[0], r[1] - 0.3));', 1, 'Direktmodus: bis an den Rand des geladenen Teils'],
  ['165-player-original.js', /return orig\.play\(\);/, 'if (origFullDrive() || (started && (!orig.ended || loadedRange(0))))', 0, 'Direktmodus: Fortsetzen'],
  // Firefox: geparktes Original (src/063) – Stelle merken, während „preload = none“ jeden Abruf anhält
  ['063-firefox-original-parken.js', /try \{ o\.currentTime = p\.at; \} catch/, "o.preload = 'none';\n    o.srcObject = null;", 2, 'Parken: Stelle merken ohne Abruf'],
  ['260-player-schliessen.js', /o\.currentTime = c \+ 0\.05;/, '!may()', 7, 'Hängerhilfe: Sprung (vorher may())'],
  ['260-player-schliessen.js', /const pr = o\.play\(\); if \(pr && pr\.catch\) pr\.catch\(\(\) => \{\}\);$/m, 'if (!may())', 1, 'Hängerhilfe: Start'],
  ['260-player-schliessen.js', /try \{ o\.currentTime = target; \} catch/, 'may()', 2, 'Übergabe: Positionsabgleich'],
  ['260-player-schliessen.js', /try \{ const pr = o\.play\(\);/, 'const start = () => {', 1, 'Übergabe: Start (nur über start())'],
];
const files = fs.readdirSync(path.join(ROOT, 'src')).filter((f) => f.endsWith('.js'));
// alle Kandidatenstellen: Quellzuweisung an ein Medienelement bzw. Start/Spulen eines Seitenelements
const ANY = /\b(vid|pv|v|o|orig|el|video|m)\.src\s*=[^=]|\.setAttribute\(\s*['"]src['"]|\b(orig|o|st\.orig)\.(play\(|currentTime\s*=[^=]|fastSeek\()/;
const found = [];
for (const f of files) src(f).split('\n').forEach((l, i) => { if (ANY.test(l) && !/^\s*\/\//.test(l)) found.push(f + ':' + (i + 1)); });
const known = new Set();
for (const [f, re, guard, back, label] of SITES) {
  const lines = src(f).split('\n');
  const idx = lines.findIndex((l) => re.test(l));
  const hits = lines.filter((l) => re.test(l)).length;
  const ctx = idx >= 0 ? lines.slice(Math.max(0, idx - back), idx + 1).join('\n') : '';
  check('B ' + label + ' (' + f + '): Stelle eindeutig und mit Wache „' + guard + '“', hits === 1 && ctx.includes(guard), { hits, line: idx + 1 });
  if (idx >= 0) known.add(f + ':' + (idx + 1));
}
const unknown = found.filter((x) => !known.has(x));
check('B Bestand vollständig: keine unbekannte Quellzuweisung bzw. kein unbekannter Start/Sprung am Seitenelement', unknown.length === 0, unknown);
check('B Wachen verknüpft: prevDirectOk enthält die Sperre, origStartGuard enthält origDriveOk bzw. den Dateibeleg, M() steuert nur ein steuerbares Original',
  /const prevDirectOk = \(u\) => NATIVE_NET_START && prevTypeOk\(u\);/.test(src('230-player-vorschau.js')) &&
  /if \(!origDriveOk\(o\) && !origProvenFile\(o\) && !origBackOk\(o\)\) return false;/.test(s260.slice(s260.indexOf('function origStartGuard'), s260.indexOf('function handBack'))) &&
  /const M = \(\) => \(st\.mode === 'direct' \? drive : st\.mode === 'capture' && origDriveOk\(orig\) \? orig : isEarly\(\) \? early : vid\);/.test(src('130-player-aufbau.js')));
check('B Parken (Firefox): nur eine nachgewiesene Einzeldatei mit Netzadresse, ungeschützt und angehalten; zurück nur dieselbe Adresse, nie gestartet, nie eine andere Quelle',
  /if \(!GECKO \|\| typeof o\.getAttribute !== 'function'\) return false;/.test(src('063-firefox-original-parken.js')) &&
  /if \(!o\.paused \|\| o\.ended \|\| o\.error \|\| o\.mediaKeys \|\| !\/\^https\?:\/i\.test\(o\.currentSrc \|\| ''\) \|\| !origProvenFile\(o\)\) return false;/.test(src('063-firefox-original-parken.js')) &&
  /function origBackOk\(o\) \{ const p = parked\.get\(o\); return !!p && parkSame\(p\) && mediaTypeOf\(p\.src\) === 'file'; \}/.test(src('063-firefox-original-parken.js')) &&
  /if \(!parkSame\(p\)\) \{ parkEnd\(p\); return false; \}/.test(src('063-firefox-original-parken.js')) &&
  !/\.(play|load|fastSeek)\(|\.src\s*=[^=]|setAttribute\(\s*['"]src|srcObject = [^n]/.test(src('063-firefox-original-parken.js').split('\n').filter((l) => !/^\s*\/\//.test(l)).join('\n')));
check('B Bedienung beim Laden: Sprung am Seitenbild nur bei laufendem, belegtem Original und erreichbarer Stelle; der Griff early startet und verstellt es nie selbst',
  /function earlyLive\(t\) \{ return !!st\.bridge && \(!orig\.paused \|\| !!st\.bridge\.hold\) && !orig\.ended && origFullDrive\(\) && \(t === undefined \|\| reachable\(t\)\); \}/.test(src('170-player-laden.js')) &&
  /const early = \{/.test(src('130-player-aufbau.js')) && !/orig\.(play\(|pause\(|load\(|currentTime\s*=[^=])/.test(src('130-player-aufbau.js').split('const early = {')[1].split('const isEarly')[0]));
{
  // Belege des Direktmodus im echten Quelltext: Griff und Laufzeitbeleg (src/165, src/040) mit nachgebildeten Elementen
  const s165 = src('165-player-original.js'), s040 = src('040-quellen-netzwerk.js');
  const cut = (t, a, b) => { const i = t.indexOf(a), j = t.indexOf(b, i); if (i < 0 || j < 0) throw new Error('Abschnitt fehlt: ' + a); return t.slice(i, j); };
  const NOTE = (l) => l.map((u) => (Array.isArray(u) ? u : [u, 0])).map(([u, at, it]) => 'noteElemUrl(' + JSON.stringify(u) + ',' + JSON.stringify(it || 'video') + ',' + at + ');').join('');
  const run = (o) => {
    const ranges = (l) => ({ length: l.length, start: (i) => l[i][0], end: (i) => l[i][1] });
    const log = [], notes = [];
    let pos = o.at === undefined ? 20 : o.at;
    const orig = { srcObject: null, readyState: 4, duration: o.dur || 120, currentSrc: o.src || 'https://cdn.test/v', paused: true, ended: !!o.ended, buffered: ranges(o.buf || [[10, 40]]), seekable: ranges(o.seek || [[0, 120]]),
      played: { length: o.played === false ? 0 : 1 }, get currentTime() { return pos; }, set currentTime(t) { log.push('seek ' + t); pos = t; }, play() { log.push('play'); return Promise.resolve(); }, pause() { log.push('pause'); } };
    const ctx = { orig, URL, Date, st: { mode: 'direct' }, toast: (m) => notes.push(m), clamp: (x, a, b) => Math.max(a, Math.min(b, x)), origDriveOk: () => !!o.pageDriven, mediaSourceAllowed: () => o.allowed !== false,
      performance: { timeOrigin: 1000, now: () => 500 }, allVideos: () => o.vids || [], document: { addEventListener(n, f) { if (n === 'loadstart') o.onLoad = f; else if (n === 'loadedmetadata') o.onMeta = f; } }, dashUrlKey: (u) => String(u).split('#')[0], mediaTypeOf: () => o.type || '' };
    ctx.performance.now = () => o.now || 500;
    require('vm').createContext(ctx);
    require('vm').runInContext(cut(s040, '  const elemUrls = new Map()', '  function seeUrl(') + '\nelemWatch = ' + (o.watch !== false) + ';' + NOTE(o.urls || []) +
      cut(s165, '    function origFullDrive()', '    // Kommt dieses Ereignis') + '\nthis.drive = drive; this.full = origFullDrive;', ctx);
    // Verlauf: ['load'|'meta', Adresse, Zeit] und ['get', Adresse, Zeit]
    (o.flow || []).forEach(([k, u, at]) => {
      o.now = at; orig.videoWidth = 640;
      if (k === 'get') require('vm').runInContext('noteElemUrl(' + JSON.stringify(u) + ',"video",' + (1000 + at) + ')', ctx);
      else if (k === 'final') require('vm').runInContext('noteElemFinal(' + JSON.stringify(orig.currentSrc) + ',' + JSON.stringify(u) + ')', ctx);
      else (k === 'load' ? o.onLoad : o.onMeta)({ target: { tagName: 'VIDEO', currentSrc: u, videoWidth: at < 0 ? 0 : 640 } });
    });
    if (o.load) o.onLoad({ target: { tagName: 'VIDEO', currentSrc: o.load } });
    return { d: ctx.drive, full: ctx.full, log, notes };
  };
  const t = (n, o, act, want) => { const r = run(o); try { const p = act(r.d); if (p && p.catch) p.catch(() => {}); } catch (e) {} check('D ' + n, JSON.stringify(r.log) === JSON.stringify(want), { log: r.log, notes: r.notes }); };
  const own = ['https://cdn.test/v'], seg = ['https://cdn.test/v', 'https://cdn.test/s1.ts'];
  t('Einzeldatei belegt: Sprung überallhin', { urls: own }, (d) => { d.currentTime = 100; }, ['seek 100']);
  t('fremder Elementabruf gesehen (getarntes HLS): kein Sprung hinaus, nur bis an den Rand', { urls: seg }, (d) => { d.currentTime = 45; }, ['seek 39.7']);
  t('… weiter Sprung bleibt ganz aus', { urls: seg }, (d) => { d.currentTime = 100; }, []);
  t('… im geladenen Teil frei', { urls: seg }, (d) => { d.currentTime = 30; }, ['seek 30']);
  t('… „alles geladen“ ohne Listenadresse zählt nicht', { urls: seg, buf: [[0, 120]] }, (d) => { d.currentTime = 100; }, []);
  t('… „alles geladen“ bei .m3u8 zählt', { urls: seg, src: 'https://cdn.test/x.m3u8', type: 'hls', buf: [[0, 120]] }, (d) => { d.currentTime = 100; }, ['seek 100']);
  t('HLS-Beleg der Adresse: begrenzt', { urls: own, type: 'hls' }, (d) => { d.currentTime = 100; }, []);
  t('DASH-Beleg der Adresse: begrenzt', { urls: own, type: 'dash' }, (d) => { d.currentTime = 100; }, []);
  t('kein Beobachter: begrenzt', { urls: own, watch: false }, (d) => { d.currentTime = 100; }, []);
  t('Livestream (Dauer unendlich): begrenzt', { urls: own, dur: Infinity }, (d) => { d.currentTime = 100; }, []);
  t('unzulässige Quelle: begrenzt', { urls: own, allowed: false }, (d) => { d.currentTime = 100; }, []);
  t('mehr als 256 Adressen: begrenzt', { urls: Array.from({ length: 257 }, (_, i) => 'https://cdn.test/v' + i) }, (d) => { d.currentTime = 100; }, []);
  t('Seite liefert selbst (blob/srcObject): frei', { urls: seg, pageDriven: true }, (d) => { d.currentTime = 100; }, ['seek 100']);
  t('Server ohne Bereichsabrufe: kein Sprung an den Anfang', { urls: own, seek: [[0, 0]] }, (d) => { d.currentTime = 100; }, []);
  // Übergabe beim Schließen (src/260 origProvenFile): strenger als der Direktmodus – zusätzlich eigene Leseprobe dieser Adresse
  const proven = (o) => {
    const ctx = { performance: { timeOrigin: 1000, now: () => 500 }, allVideos: () => o.vids || [], document: { addEventListener(n, f) { if (n === 'loadstart') o.onLoad = f; } }, dashUrlKey: (u) => String(u).split('#')[0], mediaTypeOf: () => o.type || '',
      el: { srcObject: null, readyState: o.rs === undefined ? 4 : o.rs, duration: o.dur || 120, currentSrc: o.src || 'https://cdn.test/v' } };
    require('vm').createContext(ctx);
    return require('vm').runInContext(cut(s040, '  const elemUrls = new Map()', '  function seeUrl(') + '\nelemWatch = ' + (o.watch !== false) + ';' + NOTE(o.urls || own) +
      cut(s260, '  function origProvenFile(', '  // Stelle, an der du im Player') + '\norigProvenFile(el)', ctx);
  };
  for (const [n, o, want] of [['eigene Leseprobe und nur diese Adresse', { type: 'file' }, true], ['nur Endung .mp4', { type: 'claimed-file' }, false], ['Typ unbekannt', {}, false],
    ['HLS-Beleg', { type: 'hls' }, false], ['DASH-Beleg', { type: 'dash' }, false], ['Leseprobe MP4, Element holt aber Stücke (getarntes HLS)', { type: 'file', urls: seg }, false],
    ['kein Beobachter', { type: 'file', watch: false }, false], ['Livestream', { type: 'file', dur: Infinity }, false], ['nichts geladen', { type: 'file', rs: 0 }, false],
    ['zu viele Adressen', { type: 'file', urls: Array.from({ length: 257 }, (_, i) => 'https://cdn.test/v' + i) }, false]]) {
    check('E Übergabe: ' + n + ' → ' + (want ? 'Sprung erlaubt' : 'kein Sprung'), proven(o) === want);
  }
  // Was kein Veto ist (Startbild, andere Elemente, Ton, vor dieser Quelle) – und was eins bleibt
  const pic = 'https://cdn.test/bild.jpg', V = (o) => Object.assign({ tagName: 'VIDEO', currentSrc: '', poster: '' }, o);
  const F = (n, o, want) => { const r = run(Object.assign({ type: '' }, o)); check('F Beleg „eine Datei“: ' + n + ' → ' + (want ? 'frei' : 'begrenzt'), r.full() === want); };
  F('Startbild eines Videoelements', { urls: own.concat(pic), vids: [V({ poster: pic })] }, true);
  F('dasselbe Bild ohne Element, an dem es steht', { urls: own.concat(pic) }, false);
  F('Stück als Startbild ausgegeben', { urls: seg, vids: [V({ poster: 'https://cdn.test/s1.ts' })] }, false);
  F('Unterliste als Startbild ausgegeben', { urls: own.concat('https://cdn.test/a.m3u8'), vids: [V({ poster: 'https://cdn.test/a.m3u8' })] }, false);
  F('Quelle eines anderen Videoelements', { urls: own.concat('https://cdn.test/clip.mp4'), vids: [V({ currentSrc: 'https://cdn.test/clip.mp4' })] }, true);
  F('Tonelement', { urls: own.concat([['https://cdn.test/ton.mp3', 0, 'audio']]) }, true);
  F('Abruf vor dem ersten Laden dieser Quelle', { urls: own.concat([['https://cdn.test/s1.ts', 1400]]), load: 'https://cdn.test/v' }, true);
  F('Abruf danach', { urls: own.concat([['https://cdn.test/s1.ts', 1600]]), load: 'https://cdn.test/v' }, false);
  F('davor und noch einmal danach', { urls: own.concat([['https://cdn.test/s1.ts', 1400], ['https://cdn.test/s1.ts', 1600]]), load: 'https://cdn.test/v' }, false);
  F('Ladebeginn dieser Quelle unbekannt', { urls: own.concat([['https://cdn.test/s1.ts', 1]]) }, false);
  // Weiterleitung: Startadresse einmal, danach nur noch das Ziel
  const U = own[0], Z = 'https://x.test/rc.php?t=1', L0 = ['load', U, 10], G0 = ['get', U, 11], M0 = ['meta', U, 100];
  F('Weiterleitungsziel erst nach dem Bild', { flow: [L0, G0, M0, ['get', Z, 200], ['get', Z, 300]] }, true);
  F('dasselbe Ziel mit neuem Zeitstempel', { flow: [L0, G0, M0, ['get', Z, 200], ['get', 'https://x.test/rc.php?t=2', 300]] }, true);
  F('zwei verschiedene Ziele nach dem Bild', { flow: [L0, G0, M0, ['get', Z, 200], ['get', 'https://x.test/s2.ts', 300]] }, false);
  F('fremde Adresse schon vor dem Bild (HLS)', { flow: [L0, G0, ['get', Z, 50], M0, ['get', Z, 200]] }, false);
  F('Bildzeit unbekannt', { flow: [L0, G0, ['get', Z, 200]] }, false);
  F('Ladebeginn unbekannt', { flow: [G0, M0, ['get', Z, 200]] }, false);
  F('vor dem Bild, aber eigener Abruf kam genau dort an (Index am Dateiende)', { flow: [L0, G0, ['get', Z, 50], M0, ['final', 'https://x.test/rc.php?t=9', 120]] }, true);
  F('… Ziel gesehen, dazu Stücke (weitergeleitete HLS-Liste)', { flow: [L0, G0, ['get', Z, 40], ['get', 'https://x.test/s0.ts', 50], M0, ['final', Z, 120]] }, false);
  F('… eigener Abruf kam woanders an (Liste mit Bereichen einer Datei)', { flow: [L0, G0, ['get', Z, 50], M0, ['final', 'https://x.test/anders.php', 120]] }, false);
  F('andere Qualität: frühere Weiterleitung derselben Seite belegt', { flow: [['load', 'https://cdn.test/a', 1], ['get', 'https://cdn.test/a', 2], ['meta', 'https://cdn.test/a', 5], ['get', 'https://x.test/a.php', 7], L0, G0, M0, ['get', Z, 200]] }, true);
  F('frühere Quelle war HLS', { flow: [['load', 'https://cdn.test/a', 1], ['get', 'https://x.test/s0.ts', 3], ['meta', 'https://cdn.test/a', 5], L0, G0, M0, ['get', Z, 200]] }, false);
  t('unbelegt, von der Seite schon gespielt: Fortsetzen', { urls: seg }, (d) => d.play(), ['play']);
  t('unbelegt, nie gespielt: kein Start', { urls: seg, played: false, at: 0 }, (d) => d.play(), []);
  t('unbelegt, am Ende, Anfang nicht geladen: kein Neustart', { urls: seg, ended: true, at: 120, buf: [[100, 120]] }, (d) => d.play(), []);
}
check('B Spiegeln: angehaltenes, nicht steuerbares Original → schließen statt starten (useCapture)',
  /if \(orig\.paused && \(\(originalUrl && !origSourceAllowed\(st, originalUrl, playbackAllowed\)\) \|\| !origDriveOk\(orig\)\)\) \{/.test(src('170-player-laden.js')));
check('B Rückweg (handBack/resume): nicht steuerbares Original – keine Probe, kein Start',
  /if \(placed && may\(\)\) \{ start\(\); return; \}\n\s*if \(!origDriveOk\(o\)\) return;/.test(s260));
check('B Rückweg: Typprobe nur, wenn das Element nachweislich eine einzelne Datei lädt; Sprung nur mit gültiger Entscheidung und erreichbarer Stelle',
  /if \(!NATIVE_NET_START && !origDriveOk\(o\) && elemLoadsOneFile\(o\) && \(type === 'claimed-file' \|\| type === ''\)\) \{\n\s*mediaProbe\(o\.currentSrc, st\.sess\)/.test(s260) &&
  /if \(!may\(\) \|\| !\(origDriveOk\(o\) \|\| inReach\(\)\)\) return false;/.test(s260));
check('B keine Eingrenzungsaufrufe mehr im Inhaltsskript (kadri-scope ruhend)', !files.some((f) => src(f).split('\n').some((l) => !/^\s*\/\//.test(l) && /kadri-scope|scopeHook\(|nativeScopeClaim/.test(l))));

// ---------- Teil C ----------
for (const d of ['chrome', 'firefox', 'test']) {
  const dir = path.join(ROOT, 'dist', d);
  if (!fs.existsSync(path.join(dir, 'content.js'))) { console.log('INFO dist/' + d + ' nicht gebaut – übersprungen'); continue; }
  const c = fs.readFileSync(path.join(dir, 'content.js'), 'utf8');
  const pre = fs.existsSync(path.join(dir, 'prelude.js')) ? fs.readFileSync(path.join(dir, 'prelude.js'), 'utf8') : '';
  const kadri = /const __KADRI__ = true;/.test(c) || /const __KADRI__ = true;/.test(pre);
  check('C dist/' + d + ': __KADRI__ = true, NATIVE_NET_START = !IS_KADRI (gesperrt)', kadri && /const NATIVE_NET_START = !IS_KADRI;/.test(c));
}
console.log('RESULT h2b_native_decision ' + (fail ? 'FAIL' : 'PASS') + ' ' + pass + '/' + (pass + fail));
process.exit(fail ? 1 : 0);
