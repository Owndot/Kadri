#!/usr/bin/env node
// Erzeugt vendor/psl.js aus vendor/public_suffix_list.dat (offizielle Public Suffix List, https://publicsuffix.org,
// Mozilla Public License 2.0). Nur nötig, wenn die Liste erneuert wird – der normale Bau kopiert vendor/psl.js nur.
//   node tools/make-psl.js
// Die Regeln kommen in Kleinbuchstaben und als Punycode (so stehen Adressen in URL.hostname), ohne Kommentare.
//
// H1-Mandantengrenzen: Zusätzlich zur PSL gelten Kadris ausdrückliche Mandantengrenzen – die Hosting-Endungen aus
// SHARED_SUFFIX in src/070-extern-ytdlnis.js (einzige Quelle; dieselbe Liste nutzt das Userscript ohne PSL). Unter
// jeder davon ist jede Unterdomain eine eigene Site (angreifer.wordpress.com ≠ opfer.wordpress.com), auch wenn die
// gebündelte PSL die Endung nicht kennt. Sie gehen als zusätzliche normale Regeln in dieselbe Auswertung ein: Es gilt
// die längste passende Regel, also stets die feinere (strengere) der beiden Grenzen – nie eine gröbere. Wer die Liste
// in src/070 ändert, muss dieses Werkzeug neu laufen lassen (tests/psl_release_check.js erzwingt das).
'use strict';
const fs = require('fs'), path = require('path'), crypto = require('crypto'), url = require('url');
const ROOT = path.join(__dirname, '..');
const datFile = path.join(ROOT, 'vendor', 'public_suffix_list.dat');
const dat = fs.readFileSync(datFile);
const sha = crypto.createHash('sha256').update(dat).digest('hex');
const rules = [];
for (let line of dat.toString('utf8').split('\n')) {
  line = line.trim().split(/\s/)[0];
  if (!line || line.startsWith('//')) continue;
  let pre = '';
  if (line.startsWith('!')) { pre = '!'; line = line.slice(1); }
  if (line.startsWith('*.')) { pre += '*.'; line = line.slice(2); }
  const a = url.domainToASCII(line);
  if (!a) { console.error('Regel nicht umwandelbar: ' + line); process.exit(1); }
  rules.push(pre + a.toLowerCase());
}
// ---------- Mandantengrenzen aus src/070 (SHARED_SUFFIX) ----------
const srcFile = path.join(ROOT, 'src', '070-extern-ytdlnis.js');
const lm = /const SHARED_SUFFIX = \[([^\]]*)\];/.exec(fs.readFileSync(srcFile, 'utf8'));
if (!lm || !/^(\s*'[a-z0-9.-]+'\s*,?)+\s*$/.test(lm[1])) { console.error('SHARED_SUFFIX in src/070 nicht gefunden oder nicht lesbar'); process.exit(1); }
const tenants = lm[1].match(/'[^']+'/g).map((x) => x.slice(1, -1));
for (const t of tenants) {
  if (url.domainToASCII(t) !== t || t.split('.').length < 2 || t.split('.').some((l) => !l)) { console.error('Mandantenendung ungültig: ' + t); process.exit(1); }
}
if (new Set(tenants).size !== tenants.length) { console.error('Mandantenendung doppelt'); process.exit(1); }
const tsha = crypto.createHash('sha256').update(tenants.join(',')).digest('hex');
const out = `// Erzeugt von tools/make-psl.js aus vendor/public_suffix_list.dat (SHA-256 ${sha}).
// Public Suffix List, https://publicsuffix.org – Mozilla Public License 2.0 (siehe psl.LICENSE).
// Dazu Kadris ausdrückliche Mandantengrenzen: ${tenants.length} Hosting-Endungen aus src/070-extern-ytdlnis.js SHARED_SUFFIX (SHA-256 ${tsha}).
// Beide Listen gelten gemeinsam; die längste passende Regel entscheidet, also immer die strengere Trennung.
// pslBase(host) → die „registrierbare Domain“ (eTLD+1): www.bbc.co.uk → bbc.co.uk, alice.eu.org → alice.eu.org.
// Ist host selbst eine öffentliche Endung (github.io), kommt host zurück.
// pslBoundary(site) → dieselbe Site in der Sprache von declarativeNetRequest (Domain-Suffix), siehe unten.
'use strict';
const PSL_LIST = ${JSON.stringify(rules.join(','))};
const KADRI_TENANT_SUFFIXES = ${JSON.stringify(tenants.join(','))};
const { pslBase, pslBoundary } = (() => {
  const R = new Set(), W = new Set(), X = new Set();
  for (const r of PSL_LIST.split(',')) {
    if (r[0] === '!') X.add(r.slice(1));
    else if (r.startsWith('*.')) W.add(r.slice(2));
    else R.add(r);
  }
  // H1-Mandantengrenzen: jede ausdrückliche Hosting-Endung als normale Regel (Unterdomains = eigene Sites). Die Auswertung
  // nimmt die längste passende Regel – eine Mandantenendung kann eine PSL-Grenze nur verfeinern, nie vergröbern.
  for (const t of KADRI_TENANT_SUFFIXES.split(',')) R.add(t);
  // Anzahl der Teile der öffentlichen Endung (längste passende Regel; Ausnahmen „!“ gehen vor; sonst Regel „*“ = 1)
  const suffixLen = (p) => {
    for (let i = 0; i < p.length; i++) {
      const rest = p.slice(i).join('.');
      if (X.has(rest)) return p.length - i - 1;
      if (R.has(rest)) return p.length - i;
      if (i + 1 < p.length && W.has(p.slice(i + 1).join('.'))) return p.length - i;
    }
    return 1;
  };
  const ip = (h) => /^[\\d.]+$/.test(h) || h.indexOf(':') >= 0 || h.indexOf('[') >= 0;
  const base = (host) => {
    const h = String(host || '').toLowerCase().replace(/\\.$/, '');
    if (!h || ip(h)) return h;   // IP-Adresse: nur sie selbst
    const p = h.split('.');
    const n = suffixLen(p);
    return n >= p.length ? h : p.slice(-(n + 1)).join('.');
  };
  // H1 A2-1: Sitzungsgrenze einer Site für declarativeNetRequest. requestDomains/excludedRequestDomains vergleichen per
  // Domain-Suffix: „amazonaws.com“ umfasst dort auch evil.s3.amazonaws.com – laut PSL eine ANDERE Site. Darum liefert
  // pslBoundary(site) die Teilbäume unterhalb der Site, die zu anderen Sites gehören („nested“, minimal, sortiert):
  //   - jede Regel P unterhalb der Site (s3.amazonaws.com: P und alles darunter ist fremd)
  //   - jede Ausnahme !E unterhalb der Site (E ist eine eigene registrierbare Site)
  //   - jeder Platzhalter *.Q mit Q unterhalb der Site: der ganze Teilbaum Q. Q selbst gehört noch zur Site, wird damit
  //     aber mitgesperrt (bewusst: kein Abfluss, nur weniger Funktion für den reinen Namensknoten Q)
  // Damit gilt für jeden Host h: dnrSuffix(h, site) ∧ ¬dnrSuffix(h, nested) ⇒ pslBase(h) = site (geprüft über die
  // gesamte gebündelte Liste: tests/h1p_psl_boundary_check.js).
  // null = für diese Site lässt sich die Grenze mit Domain-Suffixen NICHT ausdrücken – keine Sitzung:
  //   - die Site ist selbst eine öffentliche Endung (github.io, s3.amazonaws.com): jede Unterdomain ist eine andere Site
  //   - es gibt *.site (sch.uk): ebenso
  //   - leerer Name
  // IP-Adressen: nur sie selbst, ohne Unterbäume ({ nested: [] }).
  const cache = new Map();
  const boundary = (site) => {
    const s = String(site || '').toLowerCase();
    if (!s || s !== base(s)) return null;   // nur kanonische Sites (Ergebnis von pslBase, ohne abschließenden Punkt)
    if (ip(s)) return { nested: [] };
    if (cache.has(s)) return cache.get(s);
    let r;
    const p = s.split('.');
    if (suffixLen(p) >= p.length || W.has(s)) r = null;
    else {
      const tail = '.' + s, all = [];
      for (const x of R) if (x.endsWith(tail)) all.push(x);
      for (const x of W) if (x.endsWith(tail)) all.push(x);
      for (const x of X) if (x.endsWith(tail)) all.push(x);
      all.sort((a, b) => a.split('.').length - b.split('.').length || (a < b ? -1 : a > b ? 1 : 0));
      const nested = [];
      for (const x of all) if (!nested.some((d) => x === d || x.endsWith('.' + d))) nested.push(x);
      nested.sort();
      r = Object.freeze({ nested: Object.freeze(nested) });
    }
    if (cache.size > 256) cache.clear();
    cache.set(s, r);
    return r;
  };
  return { pslBase: base, pslBoundary: boundary };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = { pslBase, pslBoundary };
`;
// Vor dem Schreiben: Jede Mandantenendung trennt im Ergebnis wirklich (keine PSL-Ausnahme „!“ hebt sie auf), und keine
// Site wird gegenüber der reinen PSL gröber. Sonst kein neues vendor/psl.js.
{
  const vm = require('vm');
  const load = (code) => vm.runInNewContext(code + '\n;({ pslBase, pslBoundary })', {});
  const merged = load(out), pure = load(out.replace(/^const KADRI_TENANT_SUFFIXES = .*$/m, 'const KADRI_TENANT_SUFFIXES = "";').replace("for (const t of KADRI_TENANT_SUFFIXES.split(',')) R.add(t);", ''));
  const bad = [];
  for (const t of tenants) {
    for (const [h, want] of [[t, t], ['a.' + t, 'a.' + t], ['b.a.' + t, 'a.' + t], ['www.' + t, 'www.' + t]]) {
      if (merged.pslBase(h) !== want) bad.push(h + ' → ' + merged.pslBase(h) + ' (erwartet ' + want + ')');
    }
    if (merged.pslBoundary(t) !== null) bad.push(t + ': Sitzungsgrenze darstellbar');
  }
  for (const r of rules) {
    const x = r.replace(/^!/, '').replace(/^\*\./, '');
    for (const h of [x, 'a.' + x, 'b.a.' + x]) {
      const m = merged.pslBase(h), p = pure.pslBase(h);
      if (m !== p && !m.endsWith('.' + p)) bad.push(h + ': ' + m + ' gröber als PSL ' + p);
    }
  }
  if (bad.length) { console.error('Mandantengrenzen nicht durchsetzbar:\n  ' + bad.slice(0, 20).join('\n  ')); process.exit(1); }
}
fs.writeFileSync(path.join(ROOT, 'vendor', 'psl.js'), out);
console.log('vendor/psl.js: ' + rules.length + ' Regeln + ' + tenants.length + ' Mandantenendungen, ' + Math.round(out.length / 1024) + ' KB (Liste SHA-256 ' + sha + ')');
