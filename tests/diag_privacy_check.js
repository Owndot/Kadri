'use strict';
// Echte Diagnosefunktionen, ausschließlich synthetische Adressen und Fehler.
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../src/280-diagnose.js'), 'utf8');
const ctx = vm.createContext({ URL, IS_KADRI: false, addEventListener() {} });
vm.runInContext('(function () {\n' + source.replace(/\}\)\(\);\s*$/, `
  globalThis.t = { diag, diagUrl, urlTail, diagAnon, videoReport, typeShort };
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
// Jede Zeile der Vollfassung prüfen, auch Kurzfelder, Listen und weniger häufige Zweige.
// Nur URL-Eingänge tragen Marker, feste technische Begriffe bleiben lesbar.
const url = 'https://PRIVATE:PRIVATE@cdn.test/v;PRIVATE/movie.mp4?PRIVATE#PRIVATE';
Object.assign(ctx, {
  navigator: { userAgent: 'Chrome/151.0.1 PRIVATE' }, location: { href: url }, lastVia: '-', assetHits: new Map(),
  assetFor: () => ({}), postUrlFor: () => url, fbVideoId: () => '42', vp: null, FB_MIRROR: false,
  creditsFor: () => new Map(), bufCredit: new Map(), hdLog: '-', lastResolve: '-', PH: false, IG: false,
  TT: true, ttLog: '-', ttPostUrl: () => url, openTimes: null, lastIntent: { url, t: 1, how: 'Test' },
  hostOf: u => new URL(u).hostname, nextCancels: 0, hdlDiags: [], CONFIG: {}, plInfo: new Map(),
  navAt: 0, segHits: new Map(), playingStream: () => ({ u: url }), encTag: () => '', metaCount: 0,
  metaMap: new Map(), bodiesRead: 0, sources: [], recent: () => [url], lastNear: [],
  FF_MOBILE: false, NATIVE_NET_START: false   // H2 (b): Erweiterungsfassung (Diagnosezeile „Natives Laden: gesperrt“)
});
const full = ctx.t.diag({ currentSrc: url }, { best: url, ids: ['42'], list: [{ u: url, how: 'Test' }] });
for (const line of full.split('\n')) assert.ok(!line.includes('PRIVATE'));
assert.ok(full.includes('Video-ID im Kasten: 42') && full.includes('Browser: Chrome 151'));
assert.equal(urlTail(url, 50), '…/v/movie.mp4');
assert.ok(full.includes('MP4 | cdn.test …/v/movie.mp4'));
Object.defineProperty(ctx, 'navigator', { get() { throw { name: 'PRIVATE', message: 'PRIVATE', stack: 'PRIVATE' }; } });
assert.equal(diagAnon(), 'Kadri – anonymisierte Diagnose: Fehler');
console.log('PASS Diagnosefelder, Kürzung und feste Fehlermeldung');
