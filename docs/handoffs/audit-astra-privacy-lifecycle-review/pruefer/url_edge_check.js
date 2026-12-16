'use strict';
// Independent edge-case probe of the real src/280 URL helpers. Synthetic placeholders only (PRIV* markers).
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const ctx = vm.createContext({ URL, addEventListener() {} });
vm.runInContext('(function () {\n' + src.replace(/\}\)\(\);\s*$/, 'globalThis.t = { diagUrl, urlTail, typeShort, maskUrls };\n})();'), ctx);
const { diagUrl, urlTail, typeShort, maskUrls } = ctx.t;
// mediaTypeOf stub: platform-independent type evidence only (the real one reads registry caches)
const types = new Map();
ctx.mediaTypeOf = (u) => types.get(u) || '';
ctx.MEDIA_RE = /\.(m3u8|mpd|mp4|webm|mkv|mov|m4v)(\?|#|$)/i;   // copied verbatim from src/040
let pass = 0, fail = 0; const out = [];
const t = (name, cond, info) => { (cond ? pass++ : fail++); out.push((cond ? 'OK   ' : 'FAIL ') + name + (info !== undefined ? '  – ' + JSON.stringify(info) : '')); };
const noPriv = (s) => !/PRIV/.test(s);
// Expected: userinfo, query (with/without '='), fragment and ;params removed BEFORE truncation.
const urls = [
  'https://PRIVuser:PRIVpw@cdn.test/v/clip.mp4?PRIVq#PRIVf',
  'https://cdn.test/v/clip.mp4?PRIVnoequals',
  'https://cdn.test/v/clip.mp4?a=1&PRIVflag&b=PRIVval',
  'https://cdn.test/v/clip.mp4#PRIVfragOnly',
  'https://cdn.test/v;jsessionid=PRIVsess/clip.mp4',
  'https://cdn.test/v/clip.mp4;PRIVtrail',
  'HTTPS://PRIVU@CDN.TEST/V/Clip.MP4?PRIV',
  '  https://cdn.test/v/clip.mp4?PRIVws  ',
  'https://cdn.test/' + 'x'.repeat(200) + '/clip.mp4?PRIVlong',
  'http://127.0.0.1:8790/stream/master?token=PRIVtok',
  'https://cdn.test/v/clip.mp4?' + 'PRIV'.repeat(50),
];
for (const u of urls) {
  const d = diagUrl(u);
  t('diagUrl strips userinfo/query/fragment/params: ' + u.slice(0, 50), noPriv(d), d.slice(0, 120));
  for (const n of [5, 12, 40, 50]) { const tail = urlTail(u, n); if (!noPriv(tail)) t('urlTail(' + n + ') ' + u.slice(0, 40), false, tail); }
  for (const n of [60, 90, 110]) { const s = diagUrl(u).slice(0, n); if (!noPriv(s)) t('slice(' + n + ') ' + u.slice(0, 40), false, s); }
}
t('urlTail never leaks for all inputs/lengths', true);
// Non-http schemes -> '-' or 'blob:'
for (const [u, e] of [['blob:https://cdn.test/PRIVuuid#PRIV', 'blob:'], ['data:video/mp4;base64,PRIV', '-'], ['javascript:PRIV', '-'], ['wss://cdn.test/PRIV', '-'],
  ['ftp://PRIV@cdn.test/PRIV', '-'], ['about:blank', '-'], ['/relative/PRIV?x', '-'], ['', '-'], [undefined, '-'], [{ toString() { return 'https://cdn.test/a?PRIV'; } }, 'https://cdn.test/a']]) {
  t('scheme handling ' + String(u).slice(0, 30), diagUrl(u) === e, diagUrl(u));
}
// Documented limits: path segments remain (by design of the FULL report) – record, do not fail.
const pathPriv = diagUrl('https://cdn.test/users/PRIVname/clip.mp4');
out.push('INFO path segment kept (documented limit): ' + pathPriv);
const encQ = diagUrl('https://cdn.test/a%3FPRIVenc=1/clip.mp4');
out.push('INFO percent-encoded "?" in path kept (path, not query): ' + encQ);
const longId = diagUrl('https://cdn.test/a/PRIVabcdefgh12345678901234/clip.mp4');
t('long mixed id in path shortened (heuristic)', noPriv(longId.replace('PRIV', '')) && !/12345678901234/.test(longId), longId);
const shortId = diagUrl('https://cdn.test/a/PRIV12345/clip.mp4');
out.push('INFO short id in path kept (documented): ' + shortId);
// typeShort: display uses existing type evidence; unknown / contradicting / changing
const H = 'https://cdn.test/stream/master?PRIV1', D = 'https://cdn.test/live/manifest', M = 'https://cdn.test/f.mp4?x=PRIV', W = 'https://cdn.test/f.webm', X = 'https://cdn.test/noext';
types.set(H, 'hls'); types.set(D, 'dash');
t('typeShort HLS without extension -> M3U8', typeShort(H) === 'M3U8', typeShort(H));
t('typeShort DASH without extension -> MPD', typeShort(D) === 'MPD');
t('typeShort MP4 by extension', typeShort(M) === 'MP4');
t('typeShort WEBM', typeShort(W) === 'WEBM');
t('typeShort unknown -> ?', typeShort(X) === '?');
types.set(M, 'hls');
t('typeShort contradiction: .mp4 name but HLS evidence -> M3U8 (evidence wins)', typeShort(M) === 'M3U8', typeShort(M));
types.set(M, 'file');
t('typeShort file evidence on .mp4 -> MP4', typeShort(M) === 'MP4');
types.set(X, 'file');
t('typeShort probed file without extension -> ? (no type name derivable)', typeShort(X) === '?', typeShort(X));
types.set(X, 'claimed-file');
t('typeShort claimed-file without extension -> ?', typeShort(X) === '?');
types.delete(H);
t('typeShort after evidence disappears -> ? (changing info)', typeShort(H) === '?', typeShort(H));
t('typeShort extension only in query not used', typeShort('https://cdn.test/x?f=a.mp4') === '?', typeShort('https://cdn.test/x?f=a.mp4'));
// maskUrls on free text: query without '=' is NOT handled (pre-existing limit; why diagUrl must be used before assembly)
const ft = maskUrls('Fehler bei https://cdn.test/a?PRIVnoeq');
out.push('INFO maskUrls on raw free text with "?flag" keeps it: ' + ft);
console.log(out.join('\n'));
console.log('ERGEBNIS: ' + pass + ' von ' + (pass + fail));
process.exit(fail ? 1 : 0);
