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

// A2-3 (Re-Audit eb50d21): Durchsucht wird JEDE Datei außer bekannten Binärformaten – nicht nur .js/.json/.html/.css
// (Chromium führt z. B. ein als Inhaltsskript eingetragenes .mjs aus). Symbolische Verknüpfungen und andere Nicht-Dateien
// sind in einer ausgelieferten Fassung selbst ein Befund (ihr Ziel liegt außerhalb der Prüfung).
const BINARY = /\.(png|ico|jpe?g|gif|webp|wasm|woff2?|ttf|otf|zip)$/i;
function files(dir, rel = '', odd = []) {
  let out = [];
  for (const e of fs.readdirSync(path.join(dir, rel), { withFileTypes: true })) {
    const r = path.join(rel, e.name);
    if (e.isSymbolicLink()) odd.push(r + ': symbolische Verknüpfung');
    else if (e.isDirectory()) out = out.concat(files(dir, r, odd));
    else if (!e.isFile()) odd.push(r + ': keine reguläre Datei');
    else if (!BINARY.test(e.name)) out.push(r);
  }
  return out.sort();
}

// H1-NOGO N-H1-2: Verweise einer Fassung (Manifest, Seiten, importScripts) – jeder Pfad muss relativ sein, in der Fassung
// liegen und als Datei existieren; Skripte dürfen nicht leer oder nur Leerraum sein.
function inside(dir, rel) {
  if (typeof rel !== 'string' || !rel || /^[\\/]/.test(rel) || /^[a-z][a-z0-9+.-]*:/i.test(rel)) return null;
  const full = path.resolve(dir, rel), root = path.resolve(dir);
  return full === root || !full.startsWith(root + path.sep) ? null : full;
}
function refProblems(dir, from, rel, out) {
  const full = inside(dir, rel);
  if (!full) { out.push(from + ': Verweis außerhalb der Fassung oder ungültig (' + JSON.stringify(rel) + ')'); return null; }
  let st = null;
  try { st = fs.statSync(full); } catch (e) {}
  if (!st || !st.isFile()) { out.push(from + ': verwiesene Datei fehlt (' + rel + ')'); return null; }
  if (/\.js$/i.test(rel) && !fs.readFileSync(full, 'utf8').trim()) out.push(from + ': verwiesenes Skript leer (' + rel + ')');
  return full;
}
function manifestProblems(dir, out) {
  let m;
  try { m = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8')); } catch (e) {
    out.push(fs.existsSync(path.join(dir, 'manifest.json')) ? 'manifest.json: kein gültiges JSON' : 'manifest.json fehlt');
    return;
  }
  if (!m || typeof m !== 'object' || (m.manifest_version !== 2 && m.manifest_version !== 3)) { out.push('manifest.json: manifest_version fehlt oder unbekannt'); return; }
  const refs = [];
  const bg = m.background || {};
  if (m.manifest_version === 3) {
    if (typeof bg.service_worker !== 'string') out.push('manifest.json: background.service_worker fehlt');
    else refs.push(['background.service_worker', bg.service_worker]);
  } else if (!Array.isArray(bg.scripts) || !bg.scripts.length) out.push('manifest.json: background.scripts fehlt');
  else bg.scripts.forEach((x) => refs.push(['background.scripts', x]));
  const cs = Array.isArray(m.content_scripts) ? m.content_scripts : [];
  if (!cs.length) out.push('manifest.json: content_scripts fehlt');
  cs.forEach((c, i) => {
    if (!c || !Array.isArray(c.js) || !c.js.length) { out.push('manifest.json: content_scripts[' + i + '].js fehlt'); return; }
    c.js.forEach((x) => refs.push(['content_scripts[' + i + '].js', x]));
    (Array.isArray(c.css) ? c.css : []).forEach((x) => refs.push(['content_scripts[' + i + '].css', x]));
  });
  if (!cs.some((c) => c && Array.isArray(c.js) && c.js.includes('content.js'))) out.push('manifest.json: content.js wird nicht geladen');
  const act = m.action || m.browser_action || {};
  if (act.default_popup) refs.push(['action.default_popup', act.default_popup]);
  if (m.options_ui && m.options_ui.page) refs.push(['options_ui.page', m.options_ui.page]);
  if (m.options_page) refs.push(['options_page', m.options_page]);
  for (const o of [m.icons, act.default_icon]) if (o && typeof o === 'object') Object.values(o).forEach((x) => refs.push(['icons', x]));
  const dnr = m.declarative_net_request && m.declarative_net_request.rule_resources;
  (Array.isArray(dnr) ? dnr : []).forEach((r) => refs.push(['declarative_net_request', r && r.path]));
  for (const [from, rel] of refs) {
    // Skripte nur mit der Endung .js (ein .mjs/.cjs o. Ä. wäre eine zweite, ungewohnte Ladeform)
    if (/js$/.test(from) || /^background/.test(from)) { if (typeof rel === 'string' && !/\.js$/.test(rel)) out.push('manifest.json ' + from + ': Skript ohne Endung .js (' + JSON.stringify(rel) + ')'); }
    const full = refProblems(dir, 'manifest.json ' + from, rel, out);
    if (!full) continue;
    const t = /\.(html|js)$/i.test(rel) ? fs.readFileSync(full, 'utf8') : '';
    // Seiten: <script src>; Hintergrund: importScripts('…') – auch diese Skripte müssen da und nicht leer sein
    if (/\.html$/i.test(rel)) for (const x of t.matchAll(/<script\b[^>]*\bsrc\s*=\s*["']([^"']+)["']/gi)) refProblems(dir, rel, path.posix.join(path.posix.dirname(rel), x[1]), out);
    if (/^background/.test(from)) for (const call of t.matchAll(/\bimportScripts\s*\(([^)]*)\)/g)) for (const x of call[1].matchAll(/['"`]([^'"`]+)['"`]/g)) refProblems(dir, rel + ' importScripts', x[1], out);
  }
}

// → Liste der Befunde (leer = sauber). Wirft nur bei nicht lesbarem Verzeichnis.
// Grenze (ehrlich): eine Musterprüfung auf die BEKANNTEN Testmerkmale aus tools/build.js plus Gültigkeit von Manifest und
// Verweisen – kein Beweis, dass eine Fassung keine anders geschriebene Öffnung enthält.
function productProblems(dir) {
  const out = [];
  if (!fs.statSync(dir).isDirectory()) throw new Error('kein Verzeichnis');
  let content = null;
  try { content = fs.readFileSync(path.join(dir, 'content.js'), 'utf8'); } catch (e) { out.push('content.js fehlt'); }
  if (content !== null && !content.trim()) out.push('content.js leer');
  else if (content !== null) {
    const closed = (content.match(/attachShadow\s*\(\s*\{\s*mode\s*:\s*'closed'\s*\}\s*\)/g) || []).length;
    const all = (content.match(/attachShadow\s*\(/g) || []).length;
    if (closed !== 1 || all !== 1) out.push("content.js: erwartet genau ein attachShadow({ mode: 'closed' }) und kein weiteres (geschlossen " + closed + ', insgesamt ' + all + ')');
  }
  manifestProblems(dir, out);
  const odd = [];
  const all = files(dir, '', odd);
  out.push(...odd);
  for (const f of all) {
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
  console.log('SAUBER ' + dir + ': Musterprüfung ohne Befund – genau ein geschlossenes Shadow-DOM, keine der bekannten ' +
    'Testmarkierungen oder Testbrücken, Manifest und Verweise gültig (kein Beweis gegen anders geschriebene Öffnungen)');
}
