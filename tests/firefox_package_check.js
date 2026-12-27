// Firefox-Pakete: Die normale Fassung hat keinen Kanal zu Kadri Helper. Den gibt es nur im gesonderten Testpaket
// (tools/build.js --firefox-helfer), und dort ist er derselbe wie in Chrome. Gebaut wird in einer Kopie, dist/ bleibt unberührt.
//   node tests/firefox_package_check.js
'use strict';
const fs = require('fs'), os = require('os'), path = require('path');
const { execFileSync, spawnSync } = require('child_process');
const ROOT = path.join(__dirname, '..');
process.exitCode = 3;
const said = [];
const say = (ok, name, info) => { said.push(!!ok); console.log((ok ? 'OK   ' : 'FAIL ') + name + (ok || info === undefined ? '' : '  – ' + JSON.stringify(info).slice(0, 400))); };
const T = fs.mkdtempSync(path.join(os.tmpdir(), 'kadri-ff-'));
try {
  for (const d of ['src', 'chrome', 'firefox', 'firefox-helfer', 'channel', 'vendor', 'tools', 'package.json', 'LICENSE']) fs.cpSync(path.join(ROOT, d), path.join(T, d), { recursive: true });
  const build = (...a) => execFileSync(process.execPath, ['tools/build.js', ...a], { cwd: T, stdio: 'pipe' });
  const D = path.join(T, 'dist'), rd = (...p) => fs.readFileSync(path.join(D, ...p), 'utf8'), has = (...p) => fs.existsSync(path.join(D, ...p));
  const all = (dir, at = '') => fs.readdirSync(path.join(dir, at), { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? all(dir, path.join(at, e.name)) : [path.join(at, e.name)])).sort();
  build();
  say(!has('firefox-helfer') && !fs.readdirSync(D).some((f) => /helfer/.test(f)), 'normaler Bau erzeugt kein Testpaket', fs.readdirSync(D));
  const plain = all(path.join(D, 'firefox')).map((f) => f + ':' + fs.readFileSync(path.join(D, 'firefox', f)).toString('base64')).join('|');
  build('--firefox-helfer', '--test-firefox');
  say(plain === all(path.join(D, 'firefox')).map((f) => f + ':' + fs.readFileSync(path.join(D, 'firefox', f)).toString('base64')).join('|'), 'normale Firefox-Fassung ist mit und ohne Testpaket bytegleich');
  const bad = (dir) => all(path.join(D, dir)).filter((f) => /channel|wasm|kanal/.test(f));
  say(!bad('firefox').length && !/const KADRI_(?:HELPER|DOWNLOAD) =|t !== 'kadri-dash-still'/.test(rd('firefox', 'content.js')), 'normale Fassung: kein Kanal, kein Weg dorthin', bad('firefox'));
  say(JSON.parse(rd('firefox', 'manifest.json')).background.scripts.join() === 'psl.js,background.js', 'normale Fassung: Hintergrund unverändert');
  const mf = JSON.parse(rd('firefox', 'manifest.json')), mh = JSON.parse(rd('firefox-helfer', 'manifest.json'));
  say(JSON.stringify(mf.permissions) === JSON.stringify(mh.permissions) && !mh.content_security_policy && JSON.stringify(mf.content_scripts) === JSON.stringify(mh.content_scripts), 'Testpaket: dieselben Berechtigungen, keine weitere', mh.permissions);
  say(mh.name === 'Kadri Firefox-Test' && mh.browser_specific_settings.gecko.id === 'kadri-firefox-test@owndot' && mf.browser_specific_settings.gecko.id === 'kadri@owndot', 'Testpaket: eigener Name, eigene Kennung');
  say(mh.background.scripts.join() === 'psl.js,background.js,background-kanal.js,channel/kadri_pairing_poc.js,channel/channel-store.js,channel/channel-transport.js,channel/channel-session.js,channel/channel-downloads.js,channel/channel-service.js', 'Testpaket: Wächter vor dem Kanal geladen', mh.background.scripts);
  say(all(path.join(D, 'firefox-helfer', 'channel')).join() === all(path.join(D, 'chrome', 'channel')).join() && all(path.join(D, 'chrome', 'channel')).every((f) => fs.readFileSync(path.join(D, 'chrome', 'channel', f)).equals(fs.readFileSync(path.join(D, 'firefox-helfer', 'channel', f)))), 'Testpaket: Kanal und WASM-Kern bytegleich mit Chrome');
  const cut = (t, a, b) => { const i = t.indexOf(a), j = t.indexOf(b, i); return i < 0 || j < 0 ? '' : t.slice(i, j); };
  const x = cut(rd('chrome', 'content.js'), '    // ---------- Kadri Helper: nur Steuerbefehle', '    // ---------- Oberfläche eingebetteter'), y = cut(rd('firefox-helfer', 'content.js'), '    // ---------- Kadri Helper: nur Steuerbefehle', '    // DASH: unmittelbar');
  say(x.length > 1000 && x === y, 'Testpaket: Steuerbefehle und Downloads wörtlich wie in Chrome', [x.length, y.length]);
  say((rd('firefox-helfer', 'content.js').match(/m\.t !== 'kadri-dash-still'/g) || []).length === 1, 'Testpaket: Rückfrage vor dem DASH-Versand genau einmal');
  for (const f of ['options.js', 'popup.js', 'common-ui.js']) say(rd('chrome', f) === rd('firefox-helfer', f), 'Testpaket: ' + f + ' wie in Chrome');
  const guard = require(path.join(ROOT, 'tools', 'artifact-guard.js')).productProblems;
  say(!guard(path.join(D, 'firefox-helfer')).length && guard(path.join(D, 'test-firefox-helfer')).length > 0, 'Testpaket ohne Test-Öffnungen; der Wächter erkennt sie in der Prüffassung');
  // Gegenprobe: Lassen sich die Stücke in chrome/prelude.js nicht mehr eindeutig finden, bricht der Bau ab und lässt nichts zurück
  const pre = path.join(T, 'chrome', 'prelude.js'); fs.writeFileSync(pre, fs.readFileSync(pre, 'utf8').replace('// ---------- Kadri Helper: nur Steuerbefehle', '// ---------- Kadri Helper: anders'));
  const r = spawnSync(process.execPath, ['tools/build.js', '--firefox-helfer'], { cwd: T, encoding: 'utf8' });
  say(r.status === 1 && !has('firefox-helfer') && !has('firefox'), 'Gegenprobe: unklare Stelle → Bau bricht ab, keine Ausgabe', [r.status, r.stderr]);
  const pass = said.filter(Boolean).length;
  console.log('ERGEBNIS: %d von %d', pass, said.length);
  process.exitCode = pass === said.length ? 0 : 1;
} finally { fs.rmSync(T, { recursive: true, force: true }); }
