'use strict';
// Echte Diagnosefunktionen, ausschließlich synthetische Adressen und Fehler.
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../src/280-diagnose.js'), 'utf8');
const ctx = vm.createContext({ URL, addEventListener() {} });
vm.runInContext('(function () {\n' + source.replace(/\}\)\(\);\s*$/, `
  globalThis.t = { diagUrl, urlTail, diagAnon, videoReport, typeShort };
})();`), ctx);
const { diagUrl, urlTail, diagAnon, videoReport, typeShort } = ctx.t;
ctx.mediaTypeOf = (u) => u === 'https://cdn.test/movie?A' ? 'hls' : u === 'https://cdn.test/movie?B' ? 'dash' : '';
ctx.MEDIA_RE = /\.(mp4|webm)$/i;
assert.equal(typeShort('https://cdn.test/movie?A'), 'M3U8');
assert.equal(typeShort('https://cdn.test/movie?B'), 'MPD');
assert.equal(typeShort('https://cdn.test/movie?C'), '?');
assert.equal(typeShort('https://cdn.test/file.webm?end=.mp4'), 'WEBM');
const cases = [
  ['https://user:PRIVATE@cdn.test:8443/path/film.mp4?PRIVATE#PRIVATE', 'https://cdn.test:8443/path/film.mp4'],
  ['https://cdn.test/film.mp4?x=abc&PRIVATE#frag', 'https://cdn.test/film.mp4'],
  ['http://[::1]/a#PRIVATE', 'http://[::1]/a'],
  ['https://cdn.test/a;session=PRIVATE/b', 'https://cdn.test/a/b'],
  ['blob:https://cdn.test/PRIVATE', 'blob:'],
  ['data:video/mp4,PRIVATE', '-'],
  ['file:///PRIVATE', '-'],
  ['https://[PRIVATE', '-'],
  ['PRIVATE', '-'],
  [null, '-']
];
for (const [input, expected] of cases) assert.equal(diagUrl(input), expected);
assert.equal(urlTail('https://test.invalid/clip.mp4?PRIVATE', 8), '…clip.mp4');
assert.ok(!diagUrl('https://cdn.test/abc12345678901234567890PRIVATE/a').includes('PRIVATE'));
Object.assign(ctx, {
  window: {}, location: { hostname: 'test.invalid' }, shadowVids: [], SHOW_DOWNLOAD: false, DOWNLOAD_ONLY: false,
  document: { getElementsByTagName: () => [] },
  allVideos: () => [{ getBoundingClientRect: () => ({}), currentSrc: cases[0][0] }], visibleArea: () => 0
});
const report = videoReport();
assert.ok(report.includes('film.mp4') && !report.includes('PRIVATE') && !report.includes('user'));
Object.defineProperty(ctx, 'navigator', { get() { throw { name: 'PRIVATE', message: 'PRIVATE', stack: 'PRIVATE' }; } });
assert.equal(diagAnon(), 'Kadri – anonymisierte Diagnose: Fehler');
console.log('PASS Diagnosefelder, Kürzung und feste Fehlermeldung');
