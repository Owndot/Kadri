// Wächter für ausgelieferte Fassungen (H1 P3-1): Eine Produktfassung darf nie die Test-Öffnungen der Testfassung
// (tools/build.js --test) enthalten – offenes Shadow-DOM, Testmarkierung, Brücke von der Seite zu GM_xmlhttpRequest.
// Der geschlossene Shadow-DOM ist eine von zwei Linien der Vertrauensgrenze für Kadris Knopf (die andere: isTrusted).
//   node tools/artifact-guard.js <ungepackte Fassung>   → Exit 0 (sauber), 1 (Befunde, aufgelistet), 2 (Aufruf/Lesefehler)
// tools/build.js ruft productProblems() für jede Produktfassung auf und bricht bei einem Befund ab (fail closed).
// Ein lokaler Bauwächter ist keine Release-CI: Ob eine Auslieferung tatsächlich durch ihn läuft, ist gesondert zu sichern.
'use strict';
const fs = require('fs'), path = require('path');

// Merkmale der Testfassung (aus tools/build.js content(…, test=true)); jedes einzelne ist in einer Produktfassung ein Befund.
const TEST_MARKERS = [
  ['offenes Shadow-DOM', /attachShadow\s*\(\s*\{\s*mode\s*:\s*['"`]open['"`]/],
  ['Testmarkierung data-kadri-test', /data-kadri-test/],
  ['Testbrücke der Seite (__kadriTestRequests)', /__kadriTestRequests/],
  ['Testbrücke der Seite (kadriTestXhr/kadriTestAbort/kadriTestRes)', /kadriTest(?:Xhr|Abort|Res)\b/],
];

function files(dir, rel = '') {
  let out = [];
  for (const e of fs.readdirSync(path.join(dir, rel), { withFileTypes: true })) {
    const r = path.join(rel, e.name);
    if (e.isDirectory()) out = out.concat(files(dir, r));
    else if (/\.(js|json|html|css)$/i.test(e.name)) out.push(r);
  }
  return out.sort();
}

// → Liste der Befunde (leer = sauber). Wirft nur bei nicht lesbarem Verzeichnis.
function productProblems(dir) {
  const out = [];
  let content = '';
  try { content = fs.readFileSync(path.join(dir, 'content.js'), 'utf8'); } catch (e) { out.push('content.js fehlt'); }
  if (content) {
    const closed = (content.match(/attachShadow\s*\(\s*\{\s*mode\s*:\s*'closed'\s*\}\s*\)/g) || []).length;
    const all = (content.match(/attachShadow\s*\(/g) || []).length;
    if (closed !== 1 || all !== 1) out.push("content.js: erwartet genau ein attachShadow({ mode: 'closed' }) und kein weiteres (geschlossen " + closed + ', insgesamt ' + all + ')');
  }
  for (const f of files(dir)) {
    const t = fs.readFileSync(path.join(dir, f), 'utf8');
    for (const [what, re] of TEST_MARKERS) if (re.test(t)) out.push(f + ': ' + what);
  }
  return out;
}

module.exports = { productProblems, TEST_MARKERS };

if (require.main === module) {
  const dir = process.argv[2];
  if (!dir) { console.error('Aufruf: node tools/artifact-guard.js <ungepackte Fassung>'); process.exit(2); }
  let p;
  try { p = productProblems(dir); } catch (e) { console.error('nicht lesbar: ' + ((e && e.message) || e)); process.exit(2); }
  if (p.length) { console.log('BEFUND Produktfassung ' + dir + ':\n  ' + p.join('\n  ')); process.exit(1); }
  console.log('SAUBER ' + dir + ': geschlossenes Shadow-DOM, keine Testmarkierungen oder Testbrücken');
}
