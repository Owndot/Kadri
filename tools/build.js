#!/usr/bin/env node
// Baut die Erweiterung Kadri aus
//   src/*.js        – gemeinsame und Kadri-spezifische Skriptteile (tools/sync-src.sh vergleicht nur)
//   chrome/, firefox/ – je Browser eine eigene, vollständige Erweiterung (manifest.json, background.js, prelude.js =
//                       Ersatz für die Werkzeuge des Userscript-Managers, epilogue.js = Start, Menü, Einstellungsseite …)
//   vendor/hls.min.js
// nach
//   dist/chrome/   (Vivaldi, Chrome, Edge … – Manifest V3)   + dist/kadri-chrome-<version>.zip
//   dist/firefox/  (Firefox, auch Android – Manifest V2)      + dist/kadri-firefox-<version>.zip
//
//   node tools/build.js          → bauen
//   node tools/build.js --test   → zusätzlich dist/test/ (offenes Shadow-DOM + Markierung, nur für die Tests)
//   node tools/build.js --firefox-helfer → zusätzlich dist/firefox-helfer/ + ZIP: Firefox-TESTPAKET mit Kadri Helper (eigene
//                                  Kennung und eigener Name). dist/firefox bleibt immer ohne Kanal.
'use strict';
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const ROOT = path.join(__dirname, '..');
const PKG = JSON.parse(fs.readFileSync(path.join(ROOT, 'package.json'), 'utf8'));
const VERSION = PKG.version;
const DIST = path.join(ROOT, 'dist');

// ---------- Bauhygiene (H1-NOGO N-H1-3) ----------
// Zuerst ALLE Ausgaben eines früheren Laufs entfernen; gebaut wird in einen frischen Staging-Ordner, nach dist/ kommt
// erst nach bestandenem Wächter und Syntaxprüfung aller Fassungen. Endet der Lauf mit einem Fehler (Abbruch, Ausnahme,
// Wächterbefund), bleibt weder ein ZIP noch ein Fassungsordner zurück – auch kein veralteter.
// A2-4 (Re-Audit eb50d21): Abbruch per Signal (auch SIGKILL) und Parallelbau.
//  - Bausperre dist/.build-lock: atomar mit Inhalt angelegt (link einer fertigen Datei – nie eine leere Sperre sichtbar).
//    Ein zweiter gleichzeitiger Lauf bricht ab, OHNE dist/ anzufassen (Exit 1). Eine Sperre eines nicht mehr laufenden
//    Prozesses (Lauf wurde getötet) wird übernommen.
//  - Alte Ausgaben werden zuerst per rename in einen .build-*-Ordner verschoben (je Ausgabe atomar) und erst dann gelöscht:
//    Ein Abbruch hinterlässt keinen halb gelöschten Fassungsordner, höchstens .build-*-Reste, die der nächste Lauf entfernt.
//  - Ehrliche Grenze: Mehrere Einträge (Ordner, ZIPs) lassen sich nicht in EINEM Schritt tauschen; zwischen den einzelnen
//    rename-Aufrufen (Mikrosekunden) kann ein SIGKILL eine Teilmenge vollständiger Einträge hinterlassen.
const OUTPUTS = ['chrome', 'firefox', 'test', 'test-firefox', 'firefox-helfer', 'test-firefox-helfer'];
const STAGE = path.join(DIST, '.build-' + process.pid);
const LOCK = path.join(DIST, '.build-lock');
function rmrf(p) { fs.rmSync(p, { recursive: true, force: true }); }
function alive(pid) { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } }
let locked = false;
function lock() {
  fs.mkdirSync(DIST, { recursive: true });
  const tmp = path.join(DIST, '.build-lock-' + process.pid);
  fs.writeFileSync(tmp, String(process.pid));
  let why = 'Bausperre nicht erhältlich';
  for (let i = 0; i < 3 && !locked; i++) {
    try { fs.linkSync(tmp, LOCK); locked = true; break; } catch (e) { if (e.code !== 'EEXIST') { why = String(e.message || e); break; } }
    let pid = 0;
    try { pid = parseInt(fs.readFileSync(LOCK, 'utf8'), 10) || 0; } catch (e) { continue; }   // gerade freigegeben: neu versuchen
    if (pid && pid !== process.pid && alive(pid)) { why = 'ein anderer Bau läuft (pid ' + pid + ', Sperre dist/.build-lock)'; break; }
    try { if (parseInt(fs.readFileSync(LOCK, 'utf8'), 10) === pid) fs.unlinkSync(LOCK); } catch (e) {}   // verwaist: übernehmen
  }
  try { fs.unlinkSync(tmp); } catch (e) {}
  if (!locked) { console.error('Bau abgebrochen: ' + why + '; dist/ bleibt unverändert.'); process.exit(1); }
}
function unlock() {
  if (!locked) return;
  locked = false;
  try { if (parseInt(fs.readFileSync(LOCK, 'utf8'), 10) === process.pid) fs.unlinkSync(LOCK); } catch (e) {}
}
function cleanOutputs() {
  let all = [];
  try { all = fs.readdirSync(DIST); } catch (e) { return; }
  const trash = path.join(DIST, '.build-' + process.pid + '-alt');
  const old = all.filter((f) => OUTPUTS.includes(f) || /^kadri-.*\.zip$/.test(f));
  if (old.length) {
    fs.mkdirSync(trash, { recursive: true });
    for (const f of old) fs.renameSync(path.join(DIST, f), path.join(trash, f));
  }
  // Reste früherer (abgebrochener) Läufe und der eigene Papierkorb; nie die Sperre und nie der eigene Staging-Ordner
  for (const f of fs.readdirSync(DIST)) {
    if (!/^\.build-/.test(f) || f === '.build-lock' || path.join(DIST, f) === STAGE) continue;
    if (/^\.build-lock-\d+$/.test(f) && alive(+f.slice(12))) continue;   // Sperrvorlage eines laufenden Prozesses
    rmrf(path.join(DIST, f));
  }
}
lock();
process.on('exit', (code) => {
  if (code && locked) { try { rmrf(STAGE); cleanOutputs(); } catch (e) {} }
  unlock();
});
cleanOutputs();

// ---------- Skript aus src/ ----------
const parts = fs.readdirSync(path.join(ROOT, 'src')).filter((f) => /^\d{3}-[\w-]+\.js$/.test(f)).sort();
if (!parts.length) { console.error('Keine Teile in src/'); process.exit(1); }
let body = parts.map((f) => fs.readFileSync(path.join(ROOT, 'src', f), 'utf8')).join('');
const base = (body.match(/^\/\/ @version\s+(\S+)/m) || [])[1] || '?';

// Stellen, die in der Erweiterung anders sind. Jede MUSS genau einmal vorkommen – sonst bricht der Bau ab
// (dann hat sich src/ geändert und die Stelle muss hier angepasst werden).
function swap(text, from, to, what) {
  const n = from instanceof RegExp ? (text.match(new RegExp(from.source, from.flags.includes('g') ? from.flags : from.flags + 'g')) || []).length : text.split(from).length - 1;
  if (n !== 1) { console.error('Bau abgebrochen: Stelle „' + what + '“ kommt ' + n + '× vor (erwartet 1×).'); process.exit(1); }
  return text.replace(from, to);
}
body = swap(body, /^\/\/ ==UserScript==[\s\S]*?\/\/ ==\/UserScript==\n/m, '', 'Kopf des Userscripts');
body = swap(body, "'Video-Assistent · Diagnose'", "'Kadri · Diagnose'", 'Titel der Diagnose');
body = swap(body, "'Video-Assistent " + base + "'", "'Kadri ' + KADRI_VERSION + ' (Basis " + base + ")'", 'Version in der Diagnose');

// ---------- Standardwerte für Menü und Einstellungsseite (aus dem Skript gelesen, damit nichts auseinanderläuft) ----------
function defaults() {
  const src = fs.readFileSync(path.join(ROOT, 'src', '020-einstellungen-sprache.js'), 'utf8');
  const a = src.indexOf('const CONFIG = {'), b = src.indexOf('\n  };', a);
  const keysM = /const SETTING_KEYS = \[([\s\S]*?)\];/.exec(src);
  if (a < 0 || b < 0 || !keysM) { console.error('Bau abgebrochen: CONFIG/SETTING_KEYS in src/020 nicht gefunden'); process.exit(1); }
  const cfg = require('vm').runInNewContext('(' + src.slice(a + 'const CONFIG = '.length, b + 4).replace(/;\s*$/, '') + ')', {});
  const keys = (keysM[1].match(/'([A-Za-z]+)'/g) || []).map((x) => x.slice(1, -1));
  const out = {};
  keys.forEach((k) => { if (!(k in cfg)) { console.error('Bau abgebrochen: Einstellung ' + k + ' ohne Standardwert'); process.exit(1); } out[k] = cfg[k]; });
  return '// beim Bau aus src/020-einstellungen-sprache.js erzeugt\nconst KADRI_DEFAULTS = ' + JSON.stringify(out, null, 1) + ';\n';
}

// H1-Vertragsabschluss: Das Inhaltsskript entscheidet „eigene Site?“ (Sitzungswunsch der Aufrufer) mit DERSELBEN Public
// Suffix List wie der Hintergrund – vendor/psl.js byteweise unverändert eingebettet (tests/psl_release_check.js prüft das),
// erst beim ersten Aufruf ausgewertet. Sichtbar im Skript als pslBase(host); baseDomain (src/070) nutzt sie.
function pslInline() {
  const src = fs.readFileSync(path.join(ROOT, 'vendor', 'psl.js'), 'utf8');
  return '\n  // ===== Public Suffix List (vendor/psl.js, unverändert; siehe tools/build.js pslInline) =====\n' +
    '  let kadriPslCache = null;\n  const kadriPsl = () => kadriPslCache || (kadriPslCache = (function () {\n' + src +
    '\n  return { pslBase, pslBoundary };\n  })());\n  const pslBase = (host) => kadriPsl().pslBase(host);\n  // ===== Ende Public Suffix List =====\n';
}
// Firefox-Testpaket mit Kadri Helper: Das Inhaltsskript bekommt dieselben drei Stücke wie in Chrome, wörtlich aus
// chrome/prelude.js (Steuerbefehle, Downloads, Rückfrage vor dem DASH-Versand) – so können beide nicht auseinanderlaufen.
function helperPrelude(pre) {
  const src = fs.readFileSync(path.join(ROOT, 'chrome', 'prelude.js'), 'utf8');
  const cut = (from, to) => {
    const a = src.indexOf(from), b = src.indexOf(to, a + 1);
    if (a < 0 || b < 0 || src.indexOf(from, a + 1) >= 0) { console.error('Bau abgebrochen: Stelle „' + from.trim() + '“ in chrome/prelude.js nicht eindeutig'); process.exit(1); }
    return src.slice(a, b);
  };
  const part = cut('    // ---------- Kadri Helper: nur Steuerbefehle', '    // ---------- Oberfläche eingebetteter Videos') +
    cut('    // DASH: unmittelbar vor dem Versand fragt der Hintergrund', '    // Erweiterungsmenü: Stand von');
  return swap(pre, '    // ---------- Oberfläche eingebetteter Videos', () => part + '    // ---------- Oberfläche eingebetteter Videos', 'Kadri Helper im Inhaltsskript (Firefox-Testpaket)');
}
function content(target, test, helper) {
  let b = body;
  if (test) {
    // nur für die Tests: Oberfläche von außen erreichbar (wie PRE im Userscript-Test) und markiert
    b = swap(b, "root = hostEl.attachShadow({ mode: 'closed' });", "root = hostEl.attachShadow({ mode: 'open' }); hostEl.setAttribute('data-kadri-test', '');", 'Shadow-DOM (Test)');
    // nur für die Tests: die Seite kann Anfragen über Kadri stellen lassen (wie das Skript es tut) – so prüfen die
    // Tests die Schutzregeln des Hintergrunds mit echten Anfragen aus einem Tab
    b += "\n    const __kadriTestRequests = new Map(); window.addEventListener('message', (e) => { const d = e.data; if (!d || e.source !== window) return; if (d.kadriTestAbort) { const q = __kadriTestRequests.get(d.kadriTestAbort); if (q) q.abort(); return; } if (!d.kadriTestXhr) return; const o = d.kadriTestXhr;" +
      " const back = (r) => { __kadriTestRequests.delete(o.id); window.postMessage({ kadriTestRes: Object.assign({ id: o.id }, r) }, '*'); };" +
      " const req = GM_xmlhttpRequest(Object.assign({}, o, { onload: (r) => back({ status: r.status, text: r.responseText, finalUrl: r.finalUrl })," +
      " onerror: (r) => back({ error: (r && (r.error || r.statusText)) || 'Fehler', code: (r && r.kadriError) || '' }), ontimeout: () => back({ error: 'timeout' }), onabort: () => back({ error: 'aborted' }) })); __kadriTestRequests.set(o.id, req); });\n";
  }
  let pre = fs.readFileSync(path.join(ROOT, target, 'prelude.js'), 'utf8').replace("(function () {\n  'use strict';", "(function () {\n  'use strict';\n  const KADRI_VERSION = " + JSON.stringify(VERSION) + ';' + pslInline());
  if (helper) pre = helperPrelude(pre);
  const epi = fs.readFileSync(path.join(ROOT, target, 'epilogue.js'), 'utf8');
  return '// Kadri ' + VERSION + ' – gebaut aus dem Skript ' + base + ' (siehe Repository). Lizenz: GPL-3.0\n' + pre + b + epi;
}

// ---------- Manifeste: je Browser ein eigener Ordner mit eigener manifest.json (Version wird beim Bau eingesetzt) ----------
function manifestOf(target) {
  const t = fs.readFileSync(path.join(ROOT, target, 'manifest.json'), 'utf8');
  if (t.split('__VERSION__').length !== 2) { console.error('Bau abgebrochen: ' + target + '/manifest.json braucht genau einmal __VERSION__'); process.exit(1); }
  return JSON.parse(t.replace('__VERSION__', VERSION));
}

// Firefox-Testpaket mit Kadri Helper: eigene Kennung und eigener Name (neben einer normalen Fassung installierbar), dazu
// Kanal und Netzausnahme im Hintergrund – keine weitere Berechtigung
function helperManifest() {
  const m = manifestOf('firefox');
  m.name = 'Kadri Firefox-Test';
  m.browser_specific_settings.gecko.id = 'kadri-firefox-test@owndot';
  m.background.scripts.push('background-kanal.js', ...['kadri_pairing_poc.js', ...CHANNEL_JS.filter((x) => x !== 'kadri_pairing_poc.js')].map((f) => 'channel/' + f));
  return m;
}

// ---------- schreiben ----------
// target: Quell-Ordner (chrome/ oder firefox/) – alles darin kommt mit, außer prelude.js/epilogue.js (→ content.js)
// helper: nur das Firefox-Testpaket mit Kadri Helper
function write(dir, target, test, helper) {
  const SRC = path.join(ROOT, target);
  rmrf(dir); fs.mkdirSync(path.join(dir, 'icons'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'manifest.json'), JSON.stringify(helper ? helperManifest() : manifestOf(target), null, 2) + '\n');
  fs.writeFileSync(path.join(dir, 'content.js'), content(target, test, helper));
  const own = fs.readdirSync(SRC).filter((f) => !['manifest.json', 'prelude.js', 'epilogue.js', 'icons'].includes(f));
  for (const f of own) fs.copyFileSync(path.join(SRC, f), path.join(dir, f));
  fs.writeFileSync(path.join(dir, 'defaults.js'), DEFAULTS);
  fs.copyFileSync(path.join(ROOT, 'vendor', 'hls.min.js'), path.join(dir, 'hls.min.js'));
  fs.copyFileSync(path.join(ROOT, 'vendor', 'hls.LICENSE'), path.join(dir, 'hls.LICENSE'));
  fs.copyFileSync(path.join(ROOT, 'vendor', 'psl.js'), path.join(dir, 'psl.js'));
  fs.copyFileSync(path.join(ROOT, 'vendor', 'psl.LICENSE'), path.join(dir, 'psl.LICENSE'));
  fs.copyFileSync(path.join(ROOT, 'LICENSE'), path.join(dir, 'LICENSE'));
  for (const s of [16, 32, 48, 128]) fs.copyFileSync(path.join(SRC, 'icons', s + '.png'), path.join(dir, 'icons', s + '.png'));
  if (target === 'chrome' || helper) copyChannel(dir);
  // page.js (kleines Skript in der Seite) und sub.js (Wächter in eingebetteten Fenstern) sind in beiden Fassungen dieselben
  if (target === 'firefox') for (const f of ['page.js', 'sub.js']) fs.copyFileSync(path.join(ROOT, 'chrome', f), path.join(dir, f));
  // Menü und Einstellungen mit Kopplung und Downloads: dieselben wie in Chrome
  if (helper) {
    for (const f of ['common-ui.js', 'options.js', 'popup.js']) fs.copyFileSync(path.join(ROOT, 'chrome', f), path.join(dir, f));
    fs.copyFileSync(path.join(ROOT, 'firefox-helfer', 'background-kanal.js'), path.join(dir, 'background-kanal.js'));
  }
  // H1 P3-1: Produktfassungen ohne jede Test-Öffnung (offenes Shadow-DOM, Markierung, Seitenbrücke) – sonst Abbruch
  if (!test) {
    const bad = require(path.join(__dirname, 'artifact-guard.js')).productProblems(dir);
    if (bad.length) { rmrf(dir); console.error('Bau abgebrochen: Produktfassung ' + dir + ' enthält Test-Öffnungen (Ausgabe entfernt):\n  ' + bad.join('\n  ')); process.exit(1); }
  }
  // Syntax prüfen (alle Skripte)
  for (const f of fs.readdirSync(dir).filter((x) => /\.js$/.test(x) && x !== 'hls.min.js').concat(target === 'chrome' || helper ? CHANNEL_JS.map((x) => path.join('channel', x)) : [])) {
    try { execFileSync(process.execPath, ['--check', path.join(dir, f)], { stdio: 'pipe' }); }
    catch (e) { console.error('Syntaxfehler in ' + f + ':\n' + String(e.stderr || e.message)); process.exit(1); }
  }
}
// Sicherer Kanal zur Helfer-App (Chrome/Vivaldi): Kanal-Module und der geprüfte WASM-Kern (vendor/kadri-pairing-poc,
// Herkunft in PROVENANCE.md/SOURCE). background.js lädt sie mit importScripts. dist/firefox hat den Kanal nicht, nur das
// gesonderte Testpaket (--firefox-helfer): dort stehen sie im Manifest.
const CHANNEL_JS = ['channel-store.js', 'channel-transport.js', 'channel-session.js', 'channel-downloads.js', 'channel-service.js', 'kadri_pairing_poc.js'];
function copyChannel(dir) {
  const CH = path.join(ROOT, 'channel'), VW = path.join(ROOT, 'vendor', 'kadri-pairing-poc');
  fs.mkdirSync(path.join(dir, 'channel'));
  for (const f of CHANNEL_JS.filter((x) => x !== 'kadri_pairing_poc.js')) fs.copyFileSync(path.join(CH, f), path.join(dir, 'channel', f));
  for (const f of ['kadri_pairing_poc.js', 'kadri_pairing_poc_bg.wasm', 'PROVENANCE.md']) fs.copyFileSync(path.join(VW, f), path.join(dir, 'channel', f));
}
function zip(dir, out) {
  rmrf(out);
  execFileSync('zip', ['-qr9X', out, '.'], { cwd: dir });
}
const DEFAULTS = defaults();
fs.mkdirSync(STAGE, { recursive: true });
write(path.join(STAGE, 'chrome'), 'chrome', false);
write(path.join(STAGE, 'firefox'), 'firefox', false);
zip(path.join(STAGE, 'chrome'), path.join(STAGE, 'kadri-chrome-' + VERSION + '.zip'));
zip(path.join(STAGE, 'firefox'), path.join(STAGE, 'kadri-firefox-' + VERSION + '.zip'));
if (process.argv.includes('--test')) write(path.join(STAGE, 'test'), 'chrome', true);

// Firefox-Fassung mit denselben Test-Öffnungen (nur für den Firefox-Test der Schutzregeln, tests/firefox_dnr_scope.py)
if (process.argv.includes('--test-firefox')) write(path.join(STAGE, 'test-firefox'), 'firefox', true);
if (process.argv.includes('--firefox-helfer')) {
  write(path.join(STAGE, 'firefox-helfer'), 'firefox', false, true);
  zip(path.join(STAGE, 'firefox-helfer'), path.join(STAGE, 'kadri-test-firefox-helfer-' + VERSION + '.zip'));
  if (process.argv.includes('--test-firefox')) write(path.join(STAGE, 'test-firefox-helfer'), 'firefox', true, true);
}
// Veröffentlichen erst jetzt: alle Fassungen gebaut, Produktfassungen vom Wächter geprüft, alle Skripte syntaktisch geprüft
for (const f of fs.readdirSync(STAGE)) fs.renameSync(path.join(STAGE, f), path.join(DIST, f));
rmrf(STAGE);
console.log('Gebaut: Kadri ' + VERSION + ' (Skript ' + base + ', ' + parts.length + ' Teile) → dist/chrome, dist/firefox' + (process.argv.includes('--test') ? ', dist/test' : '') + (process.argv.includes('--firefox-helfer') ? ', dist/firefox-helfer (Testpaket)' : ''));
