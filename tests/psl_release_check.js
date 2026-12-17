#!/usr/bin/env node
// Freigabeprüfung der gebündelten Public Suffix List (nur lesend; ändert keine Daten im Repository).
//   node tests/psl_release_check.js
// 1. vendor/psl.js nennt im Kopf genau den SHA-256 von vendor/public_suffix_list.dat.
// 2. tools/make-psl.js erzeugt aus dieser Liste in einem Wegwerfordner byteweise dieselbe vendor/psl.js.
// 3. Der Bau kopiert vendor/psl.js unverändert in jedes Ziel (dist/chrome, dist/firefox, dist/test, sofern gebaut).
// 3b. Das Inhaltsskript (dist/*/content.js) enthält vendor/psl.js byteweise genau einmal (gemeinsame Site-Entscheidung).
// 4. Kennzahlen (tools/psl-stats.js) – zur Dokumentation, mit den in docs/PSL-FREIGABEABHAENGIGKEIT.md genannten Werten verglichen.
'use strict';
const fs = require('fs'), os = require('os'), path = require('path'), crypto = require('crypto'), cp = require('child_process');
const ROOT = path.join(__dirname, '..');
let ok = 0, fail = 0;
const t = (c, name, info) => { if (c) ok++; else fail++; console.log((c ? 'OK   ' : 'FAIL ') + name + (info !== undefined ? '  – ' + info : '')); };
const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
const dat = fs.readFileSync(path.join(ROOT, 'vendor', 'public_suffix_list.dat'));
const js = fs.readFileSync(path.join(ROOT, 'vendor', 'psl.js'));
const datSha = sha(dat);
console.log('INFO public_suffix_list.dat SHA-256 ' + datSha);
console.log('INFO psl.js SHA-256 ' + sha(js));
t(js.toString('utf8').split('\n')[0].includes('(SHA-256 ' + datSha + ')'), 'psl.js-Kopf nennt den SHA-256 der gebündelten Liste');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'kadri-psl-'));
try {
  fs.mkdirSync(path.join(tmp, 'tools')); fs.mkdirSync(path.join(tmp, 'vendor'));
  fs.copyFileSync(path.join(ROOT, 'tools', 'make-psl.js'), path.join(tmp, 'tools', 'make-psl.js'));
  fs.copyFileSync(path.join(ROOT, 'vendor', 'public_suffix_list.dat'), path.join(tmp, 'vendor', 'public_suffix_list.dat'));
  // H1-Mandantengrenzen: die zweite Quelle (SHARED_SUFFIX) – Änderung der Liste ohne Neuerzeugung fällt hier auf
  fs.mkdirSync(path.join(tmp, 'src'), { recursive: true });
  fs.copyFileSync(path.join(ROOT, 'src', '070-extern-ytdlnis.js'), path.join(tmp, 'src', '070-extern-ytdlnis.js'));
  cp.execFileSync(process.execPath, [path.join(tmp, 'tools', 'make-psl.js')], { cwd: tmp, stdio: 'pipe' });
  t(Buffer.compare(fs.readFileSync(path.join(tmp, 'vendor', 'psl.js')), js) === 0, 'Neuerzeugung mit tools/make-psl.js byteweise identisch');
} finally { fs.rmSync(tmp, { recursive: true, force: true }); }
for (const d of ['chrome', 'firefox', 'test']) {
  const f = path.join(ROOT, 'dist', d, 'psl.js');
  if (!fs.existsSync(f)) { console.log('INFO dist/' + d + ' nicht gebaut – übersprungen'); continue; }
  t(Buffer.compare(fs.readFileSync(f), js) === 0, 'dist/' + d + '/psl.js = vendor/psl.js');
}
// 3b. H1-Vertragsabschluss: das Inhaltsskript trägt dieselbe Liste (eingebettet von tools/build.js pslInline), damit
//     Aufrufer und Hintergrund dieselbe Site-Entscheidung treffen. Geprüft: vendor/psl.js steht byteweise genau einmal darin.
for (const d of ['chrome', 'firefox', 'test', 'test-firefox']) {
  const f = path.join(ROOT, 'dist', d, 'content.js');
  if (!fs.existsSync(f)) { console.log('INFO dist/' + d + '/content.js nicht gebaut – übersprungen'); continue; }
  const c = fs.readFileSync(f), i = c.indexOf(js);
  t(i >= 0 && c.indexOf(js, i + 1) < 0, 'dist/' + d + '/content.js enthält vendor/psl.js byteweise genau einmal');
}
const stats = JSON.parse(cp.execFileSync(process.execPath, [path.join(ROOT, 'tools', 'psl-stats.js'), ROOT]).toString());
console.log('INFO Kennzahlen ' + JSON.stringify(stats));
const want = { rules: 10397, sitesWithNestedSuffixes: 155, minimalNestedSubtrees: 1168, wildcardNodesInsideSites: 165 };
for (const k of Object.keys(want)) t(stats[k] === want[k], 'Kennzahl ' + k + ' = ' + want[k] + ' (dokumentiert)', stats[k]);
console.log('ERGEBNIS: ' + ok + ' von ' + (ok + fail));
process.exit(fail ? 1 : 0);
