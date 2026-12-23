// Oberfläche ohne Sprachmischung: Jeder deutsche Text, den Kadri anzeigt (Hinweise, Einblendungen, Menüs, Beschriftungen),
// hat eine englische Fassung. Gelesen wird der Quelltext; geprüft wird mit der echten Übersetzung aus src/020.
const fs = require('fs'), path = require('path'), vm = require('vm');
const SRC = path.join(__dirname, '..', 'src');
const read = (f) => fs.readFileSync(path.join(SRC, f), 'utf8');
const files = fs.readdirSync(SRC).filter((f) => /^\d{3}-[\w-]+\.js$/.test(f)).sort();
const lang = files.find((f) => f.startsWith('020'));
const text = read(lang), a = text.indexOf('  const EN = {'), z = text.indexOf('  const SKIP = ');
let en = true;
const box = vm.createContext({ UI_EN: () => en });
vm.runInContext(text.slice(a, z) + '\nthis.tr = tr; this.plainWhy = plainWhy; this.EN = EN;', box);
let ok = 0, bad = 0;
const check = (n, c, i) => { console.log((c ? 'OK   ' : 'FAIL ') + n + (i ? '  – ' + i : '')); c ? ok++ : bad++; };

// Zeichenketten eines Aufrufs: alle '…'-Literale in den Klammern (auch verkettete Teile, Bedingungen)
function calls(src, name) {
  const out = [], re = new RegExp('(?<![\\w.])' + name + '\\(', 'g');
  let m;
  while ((m = re.exec(src))) {
    let i = re.lastIndex, d = 1, lits = [];
    for (; i < src.length && d; i++) {
      const c = src[i];
      if (c === '/' && src[i + 1] === '/' && src[i - 1] !== ':') { while (src[i] !== '\n') i++; continue; }
      if (c === '(') d++; else if (c === ')') d--;
      else if (c === "'" || c === '"' || c === '`') { let j = i + 1, s = ''; while (src[j] !== c) { if (src[j] === '\\') { s += src[j + 1]; j += 2; } else s += src[j++]; } lits.push(s); i = j; }
    }
    out.push({ at: src.slice(0, m.index).split('\n').length, lits });
  }
  return out;
}
const GERMAN = /[äöüßÄÖÜ]|\b(nicht|kein|keine|der|die|das|und|oder|bitte|ist|wird|zu|vom|im|mit|ohne|auf|Seite|Quelle|Datei|Video[a-z]+|Ton|Bild|Untertitel|Spur|erst|noch|schon|neu|aus|an|gespiegelt|abgebrochen|gespeichert|Wiedergabe|Einstellungen|zurück)\b/;
// Bruchstücke, die der Quelltext mit Zahlen oder Namen zusammensetzt: geprüft als ganzer Satz
const PARTS = { 'Position gespeichert (': 'Position gespeichert (links)', 'Lautstärke ': 'Lautstärke 40 %', 'Helligkeit ': 'Helligkeit 40 %', ' s zurück': '10 s zurück', ' s vor': '10 s vor',
  ' %: kein Wischen für Helligkeit/Lautstärke': 'Oberste 15 %: kein Wischen für Helligkeit/Lautstärke', ': Wischen bis ganz an den Rand': 'Unten: Wischen bis ganz an den Rand' };
const missing = [];
for (const f of files) {
  if (f === lang || /^(280|010)/.test(f)) continue;   // Diagnose ist bewusst ein deutscher Bericht
  const src = read(f);
  for (const name of ['toast', 'showInd', 'limitNote', 'showFlash', 'setLabel', 'head', 'item', 'mi', 'menuItem', 'btn', 'say', 'dashSay', 'it', 'opt', 'openMenu', 'tr']) {
    for (const c of calls(src, name)) for (const s of c.lits) {
      const t = PARTS[s] || s.replace(/^[\s–:·(]+|[\s–:·(]+$/g, '');
      if (t.length < 3 || !GERMAN.test(t)) continue;
      const e = box.tr(t);
      if (e === t || GERMAN.test(e.replace(/\b(an|die)\b/g, ''))) missing.push(f + ':' + c.at + ' ' + name + ' „' + s + '“' + (e !== t ? ' → ' + e : ''));
    }
  }
  for (const m of src.matchAll(/(?:'aria-label'|\btitle|\blabel|\bsub|placeholder|textContent)\s*[:=]\s*'([^']{3,})'/g)) {
    if (GERMAN.test(m[1]) && box.tr(m[1]) === m[1]) missing.push(f + ' Beschriftung „' + m[1] + '“');
  }
}
check('Alle angezeigten deutschen Texte haben eine englische Fassung', !missing.length, missing.length ? missing.length + '\n  ' + missing.join('\n  ') : '');

// Technische Ablehnungsgründe (src/127): in der Oberfläche nur verständliche, übersetzte Sätze
const why = [...new Set([...read('127-player-mp4.js').matchAll(/m4no\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1]))];
const plain = why.map((w) => { en = false; const de = box.plainWhy(w); en = true; return [w, de, box.tr(de)]; });
check('Technische Gründe: ' + why.length + ' erfasst, alle übersetzt', why.length > 100 && plain.every(([, d, e]) => d && e !== d && !GERMAN.test(e.replace(/\ban\b/g, ''))), plain.filter(([, d, e]) => !d || e === d).map((x) => x[0]).slice(0, 8).join(' | '));
const kinds = [...new Set(plain.map((x) => x[1]))];
check('Technische Gründe: höchstens zwölf verschiedene Sätze', kinds.length <= 12, kinds.join(' | '));
// Zusammengesetzte Meldungen vollständig in einer Sprache
for (const w of ['fremde Quelle ohne Freigabe: weder lesbar noch spiegelbar', 'Teilbereichsangabe nicht lesbar (Content-Range ohne CORS-Freigabe)', 'Codec nicht unterstützt (hvc1)', 'Serverfehler (HTTP 503)']) {
  const e = box.tr('Dieses Video lässt sich hier nicht im eigenen Player zeigen – ' + box.plainWhy(w));
  check('Ganze Meldung englisch: ' + w.slice(0, 40), !GERMAN.test(e.replace(/\ban\b/g, '')), e);
}
console.log('ERGEBNIS: ' + ok + ' von ' + (ok + bad));
process.exit(bad ? 1 : 0);
