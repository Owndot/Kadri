// Audit-Wrapper: baut genau eine ungepackte Chrome-Fassung aus einem Kadri-Worktree, ohne dist/ und ohne ZIP.
// node buildext.js <worktree> <outdir> <test|prod>
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const [wt, out, mode] = process.argv.slice(2);
let src = fs.readFileSync(path.join(wt, 'tools', 'build.js'), 'utf8').replace(/^#!.*\n/, '');
const cut = src.indexOf('fs.mkdirSync(DIST, { recursive: true });');
if (cut < 0) throw new Error('Bauskript-Struktur unerwartet');
src = src.slice(0, cut) + '\nwrite(__OUT, "chrome", __TEST);\n';
const ctx = { require, process, console, __dirname: path.join(wt, 'tools'), __OUT: path.resolve(out), __TEST: mode === 'test', Buffer };
vm.runInNewContext(src, ctx, { filename: 'build.js' });
console.log('gebaut', mode, out);
