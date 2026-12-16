#!/usr/bin/env node
// Kennzahlen der gebündelten Public Suffix List für die Sitzungsgrenze (nur lesend; ändert keine Daten).
//   node tools/psl-stats.js [Repo-Wurzel]
// Definition „Site“: registrierbare Domain s mit pslBase(s) === s, für die pslBoundary(s) eine DNR-Grenze liefert.
// Gezählt: Sites mit nicht-leerer Liste eingebetteter fremder Teilbäume (nested), Summe der minimalen Teilbäume,
// und Platzhalterregeln *.Q, deren Knoten Q innerhalb einer darstellbaren Site liegt (Sitzungsziele dort: abgelehnt).
'use strict';
const fs = require('fs'), path = require('path'), url = require('url');
const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
const { pslBase, pslBoundary } = require(path.join(root, 'vendor', 'psl.js'));
const lines = fs.readFileSync(path.join(root, 'vendor', 'public_suffix_list.dat'), 'utf8').split('\n')
  .map((l) => l.trim().split(/\s/)[0]).filter((l) => l && !l.startsWith('//'));
const ascii = (r) => (url.domainToASCII(r) || r).toLowerCase();
const cand = new Set();
for (const l of lines) {
  const p = ascii(l.replace(/^!/, '').replace(/^\*\./, '')).split('.');
  for (let i = 1; i < p.length; i++) { const b = pslBase(p.slice(i).join('.')); if (b) cand.add(b); }
}
let sites = 0, subtrees = 0;
for (const s of cand) { const b = pslBoundary(s); if (b && b.nested.length) { sites++; subtrees += b.nested.length; } }
const W = lines.filter((l) => l.startsWith('*.')).map((l) => ascii(l.slice(2)));
const inside = W.filter((q) => { const b = pslBase(q); return b && b !== q && pslBoundary(b); });
console.log(JSON.stringify({
  rules: lines.length, normal: lines.filter((l) => !/^[!*]/.test(l)).length, wildcard: W.length,
  exception: lines.filter((l) => l.startsWith('!')).length,
  sitesWithNestedSuffixes: sites, minimalNestedSubtrees: subtrees, wildcardNodesInsideSites: inside.length,
}));
