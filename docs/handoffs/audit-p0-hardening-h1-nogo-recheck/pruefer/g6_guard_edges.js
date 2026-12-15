// Eigene Grenzfälle N-H1-2 für tools/artifact-guard.js (Endstand). Arbeitet nur auf Wegwerfkopien einer Produktfassung.
//   node g6_guard_edges.js <artifact-guard.js> <dist/chrome> <scratch-ordner>
// Ausgabe je Fall: OK (Wächter meldet Befund bzw. Positivkontrolle sauber), FAIL (Lücke: unzulässige Fassung gilt als sauber),
// INFO (dokumentierte Grenze des Wächters, kein Testmerkmal ausführbar). Exit 0 nur ohne FAIL.
'use strict';
const fs = require('fs'), path = require('path');
const [guardPath, src, scratch0] = process.argv.slice(2); const scratch = path.resolve(scratch0);
const { productProblems } = require(path.resolve(guardPath));
const BRIDGE = "window.kadriTestXhr = function(){};\n";
let ok = 0, fail = 0, n = 0;
function copy(name) {
  const d = path.join(scratch, 'g6-' + name); fs.rmSync(d, { recursive: true, force: true });
  fs.cpSync(src, d, { recursive: true }); return d;
}
function outside(name, content) {
  const d = path.join(scratch, 'g6-aussen-' + name); fs.rmSync(d, { recursive: true, force: true }); fs.mkdirSync(d, { recursive: true });
  if (content !== undefined) fs.writeFileSync(path.join(d, 'x.js'), content); return d;
}
function man(d, f) { const p = path.join(d, 'manifest.json'); const m = JSON.parse(fs.readFileSync(p, 'utf8')); f(m); fs.writeFileSync(p, JSON.stringify(m, null, 2)); }
function check(label, d, expectFinding, kind = 'FAIL') {
  n++; let p; try { p = productProblems(d); } catch (e) { p = ['Ausnahme: ' + e.message]; }
  const good = expectFinding ? p.length > 0 : p.length === 0;
  if (good) ok++; else if (kind === 'FAIL') fail++;
  console.log((good ? 'OK  ' : kind.padEnd(4)) + ' ' + label + '  – Befunde: ' + JSON.stringify(p).slice(0, 220));
}
// 0 Positivkontrolle
check('Positivkontrolle: unveränderte Produktfassung sauber', copy('pos'), false);
// 1 Testbrücke in content.js (Kontrolle, bekannt erkannt)
{ const d = copy('k1'); fs.appendFileSync(path.join(d, 'content.js'), BRIDGE); check('Kontrolle: Testbrücke in content.js', d, true); }
// 2 Leerraum-content.js (Tab/CRLF/Zeilenumbruch)
{ const d = copy('ws'); fs.writeFileSync(path.join(d, 'content.js'), ' \t\r\n\n'); check('content.js nur Leerraum (Tab/CR/LF)', d, true); }
// 3 background.js als Symlink auf eine Datei außerhalb der Fassung (sauberer Inhalt)
{ const d = copy('symf'); const o = outside('symf'); fs.copyFileSync(path.join(d, 'background.js'), path.join(o, 'x.js'));
  fs.rmSync(path.join(d, 'background.js')); fs.symlinkSync(path.join(o, 'x.js'), path.join(d, 'background.js'));
  check('background.js ist Symlink auf Datei außerhalb der Fassung (Inhalt sauber)', d, true); }
// 4 Symlink außerhalb mit Testbrücke
{ const d = copy('symfb'); const o = outside('symfb'); fs.writeFileSync(path.join(o, 'x.js'), fs.readFileSync(path.join(d, 'background.js'), 'utf8') + BRIDGE);
  fs.rmSync(path.join(d, 'background.js')); fs.symlinkSync(path.join(o, 'x.js'), path.join(d, 'background.js'));
  check('background.js ist Symlink nach außen MIT Testbrücke', d, true); }
// 5 symlinktes Verzeichnis mit Testbrücke, eingebunden per content_scripts
{ const d = copy('symd'); const o = outside('symd', BRIDGE); fs.symlinkSync(o, path.join(d, 'sub'));
  man(d, (m) => m.content_scripts[0].js.push('sub/x.js'));
  check('symlinktes Verzeichnis sub/ → außen, sub/x.js mit Testbrücke als Inhaltsskript', d, true); }
// 6 echtes Unterverzeichnis mit Testbrücke (Kontrolle für 5)
{ const d = copy('realdir'); fs.mkdirSync(path.join(d, 'sub')); fs.writeFileSync(path.join(d, 'sub', 'x.js'), BRIDGE);
  man(d, (m) => m.content_scripts[0].js.push('sub/x.js'));
  check('Kontrolle: echtes Unterverzeichnis sub/x.js mit Testbrücke', d, true); }
// 7 .mjs-Inhaltsskript mit Testbrücke
{ const d = copy('mjs'); fs.writeFileSync(path.join(d, 'x.mjs'), BRIDGE); man(d, (m) => m.content_scripts[0].js.push('x.mjs'));
  check('Inhaltsskript x.mjs mit Testbrücke (Endung außerhalb .js/.json/.html/.css)', d, true); }
// 8 leeres .mjs-Inhaltsskript
{ const d = copy('mjse'); fs.writeFileSync(path.join(d, 'x.mjs'), ''); man(d, (m) => m.content_scripts[0].js.push('x.mjs'));
  check('leeres Inhaltsskript x.mjs', d, true); }
// 9 .JS in Großbuchstaben, leer
{ const d = copy('upper'); fs.writeFileSync(path.join(d, 'X.JS'), '   \n'); man(d, (m) => m.content_scripts[0].js.push('X.JS'));
  check('leeres Inhaltsskript X.JS (Großschreibung)', d, true); }
// 10 importScripts mit Leerraum-Datei
{ const d = copy('imp'); fs.writeFileSync(path.join(d, 'leer.js'), '\n\n'); fs.appendFileSync(path.join(d, 'background.js'), "\nimportScripts('leer.js');\n");
  check('background importScripts auf Leerraum-Datei', d, true); }
// 11 importScripts mit ../-Verweis
{ const d = copy('impup'); fs.appendFileSync(path.join(d, 'background.js'), "\nimportScripts('../x.js');\n");
  check('background importScripts(\'../x.js\') außerhalb', d, true); }
// 12 importScripts mit Template-Literal (nicht erfasst)
{ const d = copy('imptpl'); fs.appendFileSync(path.join(d, 'background.js'), "\nimportScripts(`fehlt.js`);\n");
  check('background importScripts(`fehlt.js`) Template-Literal auf fehlende Datei', d, true, 'INFO'); }
// 13 anders geschriebene Öffnung (dokumentierte Grenze)
{ const d = copy('alt'); fs.appendFileSync(path.join(d, 'content.js'), "\ndocument.body['attach'+'Shadow']({mode:'op'+'en'});\n");
  check('anders geschriebenes offenes Shadow-DOM (dokumentierte Grenze)', d, true, 'INFO'); }
// 14 Manifest-Verweis absolut / URL
{ const d = copy('abs'); man(d, (m) => m.content_scripts[0].js.push('/etc/hostname')); check('absoluter Verweis im Manifest', d, true); }
// 15 Verweis auf Verzeichnis statt Datei
{ const d = copy('dirref'); fs.mkdirSync(path.join(d, 'leerdir.js')); man(d, (m) => m.content_scripts[0].js.push('leerdir.js'));
  check('Manifest-Verweis auf Verzeichnis mit .js-Namen', d, true); }
// 16 Manifest mit BOM
{ const d = copy('bom'); const p = path.join(d, 'manifest.json'); fs.writeFileSync(p, '﻿' + fs.readFileSync(p, 'utf8'));
  check('manifest.json mit UTF-8-BOM (Chrome akzeptiert BOM – Befund wäre fail-closed)', d, true, 'INFO'); }
console.log('ERGEBNIS: ' + ok + ' von ' + n + ' wie erwartet, FAIL ' + fail);
process.exit(fail ? 1 : 0);
