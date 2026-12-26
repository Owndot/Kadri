// S3c: Unit-Tests „DASH speichern“ OHNE Helfer: strenge Form von dashplan/dashstart (channel-session.js), die
// Download-Verwaltung (channel-downloads.js: Plan mit Fingerabdruck, nur speicherbares Profil, Start, abgelaufener Plan,
// Kennungen, Status, Fehlercodes, Fähigkeit "dashdl", Anfragekontext) mit einem Schein-Kanal, die Route im Hintergrund
// (channel-service.js) sowie Auswahl und Auflösung in der Quellen-Registry (045/065: Netzfolgen und alte Snapshots ohne Freigabe).
//   node tests/channel/dash_unit_check.js
'use strict';
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const zlib = require('zlib');
const { loadChannel, check, summary } = require('./lib');

const { NS } = loadChannel();
const ID = 'a'.repeat(32), PLAN = 'b'.repeat(32), OPT = 'c'.repeat(24), FP = 'd'.repeat(64);
const BIND = { player: 'p0a1b2c3d4e5f6a7b8c9d0e1', gen: 2, rev: 5 };
const URL1 = 'https://media.example/v/manifest.mpd?token=SECRET123';
const dm = NS.downloadMessage;

// ---------- dashplan/dashstart: genau die Form, die der Helfer annimmt (ControlCommands.java) ----------
check('dashplan: op, v:1, url, fp, bind', JSON.stringify(dm('dashplan', { url: URL1, fp: FP, bind: BIND })) === JSON.stringify({ op: 'dashplan', v: 1, url: URL1, fp: FP, bind: BIND }));
check('dashplan mit played, ref, ua', JSON.stringify(dm('dashplan', { url: URL1, fp: FP, bind: BIND, played: '1,2', ref: 'https://site.example/', ua: 'Mozilla/5.0 (X11)' })) ===
  JSON.stringify({ op: 'dashplan', v: 1, url: URL1, fp: FP, bind: BIND, played: '1,2', ref: 'https://site.example/', ua: 'Mozilla/5.0 (X11)' }));
check('dashstart: op, v:1, id, planId, option, bind, name',
  JSON.stringify(dm('dashstart', { id: ID, planId: PLAN, option: OPT, bind: BIND, name: 'Clip' })) ===
  JSON.stringify({ op: 'dashstart', v: 1, id: ID, planId: PLAN, option: OPT, bind: BIND, name: 'Clip' }));
// S4b-6: Auswahl unter mehreren BaseURL → dashplan v2 mit alt (genau die BaseSelection-Form des Helfers)
check('dashplan mit alt → v:2 und alt', JSON.stringify(dm('dashplan', { url: URL1, fp: FP, bind: BIND, alt: 'm:1;s3:0' })) === JSON.stringify({ op: 'dashplan', v: 2, url: URL1, fp: FP, bind: BIND, alt: 'm:1;s3:0' }));
for (const bad of ['', 'm:1;', 'x:1', 'm:10', 'm:1 ', 'https://cdn.example/', 'm:1;'.repeat(70) + 'm:1', 1])
  check('abgelehnt: dashplan mit ungültigem alt ' + JSON.stringify(String(bad).slice(0, 20)), dm('dashplan', { url: URL1, fp: FP, bind: BIND, alt: bad }) === null);
check('abgelehnt: alt bei dashstart', dm('dashstart', { id: ID, planId: PLAN, option: OPT, bind: BIND, alt: 'm:1' }) === null);
// dashmpd: Manifesttext, den Kadri am Video belegt hat (roh deflate, Base64), in höchstens 16 Teilen zu 15200 Zeichen; dashplan v3 nennt seine SHA-256
const SUM = '9'.repeat(64), PART = { mpd: SUM, part: 0, of: 2, data: 'q1YqSy0q' };
check('dashplan mit mpd → v:3, mit und ohne alt', JSON.stringify(dm('dashplan', { url: URL1, fp: FP, bind: BIND, mpd: SUM })) === JSON.stringify({ op: 'dashplan', v: 3, url: URL1, fp: FP, bind: BIND, mpd: SUM })
  && JSON.stringify(dm('dashplan', { url: URL1, fp: FP, bind: BIND, mpd: SUM, alt: 'm:1' })) === JSON.stringify({ op: 'dashplan', v: 3, url: URL1, fp: FP, bind: BIND, alt: 'm:1', mpd: SUM }));
check('dashmpd: op, v:1, mpd, part, of, data', JSON.stringify(dm('dashmpd', PART)) === JSON.stringify({ op: 'dashmpd', v: 1, mpd: SUM, part: 0, of: 2, data: 'q1YqSy0q' }));
check('… größter Teil ja, darüber nein; jede Nachricht bleibt unter 16384 Zeichen (Kanalkern)', JSON.stringify(dm('dashmpd', { mpd: SUM, part: 15, of: 16, data: 'A'.repeat(15200) })).length < 15500
  && dm('dashmpd', { mpd: SUM, part: 0, of: 1, data: 'A'.repeat(15204) }) === null && JSON.stringify(dm('dashplan', { url: 'https://media.example/' + 'a'.repeat(2020), fp: FP, bind: BIND, played: '4095,4094,4093,4092,4091,4090,4089,4088',
    alt: ('m:1;').repeat(63) + 'm:1', ref: 'https://site.example/', ua: 'M'.repeat(255), mpd: SUM })).length < 4096);
for (const [k, bad] of [['data', ''], ['data', 'AAA'], ['data', 'AA=A'], ['data', 'A==='], ['data', 'AA\nA'], ['data', 'AA-_'], ['data', '<MPD'], ['data', 'AAAA"'], ['data', null], ['data', 1], ['data', ['AAAA']], ['part', -1], ['part', 2], ['part', 0.5], ['part', '0'],
  ['of', 0], ['of', 17], ['of', '2'], ['mpd', SUM.slice(1)], ['mpd', 'G' + SUM.slice(1)], ['mpd', undefined], ['url', URL1], ['bind', BIND], ['cookie', 'a']])
  check('abgelehnt: dashmpd mit ' + k + ' ' + JSON.stringify(bad), dm('dashmpd', Object.assign({}, PART, { [k]: bad })) === null);
for (const bad of ['', SUM.slice(1), SUM.toUpperCase().replace(/9/g, 'A'), '<MPD/>', null, 1]) check('abgelehnt: dashplan mit ungültigem mpd ' + JSON.stringify(bad), dm('dashplan', { url: URL1, fp: FP, bind: BIND, mpd: bad }) === null);
check('abgelehnt: mpd und data bei dashstart, hlsplan und dlstart', dm('dashstart', { id: ID, planId: PLAN, option: OPT, bind: BIND, mpd: SUM }) === null && dm('hlsplan', { url: URL1, bind: BIND, mpd: SUM }) === null && dm('dlstart', { id: ID, url: URL1, data: 'AAAA' }) === null
  && dm('dashplan', { url: URL1, fp: FP, bind: BIND, mpd: SUM, data: 'AAAA' }) === null);
check('dashplan und dashmpd werden nach Sitzungswechsel wiederholt, dashstart nicht', NS.retryableAfterStaleSession('dashplan') && NS.retryableAfterStaleSession('dashmpd') && !NS.retryableAfterStaleSession('dashstart'));
for (const [what, op, a] of [
  ['dashplan ohne Fingerabdruck', 'dashplan', { url: URL1, bind: BIND }],
  ['dashplan Fingerabdruck groß geschrieben', 'dashplan', { url: URL1, fp: FP.toUpperCase(), bind: BIND }],
  ['dashplan Fingerabdruck zu kurz', 'dashplan', { url: URL1, fp: FP.slice(1), bind: BIND }],
  ['dashplan ohne Bindung', 'dashplan', { url: URL1, fp: FP }],
  ['dashplan mit Cookie', 'dashplan', { url: URL1, fp: FP, bind: BIND, cookie: 'a=b' }],
  ['dashplan mit Headern', 'dashplan', { url: URL1, fp: FP, bind: BIND, headers: { Authorization: 'x' } }],
  ['dashplan mit Kennung', 'dashplan', { id: ID, url: URL1, fp: FP, bind: BIND }],
  ['dashplan URL file:', 'dashplan', { url: 'file:///x.mpd', fp: FP, bind: BIND }],
  ['dashplan URL > 2048', 'dashplan', { url: 'https://media.example/' + 'a'.repeat(2030), fp: FP, bind: BIND }],
  ['dashplan ref mit Pfad', 'dashplan', { url: URL1, fp: FP, bind: BIND, ref: 'https://site.example/watch' }],
  ['played mit Leerzeichen', 'dashplan', { url: URL1, fp: FP, bind: BIND, played: '1, 2' }],
  ['played mit Wiederholung', 'dashplan', { url: URL1, fp: FP, bind: BIND, played: '1,1' }],
  ['played über 4095', 'dashplan', { url: URL1, fp: FP, bind: BIND, played: '4096' }],
  ['played mehr als 8', 'dashplan', { url: URL1, fp: FP, bind: BIND, played: '0,1,2,3,4,5,6,7,8' }],
  ['played führende Null', 'dashplan', { url: URL1, fp: FP, bind: BIND, played: '01' }],
  ['played leer', 'dashplan', { url: URL1, fp: FP, bind: BIND, played: '' }],
  ['played als Zahl', 'dashplan', { url: URL1, fp: FP, bind: BIND, played: 1 }],
  ['dashstart ohne Plan', 'dashstart', { id: ID, option: OPT, bind: BIND }],
  ['dashstart mit URL', 'dashstart', { id: ID, planId: PLAN, option: OPT, bind: BIND, url: URL1 }],
  ['dashstart mit Fingerabdruck', 'dashstart', { id: ID, planId: PLAN, option: OPT, bind: BIND, fp: FP }],
  ['dashstart Option groß', 'dashstart', { id: ID, planId: PLAN, option: OPT.toUpperCase(), bind: BIND }],
  ['dashstart Name mit Anführungszeichen', 'dashstart', { id: ID, planId: PLAN, option: OPT, bind: BIND, name: 'a"b' }],
]) check('abgelehnt: ' + what, dm(op, a) === null);
check('played: gültige Formen', ['0', '4095', '0,3,7', '1,2,3,4,5,6,7,8'].every(NS.dashPlayedValid));

// ---------- Fähigkeit "dashdl" ----------
const capable = (d) => NS.dashCapable({ ok: true, v: 3, dashdl: d });
check('dashdl v1, Profil fmp4-avc-aac, fp kadri-dash-fp/1: fähig', capable({ v: 1, profiles: ['fmp4-avc-aac'], fp: 'kadri-dash-fp/1', ctx: 1 }));
check('ohne dashdl / v 2 / anderes Profil / anderer Abdruck: nicht fähig', !NS.dashCapable({ ok: true, v: 3 }) && !capable({ v: 2, profiles: ['fmp4-avc-aac'], fp: 'kadri-dash-fp/1' })
  && !capable({ v: 1, profiles: ['webm'], fp: 'kadri-dash-fp/1' }) && !capable({ v: 1, profiles: ['fmp4-avc-aac'], fp: 'kadri-dash-fp/2' }) && !NS.dashCapable({ dash: false }));

// ---------- Verwaltung mit Schein-Helfer ----------
const OPTS = [
  { id: '1'.repeat(24), height: 360, width: 640, bandwidth: 370838, video: 'avc1.4d401e', audio: 'mp4a.40.2', played: true },
  { id: '2'.repeat(24), height: 180, width: 320, bandwidth: 135856, video: 'avc1.4d400c', audio: 'mp4a.40.2', lang: 'de', played: false },
];
function world(hooks) {
  const mem = { jobs: undefined };
  const sent = [];
  let n = 0, planNo = 0;
  const helper = { jobs: new Map(), plans: new Map(), hooks: hooks || {}, dashCaps: true, ctx: false, alt: false, urlq: false, webm: false, joint: false, mpd: false, rotates: false, opts: OPTS };
  const salted = (p, o) => crypto.createHash('sha256').update(p + o.id).digest('hex').slice(0, 24);
  const channel = {
    async download(op, a) {
      sent.push({ op, a: JSON.parse(JSON.stringify(a)) });
      const m = NS.downloadMessage(op, a);
      if (!m) { const e = new Error('input'); e.kind = 'input'; throw e; }
      const hook = helper.hooks[op];
      if (hook) { const r = hook(m, helper); if (r !== undefined) { if (r instanceof Error) throw r; return r; } }
      if (op === 'dashplan') {
        if (m.mpd) {   // wie GivenTexts: vollständig, Prüfsumme stimmt, nur einmal
          const g = helper.text; helper.text = null;
          if (!g || g.mpd !== m.mpd || g.data.length !== g.of || crypto.createHash('sha256').update(Buffer.concat(g.data)).digest('hex') !== m.mpd) return { ok: false, reason: 'mpd_missing' };
          helper.used = (helper.used || []).concat([Buffer.concat(g.data)]);
        }
        // rotates: der Server liefert bei jedem Abruf ein anderes Manifest – nur der mitgegebene Text passt
        if (m.fp !== FP || (helper.rotates && !m.mpd)) return { ok: false, reason: 'manifest_mismatch', diag: { v: 1, phase: 'fingerprint' } };
        const planId = crypto.createHash('sha256').update('plan' + (++planNo)).digest('hex').slice(0, 32);
        const opts = helper.opts.map((o) => Object.assign({}, o, { id: salted(planId, o) }));
        helper.plans.set(planId, { bind: JSON.stringify(m.bind), opts });
        return { ok: true, planId, expiresSec: 600, duration: 20.0, fp: 'kadri-dash-fp/1', options: opts };
      }
      if (op === 'dashmpd') {
        if (m.part === 0) helper.text = { mpd: m.mpd, of: m.of, data: [] };
        const g = helper.text;
        if (!g || g.mpd !== m.mpd || g.of !== m.of || g.data.length !== m.part) { helper.text = null; return { ok: false, reason: 'mpd_part' }; }
        g.data.push(Buffer.from(m.data, 'base64'));
        return { ok: true };
      }
      if (op === 'dashstart') {
        const p = helper.plans.get(m.planId);
        if (!p || p.bind !== JSON.stringify(m.bind)) return { ok: false, id: m.id, state: 'rejected', reason: 'plan_stale' };
        if (!p.opts.some((o) => o.id === m.option)) return { ok: false, id: m.id, state: 'rejected', reason: 'option_unknown' };
        helper.plans.delete(m.planId);
        helper.chosen = (helper.chosen || []).concat([p.opts.find((o) => o.id === m.option).height]);
        if (!helper.jobs.has(m.id)) helper.jobs.set(m.id, { kind: 'dash', state: 'running', bytes: 0, total: -1, done: 0, of: 13, phase: 'fetch' });
      }
      if (op === 'dlcancel' && helper.jobs.has(m.id)) helper.jobs.get(m.id).state = 'cancelled';
      const j = helper.jobs.get(m.id);
      return j ? Object.assign({ ok: true, id: m.id, reason: '' }, j) : { ok: true, id: m.id, state: 'unknown' };
    },
    async status() {
      return Object.assign({ ok: true, v: 3, hls: { v: 1, profiles: ['ts-avc-aac'], opus: false, ctx: 1 } },
        helper.dashCaps ? { dashdl: Object.assign({ v: 1, profiles: ['fmp4-avc-aac'].concat(helper.webm ? ['webm-vp9-opus'] : []), fp: 'kadri-dash-fp/1' }, helper.joint ? { joint: 1 } : {}, helper.mpd ? { mpd: 1 } : {}, helper.ctx ? { ctx: 1 } : {}, helper.alt ? { alt: 1 } : {}, helper.urlq ? { urlq: 1 } : {}) } : {});
    },
  };
  const storage = { get: async () => mem.jobs && JSON.parse(JSON.stringify(mem.jobs)), set: async (v) => { mem.jobs = JSON.parse(JSON.stringify(v)); } };
  const digest = async (u) => crypto.createHash('sha256').update('salt\n' + u).digest('hex');
  const timers = [];
  const dl = NS.createDownloads({ channel, storage, digest, setTimer: (f, ms) => timers.push({ f, ms }), random: () => (++n).toString(16).padStart(32, '0') });
  return { mem, sent, helper, dl, timers, channel };
}
const err = (kind, notSent) => { const e = new Error(kind); e.kind = kind; if (notSent) e.notSent = true; return e; };
const ops = (w, op) => w.sent.filter((s) => s.op === op);
const rejectWith = async (p) => { try { await p; return null; } catch (e) { return e; } };

(async () => {
  {
    const w = world();
    const p = await w.dl.dashPlan(URL1, FP, BIND, '1,2');
    check('Plan: Optionen ohne Adressen, played und Sprache übernommen, Fingerabdruck an den Helfer', p.options.length === 2 && p.options[0].played === true && p.options[1].lang === 'de'
      && !JSON.stringify(p).includes('https:') && ops(w, 'dashplan')[0].a.fp === FP && ops(w, 'dashplan')[0].a.played === '1,2', JSON.stringify(p));
    check('Plan: noch kein Auftrag gespeichert, kein Medienabruf', !w.mem.jobs && w.sent.length === 1);
    const r = await w.dl.dashStart(p.planId, p.options[0].id, 'Mein Film');
    check('Start: Auftrag kind dash, Kennung VOR dem Senden gespeichert, dieselbe Option beim Helfer', r.job.kind === 'dash' && r.job.state === 'running' && w.helper.chosen[0] === 360
      && w.mem.jobs.length === 1 && !JSON.stringify(w.mem.jobs).includes('https:') && !JSON.stringify(w.mem.jobs).includes(FP), JSON.stringify(w.mem.jobs));
    const r2 = await w.dl.dashStart(p.planId, p.options[0].id, 'Mein Film');
    check('Doppelter Start derselben Quelle: derselbe Auftrag (kein zweites dashstart)', r2.existing && r2.job.id === r.job.id && ops(w, 'dashstart').length === 1);
    w.helper.jobs.get(r.job.id).state = 'failed'; w.helper.jobs.get(r.job.id).reason = 'media_duration';
    const s = await w.dl.status(r.job.id);
    check('Status: failed mit festem Grund; Beschreibung ohne Adresse', s.job.state === 'failed' && s.job.reason === 'media_duration'
      && NS.describeDownload(s.job).label === 'Stücke passen nicht zur angegebenen Länge – nichts gespeichert', JSON.stringify(s.job));
  }
  {
    const w = world();
    const e = await rejectWith(w.dl.dashPlan(URL1, '0'.repeat(64), BIND));
    check('Abweichender Fingerabdruck beim Helfer: Fehler plan mit Grund manifest_mismatch und Phase fingerprint, kein Auftrag',
      e && e.kind === 'plan' && e.reason === 'manifest_mismatch' && JSON.stringify(e.diag) === '{"v":1,"phase":"fingerprint"}' && !w.mem.jobs, e && JSON.stringify(e));
    check('… Text für den Nutzer fest, ohne Adresse', NS.downloadReasonText('manifest_mismatch') === 'Das Manifest bei Kadri Helper weicht vom gespielten ab – nicht gespeichert');
    const bad = await rejectWith(w.dl.dashPlan(URL1, 'x', BIND));
    check('Ungültiger Fingerabdruck verlässt den Browser nicht', bad && bad.kind === 'input' && ops(w, 'dashplan').length === 1);
    const ftp = await rejectWith(w.dl.dashPlan('ftp://x/m.mpd', FP, BIND));
    check('Ungültige Adresse verlässt den Browser nicht', ftp && ftp.kind === 'input' && ops(w, 'dashplan').length === 1);
  }
  {
    // nur das speicherbare Profil: Optionen mit anderem Ton/Bild entfallen; ohne übrige Option → Protokollfehler
    const w = world();
    w.helper.opts = OPTS.concat([{ id: '3'.repeat(24), height: 720, width: 1280, bandwidth: 1, video: 'avc1.640028', audio: 'mp4a.40.5' },
      { id: '4'.repeat(24), height: 720, width: 1280, bandwidth: 1, video: 'hvc1.1.6.L93', audio: 'mp4a.40.2' }]);
    const p = await w.dl.dashPlan(URL1, FP, BIND);
    check('Nur fMP4/H.264 + AAC-LC angeboten (HE-AAC- und HEVC-Optionen entfallen)', p.options.length === 2 && p.options.every((o) => o.audio === 'mp4a.40.2' && /^avc/.test(o.video)), JSON.stringify(p.options));
    w.helper.opts = [{ id: '3'.repeat(24), height: 720, width: 1280, bandwidth: 1, video: 'avc1.640028', audio: 'mp4a.40.5' }];
    const e = await rejectWith(w.dl.dashPlan(URL1, FP, BIND));
    check('Keine speicherbare Option: Protokollfehler, kein Angebot', e && e.kind === 'protocol');
    const w2 = world({ dashplan: (m) => ({ ok: true, planId: PLAN, expiresSec: 600, duration: 1, fp: 'kadri-dash-fp/2', options: OPTS }) });
    check('Plan mit anderer Fingerabdruck-Version: Protokollfehler', (await rejectWith(w2.dl.dashPlan(URL1, FP, BIND))).kind === 'protocol');
    const w3 = world({ dashplan: () => ({ ok: true, planId: PLAN, fp: 'kadri-dash-fp/1', options: [Object.assign({}, OPTS[0], { id: 'x' })] }) });
    check('Plan mit ungültiger Optionskennung: Protokollfehler', (await rejectWith(w3.dl.dashPlan(URL1, FP, BIND))).kind === 'protocol');
    const w4 = world({ dashplan: () => ({ ok: false }) });
    check('Helfer ohne DASH (ok:false ohne Grund): unsupported', (await rejectWith(w4.dl.dashPlan(URL1, FP, BIND))).kind === 'unsupported');
    for (const [reason, text] of [['dash_live', 'Live-Stream – nicht speicherbar'], ['dash_protected', 'Stream ist verschlüsselt (DRM) – nicht speicherbar'],
      ['dash_no_audio', 'Stream ohne Ton – nicht gespeichert'], ['audio_codec', 'Tonformat wird nicht unterstützt'], ['encrypted', 'Stream ist verschlüsselt (DRM/AES) – nicht speicherbar'],
      ['codec_mismatch', 'Format weicht von den Angaben ab – nicht speicherbar'], ['dash_multiperiod', 'Stream-Form nicht unterstützt'], ['verify_duration', 'Prüfung des Ergebnisses fehlgeschlagen – nichts gespeichert']]) {
      const ww = world({ dashplan: () => ({ ok: false, reason, diag: { v: 1, phase: 'profile', url: URL1 } }) });
      const ee = await rejectWith(ww.dl.dashPlan(URL1, FP, BIND));
      check('Plan abgelehnt (' + reason + '): fester Grund, Diagnose nur Phase', ee.kind === 'plan' && ee.reason === reason && JSON.stringify(ee.diag) === '{"v":1,"phase":"profile"}'
        && NS.downloadReasonText(reason) === text, NS.downloadReasonText(reason));
    }
  }
  {
    // Planablauf: Plan beim Helfer verfallen → zurück zur Auswahl; nie von selbst neu planen oder erneut starten
    const w = world();
    const p = await w.dl.dashPlan(URL1, FP, BIND, '1,2');
    w.helper.plans.clear();
    const e = await rejectWith(w.dl.dashStart(p.planId, p.options[1].id, 'x'));
    check('plan_stale: kein Neuplanen, kein zweiter Start, kein Auftrag', e && e.kind === 'plan-rejected' && e.reason === 'plan_stale' && ops(w, 'dashplan').length === 1
      && ops(w, 'dashstart').length === 1 && w.helper.jobs.size === 0 && (!w.mem.jobs || !w.mem.jobs.length), JSON.stringify(e));
    const w2 = world({ dashstart: () => err('stale-session', true) });
    const q = await w2.dl.dashPlan(URL1, FP, BIND);
    const e2 = await rejectWith(w2.dl.dashStart(q.planId, q.options[1].id, 'x'));
    check('Sitzung bei Kadri Helper weg: ebenso zurück zur Auswahl (plan_stale), nichts wiederholt', e2 && e2.reason === 'plan_stale' && ops(w2, 'dashplan').length === 1
      && ops(w2, 'dashstart').length === 1 && (!w2.mem.jobs || !w2.mem.jobs.length), JSON.stringify(e2));
    const w3 = world();
    const z = await w3.dl.dashPlan(URL1, FP, BIND);
    const unknownPlan = await rejectWith(w3.dl.dashStart(PLAN, z.options[0].id, 'x'));
    check('Unbekannter Plan (nicht im Speicher): plan_stale ohne Senden', unknownPlan.reason === 'plan_stale' && ops(w3, 'dashstart').length === 0);
    const hp = await w3.dl.hlsPlan('https://media.example/s/master.m3u8', BIND).catch((x) => x);
    check('HLS-Plan nicht als DASH-Start verwendbar (Art des Plans geprüft)', (await rejectWith(w3.dl.dashStart(hp.planId || PLAN, OPT, 'x'))).reason === 'plan_stale');
  }
  {
    // Antwort verloren: Der alte Plan ist noch in beiden Speichern. Der Helfer kennt die Kennung zunächst nicht.
    const w = world({ dashstart: () => err('timeout') });
    const p = await w.dl.dashPlan(URL1, FP, BIND);
    const r = await w.dl.dashStart(p.planId, p.options[0].id, 'x');
    check('Antwort verloren: Auftrag unbestätigt und gespeichert', r.job.state === 'unconfirmed' && w.mem.jobs.length === 1 && w.timers.length === 1);
    const before = w.sent.length;
    const s = await w.dl.status(r.job.id);
    const list = await w.dl.list();
    const delays = [];
    while (w.timers.length && delays.length < 4) {
      const timer = w.timers.shift();
      delays.push(timer.ms);
      timer.f();
      await new Promise(setImmediate);
    }
    const follow = w.sent.slice(before).map(({ op }) => op);
    check('Nach Antwortverlust: Status, Liste und begrenzter Timer senden ausschließlich fünf Abfragen',
      JSON.stringify(delays) === '[2000,6000,20000]' && follow.length === 5 && follow.every(op => op === 'dlstatus'),
      JSON.stringify({ delays, follow }));
    check('unknown bleibt unbestätigt, kein neuer Auftrag und keine Neuplanung',
      s.job.state === 'unconfirmed' && list[0].state === 'unconfirmed' && w.mem.jobs.length === 1 &&
      w.mem.jobs[0].state === 'unconfirmed' && w.helper.jobs.size === 0 && w.helper.plans.has(p.planId),
      JSON.stringify({ status: s.job.state, list: list[0].state, journal: w.mem.jobs[0].state, jobs: w.helper.jobs.size }));
    const cancel = await w.dl.cancel(r.job.id);
    check('Abbruch bei unknown bleibt vorgemerkt', cancel.job.state === 'cancelling');
    w.helper.jobs.set(r.job.id, { kind: 'dash', state: 'running' });
    const late = await w.dl.status(r.job.id);
    check('Spät bekannter Altauftrag: Abbruch vor Wiederstart', late.job.state === 'cancelled' &&
      ops(w, 'dlcancel').length === 2 && ops(w, 'dashstart').length === 1 && ops(w, 'dashplan').length === 1);
  }
  {
    // Neustart des Hintergrunds: Nur der Journaleintrag ist noch vorhanden.
    const w = world();
    w.mem.jobs = [{ id: ID, key: 'legacy', name: 'Altauftrag', kind: 'dash', state: 'starting', at: 1 }];
    const s = await w.dl.status(ID);
    check('Alter DASH-Journaleintrag ohne Plan bleibt bei unknown unbestätigt',
      s.job.state === 'unconfirmed' && w.mem.jobs[0].state === 'unconfirmed' && w.sent.length === 1 &&
      w.sent[0].op === 'dlstatus', JSON.stringify({ state: s.job.state, sent: w.sent.map(({ op }) => op) }));
  }
  {
    // Status: Art bleibt dash; Fehlerort nur feste Codes
    const w = world();
    const p = await w.dl.dashPlan(URL1, FP, BIND);
    const r = await w.dl.dashStart(p.planId, p.options[0].id, 'x');
    Object.assign(w.helper.jobs.get(r.job.id), { state: 'interrupted', reason: 'http_404', at: 'video_segment', at_index: 3, done: 4, of: 13 });
    const s = await w.dl.status(r.job.id);
    check('Unterbrochen mit Fehlerort video_segment/3: übernommen, Text nennt Fortsetzen in Kadri Helper', s.job.kind === 'dash' && JSON.stringify(s.job.loc) === '{"at":"video_segment","index":3}'
      && /^Unterbrochen – in der Benachrichtigung von Kadri Helper fortsetzen/.test(NS.describeDownload(s.job).label), JSON.stringify(s.job));
    Object.assign(w.helper.jobs.get(r.job.id), { state: 'running', at: 'master', at_index: 0, phase: 'mux', done: 13, of: 13 });
    const s2 = await w.dl.status(r.job.id);
    check('Fremder Fehlerort (HLS-Code) bei DASH: verworfen; Fortschritt wie bei Streams', s2.job.loc === undefined && NS.describeDownload(s2.job).progress === 'Wird zusammengesetzt …', JSON.stringify(s2.job));
    w.helper.jobs.get(r.job.id).kind = 'hls';
    const s3 = await w.dl.status(r.job.id);
    check('Helfer meldet für die Kennung eine andere Art: Protokollfehler (nie die Art wechseln)', s3.reachable === false && s3.error === 'protocol', JSON.stringify(s3));
  }
  {
    // Fähigkeit und Anfragekontext
    const w = world();
    const caps = await w.dl.capabilities();
    check('Fähigkeit: dash true bei gemeldetem dashdl', caps.dash === true && caps.hls === true, JSON.stringify(caps));
    const w2 = world(); w2.helper.dashCaps = false;
    check('Fähigkeit: dash false ohne dashdl (alter Helfer)', (await w2.dl.capabilities()).dash === false);
    const w3 = world(); w3.helper.ctx = false;
    await w3.dl.dashPlan(URL1, FP, BIND, undefined, { ref: 'https://site.example/', ua: 'Mozilla/5.0 (X11)' });
    check('Kontext nur an Helfer mit dashdl.ctx 1: ohne → ohne ref/ua', !('ref' in ops(w3, 'dashplan')[0].a) && !('ua' in ops(w3, 'dashplan')[0].a));
    // S4b-6: alt nur an einen Helfer, der "dashdl":{…,"alt":1} meldet – sonst lokal abgelehnt, nichts gesendet
    const w5 = world();
    check('Fähigkeit: dashAlt false ohne "alt" im dashdl', (await w5.dl.capabilities()).dashAlt === false);
    let e5 = null; try { await w5.dl.dashPlan(URL1, FP, BIND, undefined, null, 'm:1'); } catch (e) { e5 = e; }
    check('dashplan mit alt an Helfer ohne alt: abgelehnt (alt_unsupported), kein dashplan gesendet', e5 && e5.reason === 'alt_unsupported' && ops(w5, 'dashplan').length === 0, e5 && e5.reason);
    const w6 = world(); w6.helper.alt = true;
    check('Fähigkeit: dashAlt true mit "alt":1', (await w6.dl.capabilities()).dashAlt === true);
    // S4b-8: Annex I – Fähigkeit "urlq" (Helfer bildet UrlQueryInfo-Adressen selbst); ohne: dashUrlq false
    check('Fähigkeit: dashUrlq false ohne "urlq" im dashdl (Helfer vor S4b-8)', (await w6.dl.capabilities()).dashUrlq === false);
    const w7 = world(); w7.helper.alt = true; w7.helper.urlq = true;
    check('Fähigkeit: dashUrlq true mit "urlq":1', (await w7.dl.capabilities()).dashUrlq === true);
    const w8 = world(); w8.helper.dashCaps = false; w8.helper.urlq = true;
    check('Fähigkeit: dashUrlq nie ohne dashdl', (await w8.dl.capabilities()).dashUrlq === false);
    const webmCap = async (o) => { const x = world(); Object.assign(x.helper, o); return (await x.dl.capabilities()).dashWebm; };
    check('Fähigkeit: dashWebm nur mit Profil webm-vp9-opus UND joint 1', await webmCap({ webm: true, joint: true }) === true && await webmCap({ webm: true }) === false
      && await webmCap({ joint: true }) === false && await webmCap({ webm: true, joint: true, dashCaps: false }) === false);
    // WebM-Optionen: nur VP9 + Opus mit container webm, Nummern nur beide zusammen; gemischte oder unbekannte Paare entfallen
    const wx = world(), base = { height: 720, width: 1280, bandwidth: 900000, played: false };
    wx.helper.opts = [
      Object.assign({ id: 'a'.repeat(24), video: 'vp9', audio: 'opus', container: 'webm', vr: 0, ar: 3 }, base),
      Object.assign({ id: 'b'.repeat(24), video: 'vp09.00.31.08', audio: 'opus', container: 'webm', vr: 0, ar: 4 }, base),
      Object.assign({ id: 'c'.repeat(24), video: 'vp9', audio: 'opus' }, base), Object.assign({ id: 'd'.repeat(24), video: 'vp9', audio: 'mp4a.40.2', container: 'webm' }, base),
      Object.assign({ id: 'e'.repeat(24), video: 'av01.0.05M.08', audio: 'opus', container: 'webm' }, base), Object.assign({ id: 'f'.repeat(24), video: 'avc1.4d401e', audio: 'opus' }, base),
      Object.assign({ id: '9'.repeat(24), video: 'vp9', audio: 'opus', container: 'webm', vr: 1 }, base)];
    const px = await wx.dl.dashPlan(URL1, FP, BIND);
    check('Plan: WebM-Paare übernommen, gemischte/unbekannte entfallen, vr/ar nur zusammen', px.options.length === 3 && px.options.every((o) => o.container === 'webm' && o.audio === 'opus')
      && px.options[1].vr === 0 && px.options[1].ar === 4 && px.options[2].vr === undefined, JSON.stringify(px.options));
    await w6.dl.dashPlan(URL1, FP, BIND, undefined, null, 'm:1');
    check('… dashplan mit alt gesendet (an den Helfer, der die Auswahl selbst prüft)', ops(w6, 'dashplan').length === 1 && ops(w6, 'dashplan')[0].a.alt === 'm:1', JSON.stringify(ops(w6, 'dashplan')));
    const w4 = world(); w4.helper.ctx = true;
    await w4.dl.dashPlan(URL1, FP, BIND, undefined, { ref: 'https://site.example/', ua: 'Mozilla/5.0 (X11)' });
    check('… mit dashdl.ctx 1: ref (nur Herkunft) und ua gesendet', ops(w4, 'dashplan')[0].a.ref === 'https://site.example/' && ops(w4, 'dashplan')[0].a.ua === 'Mozilla/5.0 (X11)');
  }
  {
    // dashplan v3: Text des am Video belegten Manifests, wenn der Server bei jedem Abruf ein anderes liefert
    const TEXT = '<?xml version="1.0"?>\n<MPD title="Ünïcode ✓ 😀"><BaseURL>https://cdn.example/a/</BaseURL></MPD>\n';
    // was der Helfer mit der k-ten Übergabe bekam (null: keine)
    const text = (t, k) => { const b = (t.w.helper.used || [])[k || 0]; if (!b) return null; try { return zlib.inflateRawSync(b).toString('utf8'); } catch (e) { return 'unlesbar'; } };
    const run = async (set, args, hooks) => {
      const w = world(hooks); Object.assign(w.helper, { ctx: true, mpd: true }, set);
      const seen = [], inner = w.channel.download;
      w.channel.download = (op, a, before) => { if (op === 'dashplan' || op === 'dashmpd') seen.push(before); return inner(op, a); };
      const still = () => true;
      const a = Object.assign({ mpd: TEXT, proof: 'abruf' }, args);
      let r = null, e = null;
      try { r = await w.dl.dashPlan(URL1, FP, BIND, a.played, { ref: 'https://site.example/' }, a.alt, still, a.mpd, a.proof); } catch (x) { e = x; }
      return { w, r, e, sent: ops(w, 'dashplan'), parts: ops(w, 'dashmpd'), order: w.sent.map((x) => x.op).filter((x) => x !== 'dlstatus').join(','), guarded: seen.length > 0 && seen.every((f) => f === still) };
    };
    check('Fähigkeit: dashMpd nur mit "mpd":1 im dashdl', await (async () => { const f = async (o) => { const x = world(); Object.assign(x.helper, o); return (await x.dl.capabilities()).dashMpd; };
      return await f({ mpd: true }) === true && await f({}) === false && await f({ mpd: true, dashCaps: false }) === false; })());
    let t = await run({ rotates: true }, { proof: 'bild' });
    check('Nach dem Bildvergleich: Text, dann ein einziges dashplan; beim Helfer Zeichen für Zeichen gleich', t.r && t.r.options.length === 2 && t.order === 'dashmpd,dashplan' && text(t) === TEXT && t.r.via === 'text', t.e && t.e.reason);
    check('… übrige Angaben unverändert, Wächter bei jeder Anfrage', t.sent[0].a.url === URL1 && t.sent[0].a.fp === FP && t.sent[0].a.ref === 'https://site.example/' && t.guarded);
    check('… Text und Adressen weder in der Antwort noch gespeichert', !JSON.stringify([t.r, t.w.mem]).includes('cdn.example') && !JSON.stringify([t.r, t.w.mem]).includes(t.parts[0].a.data) && !JSON.stringify([t.r, t.w.mem]).includes(t.sent[0].a.mpd));
    t = await run({ rotates: true }, {});
    check('Über die Abrufe belegt: der Helfer lädt erst selbst, danach einmal mit Text', t.r && t.order === 'dashplan,dashmpd,dashplan' && !('mpd' in t.sent[0].a) && text(t) === TEXT && t.r.via === 'eigen-text' && t.guarded, t.e && t.e.reason);
    t = await run({}, { played: '1,2' });
    check('… passt sein eigenes Manifest: eine Anfrage, kein Text gesendet', t.r && t.order === 'dashplan' && !('mpd' in t.sent[0].a) && t.r.via === 'eigen' && t.sent[0].a.played === '1,2');
    t = await run({ rotates: true, alt: true }, { alt: 'm:1', played: '3' });
    check('… mit Server-Auswahl: alt und played in beiden Anfragen', t.r && t.sent.length === 2 && t.sent.every((s) => s.a.alt === 'm:1' && s.a.played === '3') && text(t) === TEXT);
    for (const reason of ['http_403', 'http_404', 'dash_live', 'dash_protected', 'blocked_host', 'audio_codec', 'timeout', 'alt_invalid']) {
      t = await run({}, {}, { dashplan: () => ({ ok: false, reason, diag: { v: 1, phase: 'mpd_fetch' } }) });
      check('… anderer Grund (' + reason + '): keine zweite Anfrage', t.e && t.e.reason === reason && t.order === 'dashplan' && t.e.via === 'eigen', t.e && t.e.reason);
    }
    for (const proof of ['bild', 'abruf']) {
      t = await run({}, { proof }, { dashplan: (m) => ({ ok: false, reason: 'manifest_mismatch', diag: { v: 1, phase: m.mpd ? 'mpd_given' : 'fingerprint' } }) });
      check('Auch mit Text abgelehnt (' + proof + '): Grund manifest_mismatch, danach nichts mehr', t.e && t.e.reason === 'manifest_mismatch' && t.sent.length === (proof === 'bild' ? 1 : 2) && t.e.via === (proof === 'bild' ? 'text' : 'eigen-text')
        && t.e.diag.phase === 'mpd_given', t.e && [t.e.reason, t.sent.length]);
    }
    t = await run({ mpd: false, rotates: true }, { proof: 'bild' });
    check('Älterer Helfer: nie Text, eine Anfrage wie bisher; der Grund nennt die nötige App-Aktualisierung', t.e && t.e.reason === 'manifest_app_old' && t.order === 'dashplan' && !('mpd' in t.sent[0].a) && t.e.via === 'eigen-alt'
      && /Kadri Helper aktualisieren/.test(NS.downloadReasonText('manifest_app_old')), t.e && t.e.reason);
    t = await run({ mpd: false }, { proof: 'bild' });
    check('… liefert der Server ihm dasselbe Manifest: Plan wie bisher', t.r && t.order === 'dashplan' && t.r.via === 'eigen-alt');
    t = await run({ rotates: true }, { proof: 'bild', mpd: '<MPD>' + crypto.randomBytes(181000).toString('base64') + '</MPD>' });
    check('Text über der Obergrenze: nie gekürzt, der Helfer lädt selbst', t.e && t.e.reason === 'manifest_mismatch' && t.order === 'dashplan' && !('mpd' in t.sent[0].a) && t.e.via === 'eigen-ohne', t.e && t.e.reason);
    // Größenordnung: 3 h, 6 Bild- und 5 Tonspuren mit eigener Zeitleiste (1-s-Stücke, schwankende Dauern) und langen signierten Adressen
    let seed = 7; const rnd = (n) => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
    const line = (n, d, spread) => { let s = ''; for (let i = 0; i < n; i++) s += '<S d="' + (d + (spread ? rnd(spread) : 0)) + '"/>'; return s; };
    let big = '<MPD mediaPresentationDuration="PT3H">';
    const video = line(2700, 48000), audio = line(2700, 192000, 3);
    for (let i = 0; i < 11; i++) big += '<AdaptationSet><Representation id="' + i + '"><BaseURL>https://cdn.example/' + crypto.randomBytes(300).toString('hex') + '/</BaseURL><SegmentTemplate><SegmentTimeline>' + (i < 6 ? video : audio) + '</SegmentTimeline></SegmentTemplate></Representation></AdaptationSet>';
    big += '</MPD>';
    t = await run({ rotates: true }, { proof: 'bild', mpd: big });
    check('Drei Stunden, 11 Spuren (' + Math.round(big.length / 1024) + ' KB Text): in ' + t.parts.length + ' Teilen, beim Helfer unverändert', t.r && t.parts.length === 2 && text(t) === big && t.guarded, t.e && t.e.reason);
    const most = '<MPD>' + crypto.randomBytes(178000).toString('base64') + '</MPD>';
    t = await run({ rotates: true }, { proof: 'bild', mpd: most });
    check('Knapp unter der Obergrenze: ' + t.parts.length + ' von 16 Teilen, beim Helfer unverändert', t.r && t.parts.length === 16 && text(t) === most, t.e && t.e.reason);
    // Kanal-Sitzung geht mitten in der Übergabe verloren (der Kanal verbindet neu und wiederholt nur die eine Nachricht)
    const lose = (at, times) => { let n = 0; return (m, helper) => { if (m.part === at && n++ < times) helper.text = null; return undefined; }; };
    t = await run({ rotates: true }, { proof: 'bild', mpd: big }, { dashmpd: lose(1, 1) });
    check('Sitzung mitten in der Übergabe verloren: einmal von vorn, dann Plan', t.r && t.order === 'dashmpd,dashmpd,dashmpd,dashmpd,dashplan' && text(t) === big && t.guarded, t.order);
    t = await run({ rotates: true }, { proof: 'bild' }, { dashplan: (() => { let n = 0; return (m, helper) => { if (!n++) helper.text = null; return undefined; }; })() });
    check('Sitzung vor dem Plan verloren: Text noch einmal, dann Plan', t.r && t.order === 'dashmpd,dashplan,dashmpd,dashplan' && text(t) === TEXT, t.order);
    t = await run({ rotates: true }, { proof: 'bild' }, { dashmpd: lose(0, 9), dashplan: (m, helper) => { helper.text = null; return undefined; } });
    check('… klappt es wieder nicht: Schluss mit klarem Grund, nichts Endloses', t.e && t.e.reason === 'mpd_missing' && t.order === 'dashmpd,dashplan,dashmpd,dashplan' && /unterbrochen/.test(NS.downloadReasonText('mpd_missing')), t.order);
    t = await run({}, { mpd: undefined, proof: undefined });
    check('Ohne Text: wie bisher ohne vorherige Fähigkeitsabfrage', t.r && t.order === 'dashplan' && t.r.via === 'eigen' && t.w.sent.length === 1);
  }
  {
    // Route im Hintergrund: Felder streng, Antwort ohne Adresse/Fingerabdruck. Dazu der Wächter: unmittelbar vor dem Absenden
    // fragt der Hintergrund das Dokument des Tipps; der echte Kanalkern (channel-session.js request) setzt ihn um – hier der
    // Schein-Kanal mit derselben Regel.
    const w = world();
    let receive, still = true;
    const asked = [];
    const inner = w.channel.download;
    w.channel.download = async (op, a, before) => {
      if ((op === 'dashplan' || op === 'dashmpd' || op === 'dashstart') && gated) {
        if (typeof before !== 'function') throw new Error('Wächter fehlt: ' + op);
        if ((await before()) !== true) { const e = new Error('plan-rejected'); e.kind = 'plan-rejected'; e.reason = 'source_changed'; e.notSent = true; throw e; }
      }
      return inner(op, a);
    };
    let gated = false;
    const serviceNS = Object.assign({}, NS, { createDownloads: () => w.dl, createTransport: () => ({}), createStore: () => ({}), createChannel: () => ({}), idbBackend: () => ({}) });
    const context = { KadriChannel: serviceNS, wasm_bindgen: () => Promise.resolve(), URL, setTimeout: (f, ms) => setTimeout(f, Math.min(ms, 60)), Promise,
      chrome: { tabs: { sendMessage: async (id, m, to) => { asked.push({ id, m, to }); return typeof still === 'function' ? still() : { ok: still }; } },
        runtime: { id: 'test-extension', getURL: (p) => 'chrome-extension://test-extension/' + p, onMessage: { addListener: (f) => { receive = f; } } }, storage: { local: {} } } };
    context.self = context;
    vm.runInNewContext(fs.readFileSync(path.join(process.env.CHANNEL_SRC_DIR || path.join(__dirname, '../../channel'), 'channel-service.js'), 'utf8'), context);
    const tab = { id: 'test-extension', tab: { id: 1 }, frameId: 3, documentId: 'DOC7', url: 'https://page.example/watch' };
    const call = (m, s) => new Promise((resolve) => receive(Object.assign({ t: 'kadri-download' }, m), s || tab, resolve));
    const popup = { id: 'test-extension', url: 'chrome-extension://test-extension/popup.html' };
    const oldPlan = await w.dl.dashPlan(URL1, FP, BIND);
    const old = await w.dl.dashStart(oldPlan.planId, oldPlan.options[0].id, 'Altauftrag');
    gated = true;
    const GUARD = 'e'.repeat(32), URL2 = 'https://media.example/other/manifest.mpd';
    const planRequest = { op: 'dashplan', url: URL2, fp: FP, bind: BIND, played: '1', guard: GUARD };
    const refused = (r) => r.ok === false && r.error.kind === 'refused';
    const before = w.sent.length;
    check('Ohne Wächterkennung (dashplan und dashstart): schon an der Route abgewiesen, nichts gesendet',
      refused(await call(Object.assign({}, planRequest, { guard: undefined }))) && refused(await call({ op: 'dashstart', planId: PLAN, option: OPT, name: 'x' }))
      && refused(await call(Object.assign({}, planRequest, { guard: 'x' }))) && w.sent.length === before && asked.length === 0);
    for (const [what, st] of [['nein', false], ['keine Antwort', () => new Promise(() => {})], ['Dokument weg', () => Promise.reject(new Error('gone'))], ['leere Antwort', () => undefined], ['nur wahrheitsähnlich', () => ({ ok: 1 })]]) {
      still = st;
      const r = await call(planRequest);
      check('Wächter des Dokuments „' + what + '“: dashplan geht nicht hinaus', r.ok === false && r.error.reason === 'source_changed' && w.sent.length === before
        && r.error.message === 'Video hat sich geändert – nichts gestartet, bitte erneut auswählen', JSON.stringify(r));
    }
    still = true;
    asked.length = 0;
    const plan = await call(planRequest);
    check('Wächter „ja“: dashplan einmal gesendet; gefragt wurde genau das Dokument des Tipps mit genau dieser Kennung', plan.ok && ops(w, 'dashplan').length === 2 && asked.length === 1
      && asked[0].id === 1 && JSON.stringify(asked[0].to) === '{"documentId":"DOC7"}' && JSON.stringify(asked[0].m) === JSON.stringify({ t: 'kadri-dash-still', guard: GUARD }), JSON.stringify(asked));
    check('… Antwort und Nachricht an die Seite ohne Adresse und Fingerabdruck', !JSON.stringify([plan, asked]).includes('media.example') && !JSON.stringify([plan, asked]).includes(FP));
    const startRequest = { op: 'dashstart', planId: plan.value.planId, option: plan.value.options[0].id, name: 'x', guard: GUARD };
    still = false;
    const n0 = ops(w, 'dashstart').length, no = await call(startRequest);
    check('Zwischen Auswahl und Start gewechselt: dashstart geht nicht hinaus, kein Auftrag bleibt zurück', no.ok === false && no.error.reason === 'source_changed'
      && ops(w, 'dashstart').length === n0 && w.mem.jobs.length === 1, JSON.stringify(no));
    still = true;
    const yes = await Promise.all([call(startRequest), call(startRequest)]);
    check('Start mit „ja“, zweimal getippt: genau ein dashstart, derselbe Auftrag', yes.every((r) => r.ok) && ops(w, 'dashstart').length === n0 + 1
      && yes[0].value.job.id === yes[1].value.job.id && w.mem.jobs.length === 2, JSON.stringify(yes));
    const mark = w.sent.length;
    const status = await call({ op: 'status', id: old.job.id });
    const list = await call({ op: 'list' }, popup);
    const cancel = await call({ op: 'cancel', id: old.job.id }, popup);
    check('Berechtigter Tab und Popup verwalten einen laufenden DASH-Altauftrag',
      status.value.job.state === 'running' && list.value.some(j => j.id === old.job.id && j.state === 'running') &&
      cancel.value.job.state === 'cancelled' && w.sent.slice(mark).map(({ op }) => op).every(op => op === 'dlstatus' || op === 'dlcancel'));
    w.helper.hooks.dlstart = (m) => ({ ok: true, id: m.id, state: 'running' });
    w.helper.hooks.hlsplan = () => ({ ok: true, planId: PLAN, options: [{ id: OPT, height: 360, audio: 'muxed' }] });
    const mp4 = await call({ op: 'start', url: 'https://media.example/clip.mp4' });
    const hls = await call({ op: 'hlsplan', url: 'https://media.example/master.m3u8', bind: BIND });
    check('Dispatcher: MP4-Start und HLS-Plan weiterhin erlaubt', mp4.ok && mp4.value.job.state === 'running' &&
      hls.ok && hls.value.options[0].id === OPT && ops(w, 'dlstart').length === 1 && ops(w, 'hlsplan').length === 1,
      JSON.stringify({ mp4: mp4.ok, hls: hls.ok }));
    for (const [what, m, s] of [
      ['ohne Tab (Menü)', planRequest, { id: 'test-extension', url: 'chrome-extension://test-extension/popup.html' }],
      ['fremde Erweiterung', planRequest, { id: 'other', tab: { id: 1 }, url: 'https://page.example/' }],
      ['Zusatzfeld cookie', Object.assign({ cookie: 'a' }, planRequest)],
      ['Fingerabdruck ungültig', Object.assign({}, planRequest, { fp: 'zz' })],
      ['played ungültig', Object.assign({}, planRequest, { played: '1,1' })],
      ['mpd ohne Art des Belegs', Object.assign({ mpd: '<MPD/>' }, planRequest)],
      ['Art des Belegs ohne mpd', Object.assign({ proof: 'bild' }, planRequest)],
      ['unbekannte Art des Belegs', Object.assign({ mpd: '<MPD/>', proof: 'ja' }, planRequest)],
      ['mpd leer', Object.assign({ mpd: '', proof: 'bild' }, planRequest)],
      ['mpd kein Text', Object.assign({ mpd: { a: 1 }, proof: 'bild' }, planRequest)],
      ['mpd über 2 Mio. Zeichen', Object.assign({ mpd: 'a'.repeat(2e6 + 1), proof: 'bild' }, planRequest)],
      ['mpd bei hlsplan', { op: 'hlsplan', url: URL2, bind: BIND, mpd: '<MPD/>', proof: 'bild' }],
      ['dashstart mit mpd', { op: 'dashstart', planId: PLAN, option: OPT, guard: GUARD, mpd: '<MPD/>', proof: 'bild' }],
      ['dashstart mit URL', { op: 'dashstart', planId: PLAN, option: OPT, guard: GUARD, url: URL1 }],
    ]) { const r = await call(m, s); check('Route abgelehnt: ' + what, r.ok === false && r.error.kind === 'refused'); }
    w.helper.mpd = true; w.helper.rotates = true;
    const n1 = ops(w, 'dashplan').length, given = await call(Object.assign({}, planRequest, { mpd: '<MPD/>', proof: 'abruf' }));
    check('Route mit Text: zwei Anfragen, Antwort nennt nur den festen Weg, nie Text oder Adresse', given.ok && given.value.via === 'eigen-text' && ops(w, 'dashplan').length === n1 + 2 && !/MPD|media\.example/.test(JSON.stringify(given)), JSON.stringify(given));
    asked.length = 0; let first = true;
    still = () => { const r = { ok: first }; first = false; return r; };
    const lost = await call(Object.assign({}, planRequest, { mpd: '<MPD/>', proof: 'abruf' }));
    check('Quelle zwischen eigener Anfrage und Anfrage mit Text gewechselt: der Text geht nicht hinaus', lost.ok === false && lost.error.reason === 'source_changed' && ops(w, 'dashplan').length === n1 + 3 && ops(w, 'dashmpd').length === 1 && asked.length === 2, JSON.stringify(lost));
    still = true;
    w.helper.hooks.dashplan = () => ({ ok: false, reason: 'dash_live', diag: { v: 1, phase: 'mpd_given' } });
    const no3 = await call(Object.assign({}, planRequest, { mpd: '<MPD/>', proof: 'bild' }));
    check('Ablehnung: fester Weg und Planungsschritt für die Diagnose', no3.ok === false && no3.error.via === 'text' && no3.error.diag.phase === 'mpd_given' && no3.error.reason === 'dash_live', JSON.stringify(no3));
  }
  {
    // Quellen-Registry: Netzfolgen und alte Snapshots ohne Freigabe; nur der Beleg am Element macht auswählbar
    const SRC = (f) => fs.readFileSync(path.join(__dirname, '../../src', f), 'utf8');
    const ctx = { URL, Uint8Array, JSON, Object, Array, Math, Number, String, Map, Set, WeakMap, Date, isFinite, Promise,
      location: { href: 'https://site.example/watch/1' }, crypto: { getRandomValues: (a) => a } };
    vm.createContext(ctx);
    vm.runInContext(SRC('045-media-source.js') + '\n' + SRC('065-media-registry.js').replace('const mediaRegistry = createMediaRegistry();', '') +
      '\nthis.A = { createMediaRegistry, selectDashStreams, mediaDashStreamState, selectStreams, selectDownloads };', ctx);
    const A = ctx.A;
    let k = 0;
    const reg = A.createMediaRegistry({ random: () => 'id' + (++k).toString(16).padStart(6, '0'), docKey: () => 'doc' });
    const c = reg.contextFor({ addEventListener() {} });
    const put = (u, state, ev, extra) => reg.observe(c, Object.assign({ url: u, provenance: { kind: 'network', origin: ev[0] || 'recent' }, association: { state, evidence: ev } }, extra || {}));
    put('https://cdn.example/a/manifest.mpd', 'ambiguous', ['start-timing']);
    let sel = A.selectDashStreams(reg.snapshot(c), { dash: true });
    check('Registry: nur zeitlich vermutetes MPD → candidate (ambiguous), kein Angebot', sel.length === 1 && sel[0].state === 'candidate' && sel[0].reason === 'ambiguous', JSON.stringify(sel));
    put('https://cdn.example/a/manifest.mpd', 'bound', ['dash-segments']);
    sel = A.selectDashStreams(reg.snapshot(c), { dash: true });
    check('Alter bound + dash-segments-Snapshot: Kandidat ohne Zuordnung, auch bei fähigem Helfer',
      sel.length === 1 && sel[0].state === 'candidate' && sel[0].identity !== 'played' && !sel[0].loaded, JSON.stringify(sel));
    check('Fehlende Helferfähigkeit ändert die Zuordnung nicht',
      A.selectDashStreams(reg.snapshot(c), { dash: false })[0].state === 'candidate');
    const res = reg.resolveDash(c, sel[0].sourceId, sel[0].revision);
    check('Auflösung auch mit gültiger Revision und Kontext gesperrt', !res.ok && !res.url, JSON.stringify({ ok: res.ok, reason: res.reason }));
    check('Auflösung mit veralteter Revision abgelehnt', reg.resolveDash(c, sel[0].sourceId, sel[0].revision - 1).ok === false);
    put('https://cdn.example/b/manifest.mpd', 'bound', ['dash-segments']);
    sel = A.selectDashStreams(reg.snapshot(c), { dash: true });
    check('Zwei alte Netzzuordnungen: beide bleiben Kandidaten ohne Freigabe',
      sel.length === 2 && sel.every((x) => x.state === 'candidate' && x.identity !== 'played'), JSON.stringify(sel));
    const c2 = reg.contextFor({ addEventListener() {} });
    reg.observe(c2, { url: 'https://cdn.example/c/manifest.mpd', provenance: { kind: 'element', origin: 'element-src' }, association: { state: 'bound', evidence: ['element-src'] } });
    check('MPD am Element (Beleg element-src, keine Stückfolge): nicht angeboten', A.selectDashStreams(reg.snapshot(c2), { dash: true }).every((x) => x.state !== 'attemptable'));
    const c3 = reg.contextFor({ addEventListener() {} });
    reg.observe(c3, { url: 'https://cdn.example/d/manifest.mpd', provenance: { kind: 'network', origin: 'dash-segments' }, association: { state: 'bound', evidence: ['dash-segments'] }, protection: 'drm' });
    check('Gebunden, aber als geschützt bekannt: nicht angeboten (protected)', A.selectDashStreams(reg.snapshot(c3), { dash: true })[0].reason === 'protected');
    // Beleg am Element (src/062): nur zusammen mit der Stückfolge auswählbar, nur bei fähigem Helfer, nie geschützt
    const c4 = reg.contextFor({ addEventListener() {} });
    const put4 = (ev, extra) => reg.observe(c4, Object.assign({ url: 'https://cdn.example/e/manifest.mpd', provenance: { kind: 'network', origin: 'dash-segments' }, association: { state: 'ambiguous', evidence: ev } }, extra || {}));
    put4(['element-buffer']);
    check('Beleg element-buffer ohne Stückfolge: nicht auswählbar', A.selectDashStreams(reg.snapshot(c4), { dash: true })[0].state === 'candidate');
    put4(['dash-segments', 'element-buffer']);
    const ok4 = A.selectDashStreams(reg.snapshot(c4), { dash: true });
    check('Stückfolge + Beleg am Element: auswählbar, Auflösung liefert die Adresse', ok4.length === 1 && ok4[0].state === 'attemptable'
      && reg.resolveDash(c4, ok4[0].sourceId, ok4[0].revision).url === 'https://cdn.example/e/manifest.mpd', JSON.stringify(ok4));
    put4(['dash-segments', 'element-buffer'], { protection: 'drm' });
    check('… nicht mehr, sobald geschützt', A.selectDashStreams(reg.snapshot(c4), { dash: true })[0].reason === 'protected');
    check('HLS- und MP4-Auswahl bieten DASH weiterhin nie an', A.selectStreams(reg.snapshot(c), { hls: true }).length === 0 && A.selectDownloads(reg.snapshot(c), { supported: true }).length === 0);
  }
  summary('dash-unit');
})();
