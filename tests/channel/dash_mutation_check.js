// Mutationsprobe zu dashplan v3 (Manifesttext für den Helfer): Jeder Mutant schwächt eine KOPIE von channel/ ab, und
// dash_unit_check.js muss ihn erkennen. Braucht weder Browser noch Helfer. Die echten Quellen werden nie verändert.
//   node tests/channel/dash_mutation_check.js
'use strict';
const fs = require('fs'), os = require('os'), path = require('path');
const { spawn } = require('child_process');
const { ROOT } = require('./lib');
const D = 'channel-downloads.js', X = 'channel-session.js', V = 'channel-service.js';
const M = [
  ['Text auch nach anderen Gründen', D, "r && r.ok === false && r.reason === 'manifest_mismatch') { via", "r && r.ok === false) { via"],
  ['Text ohne Fähigkeit des Helfers', D, "const able = !!(c && c.dashMpd)", "const able = !!c"],
  ['Fähigkeit nicht aus dem Status', D, "value.dashMpd = value.dash && st.dashdl.mpd === 1;", "value.dashMpd = value.dash;"],
  ['Text sofort, obwohl nur über Abrufe belegt', D, "proof === 'bild' ? 'text' : 'eigen'", "'text'"],
  ['nach dem Bildvergleich trotzdem erst eigener Abruf', D, "proof === 'bild' ? 'text' : 'eigen'", "'eigen'"],
  ['Plan mit Text ohne Wächter', D, "Object.assign({}, args, { mpd: packed.mpd }), still);", "Object.assign({}, args, { mpd: packed.mpd }));"],
  ['Text ohne Wächter', D, "data: packed.parts[k] }, still);", "data: packed.parts[k] });"],
  ['eigener Abruf ohne Wächter', D, "await channel.download('dashplan', args, still);", "await channel.download('dashplan', args);"],
  ['zu großer Text gekürzt gesendet', D, "if (b.length > MPD_PACKED) return null;", "if (b.length > MPD_PACKED) { const c = await packMpd('<MPD/>'); return c; }"],
  ['nach verlorener Sitzung kein zweiter Versuch', D, "if (n || !(r && r.ok === false && r.reason === 'mpd_missing')) return r;", "return r;"],
  ['Übergabe endlos wiederholt (hier bis 5)', D, "if (n || !(r", "if (n > 4 || !(r"],
  ['Teil abgelehnt, trotzdem weiter', D, "if (!a || a.ok !== true) break;", ""],
  ['mit Kopf komprimiert', D, "new CompressionStream('deflate-raw')", "new CompressionStream('deflate')"],
  ['alter Helfer: Hinweis auf die App fehlt', D, "r.reason === 'manifest_mismatch' && via === 'eigen-alt' ? 'manifest_app_old' : r.reason", "r.reason"],
  ['Text bleibt in der Antwort', D, "options: p.options, via, job:", "options: p.options, via, mpd: packed && packed.parts, job:"],
  ['Base64 ungeprüft', X, "x.length % 4 === 0 && /^[A-Za-z0-9+/]+={0,2}$/.test(x)", "true"],
  ['Base64 ohne Grenze', X, "x.length <= MPD_B64 && ", ""],
  ['Teile: fremde Felder', X, "|| !Object.keys(a).every((k) => k === 'mpd' || k === 'part' || k === 'of' || k === 'data')", ""],
  ['Teile: Nummer ungeprüft', X, " || a.part >= a.of", ""],
  ['Teile: Anzahl ohne Grenze', X, " || a.of > MPD_PARTS", ""],
  ['Teil nach Sitzungswechsel nicht wiederholt', X, "'dashplan', 'dashmpd']);", "'dashplan']);"],
  ['Version nicht 3', X, "a.mpd !== undefined ? 3 : ", ""],
  ['Route: Text ohne Art des Belegs', V, "m.proof === undefined : ", "true : "],
  ['Route: jede Art des Belegs', V, "(m.proof === 'bild' || m.proof === 'abruf')", "true"],
  ['Route: Text ohne Grenze', V, "m.mpd.length <= 2e6 && ", ""],
  ['Route: Weg ungeprüft übernommen', V, "DASH_VIA.includes(e.via)", "false"],
];
const run = (dir) => new Promise((done) => {
  const p = spawn(process.execPath, [path.join(__dirname, 'dash_unit_check.js')], { env: Object.assign({}, process.env, dir ? { CHANNEL_SRC_DIR: dir } : {}) });
  let out = '', err = '';
  const t = setTimeout(() => p.kill('SIGKILL'), 60000);
  p.stdout.on('data', (d) => { out += d; }); p.stderr.on('data', (d) => { err += d; });
  p.on('close', (code) => { clearTimeout(t); done({ pass: code === 0 && /RESULT dash-unit PASS/.test(out), red: code !== 0 && /^FAIL /m.test(out), text: (out + err).slice(-400) }); });
});
(async () => {
  const base = await run();
  if (!base.pass) { console.log('RESULT dash-mutation FAIL (Ausgangsstand rot)\n' + base.text); process.exit(1); }
  let bad = 0;
  const queue = M.slice();
  await Promise.all([0, 1].map(async () => {
    while (queue.length) {
      const [name, file, from, to] = queue.shift(), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'kadri-dash-mutant-'));
      try {
        fs.cpSync(path.join(ROOT, 'channel'), dir, { recursive: true });
        const f = path.join(dir, file), s = fs.readFileSync(f, 'utf8');
        if (s.split(from).length !== 2) { bad++; console.log('STALE    ' + name); continue; }
        fs.writeFileSync(f, s.replace(from, () => to));
        const r = await run(dir);
        // nur eine klar fehlgeschlagene Prüfung zählt (ein Absturz ohne sie oder eine Zeitüberschreitung nicht)
        const how = r.red ? 'killed   ' : r.pass ? 'SURVIVED ' : 'INVALID  ';
        if (!r.red) bad++;
        console.log(how + name + (how === 'INVALID  ' ? '\n' + r.text : ''));
      } finally { fs.rmSync(dir, { recursive: true, force: true }); }
    }
  }));
  console.log('RESULT dash-mutation ' + (bad ? 'FAIL' : 'PASS') + ' ' + (M.length - bad) + '/' + M.length);
  process.exitCode = bad ? 1 : 0;
})();
