// H1 P3-1 – Produktartefakt-Wächter (tools/artifact-guard.js, Einbindung in tools/build.js), ohne Browser.
//   node tests/h1_artifact_guard_check.js <Arbeitsbaum>
// Baut in einer Wegwerfkopie des Arbeitsbaums (nur src/, chrome/, firefox/, tools/, vendor/, channel/, LICENSE und
// tests/build_unpacked.js; dist/ des Arbeitsbaums bleibt unberührt):
//  1. die Produktfassung dieses Arbeitsbaums (muss gelingen und sauber sein – unabhängig vom Wächter nachgezählt),
//  2. die Testfassung (Positivkontrolle: der Wächter erkennt dort jedes Testmerkmal),
//  3. verunreinigte Kopien der Produktfassung (jedes Merkmal einzeln, zweites/offenes Shadow-DOM, fehlendes content.js),
//  4. Bau aus verunreinigter Quelle (offenes Shadow-DOM, Testmarkierung, Seitenbrücke): tests/build_unpacked.js und der
//     vollständige tools/build.js müssen abbrechen und dürfen keine Produktfassung bzw. kein ZIP hinterlassen.
// Ein lokaler Bauwächter ist KEIN Nachweis einer aktiven Release-CI (siehe Bericht).
// Ausgabe: OK/FAIL je Zusicherung, „ERGEBNIS: x von y“; Exit 0 (alle OK), 1 (FAIL), 3 (unvollständig).
'use strict';
const fs = require('fs'), os = require('os'), path = require('path'), { spawnSync } = require('child_process');
process.exitCode = 3;
const WT = path.resolve(process.argv[2] || path.join(__dirname, '..'));
let ok = 0, n = 0;
function check(name, cond, detail) {
  n++; if (cond) ok++;
  console.log((cond ? 'OK   ' : 'FAIL ') + name + (detail === undefined ? '' : '  – ' + (typeof detail === 'string' ? detail : JSON.stringify(detail))));
}
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'kadri-h1-guard-'));
function copyTree(dst) {
  for (const d of ['src', 'chrome', 'firefox', 'tools', 'vendor', 'channel']) fs.cpSync(path.join(WT, d), path.join(dst, d), { recursive: true });
  fs.copyFileSync(path.join(WT, 'LICENSE'), path.join(dst, 'LICENSE'));
  fs.mkdirSync(path.join(dst, 'tests'));
  fs.copyFileSync(path.join(WT, 'tests', 'build_unpacked.js'), path.join(dst, 'tests', 'build_unpacked.js'));
  if (fs.existsSync(path.join(WT, 'package.json'))) fs.copyFileSync(path.join(WT, 'package.json'), path.join(dst, 'package.json'));
}
const node = (args, cwd) => spawnSync(process.execPath, args, { cwd, encoding: 'utf8' });
// Unabhängige Zählung (nicht über den Wächter): Merkmale der Testfassung in einer ausgelieferten Fassung
function independentScan(dir) {
  const hits = [];
  const walk = (rel) => {
    for (const e of fs.readdirSync(path.join(dir, rel), { withFileTypes: true })) {
      const r = path.join(rel, e.name);
      if (e.isDirectory()) walk(r);
      else if (/\.(js|json|html|css)$/i.test(e.name)) {
        const t = fs.readFileSync(path.join(dir, r), 'utf8');
        if (t.includes("mode: 'open'") || t.includes('mode: "open"')) hits.push(r + ': open');
        for (const k of ['data-kadri-test', '__kadriTestRequests', 'kadriTestXhr', 'kadriTestRes', 'kadriTestAbort']) if (t.includes(k)) hits.push(r + ': ' + k);
      }
    }
  };
  walk('');
  const c = fs.readFileSync(path.join(dir, 'content.js'), 'utf8');
  if (c.split("attachShadow({ mode: 'closed' })").length !== 2) hits.push('content.js: nicht genau ein geschlossenes Shadow-DOM');
  return hits;
}
try {
  const repo = path.join(tmp, 'repo');
  copyTree(repo);
  // fehlt der Wächter (Stand vor H1), gilt jede Wächter-Zusicherung als nicht erfüllt (Rotnachweis), die Bauprüfungen laufen
  let guard = null;
  try { guard = require(path.join(repo, 'tools', 'artifact-guard.js')); } catch (e) { check('tools/artifact-guard.js vorhanden und ladbar', false, String(e.code || e.message).slice(0, 80)); }
  const problems = (d) => (guard ? guard.productProblems(d) : ['(kein Wächter)']);
  const clean = (d) => !!guard && guard.productProblems(d).length === 0;
  // ---------- 1. Produktfassung dieses Arbeitsbaums ----------
  const prod = path.join(tmp, 'prod');
  const bp = node([path.join(repo, 'tests', 'build_unpacked.js'), prod, 'prod'], repo);
  const prodBuilt = bp.status === 0 && fs.existsSync(path.join(prod, 'content.js'));
  check('Produktfassung dieses Arbeitsbaums: Bau gelingt', prodBuilt, prodBuilt ? undefined : (bp.stderr || '').slice(0, 300));
  if (prodBuilt) {
    const ind = independentScan(prod);
    check('Produktfassung dieses Arbeitsbaums: unabhängig gezählt ohne Testmerkmale, genau ein geschlossenes Shadow-DOM', ind.length === 0, ind);
    check('Produktfassung dieses Arbeitsbaums: Wächter meldet sauber', clean(prod), problems(prod));
    const cli = node([path.join(repo, 'tools', 'artifact-guard.js'), prod], repo);
    check('Wächter-Aufruf: saubere Produktfassung → Exit 0', cli.status === 0, cli.status);
  }
  // ---------- 2. Testfassung: Positivkontrolle ----------
  const test = path.join(tmp, 'test');
  const bt = node([path.join(repo, 'tests', 'build_unpacked.js'), test, 'test'], repo);
  check('Testfassung: Bau gelingt (Wächter greift nur für Produktfassungen)', bt.status === 0, bt.status === 0 ? undefined : (bt.stderr || '').slice(0, 300));
  if (bt.status === 0) {
    const p = guard ? guard.productProblems(test).join(' | ') : '';
    check('Positivkontrolle Testfassung: offenes Shadow-DOM erkannt', /offenes Shadow-DOM/.test(p) && /geschlossen 0/.test(p), p);
    check('Positivkontrolle Testfassung: Testmarkierung data-kadri-test erkannt', /data-kadri-test/.test(p), p);
    check('Positivkontrolle Testfassung: Seitenbrücke (__kadriTestRequests, kadriTestXhr) erkannt', /__kadriTestRequests/.test(p) && /kadriTestXhr/.test(p), p);
    const cli = node([path.join(repo, 'tools', 'artifact-guard.js'), test], repo);
    check('Wächter-Aufruf: Testfassung als Produkt → Exit 1 mit Befund', cli.status === 1 && /BEFUND/.test(cli.stdout), cli.status);
  }
  const cli2 = node([path.join(repo, 'tools', 'artifact-guard.js')], repo);
  check('Wächter-Aufruf ohne Verzeichnis → Exit 2', cli2.status === 2, cli2.status);
  const cli3 = node([path.join(repo, 'tools', 'artifact-guard.js'), path.join(tmp, 'gibt-es-nicht')], repo);
  check('Wächter-Aufruf mit unlesbarem Verzeichnis → nicht sauber (Exit ≠ 0)', cli3.status !== 0, cli3.status);
  // ---------- 3. verunreinigte Kopien der Produktfassung ----------
  if (prodBuilt) {
    const variants = [
      ['content.js', (t) => t.replace("attachShadow({ mode: 'closed' })", "attachShadow({ mode: 'open' })"), 'offenes statt geschlossenes Shadow-DOM in content.js'],
      ['content.js', (t) => t + "\nconst __x = document.createElement('div').attachShadow({ mode: 'closed' });\n", 'zweites Shadow-DOM in content.js'],
      ['content.js', (t) => t + "\ndocument.body.setAttribute('data-kadri-test', '');\n", 'Testmarkierung in content.js'],
      ['content.js', (t) => t + "\nconst __kadriTestRequests = new Map();\n", 'Seitenbrücke __kadriTestRequests in content.js'],
      ['content.js', (t) => t + "\nwindow.addEventListener('message', (e) => { if (e.data && e.data.kadriTestXhr) {} });\n", 'Seitenbrücke kadriTestXhr in content.js'],
      ['page.js', (t) => t + "\nwindow.postMessage({ kadriTestRes: {} }, '*');\n", 'Seitenbrücke kadriTestRes in page.js'],
      ['background.js', (t) => t + "\n// kadriTestAbort\n", 'Testbrücke kadriTestAbort in background.js'],
      ['options.html', (t) => t.replace('<body', '<body data-kadri-test'), 'Testmarkierung in options.html'],
      ['channel/channel-service.js', (t) => t + "\nconst h = document.createElement('div').attachShadow({ mode: \"open\" });\n", 'offenes Shadow-DOM in channel/channel-service.js'],
    ];
    variants.forEach(([f, fn, label], i) => {
      const d = path.join(tmp, 'v' + i);
      fs.cpSync(prod, d, { recursive: true });
      const p = path.join(d, f);
      if (!fs.existsSync(p)) { check('Verunreinigung „' + label + '“: Datei vorhanden (Fall prüfbar)', false, f); return; }
      const before = fs.readFileSync(p, 'utf8'), after = fn(before);
      if (after === before) { check('Verunreinigung „' + label + '“: eingefügt (Fall prüfbar)', false, f); return; }
      fs.writeFileSync(p, after);
      const probs = guard ? guard.productProblems(d) : [];
      check('Verunreinigung „' + label + '“ → Wächter meldet Befund', probs.length > 0, probs);
    });
    const d = path.join(tmp, 'vmissing');
    fs.cpSync(prod, d, { recursive: true });
    fs.rmSync(path.join(d, 'content.js'));
    check('Verunreinigung „content.js fehlt“ → Wächter meldet Befund', !!guard && guard.productProblems(d).length > 0, problems(d));
  }
  // ---------- 4. Bau aus verunreinigter Quelle muss abbrechen ----------
  const SRC = path.join('src', '100-knopf-oberflaeche.js');
  const srcCases = [
    [(t) => t.replace("root = hostEl.attachShadow({ mode: 'closed' });", "root = hostEl.attachShadow({ mode: 'open' });"), 'offenes Shadow-DOM in der Quelle'],
    [(t) => t.replace("root = hostEl.attachShadow({ mode: 'closed' });", "root = hostEl.attachShadow({ mode: 'closed' }); hostEl.setAttribute('data-kadri-test', '');"), 'Testmarkierung in der Quelle'],
    [(t) => t + "\n    window.addEventListener('message', (e) => { if (e.data && e.data.kadriTestXhr) GM_xmlhttpRequest(e.data.kadriTestXhr); });\n", 'Seitenbrücke in der Quelle'],
  ];
  srcCases.forEach(([fn, label], i) => {
    const r = path.join(tmp, 'srepo' + i);
    copyTree(r);
    const p = path.join(r, SRC), before = fs.readFileSync(p, 'utf8'), after = fn(before);
    if (after === before) { check('Bau aus Quelle mit „' + label + '“: Verunreinigung eingefügt (Fall prüfbar)', false); return; }
    fs.writeFileSync(p, after);
    const out = path.join(tmp, 'sout' + i);
    const b = node([path.join(r, 'tests', 'build_unpacked.js'), out, 'prod'], r);
    check('Bau (build_unpacked, Produktfassung) aus Quelle mit „' + label + '“ → Abbruch, keine Fassung hinterlassen',
      b.status !== 0 && /Bau abgebrochen/.test(b.stderr || '') && !fs.existsSync(path.join(out, 'content.js')), { exit: b.status, left: fs.existsSync(path.join(out, 'content.js')) });
    if (i === 0) {
      const full = node([path.join(r, 'tools', 'build.js')], r);
      const dist = path.join(r, 'dist');
      const zips = fs.existsSync(dist) ? fs.readdirSync(dist).filter((x) => /\.zip$/.test(x)) : [];
      check('Bau (tools/build.js, vollständig) aus Quelle mit „' + label + '“ → Abbruch, keine Produktfassung, kein ZIP',
        full.status !== 0 && /Bau abgebrochen/.test(full.stderr || '') && !fs.existsSync(path.join(dist, 'chrome', 'content.js')) && zips.length === 0,
        { exit: full.status, chrome: fs.existsSync(path.join(dist, 'chrome', 'content.js')), zips });
      // Gegenprobe: dieselbe Kopie ohne Verunreinigung baut vollständig (Bauweg erreichbar, nicht nur kaputt)
      fs.writeFileSync(p, before);
      const ok2 = node([path.join(r, 'tools', 'build.js')], r);
      check('Gegenprobe: dieselbe Kopie ohne Verunreinigung – tools/build.js gelingt mit sauberer Produktfassung',
        ok2.status === 0 && fs.existsSync(path.join(dist, 'chrome', 'content.js')) && independentScan(path.join(dist, 'chrome')).length === 0, { exit: ok2.status, err: (ok2.stderr || '').slice(0, 200) });
    }
  });
  console.log('ERGEBNIS: ' + ok + ' von ' + n);
  process.exitCode = ok === n ? 0 : 1;
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
