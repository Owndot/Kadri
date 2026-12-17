// Offline. Originalteile aus der Produktfassung, ohne Browser oder Netzwerk.
'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const content = fs.readFileSync('dist/chrome/content.js', 'utf8');
const { pslBase, pslBoundary } = require(process.cwd() + '/vendor/psl.js');
function part(first, last) {
  const a = content.indexOf(first), b = content.indexOf(last, a + 1);
  assert(a >= 0 && b > a, first);
  return content.slice(a, b);
}
const sites = part('const SHARED_SUFFIX =', 'function needsResolve(');
const old = vm.runInNewContext(sites + '\n({ baseDomain, SHARED_SUFFIX })');
const notes = [], requests = [], pages = [];
let reply, disconnect;
const port = {
  onMessage: { addListener(f) { reply = f; } },
  onDisconnect: { addListener(f) { disconnect = f; } },
  postMessage(m) { requests.push(m); }, disconnect() {}
};
const model = {
  URL, location: new URL('https://a.test/'), api: { runtime: { connect: () => port } },
  gmXhr: () => model.GM_xmlhttpRequest, mediaReferrer: () => '', fileNameFor: () => 'demo.mp4',
  toast: msg => notes.push(msg), fetch: u => { pages.push(u); throw Error('offline'); }
};
vm.runInNewContext([
  part('let kadriPslCache', '// ===== Ende Public Suffix List'), sites,
  part('const PURPOSES =', '// ---------- Meldungen des Hintergrunds'),
  part('function kadriErrKind(', 'function hdlDiagGetList('),
  part('let dlBusy =', 'let lastIntent =')
].join('\n'), model);
const merged = [];
for (const suffix of old.SHARED_SUFFIX) {
  const a = 'a.' + suffix, b = 'b.' + suffix;
  assert.notEqual(old.baseDomain(a), old.baseDomain(b));
  assert.equal(model.baseDomain(a), pslBase(a));
  assert.equal(model.baseDomain(b), pslBase(b));
  if (pslBase(a) === pslBase(b)) {
    assert(pslBoundary(pslBase(a)));
    merged.push(suffix);
  }
}
console.log('explicit groups', old.SHARED_SUFFIX.length, 'now same site', merged.length, merged.join(' '));
model.directDownload('https://a.test/test.mp4', null, () => true);
assert.equal(requests.length, 1);
assert.equal(requests[0].anonymous, false);
reply({ t: 'head', status: 200, finalUrl: requests[0].url });
disconnect();
assert.equal(pages.length, 0);
assert.equal(requests.length, 1);
console.log('head 200, disconnect, retries 0, message:', notes.at(-1));
