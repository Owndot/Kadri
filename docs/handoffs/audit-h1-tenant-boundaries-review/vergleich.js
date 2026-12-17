// Im Wurzelverzeichnis des Auditbranches mit Node 24 ausführen. Nur lokale Git-Objekte und Testattrappen.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const os = require('node:os');
const { execFileSync, spawnSync } = require('node:child_process');
const base = 'f39e466d8454ac4153a49b2356b9d8015ebca27c';
const old = file => execFileSync('git', ['show', base + ':' + file], { encoding: 'utf8' });
const read = file => fs.readFileSync(file, 'utf8');
const src = 'src/070-extern-ytdlnis.js', psl = 'vendor/psl.js', dat = 'vendor/public_suffix_list.dat';
const list = code => JSON.parse(/const SHARED_SUFFIX = (\[[^\]]+\]);/.exec(code)[1].replaceAll("'", '"'));
const tenants = list(old(src));
assert.equal(new Set(tenants).size, 34);
assert.equal(tenants.length, 34);
assert.deepEqual(list(read(src)), tenants);
assert.equal(read(dat), old(dat));

const before = old(psl), after = read(psl);
const load = code => vm.runInNewContext(code + '\n;({pslBase, pslBoundary, PSL_LIST})');
const a = load(before), b = load(after);
assert.equal(a.PSL_LIST, b.PSL_LIST);
assert.equal(vm.runInNewContext(after + '\n;KADRI_TENANT_SUFFIXES'), tenants.join(','));
const addition = "  for (const t of KADRI_TENANT_SUFFIXES.split(',')) R.add(t);";
assert.equal(after.split('\n').filter(x => x === addition).length, 1);
const codeLines = s => s.split('\n').filter(line => !line.trim().startsWith('//'));
assert.deepEqual(codeLines(after).filter(l => !l.startsWith('const KADRI_TENANT_SUFFIXES = ') && l !== addition), codeLines(before));
const rules = a.PSL_LIST.split(',');
const nodes = rules.map(r => r.replace(/^!|^\*\./, ''));
const delta = tenants.filter(t => !rules.includes(t));
assert.deepEqual(delta, ['glitch.me', 'wordpress.com', 'tumblr.com', 'neocities.org', 'b-cdn.net']);
const subrules = tenants.flatMap(t => nodes.filter(n => n.endsWith('.' + t)));
console.log('Altbestand 34/34, PSL unverändert, Regeln', rules.length, 'darunter feinere Regeln', subrules.length);
for (const t of delta) {
  assert.equal(t.split('.').length, 2);
  assert(rules.includes(t.split('.')[1]));
  assert(!nodes.some(n => n === t || n.endsWith('.' + t)));
  assert.deepEqual([...a.pslBoundary(t).nested], []);
}
console.log('Neue normale Regeln ohne Unterregeln oder Konflikte:', delta.join(', '));
for (const t of tenants) {
  assert.equal(b.pslBoundary(t), null);
  for (const label of ['a', 'b', 'xn--bcher-kva', 'xy-5']) {
    const site = label + '.' + t;
    for (const h of [site, 'z.y.x.' + site, 'CDN.' + site.toUpperCase() + '.']) {
      assert.equal(b.pslBase(h), site);
      assert.equal(a.pslBase(h), delta.includes(t) ? t : site);
    }
    const prior = a.pslBoundary(a.pslBase(site)), current = b.pslBoundary(site);
    assert(prior && current);
    assert.deepEqual([...current.nested], [...prior.nested]);
  }
}
for (const node of subrules) {
  for (const host of [node, 'u.' + node, 'v.u.' + node]) {
    const site = a.pslBase(host);
    assert.equal(b.pslBase(host), site);
    assert.equal(JSON.stringify(a.pslBoundary(site)), JSON.stringify(b.pslBoundary(site)));
  }
}
console.log('OK Basis und Grenzen der Mandanten sowie aller vorhandenen Unterregeln');

// Generator in einer temporären Kopie. Bei Ablehnung muss ein vorhandenes Artefakt unangetastet bleiben.
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'kadri-audit-'));
function generator(name, source, data, expectedError) {
  const tool = 'tools/make-psl.js';
  for (const [file, content] of [[tool, read(tool)], [src, source], [dat, data], [psl, 'sentinel']]) {
    const to = path.join(dir, file);
    fs.mkdirSync(path.dirname(to), { recursive: true });
    fs.writeFileSync(to, content);
  }
  const result = spawnSync(process.execPath, [tool], { cwd: dir, encoding: 'utf8' });
  const out = read(path.join(dir, psl));
  assert.equal(result.status, expectedError ? 1 : 0, result.stderr);
  if (expectedError) {
    assert.match(result.stderr, expectedError);
    assert.equal(out, 'sentinel');
  } else assert.equal(out, after);
  console.log('OK Generator', name);
}
try {
  generator('Reproduktion', read(src), read(dat));
  generator('Duplikat abgelehnt', read(src).replace("'glitch.me'", "'github.io'"), read(dat), /doppelt/);
  generator('Ausnahme abgelehnt', read(src), read(dat) + '\n!glitch.me\n', /glitch\.me/);
  generator('Feinere Regel am Testnamen konservativ abgelehnt', read(src), read(dat) + '\na.glitch.me\n', /b\.a\.glitch\.me/);
} finally { fs.rmSync(dir, { recursive: true, force: true }); }

// Nur die vorhandene Browserattrappe laden. Es laufen keine Testfälle aus ihrem eigenen Hauptprogramm.
const helper = read('tests/h1n_bridge_boundary_check.js').split('const iframe =')[0];
const { world, top, run } = vm.runInNewContext(helper + '\n;({world, top, run})', {
  require, console, __dirname: path.resolve('tests'), process: { argv: ['', '', 'chrome/background.js'] },
  URL, AbortController, setTimeout, clearTimeout, btoa, atob, TextEncoder, TextDecoder, crypto: globalThis.crypto
});
async function responses() {
  let denied = 0, allowed = 0;
  for (const t of tenants) {
    const origin = 'https://a.' + t;
    for (const end of ['https://b.' + t, 'https://' + t, 'http://a.' + t, 'https://cdn.a.' + t]) {
      const w = world(), fetchMock = w.ctx.fetch;
      const finalUrl = end + '/final';
      let reads = 0;
      w.ctx.fetch = async (...args) => {
        const response = await fetchMock(...args);
        return { ...response, url: finalUrl, text: async () => { reads++; return 'LOCAL'; } };
      };
      const reply = await run(w, top(origin + '/page'), {
        url: origin + '/start', purpose: 'subtitle', anonymous: false
      });
      assert.equal(reply.fetched, 1);
      assert.equal(reply.cred, 'include');
      assert.deepEqual([...reply.sent], [origin + '/start']);
      const msgs = JSON.parse(JSON.stringify(reply.raw));
      if (end.startsWith('https://cdn.')) {
        assert.deepEqual(msgs.map(m => m.t), ['head', 'done']);
        assert.equal(msgs[0].finalUrl, finalUrl);
        assert.equal(reads, 1);
        allowed++;
      } else {
        assert.equal(reads, 0);
        assert.deepEqual(msgs, [{ t: 'error', timeout: false, code: 'boundary',
          msg: 'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt' }]);
        denied++;
      }
    }
  }
  console.log('OK Endadresse im Portablauf, nur boundary', denied, 'eigene Antwort', allowed);
}
responses().catch(e => { console.error(e); process.exitCode = 1; });
