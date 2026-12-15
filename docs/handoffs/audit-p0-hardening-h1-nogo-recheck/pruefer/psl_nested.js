// Unabhängige Ableitung: öffentliche Endungen (Regeln der gebündelten PSL), die UNTER einer registrierbaren Domain liegen.
// Für solche Paare (S, P) gilt: Host t.P hat pslBase t.P != S, aber DNR-Domainabgleich "S" passt (Suffix).
const { pslBase } = require(process.argv[2]);
const src = require('fs').readFileSync(process.argv[2], 'utf8');
const list = JSON.parse(src.match(/const PSL_LIST = (".*?");/)[1]).split(',');
const out = [];
for (let r of list) {
  if (r[0] === '!') continue;
  const wild = r.startsWith('*.'); if (wild) r = r.slice(2);
  const p = r.split('.');
  for (let i = 1; i < p.length - 1; i++) {
    const s = p.slice(i).join('.');
    if (pslBase(s) === s && pslBase('zz.' + s) === s) { out.push([s, (wild ? '*.' : '') + r]); break; }
  }
}
const by = {};
out.forEach(([s, r]) => (by[s] = by[s] || []).push(r));
console.log('Paare', out.length, 'registrierbare Domains mit eingebetteten öffentlichen Endungen', Object.keys(by).length);
for (const s of process.argv.slice(3)) console.log(s, JSON.stringify((by[s] || []).slice(0, 8)), (by[s]||[]).length);
console.log(Object.keys(by).slice(0, 60).join(' '));
