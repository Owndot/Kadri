// Baut GENAU EINE ungepackte Chrome-Fassung aus diesem Arbeitsbaum in ein beliebiges Verzeichnis – ohne dist/, ohne ZIP
// (nur für Prüfer, z. B. tests/test_p0a_auth_prod_ext.py: Produktfassung mit geschlossenem Shadow-DOM, ohne Test-Hooks).
// Verwendet tools/build.js unverändert bis vor den Schreibteil.
//   node tests/build_unpacked.js <ausgabe> <prod|test>
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const [out, mode] = process.argv.slice(2);
if (!out || !/^(prod|test)$/.test(mode || '')) { console.error('Aufruf: node tests/build_unpacked.js <ausgabe> <prod|test>'); process.exit(2); }
const tools = path.join(__dirname, '..', 'tools');
let src = fs.readFileSync(path.join(tools, 'build.js'), 'utf8').replace(/^#!.*\n/, '');
// Die Aufräumzeilen des Hauptlaufs (dist/ leeren, Abbruch räumt auf) gehören nicht hierher: dieses Werkzeug schreibt nur <ausgabe>.
// (A2-4: dazu gehören auch Bausperre und Freigabe – dieses Werkzeug sperrt dist/ nicht und räumt dort nichts weg)
const HYG = "lock();\nprocess.on('exit', (code) => {\n  if (code && locked) { try { rmrf(STAGE); cleanOutputs(); } catch (e) {} }\n  unlock();\n});\ncleanOutputs();\n";
if (src.split(HYG).length !== 2) { console.error('Bauskript-Struktur unerwartet (Aufräumzeilen)'); process.exit(1); }
src = src.replace(HYG, '');
const cut = src.indexOf('fs.mkdirSync(STAGE, { recursive: true });');
if (cut < 0) { console.error('Bauskript-Struktur unerwartet'); process.exit(1); }
src = src.slice(0, cut) + '\nwrite(__OUT, "chrome", __TEST);\n';
vm.runInNewContext(src, { require, process, console, __dirname: tools, __OUT: path.resolve(out), __TEST: mode === 'test', Buffer }, { filename: 'build.js' });
console.log('gebaut', mode, path.resolve(out));
