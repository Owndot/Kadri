// Sollmatrix „Hier speichern“ und Untertitelabruf im Modell (Gegenstück zu audit-h1-finalization-review/download.js,
// das die ALTEN Beobachtungen festhält und unverändert bleibt). Offline, keine Netz-API, kein Schreiben in Produktdateien.
//   node docs/handoffs/h1-contract-closure/gegenproben/download_soll.js        (aus der Repositorywurzel)
// Liest die Originalfunktionen aus vier Quelldateien (wie das Auditskript) und gibt ihnen, was der Bau ihnen gibt:
// pslBase aus vendor/psl.js (im Bau byteweise ins Inhaltsskript eingebettet, tools/build.js pslInline) und URL.
// Netzwerk und Oberfläche sind Zähler: calls = Aufrufe der Brücke (GM_xmlhttpRequest), page = Abrufe über die Seite
// (fetch mit Cookies – der frühere Ersatzweg), notes = Hinweise, saved = gespeicherte Dateien.
// Soll: 1) Sitzungswunsch nur für die eigene Site laut PSL (dieselbe Entscheidung wie der Hintergrund);
//       2) jeder Fehler der Brücke (jede Fehlerart, mit und ohne Feld kadriError) endet ohne zweiten Netzweg –
//          page = 0, genau ein Brückenaufruf – mit wahrheitsgemäßem Hinweis;
//       3) HTTP-Fehler/winzige Antwort: kein Abruf über die Seite, Hinweis „Die Seite sperrt den Download“ (onFail);
//       4) ohne Brücke (Userscript-Manager ohne GM-Anfragen) bleibt der Seitenweg der einzige Weg (Funktionsumfang).
// Exitcode 0 nur bei vollständigem Lauf ohne FAIL; sonst 1.
'use strict';
const fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
const ROOT = process.cwd();
const { pslBase } = require(path.join(ROOT, 'vendor', 'psl.js'));
let ok = 0, fail = 0;
const t = (c, name, info) => { if (c) ok++; else fail++; console.log((c ? 'OK   ' : 'FAIL ') + name + (c || info === undefined ? '' : '  – ' + JSON.stringify(info))); };
function section(file, from, to) {
  const s = fs.readFileSync(path.join(ROOT, 'src', file + '.js'), 'utf8');
  const i = s.indexOf(from), j = s.indexOf(to, i + 1);
  if (i < 0 || j <= i) throw new Error('Abschnitt nicht gefunden: ' + file + ' ' + from);
  return s.slice(i, j);
}
const source = [
  section('070-extern-ytdlnis', 'const SHARED_SUFFIX', 'function needsResolve'),
  section('080-helper-app', 'function kadriErrKind', 'function hdlDiagGetList'),
  section('090-oeffnen-download', 'let dlBusy', 'let lastIntent'),
  section('210-player-untertitel', 'function gmText', 'const SUB_EXT'),
].join('\n');
function model(host, opts = {}) {
  const calls = [], page = [], notes = [], saved = [];
  const ctx = { URL, pslBase, location: { hostname: host, href: 'https://' + host + '/watch' }, hostOf: (u) => new URL(u).hostname,
    gmXhr: () => (opts.noBridge ? null : (o) => { calls.push(o); return { abort() {} }; }), fileNameFor: () => 'test.mp4', toast: (x) => notes.push(x),
    mediaReferrer: () => '', saveBlob: (b, n) => saved.push(n), setTimeout, clearTimeout,
    fetch: (_, opt) => { page.push(opt.credentials); return Promise.resolve({ ok: false, url: '' }); } };
  vm.runInNewContext(source, ctx);
  return { calls, page, notes, saved, ctx };
}
const tick = () => new Promise((r) => setImmediate(r));

(async () => {
  // 1) Site-Entscheidung des Aufrufers = PSL (Audit 619d387 #1, a.eu.org / b.eu.org)
  for (const [doc, dest, own] of [['a.eu.org', 'b.eu.org', false], ['www.kadri-a.test', 'cdn.kadri-a.test', true], ['www.kadri-a.test', 'cdn.kadri-b.test', false],
    ['x.github.io', 'y.github.io', false], ['www.example.co.uk', 'cdn.example.co.uk', true], ['www.example.co.uk', 'other.co.uk', false],
    // umgekehrter Unterschied: Heuristik „fremd“ (Land zweistellig + kurze zweite Stufe = vermeintliche Endung), PSL „dieselbe Site“
    ['www.abc.de', 'cdn.abc.de', true]]) {
    const m = model(doc);
    m.ctx.gmText('https://' + dest + '/t.vtt');
    m.ctx.directDownload('https://' + dest + '/t.mp4', null, () => true);
    t(m.calls.length === 2 && m.calls.every((o) => o.anonymous === !own) && pslBase(doc) === pslBase(dest) === own,
      doc + ' → ' + dest + ': Untertitel und Download verlangen ' + (own ? 'Sitzung (anonymous false)' : 'anonym (anonymous true)') + ' – wie die PSL des Hintergrunds',
      m.calls.map((o) => [o.kadriPurpose, o.anonymous]));
  }
  // 2) Fehler der Brücke: kein zweiter Netzweg, wahrheitsgemäßer Hinweis
  const S = (msg) => ({ kadriError: 'session', error: 'nicht erlaubt: ' + msg });
  const cases = [
    ['Ablehnung: Grenze nicht darstellbar', S('Sitzungsgrenze nicht darstellbar'), 'Download nicht zulässig (Anmeldegrenze dieser Seite nicht darstellbar – kein Abruf)'],
    ['Ablehnung: andere Site', S('Ziel außerhalb der Sitzungsgrenze (andere Site)'), 'Download nicht zulässig (Ziel außerhalb der Anmeldegrenze – kein Abruf)'],
    ['Ablehnung: Kontext', S('keine Sitzung in diesem Kontext'), 'Download nicht zulässig (in diesem Kontext – kein Abruf)'],
    ['Ablehnung: Wunsch unklar', S('Sitzungswunsch unklar'), 'Download nicht zulässig (Anmeldewunsch unklar – kein Abruf)'],
    ['Ablehnung: Zweck ohne Vertrag', S('Zweck ohne Sitzungsvertrag'), 'Download nicht zulässig (Anmeldewunsch unklar – kein Abruf)'],
    ['Netzschutz (guard)', { kadriError: 'guard', error: 'nicht erlaubt: Adresse im eigenen Netz' }, 'Download gesperrt (Netzschutz)'],
    ['Schutzregeln fehlen', { kadriError: 'protection', error: 'nicht erlaubt: Schutzregeln fehlen' }, 'Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)'],
    ['Freigabe fehlt', { kadriError: 'protection', error: 'nicht erlaubt: Freigabe fehlt' }, 'Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)'],
    ['Regelphase gescheitert (Rohtext)', { kadriError: 'protection', error: 'Schutzregeln nicht bestätigt' }, 'Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)'],
    ['Rücksetzfehler', { kadriError: 'protection', error: 'Schutzregeln konnten nicht zurückgesetzt werden' }, 'Download Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)'],
    ['Verbindung getrennt (Prelude)', { kadriError: 'protection', error: 'getrennt' }, 'Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)'],
    ['Weiterleitung gesperrt', { kadriError: 'boundary', error: 'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt' }, 'Download fehlgeschlagen (Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt)'],
    ['Weiterleitung ins eigene Netz', { kadriError: 'boundary', error: 'nicht erlaubt: Weiterleitung ins eigene Netz' }, 'Download fehlgeschlagen (Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt)'],
    ['Netzwerkfehler', { kadriError: 'network', error: 'Failed to fetch' }, 'Download fehlgeschlagen (Netzwerkfehler)'],
    // Altpfad ohne Feld kadriError (Text wie in 619d387): gleiche Zuordnung über den Wortlaut, nie Seitenabruf
    ['ohne Fehlerart: Grenze nicht darstellbar', { error: 'nicht erlaubt: Sitzungsgrenze nicht darstellbar' }, 'Download nicht zulässig (Anmeldegrenze dieser Seite nicht darstellbar – kein Abruf)'],
    ['ohne Fehlerart: Schutzregeln fehlen', { error: 'nicht erlaubt: Schutzregeln fehlen' }, 'Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)'],
    ['ohne Fehlerart: nicht bestätigt', { error: 'Schutzregeln nicht bestätigt' }, 'Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)'],
    ['ohne Fehlerart: Rücksetzfehler', { error: 'Schutzregeln konnten nicht zurückgesetzt werden' }, 'Download Fehler (Schutzregeln nicht zurückgesetzt – Ergebnis verworfen)'],
    ['ohne Fehlerart: Weiterleitung', { error: 'Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt' }, 'Download fehlgeschlagen (Netzwerkfehler oder Weiterleitung außerhalb der Seite gesperrt)'],
  ];
  for (const [label, r, want] of cases) {
    const m = model('www.kadri-a.test');
    m.ctx.directDownload('https://cdn.kadri-a.test/file.mp4', () => m.notes.push('onFail'), () => true);
    const first = m.calls.length === 1 && m.calls[0].anonymous === false && m.calls[0].kadriPurpose === 'browser-download';
    m.calls[0].onerror(Object.assign({ status: 0 }, r));
    await tick(); await tick();
    t(first && m.calls.length === 1 && m.page.length === 0 && m.saved.length === 0 && m.notes[m.notes.length - 1] === want,
      'Fehler „' + label + '“: kein Abruf über die Seite, kein zweiter Brückenaufruf, Hinweis „' + want + '“', { calls: m.calls.length, page: m.page, notes: m.notes });
  }
  {
    const m = model('www.kadri-a.test');
    m.ctx.directDownload('https://cdn.kadri-a.test/file.mp4', null, () => true);
    m.calls[0].ontimeout({ kadriError: 'timeout', error: 'timeout' });
    await tick();
    t(m.calls.length === 1 && m.page.length === 0 && m.notes[m.notes.length - 1] === 'Download fehlgeschlagen (Zeitüberschreitung)', 'Zeitüberschreitung: kein Abruf über die Seite, Hinweis benannt', m.notes);
    // nach dem Fehler ist der Download wieder frei (dlBusy zurückgesetzt)
    m.ctx.directDownload('https://cdn.kadri-a.test/file2.mp4', null, () => true);
    t(m.calls.length === 2, 'nach einem Fehler kann erneut gespeichert werden (kein hängender Zustand)', m.calls.length);
  }
  // 3) HTTP-Fehler / winzige Antwort: kein Seitenabruf
  for (const [label, r] of [['HTTP 403', { status: 403, response: { size: 100000 }, finalUrl: 'https://cdn.kadri-a.test/file.mp4' }],
    ['HTTP 200, winzige Antwort', { status: 200, response: { size: 500 }, finalUrl: 'https://cdn.kadri-a.test/file.mp4' }]]) {
    const m = model('www.kadri-a.test');
    m.ctx.directDownload('https://cdn.kadri-a.test/file.mp4', () => m.notes.push('Die Seite sperrt den Download'), () => true);
    m.calls[0].onload(r);
    await tick(); await tick();
    t(m.calls.length === 1 && m.page.length === 0 && m.saved.length === 0 && m.notes[m.notes.length - 1] === 'Die Seite sperrt den Download',
      label + ': kein Abruf über die Seite, Hinweis „Die Seite sperrt den Download“', { page: m.page, notes: m.notes });
  }
  {
    const m = model('www.kadri-a.test');
    m.ctx.directDownload('https://cdn.kadri-a.test/file.mp4', null, () => true);
    m.calls[0].onload({ status: 200, response: { size: 100000 }, finalUrl: 'https://cdn.kadri-a.test/file.mp4' });
    t(m.saved.length === 1 && m.page.length === 0, 'Positivkontrolle: erfolgreiche Antwort wird gespeichert, kein Seitenabruf', { saved: m.saved, page: m.page });
  }
  {
    const m = model('www.kadri-a.test');
    const x = m.ctx.gmXhr;
    m.ctx.gmXhr = () => () => { throw new Error('Port'); };
    m.ctx.directDownload('https://cdn.kadri-a.test/file.mp4', null, () => true);
    await tick();
    t(m.page.length === 0 && m.notes[m.notes.length - 1] === 'Download abgebrochen (Schutzregeln nicht verfügbar – kein Abruf)', 'Brücke wirft beim Senden: kein Seitenabruf, Hinweis „abgebrochen“', m.notes);
    m.ctx.gmXhr = x;
  }
  // 4) ohne Brücke (Userscript): einziger Weg über die Seite – bleibt
  {
    const m = model('www.kadri-a.test', { noBridge: true });
    m.ctx.directDownload('https://cdn.kadri-a.test/file.mp4', null, () => true);
    await tick();
    t(m.calls.length === 0 && m.page.length === 1 && m.page[0] === 'include', 'ohne Brücke (Userscript): Abruf über die Seite ist der einzige Weg (unverändert)', m.page);
  }
  console.log('ERGEBNIS: ' + ok + ' von ' + (ok + fail));
  process.exitCode = fail || !ok ? 1 : 0;
})().catch((e) => { console.error(e); process.exitCode = 1; });
