// H1-NOGO N-H1-2/N-H1-3: Artefaktwächter (leere/ungültige Inhalte, Manifest und Verweise) und Bauhygiene (Bau in frischen
// Staging-Ordnern, Veröffentlichung nach dist/ erst nach bestandenem Wächter; nach jedem Abbruch kein ZIP und kein
// ungeprüfter Ordner – auch keine veralteten des Vorlaufs).
//   node tests/h1n_guard_build_check.js
// Arbeitet nur in Wegwerfkopien (os.tmpdir) des Arbeitsbaums (git ls-files), nie in dist/ des Repos.
// Exitcode: 0 nur bei vollständigem Lauf ohne FAIL, 1 bei FAIL, 3 unvollständig.
'use strict';
const fs = require('fs'), path = require('path'), os = require('os'), { execFileSync, spawnSync } = require('child_process');
process.exitCode = 3;
const ROOT = path.join(__dirname, '..');
const out = [];
const ok = (name, cond, info) => { out.push(!!cond); console.log((cond ? 'OK   ' : 'FAIL ') + name + (cond ? '' : '  – ' + JSON.stringify(info))); };
const tmp = (p) => fs.mkdtempSync(path.join(os.tmpdir(), p));
const guardOf = (root) => { delete require.cache[require.resolve(path.join(root, 'tools', 'artifact-guard.js'))]; return require(path.join(root, 'tools', 'artifact-guard.js')); };

// ---------- Wächter: Einheit auf einer sauberen Produktfassung (frisch gebaut in einer Kopie) ----------
function copyTree() {
  const d = tmp('kadri-h1n-wt-');
  const list = execFileSync('git', ['ls-files', '-z'], { cwd: ROOT }).toString().split('\0').filter(Boolean);
  for (const f of list) {
    if (!fs.existsSync(path.join(ROOT, f))) continue;
    fs.mkdirSync(path.dirname(path.join(d, f)), { recursive: true });
    fs.copyFileSync(path.join(ROOT, f), path.join(d, f));
  }
  return d;
}
const build = (d, args = []) => spawnSync(process.execPath, [path.join(d, 'tools', 'build.js')].concat(args), { cwd: d, encoding: 'utf8' });
const ls = (p) => { try { return fs.readdirSync(p).sort(); } catch (e) { return null; } };
const cpdir = (a, b) => { fs.mkdirSync(b, { recursive: true }); for (const e of fs.readdirSync(a, { withFileTypes: true })) { const x = path.join(a, e.name), y = path.join(b, e.name); if (e.isDirectory()) cpdir(x, y); else fs.copyFileSync(x, y); } };

const W = copyTree();
let r = build(W);
ok('Positivkontrolle: Bau in der Kopie gelingt (Exit 0)', r.status === 0, (r.stderr || '').slice(0, 300));
const dist = path.join(W, 'dist');
const pub = ls(dist) || [];
ok('Positivkontrolle: dist enthält genau chrome, firefox und beide ZIPs (kein Staging-Ordner übrig)',
  pub.length === 4 && pub.includes('chrome') && pub.includes('firefox') && pub.filter((x) => /^kadri-(chrome|firefox)-.*\.zip$/.test(x)).length === 2, pub);
if (!fs.existsSync(path.join(W, 'tools', 'artifact-guard.js'))) {
  ok('Wächter tools/artifact-guard.js vorhanden', false, 'fehlt in diesem Stand');
  console.log('ERGEBNIS: ' + out.filter(Boolean).length + ' von ' + out.length + ' (Rest nicht prüfbar)');
  process.exit(1);
}
const G = guardOf(W);
ok('Positivkontrolle: Wächter auf dist/chrome und dist/firefox ohne Befund', G.productProblems(path.join(dist, 'chrome')).length === 0 && G.productProblems(path.join(dist, 'firefox')).length === 0,
  [G.productProblems(path.join(dist, 'chrome')), G.productProblems(path.join(dist, 'firefox'))]);

const variant = (label, fn) => {
  const d = tmp('kadri-h1n-g-');
  cpdir(path.join(dist, 'chrome'), d);
  fn(d);
  let p;
  try { p = guardOf(W).productProblems(d); } catch (e) { p = ['wirft: ' + e.message]; }
  const cli = spawnSync(process.execPath, [path.join(W, 'tools', 'artifact-guard.js'), d], { encoding: 'utf8' });
  ok('Wächter: ' + label + ' → Befund (productProblems) und CLI-Exit ≠ 0', p.length > 0 && cli.status !== 0, { p, cli: cli.status, out: (cli.stdout || '').slice(0, 160) });
};
variant('content.js leer (0 Byte)', (d) => fs.writeFileSync(path.join(d, 'content.js'), ''));
variant('content.js nur Leerraum', (d) => fs.writeFileSync(path.join(d, 'content.js'), ' \n\t\n'));
variant('content.js fehlt', (d) => fs.unlinkSync(path.join(d, 'content.js')));
variant('manifest.json ungültiges JSON', (d) => fs.writeFileSync(path.join(d, 'manifest.json'), '{ "manifest_version": 3,'));
variant('manifest.json fehlt', (d) => fs.unlinkSync(path.join(d, 'manifest.json')));
variant('manifest.json verweist auf fehlendes Inhaltsskript', (d) => {
  const m = JSON.parse(fs.readFileSync(path.join(d, 'manifest.json'), 'utf8'));
  m.content_scripts[0].js.push('fehlt.js');
  fs.writeFileSync(path.join(d, 'manifest.json'), JSON.stringify(m));
});
variant('manifest.json: service_worker fehlt als Datei', (d) => fs.unlinkSync(path.join(d, 'background.js')));
variant('manifest.json verweist auf leeres Skript', (d) => fs.writeFileSync(path.join(d, 'page.js'), ''));
variant('manifest.json: Inhaltsskript außerhalb der Fassung (../)', (d) => {
  const m = JSON.parse(fs.readFileSync(path.join(d, 'manifest.json'), 'utf8'));
  m.content_scripts[0].js = ['../x.js'];
  fs.writeFileSync(path.join(d, 'manifest.json'), JSON.stringify(m));
});
variant('importScripts-Ziel des Hintergrunds fehlt (channel/channel-service.js)', (d) => fs.unlinkSync(path.join(d, 'channel', 'channel-service.js')));
variant('Skript einer Seite (popup.html → popup.js) leer', (d) => fs.writeFileSync(path.join(d, 'popup.js'), '\n'));
variant('sub.js mit mode:"open"', (d) => fs.appendFileSync(path.join(d, 'sub.js'), '\nel.attachShadow({mode:"open"});\n'));
{
  const cli = spawnSync(process.execPath, [path.join(W, 'tools', 'artifact-guard.js'), path.join(dist, 'chrome')], { encoding: 'utf8' });
  ok('Wächter-CLI: sauberer Befund benennt die Grenze (Musterprüfung bekannter Testmerkmale, kein Beweis)', cli.status === 0 && /Musterprüfung/.test(cli.stdout) && /bekannte/.test(cli.stdout), cli.stdout);
}

// ---------- Bauhygiene: Abbruch hinterlässt nichts (auch keine veralteten Ausgaben des Vorlaufs) ----------
const stale = (d) => {
  const di = path.join(d, 'dist');
  fs.mkdirSync(path.join(di, 'firefox'), { recursive: true }); fs.writeFileSync(path.join(di, 'firefox', 'alt.txt'), 'alt');
  fs.mkdirSync(path.join(di, 'test'), { recursive: true }); fs.writeFileSync(path.join(di, 'test', 'alt.txt'), 'alt');
  fs.mkdirSync(path.join(di, 'chrome'), { recursive: true }); fs.writeFileSync(path.join(di, 'chrome', 'alt.txt'), 'alt');
  fs.writeFileSync(path.join(di, 'kadri-chrome-0.0.1.zip'), 'alt');
  fs.writeFileSync(path.join(di, 'kadri-firefox-0.0.1.zip'), 'alt');
};
const leftovers = (d) => (ls(path.join(d, 'dist')) || []).filter((x) => x !== '.gitkeep');
for (const [label, fn, args] of [
  ['Wächterbefund (offenes Shadow-DOM in chrome/sub.js)', (d) => fs.appendFileSync(path.join(d, 'chrome', 'sub.js'), '\nel.attachShadow({mode:"open"});\n'), []],
  ['Wächterbefund (Testmarkierung in firefox/popup.js)', (d) => fs.appendFileSync(path.join(d, 'firefox', 'popup.js'), '\n// data-kadri-test\n'), []],
  ['Wächter wirft (Modul defekt)', (d) => fs.writeFileSync(path.join(d, 'tools', 'artifact-guard.js'), "module.exports = { productProblems() { throw new Error('defekt'); } };\n"), []],
  ['Syntaxfehler in chrome/popup.js', (d) => fs.appendFileSync(path.join(d, 'chrome', 'popup.js'), '\n)(\n'), []],
  ['Abbruch beim Testbau (--test, Syntaxfehler nur im Testpfad)', (d) => {
    const b = path.join(d, 'tools', 'build.js');
    const t0 = fs.readFileSync(b, 'utf8'), t1 = t0.replace(/write\(path\.join\(\w+, 'test'\), 'chrome', true\)/, "(() => { throw new Error('Testbau defekt'); })()");
    ok('Mutation Testbau angewandt (Stelle in tools/build.js gefunden)', t1 !== t0, '');
    fs.writeFileSync(b, t1);
  }, ['--test']],
]) {
  const d = copyTree();
  stale(d);
  fn(d);
  const rr = build(d, args);
  const left = leftovers(d);
  ok('Bau mit ' + label + ': Exit ≠ 0', rr.status !== 0, rr.status);
  ok('Bau mit ' + label + ': dist ohne ZIP und ohne Fassungsordner (auch keine veralteten, kein Staging)', left.length === 0, left);
}
{
  const d = copyTree();
  stale(d);
  const rr = build(d, ['--test']);
  const left = leftovers(d);
  ok('Positivkontrolle mit veralteten Vorlaufausgaben: Bau --test gelingt, nur frische Ausgaben (keine alt.txt, keine alten ZIPs)',
    rr.status === 0 && JSON.stringify(left) === JSON.stringify(['chrome', 'firefox', fs.readdirSync(path.join(d, 'dist')).find((x) => /^kadri-chrome-/.test(x)), fs.readdirSync(path.join(d, 'dist')).find((x) => /^kadri-firefox-/.test(x)), 'test'].sort()) &&
    !fs.existsSync(path.join(d, 'dist', 'chrome', 'alt.txt')) && !left.includes('kadri-chrome-0.0.1.zip'), left);
}

const pass = out.filter(Boolean).length;
console.log('ERGEBNIS: ' + pass + ' von ' + out.length);
process.exitCode = pass === out.length && out.length ? 0 : 1;
