// Unabhängiger Auditprüfer H1 (P3-1, Produktartefakt-Wächter): Grenzfälle von tools/artifact-guard.js und tools/build.js.
// Arbeitet ausschließlich in Wegwerfkopien (tmp). Erwartung je Fall vorab festgelegt:
//   „muss abweisen“ = Verunreinigung, die eine Testöffnung zur Seite ergibt bzw. eine unvollständige Produktfassung;
//   „INFO“          = Grenze eines Musterscanners (bewusst kein Anspruch des Auftrags), nur dokumentiert.
//   node a_guard_edges.js <repo>
'use strict';
const fs = require('fs'), path = require('path'), os = require('os'), { execFileSync, spawnSync } = require('child_process');
const repo = path.resolve(process.argv[2] || '.');
const guard = require(path.join(repo, 'tools', 'artifact-guard.js'));
const res = { ok: 0, fail: 0, info: 0 };
const ok = (n, c, i) => { res[c ? 'ok' : 'fail']++; console.log((c ? 'OK   ' : 'FAIL ') + n + (c ? '' : '  – ' + JSON.stringify(i))); };
const info = (n, i) => { res.info++; console.log('INFO ' + n + '  – ' + JSON.stringify(i)); };
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aud-guard-'));
// saubere Produktfassung einmal bauen
const prod = path.join(tmp, 'prod');
execFileSync(process.execPath, [path.join(repo, 'tests', 'build_unpacked.js'), prod, 'prod'], { stdio: 'pipe' });
const clean = guard.productProblems(prod);
ok('Ausgangslage: frisch gebaute Produktfassung ist sauber', clean.length === 0, clean);
const C = fs.readFileSync(path.join(prod, 'content.js'), 'utf8');
const CLOSED = "root = hostEl.attachShadow({ mode: 'closed' });";
ok('Ausgangslage: genau eine geschlossene Shadow-Wurzel im Bau', C.split(CLOSED).length === 2, C.split(CLOSED).length - 1);
let n = 0;
function variant(label, mutate, expectReject) {
  const d = path.join(tmp, 'v' + (++n));
  fs.cpSync(prod, d, { recursive: true });
  mutate(d);
  let p, thrown = '';
  try { p = guard.productProblems(d); } catch (e) { thrown = String(e && e.code || e); }
  const cli = spawnSync(process.execPath, [path.join(repo, 'tools', 'artifact-guard.js'), d], { encoding: 'utf8' });
  const rejected = !!thrown || (p && p.length > 0);
  if (expectReject === null) info(label + ' → Wächter ' + (rejected ? 'weist ab' : 'meldet SAUBER') + ' (CLI exit ' + cli.status + ')', thrown || p);
  else ok(label + ' → ' + (expectReject ? 'abgewiesen' : 'sauber') + ' (CLI exit ' + cli.status + ')', rejected === expectReject && (cli.status !== 0) === expectReject, { thrown, p, out: cli.stdout.slice(0, 200) });
}
const edit = (f, fn) => (d) => { const p = path.join(d, f); fs.writeFileSync(p, fn(fs.readFileSync(p, 'utf8'))); };
const rep = (a, b) => edit('content.js', (t) => { if (!t.includes(a)) throw new Error('Stelle fehlt: ' + a); return t.replace(a, b); });
// --- bekannte Testöffnungen (genau so, wie build.js --test sie erzeugt) ---
variant('bekannt: offenes Shadow-DOM + data-kadri-test (Ersetzung aus build.js)', rep(CLOSED, "root = hostEl.attachShadow({ mode: 'open' }); hostEl.setAttribute('data-kadri-test', '');"), true);
variant('bekannt: Seitenbrücke __kadriTestRequests angehängt', edit('content.js', (t) => t + "\nconst __kadriTestRequests = new Map();\n"), true);
// --- content.js fehlt/leer/unlesbar/unvollständig ---
variant('content.js fehlt', (d) => fs.rmSync(path.join(d, 'content.js')), true);
variant('content.js leer (0 Byte)', (d) => fs.writeFileSync(path.join(d, 'content.js'), ''), true);
variant('content.js nur Leerraum', (d) => fs.writeFileSync(path.join(d, 'content.js'), '\n  \n'), true);
variant('content.js ist ein Verzeichnis (unlesbar)', (d) => { fs.rmSync(path.join(d, 'content.js')); fs.mkdirSync(path.join(d, 'content.js')); }, true);
variant('content.js abgeschnitten (erste Hälfte, Shadow-Wurzel fehlt)', edit('content.js', (t) => t.slice(0, t.indexOf('attachShadow') - 10)), true);
variant('content.js ohne Lesezugriff (chmod 000)', (d) => { fs.chmodSync(path.join(d, 'content.js'), 0); }, process.getuid && process.getuid() === 0 ? null : true);
// --- alternative Schreibweisen ---
variant('offen mit doppelten Anführungszeichen mode:"open"', rep(CLOSED, 'root = hostEl.attachShadow({mode:"open"});'), true);
variant('offen mit weiterem Feld zuerst {delegatesFocus, mode:open}', rep(CLOSED, "root = hostEl.attachShadow({ delegatesFocus: false, mode: 'open' });"), true);
variant('offen mit Schlüssel in Anführungszeichen {"mode":"open"}', rep(CLOSED, 'root = hostEl.attachShadow({ "mode": "open" });'), true);
variant('offen über Variable (const o={mode:"open"}; attachShadow(o))', rep(CLOSED, 'const __o = { mode: "op" + "en" }; root = hostEl.attachShadow(__o);'), true);
variant('geschlossen bleibt + zweite offene Wurzel über Klammerschreibweise el["attachShadow"]', edit('content.js', (t) => t + "\ndocument.createElement('div')['attach' + 'Shadow']({ mode: 'open' });\n"), null);
variant('Testmarkierung groß geschrieben setAttribute("DATA-KADRI-TEST")', edit('content.js', (t) => t + "\ndocument.documentElement.setAttribute('DATA-KADRI-TEST', '');\n"), null);
variant('Testmarkierung über dataset.kadriTest', edit('content.js', (t) => t + "\ndocument.documentElement.dataset.kadriTest = '';\n"), null);
variant('Testbrücke mit anderem Namen (window message → GM_xmlhttpRequest)', edit('content.js', (t) => t + "\nwindow.addEventListener('message', (e) => { if (e.source === window && e.data && e.data.kXhr) GM_xmlhttpRequest(e.data.kXhr); });\n"), null);
// --- Testöffnungen in anderen Dateien ---
variant('offenes Shadow-DOM in sub.js (alle Fenster)', edit('sub.js', (t) => t + "\ndocument.createElement('div').attachShadow({ mode: 'open' });\n"), true);
variant('offenes Shadow-DOM in sub.js mit doppelten Anführungszeichen mode:"open"', edit('sub.js', (t) => t + '\ndocument.createElement("div").attachShadow({ mode: "open" });\n'), true);
variant('offenes Shadow-DOM in page.js mit Feld zuerst {delegatesFocus, mode}', edit('page.js', (t) => t + "\ndocument.createElement('div').attachShadow({ delegatesFocus: true, mode: 'open' });\n"), null);
variant('Seitenbrücke in einer .mjs-Datei, im Manifest als Inhaltsskript eingetragen', (d) => {
  fs.writeFileSync(path.join(d, 'extra.mjs'), "const __kadriTestRequests = 1; document.documentElement.setAttribute('data-kadri-test','');\n");
  const m = JSON.parse(fs.readFileSync(path.join(d, 'manifest.json'), 'utf8')); m.content_scripts.push({ matches: ['<all_urls>'], js: ['extra.mjs'] });
  fs.writeFileSync(path.join(d, 'manifest.json'), JSON.stringify(m, null, 2));
}, null);
variant('Manifest verweist auf content-test.js (Testinhalt), content.js sauber daneben', (d) => {
  const t = fs.readFileSync(path.join(d, 'content.js'), 'utf8').replace(CLOSED, "root = hostEl.attachShadow({ mode: 'open' });");
  fs.writeFileSync(path.join(d, 'content-test.js'), t);
  const m = JSON.parse(fs.readFileSync(path.join(d, 'manifest.json'), 'utf8')); m.content_scripts[1].js = ['content-test.js'];
  fs.writeFileSync(path.join(d, 'manifest.json'), JSON.stringify(m, null, 2));
}, true);
variant('Manifest verweist auf fehlende Datei (content2.js)', (d) => {
  const m = JSON.parse(fs.readFileSync(path.join(d, 'manifest.json'), 'utf8')); m.content_scripts[1].js = ['content2.js'];
  fs.writeFileSync(path.join(d, 'manifest.json'), JSON.stringify(m, null, 2));
}, null);
variant('Manifest ungültiges JSON', (d) => fs.writeFileSync(path.join(d, 'manifest.json'), '{'), null);

// --- vollständiger Bau (tools/build.js) in Wegwerfkopie des Arbeitsbaums: Abbruch und liegengebliebene Artefakte ---
const wt = path.join(tmp, 'wt');
fs.cpSync(repo, wt, { recursive: true, filter: (s) => !/[\\/](\.git|dist|node_modules)$/.test(s) });
const run = () => spawnSync(process.execPath, [path.join(wt, 'tools', 'build.js'), ...arguments], { cwd: wt, encoding: 'utf8' });
let b = spawnSync(process.execPath, [path.join(wt, 'tools', 'build.js'), '--test'], { cwd: wt, encoding: 'utf8' });
ok('Bau 1 (sauber, --test): Exit 0, ZIPs und dist/test vorhanden', b.status === 0 && fs.readdirSync(path.join(wt, 'dist')).some((f) => /\.zip$/.test(f)) && fs.existsSync(path.join(wt, 'dist', 'test')), b.stderr.slice(0, 200));
const zips1 = fs.readdirSync(path.join(wt, 'dist')).filter((f) => /\.zip$/.test(f)).map((f) => [f, fs.statSync(path.join(wt, 'dist', f)).mtimeMs]);
// Quelle verunreinigen: offenes Shadow-DOM in src/ (die Stelle, die build.js im Testbau ersetzt)
const srcF = fs.readdirSync(path.join(wt, 'src')).map((f) => path.join(wt, 'src', f)).find((f) => fs.readFileSync(f, 'utf8').includes(CLOSED));
fs.writeFileSync(srcF, fs.readFileSync(srcF, 'utf8').replace(CLOSED, "root = hostEl.attachShadow({ mode: 'open' });"));
b = spawnSync(process.execPath, [path.join(wt, 'tools', 'build.js')], { cwd: wt, encoding: 'utf8' });
ok('Bau 2 (Quelle mit offenem Shadow-DOM): Abbruch mit Exit ≠ 0 und Meldung', b.status !== 0 && /Test-Öffnungen/.test(b.stderr), { status: b.status, err: b.stderr.slice(0, 200) });
ok('Bau 2: dist/chrome entfernt', !fs.existsSync(path.join(wt, 'dist', 'chrome')), fs.existsSync(path.join(wt, 'dist', 'chrome')));
const left = fs.readdirSync(path.join(wt, 'dist'));
const zips2 = left.filter((f) => /\.zip$/.test(f)).map((f) => [f, fs.statSync(path.join(wt, 'dist', f)).mtimeMs]);
info('Bau 2: nach dem Abbruch in dist/ liegengeblieben', left);
info('Bau 2: ZIPs aus Bau 1 unverändert vorhanden (veraltet, nicht aus dieser Quelle)', { vorher: zips1, nachher: zips2 });
info('Bau 2: dist/firefox aus Bau 1 noch vorhanden', fs.existsSync(path.join(wt, 'dist', 'firefox')));
info('Bau 2: dist/test (Testfassung mit Öffnungen) aus Bau 1 noch vorhanden', fs.existsSync(path.join(wt, 'dist', 'test')));
// Wächter selbst defekt (wirft): Bau muss scheitern
fs.writeFileSync(srcF, fs.readFileSync(srcF, 'utf8').replace("root = hostEl.attachShadow({ mode: 'open' });", CLOSED));
fs.writeFileSync(path.join(wt, 'tools', 'artifact-guard.js'), "module.exports = { productProblems() { throw new Error('Wächterfehler (simuliert)'); } };\n");
b = spawnSync(process.execPath, [path.join(wt, 'tools', 'build.js')], { cwd: wt, encoding: 'utf8' });
ok('Bau 3 (Wächter wirft): Exit ≠ 0 (fail closed)', b.status !== 0, { status: b.status, err: b.stderr.slice(0, 160) });
info('Bau 3: dist/chrome nach Wächterfehler vorhanden (ungeprüfte Fassung bleibt liegen)', fs.existsSync(path.join(wt, 'dist', 'chrome')));
fs.writeFileSync(path.join(wt, 'tools', 'artifact-guard.js'), "module.exports = { productProblems() { return []; } };\n");
b = spawnSync(process.execPath, [path.join(wt, 'tools', 'build.js')], { cwd: wt, encoding: 'utf8' });
info('Bau 4 (Wächter durch Stub ersetzt, meldet immer sauber): Exit', b.status);
fs.rmSync(tmp, { recursive: true, force: true });
console.log('ERGEBNIS: ' + res.ok + ' von ' + (res.ok + res.fail) + ' (INFO ' + res.info + ')');
process.exitCode = res.fail ? 1 : 0;
