"""P0-A/B1 im Chromium-Komponententest nach Audit-Anhang A."""
import os
from pathlib import Path
import subprocess
import tempfile

from common import B, check, done, exit_code, guarded, results, shutdown, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
# Gemeinsamer Prüfstand für Resource Timing, Manifestanalyse und Netzfolge wie beim Annex-I-Test.
fixture = (ROOT / 'tests/test_dash_urlparam.py').read_text(encoding='utf-8')
scope = {'__name__': __name__}
exec(fixture[:fixture.index('class H(')], scope)


def mod(number):
    return next((ROOT / 'src').glob(number + '-*.js')).read_text(encoding='utf-8')


cut = scope['cut']
player = mod('180')
player_menu = cut(player, '    const hdlMenuKey = ', '\n', True) + cut(player, '    function dashList(', '    // Gehört der laufende') + cut(
    player, '    function dlMenu(', '    // Tipp: immer die Auswahl')
# diagVideo (seit 4fb898d von diagFrameSources benutzt) gehört zum Ausschnitt – sonst endet der Prüfer vor jeder Aussage
diagnose = cut(mod('280'), '  function diagVideo()', '  function videoReport()') + cut(mod('280'), '  const anonKind = ', '  function diagAnon()')
# Die Annex-I-Fixture stellt anonExt bereits für den Ressourcenbeobachter bereit.
diagnose = diagnose[:diagnose.index('  const anonExt = ')] + diagnose[diagnose.index('  const anonCount = '):]
units = (cut(mod('040'), '  function dashSummaryOf(', '  try {\n    new PerformanceObserver(')
         + mod('045') + mod('065') + cut(mod('080'), '  function hdlElementOptions(', '  // Gemeinsame Quellenangaben')
         + cut(mod('080'), '  function dlNameRes(', '  // Fehler vor einer Auftragskennung') + mod('096') + mod('105') + diagnose)
stubs = '''
  const PH = false, CONFIG = {}, SHOW_DOWNLOAD = false, IN_FRAME = self !== top,
    KADRI_DOWNLOAD = () => {}, playerSources = () => {}, shadowVids = [],
    dlWebItem = () => null, pageTitle = () => 'Seite', fmtTime = String, sameOrigin = u => new URL(u).origin === location.origin,
    IS_ANDROID_UA = () => false, hdlSourceInfo = () => ({}), hdlDiagFailure = () => {},
    hdlDiagCode = () => '', toast = () => {};
  const caps = { reachable: true, supported: true, hls: true, dash: true };
  const hdlCapsSeen = {...caps, at: Date.now()};
  let active, menu, commands = [], relayed = [], planReply, sheets = 0;
  const KADRI_FRAMEUI = { send: async m => { relayed.push(m); return {ok: true}; } };
  pageDlMenu = (title, items, here, rid) => {
    if (!here && IN_FRAME && fuiRelay()) fuiFrameMenu(title, items, rid);
    else { menu = items; sheets++; }
  };
  const helperDl = async (op) => {
    commands.push(op);
    if (op === 'caps') return {ok: true, value: caps};
    if (op === 'dashplan') return planReply;
    if (op === 'dashstart') return null;
    return {ok: true, value: null};
  };
'''
export = '''
  function playerMenuFor(orig) {
    const ctx = mediaRegistry.contextFor(orig), st = {media: {orig: ctx}, hdl: {ok: true, hls: true, dash: true}};
    const directUrl = () => '', hdlUrl = () => '', hdlProbe = () => {}, hdlActive = () => false,
      hdlOptions = () => selectDownloads(mediaRegistry.snapshot(ctx), {supported: true}).map(x => ({...x, ctx})),
      hdlAttemptable = () => hdlOptions().filter(x => x.state === 'attemptable'),
      hlsOptions = () => [], hlsAttemptable = () => [], menu = {querySelector: () => null};
    let labels;
    const bsItems = () => [], bsKnown = () => false, hdlStart = () => {};   // „Im Browser“ (src/095) ist hier nicht Gegenstand
    const openMenu = (_, items) => { labels = items.map(x => x.label); };
    __PLAYER__
    dlMenu(false, true);
    return {labels, primary: hdlPrimary(), shown: hdlShown()};
  }
  Object.assign(window.__k, {
    mediaRegistry, pageDlOptions, dashOfferStill, pageDlDashGo, pageDlDashPlan, selectDashStreams, dashEpochNote,
    open: async v => { active = v; await onPageDownload(); return menu.map(x => x.label); },
    playerMenuFor,
    diag: () => { const lines = []; diagFrameSources(lines); return anonScrub(lines.join('\\n')); },
    handleRelay: v => {
      active = v;
      fui.shown = true;
      fui.mode = 'remote';
      return KADRI_FRAMEUI.onMsg({op: 'act', a: 'dl', n: fui.n, rid: '12345678'});
    },
    pickRelay: (seq, i) => fuiFramePick(seq, i),
    sheetCount: () => sheets,
    setPlanReply: reply => { planReply = reply; }, commands, relayed,
  });
'''.replace('__PLAYER__', player_menu)
base = scope['SRC'].replace('allVideos = () => []', "allVideos = () => Array.from(document.querySelectorAll('video'))")
src = base.replace(scope['EXPORT'], units + stubs + mod('035') + scope['EXPORT'] + export)

try:
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        clip = Path(tmp) / 'clip.mp4'
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-stream_loop', '-1', '-i', str(ROOT / 'tests/web/clip.mp4'),
                        '-t', '20', '-c', 'copy', '-movflags', '+faststart', str(clip)], check=True)
        browser = pw.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM'))
        page = browser.new_page()
        page.goto(B)
        page.set_content('<video id="v" muted loop></video><video id="other" preload="none" muted></video>')
        page.route('**/clip-*.mp4', lambda route: route.fulfill(path=str(clip), content_type='video/mp4'))
        page.add_script_tag(content=src)
        page.evaluate("async () => { v.src='/clip-a.mp4'; await v.play(); other.src='/clip-b.mp4'; other.load(); }")
        page.evaluate("""async () => {
            const dir = '/public/s3d-dash/', response = await fetch(dir + 'manifest.mpd');
            if (!response.ok) throw Error('MPD ' + response.status);
            __k.notePlaylist(response.url, response.url, await response.text());
            for (const n of ['00001', '00002', '00003']) {
                const response = await fetch(dir + 'chunk-0-' + n + '.m4s');
                if (!response.ok || !(await response.arrayBuffer()).byteLength) throw Error('Fixture ' + n);
            }
        }""")
        page.wait_for_function("Object.values(__k.dashBindingFor(v).res).some(r => r.hits === 3 && r.run === 3)")
        outcome = page.evaluate("""async () => {
            const k = __k, opts = k.pageDlOptions(v, {reachable: true, supported: true, dash: true});
            const ctx = k.mediaRegistry.contextFor(v), snap = k.mediaRegistry.snapshot(ctx);
            const source = snap.find(s => s.kind === 'dash');
            const choice = k.selectDashStreams(snap, {dash: true})[0];
            const url = new URL('/public/s3d-dash/manifest.mpd', location.href).href;
            const bind = {player: ctx.playerId, gen: ctx.mediaEpoch, rev: source.revision};
            const offer = k.dashOfferOf(url, k.dashFromOf(v)), old = {v, x: {...source, ctx}, offer};
            window.prepared = {old, bind};
            return {playing: !v.paused && other.paused && v.currentSrc.endsWith('/clip-a.mp4'),
                association: source.association.state, selection: choice.state, identity: choice.identity,
                mp4: opts.mp4.some(x => x.identity === 'played'), levels: opts.dashLv?.code, profile: opts.dashLv?.e3.code,
                offer: !!opts.dashOffer?.offer, validOldMenu: k.dashOfferStill(old, bind),
                menu: await k.open(v), player: k.playerMenuFor(v), diag: k.diag(), commands: k.commands};
        }""")
        check('MP4 A spielt, Zweitvideo pausiert, DASH-Vorprüfung bleibt positiv',
              outcome['playing'] and outcome['mp4'] and outcome['profile'] == 'ok')
        check('Fremde DASH-Folge bleibt Kandidat ohne gespielte Identität',
              outcome['association'] == 'ambiguous' and outcome['selection'] == 'candidate' and outcome.get('identity') != 'played',
              {key: outcome.get(key) for key in ('association', 'selection', 'identity')})
        item = 'DASH-Stream erkannt – Zuordnung zum Video nicht nachgewiesen'
        check('E2 in beiden Menüs, MP4 bleibt wählbar, keine DASH-Befehle oder Aktion',
              outcome['levels'] == 'E2/element-unproven' and not outcome['offer'] and
              all(item in labels and not any('DASH-Stream mit Helper' in x for x in labels) and
                  'Mit Kadri Helper herunterladen' in labels for labels in (outcome['menu'], outcome['player']['labels'])) and
              outcome['player']['primary'].endswith('/clip-a.mp4') and
              not {'dashplan', 'dashstart'} & set(outcome['commands']), (outcome['menu'], outcome['player'], outcome['commands']))
        check('Alte Auswahl bleibt auch mit aktuellem Kontext gesperrt', outcome['validOldMenu'] is False)
        check('Diagnose trennt Netzfolge, Angebot und Helferfähigkeit und bleibt anonym',
              all(x in outcome['diag'] for x in ('Netzfolge passt', 'Angebot nein', 'DASH ja', 'Treffer 3')) and
              not any(x in outcome['diag'] for x in ('://', 'clip-a', 's3d-dash', 'manifest.mpd')))

        delayed = page.evaluate("""async () => {
            const k = __k, {old, bind} = window.prepared, {x, offer} = old;
            const option = 'a'.repeat(24), planId = 'b'.repeat(32);
            // Testdouble nur für die erste Prüfung: Eine bereits gesendete Planung antwortet verspätet.
            const resolveDash = k.mediaRegistry.resolveDash;
            let first = true, answer;
            k.mediaRegistry.resolveDash = (...args) => {
                if (!first) return resolveDash(...args);
                first = false;
                return {ok: true, url: offer.url, bind};
            };
            k.setPlanReply(new Promise(resolve => { answer = resolve; }));
            const sheets = k.sheetCount(), pending = k.pageDlDashPlan(old);
            v.src = '/clip-b.mp4';
            await v.play();
            answer({ok: true, value: {planId, options: [{id: option}]}});
            await pending;
            k.mediaRegistry.resolveDash = resolveDash;
            for (let i = 0; i < 2; i++) await k.pageDlDashGo(offer.url, planId, {id: option}, x, old, bind);
            return {plan: k.commands.filter(op => op === 'dashplan').length,
                start: k.commands.filter(op => op === 'dashstart').length,
                newSheets: k.sheetCount() - sheets, oldEpoch: x.ctx.mediaEpoch < k.mediaRegistry.contextFor(v).mediaEpoch,
                still: k.dashOfferStill(old, bind)};
        }""")
        # P0-B B2 (geplante Erwartungsänderung): die Frische wird jetzt schon VOR dashplan geprüft – die ungebundene alte
        # Auswahl erreicht den Helfer nicht mehr (plan 0 statt 1). Der Fall „Antwort kommt nach dem Wechsel“ mit gesendetem
        # Plan ist in tests/dash_fresh_check.js mit gebundener Ausgangslage geprüft (dashplan 1, dashstart 0).
        check('Vorbereiteter Plan: verspätete Antwort nach Medienwechsel und wiederholte Auswahl starten nichts',
              delayed == {'plan': 0, 'start': 0, 'newSheets': 0, 'oldEpoch': True, 'still': False}, delayed)

        page.set_content('<iframe src="/direct.html"></iframe>')
        page.locator('iframe').content_frame.locator('video').wait_for(state='attached')
        child = page.frames[1]
        child.set_content('<video muted playsinline></video>')
        child.add_script_tag(content=src)
        child.add_script_tag(url=B + 's4a/own.js')
        child.evaluate("""async () => {
            const v = document.querySelector('video');
            const u = '/public/s3d-dash/manifest.mpd', r = await fetch(u);
            __k.notePlaylist(r.url, r.url, await r.text());
            const p = await S4A.start({video: v, mpd: u, mode: 'main', burst: true});
            if (p.err || !p.done || p.segs < 3) throw Error(p.err || 'Wiedergabe-Fixture fehlgeschlagen');
        }""")
        child.wait_for_function("""() => {
            const v = document.querySelector('video');
            return v.currentTime > 0.5 && v.videoWidth > 0 && v.webkitAudioDecodedByteCount > 0 && !v.error && /^blob:/.test(v.currentSrc);
        }""")
        relay = child.evaluate("""async () => {
            const v = document.querySelector('video'), k = __k;
            const o = k.pageDlOptions(v, {reachable: true, supported: true, dash: true}), handled = k.handleRelay(v);
            for (let i = 0; i < 20 && !k.relayed.length; i++) await new Promise(r => setTimeout(r, 10));
            const m = k.relayed.find(m => m.op === 'menu');
            const info = m?.items.findIndex(x => x.label.includes('Zuordnung zum Video nicht nachgewiesen'));
            const pick = info >= 0 ? k.pickRelay(m.seq, info) : null;
            const player = k.playerMenuFor(v);
            return {handled: handled.ok, code: o.dashLv?.code, gate: o.dashLv?.e3.code, items: m?.items,
                primary: player.primary, shown: player.shown, relayId: m?.rid, pick, commands: k.commands};
        }""")
        check('Echtes DASH im iframe: Gate positiv, Relay meldet E2 ohne Aktion und keine speicherbare Primärquelle',
              relay['handled'] and relay['gate'] == 'ok' and relay['code'] == 'E2/element-unproven' and
              relay['relayId'] == '12345678' and relay['pick'] == {'ok': False} and relay['primary'] == '' and not relay['shown'] and
              not any('DASH-Stream mit Helper' in x['label'] for x in relay['items']) and
              not {'dashplan', 'dashstart'} & set(relay['commands']), relay)
        # P0-B B1-Zusatzkontrollen: Video A spielt nachweislich (Testwahrheit: currentSrc/paused am Element, nicht der
        # Produktentscheider); Stücke des DASH-MPD B lädt ein Testskript (nicht A). B darf höchstens Kandidat sein – kein
        # auswählbares DASH-Angebot, kein dashplan/dashstart/Helferauftrag, MP4 A bleibt (wo A eine MP4 ist) wählbar.
        g02 = (ROOT / 'tests/web/dash/gate/g02-number-duration.mpd').read_text(encoding='utf-8')
        drm = g02.replace('<AdaptationSet id="0" contentType="video">', '<AdaptationSet id="0" contentType="video"><ContentProtection '
                          'schemeIdUri="urn:uuid:edef8ba9-79d6-4ace-a3c8-27dcd51d21ed"/>', 1)
        for name, kind, texts in (
            ('Blob-Video A', 'blob', [g02]),
            ('gleiche Dauer (A 20 s, B 20 s)', 'mp4', [g02]),
            ('gemeinsame Tonspur zweier MPDs', 'mp4', [g02, g02.replace('<Period id="0">', '<BaseURL>/b1-audio/</BaseURL><Period id="0">', 1)]),
            ('DRM/ContentProtection', 'mp4', [drm]),
        ):
            page.goto(B)
            page.set_content('<video id="v" muted loop></video><video id="other" preload="none" muted></video>')
            page.route('**/clip-*.mp4', lambda route: route.fulfill(path=str(clip), content_type='video/mp4'))
            page.add_script_tag(content=src)
            outcome = page.evaluate("""async ([kind, texts]) => {
                const k = __k;
                if (kind === 'blob') { const b = await (await fetch('/clip-a.mp4')).blob(); v.src = URL.createObjectURL(b); }
                else v.src = '/clip-a.mp4';
                await v.play();
                await new Promise(r => setTimeout(r, 300));
                const urls = texts.map((t, i) => new URL(i ? '/b1-other/manifest.mpd' : '/b1-audio/manifest.mpd', location.href).href);
                texts.forEach((t, i) => k.notePlaylist(urls[i], urls[i], t));
                // Testskript lädt Stücke von B (Bild 1–3 bzw. bei geteilter Tonspur Ton 1–3), angefragt nach Beginn von A
                const audio = texts.length > 1;
                for (let i = 1; i <= 3; i++) {
                    const seg = new URL((audio ? 'a/a0/' : 'v/v0/') + String(i).padStart(5, '0') + '.m4s', urls[0]).href;
                    const t = performance.timeOrigin + performance.now();   // (P0-B NO-GO B3: Dokumentachse)
                    k.seeUrl(seg, t + 20, 'fetch', t);
                    await new Promise(r => setTimeout(r, 30));
                }
                const caps = {reachable: true, supported: true, dash: true};
                const opts = k.pageDlOptions(v, caps);
                const ctx = k.mediaRegistry.contextFor(v), snap = k.mediaRegistry.snapshot(ctx);
                const sel = k.selectDashStreams(snap);
                const res = k.dashBindingFor(v).res;
                const labels = (await k.open(v)).concat(k.playerMenuFor(v).labels);
                return {truth: !v.paused && other.paused && (kind === 'blob' ? /^blob:/.test(v.currentSrc) : v.currentSrc.endsWith('/clip-a.mp4')),
                    duration: Math.round(v.duration), decisions: Object.values(res).map(r => r.state + '/' + r.reason),
                    states: sel.map(x => x.state), offer: !!opts.dashOffer?.offer, level: opts.dashLv?.code, gate: opts.dashLv?.e3?.code,
                    action: labels.some(x => x.includes('DASH-Stream mit Helper')), mp4: labels.includes('Mit Kadri Helper herunterladen'),
                    // (Helferbefehle, die einen Plan oder Auftrag erzeugen; caps/find sind reine Abfragen)
                    commands: k.commands.filter(op => ['dashplan', 'dashstart', 'start', 'hlsplan', 'hlsstart', 'hlsresume'].includes(op)), diag: k.diag()};
            }""", [kind, texts])
            check('B1 ' + name + ': Testwahrheit – A spielt, Zweitvideo pausiert', outcome['truth'], outcome)
            # (ohne Testwahrheit ist die Aussage ungültig, nicht grün)
            guarded('B1 ' + name + ': B höchstens Kandidat, kein DASH-Angebot, keine DASH-Aktion, kein Plan-/Auftragsbefehl an den Helfer',
                    not outcome['offer'] and not outcome['action'] and outcome['commands'] == [] and
                    'attemptable' not in outcome['states'], outcome['truth'], outcome, 'Testwahrheit nicht hergestellt')
            if kind == 'mp4':
                check('B1 ' + name + ': MP4 A bleibt wählbar', outcome['mp4'], outcome)
            check('B1 ' + name + ': Diagnose anonym (keine Adresse, kein Pfad)',
                  not any(x in outcome['diag'] for x in ('://', 'clip-a', 'b1-audio', 'b1-other', 'manifest.mpd')), outcome['diag'][:300])
            print('MEAS B1 %s: %s' % (name, {k_: outcome[k_] for k_ in ('duration', 'decisions', 'states', 'level', 'gate')}), flush=True)

        # Audit-Gegenproben B2–B4: synthetische Zeitwerte unterhalb der weiterhin gesperrten Produktentscheidung.
        fixture = (ROOT / 'tests/web/dash/gate/g02-number-duration.mpd').read_text(encoding='utf-8')
        # P0-B (geplante Erwartungsänderung): B3 – vor dem Epochenbeginn angefragte Stücke zählen nicht mehr, B4 – Stücke
        # außerhalb des Planfensters zählen nicht mehr; in beiden Fällen entsteht gar kein DASH-Kandidat (vorher: Kandidat
        # mit 'stueckfolge', nur durch die P0-A-Sperre gehalten).
        for name, reason, level, cand, assoc in (
            ('B2', 'nicht-aktiv', 'E2/stale', 'candidate', 'ambiguous'),
            ('B3', 'keine-treffer', 'E2/none', 'none', 'none'),
            ('B4', 'keine-treffer', 'E2/number', 'none', 'none'),
        ):
            page.goto(B)
            page.set_content('<video id="v"></video>')
            page.add_script_tag(content=src)
            outcome = page.evaluate("""async ([name, text]) => {
                const k = __k, u = new URL('/audit-check/manifest.mpd', location.href).href;
                // P0-B NO-GO B3: Testuhr auf der Dokumentachse (performance.timeOrigin + performance.now()), Versatz O vor die
                // echte Zeit gelegt (monoton). Epochenbeginn bei O + 10000 durch ein ECHTES loadstart des Browsers (Quelle ohne
                // Inhalt, isTrusted) statt des entfernten Testzugangs dashEpochSet
                const O = Math.ceil(performance.timeOrigin + performance.now()) + 5000;
                let now = O + 10000;
                performance.now = () => now - performance.timeOrigin; Date.now = () => now;
                Object.defineProperty(v, 'duration', {value: 20});
                await new Promise((r) => { v.addEventListener('loadstart', r, {once: true}); v.src = '/b2b4-keine-quelle.mp4'; });
                const ep0 = k.dashEpochOf(v);
                if (ep0.by !== 'loadstart' || ep0.from !== O + 10000) return {epoch: ep0};
                now = O + 10400;
                k.notePlaylist(u, u, text);
                const first = name === 'B4' ? 6 : 1, start = O + (name === 'B3' ? 9600 : 10100);
                for (let i = 0; i < 3; i++) {
                    const segment = new URL('v/v0/' + String(first + i).padStart(5, '0') + '.m4s', u).href;
                    k.seeUrl(segment, start + i * 100 + 50, 'fetch', start + i * 100);
                }
                const caps = {reachable: true, supported: true, dash: true};
                k.pageDlOptions(v, caps);
                const ctx = k.mediaRegistry.contextFor(v), source = k.mediaRegistry.snapshot(ctx).find(x => x.kind === 'dash');
                // P0-B B3/B4: ohne der Epoche bzw. dem Plan zugerechnete Stücke entsteht kein DASH-Kandidat (kein Abbruch,
                // sondern Ergebnis 'none'); Plan und Start werden dann mit der letzten Auswahl ohne Kandidat versucht
                const bind = source ? {player: ctx.playerId, gen: ctx.mediaEpoch, rev: source.revision} : {player: ctx.playerId, gen: ctx.mediaEpoch, rev: 0};
                const offer = k.dashOfferOf(u, k.dashFromOf(v)), old = {v, x: {...(source || {kind: 'dash', url: u}), ctx}, offer};
                if (name === 'B2') now += 30000;
                const opts = k.pageDlOptions(v, caps);
                const selection = k.selectDashStreams(k.mediaRegistry.snapshot(ctx))[0];
                const labels = (await k.open(v)).concat(k.playerMenuFor(v).labels);
                await k.pageDlDashPlan(old);
                await k.pageDlDashGo(u, 'a'.repeat(32), {id: 'b'.repeat(24)}, old.x, old, bind);
                const r = k.dashBindingFor(v).res[k.dashUrlKey(u)];
                return {reason: r ? r.reason : 'none', level: opts.dashLv?.code,
                    candidate: selection?.state || 'none', association: source ? source.association.state : 'none',
                    gate: offer?.gate?.ok, action: !!opts.dashOffer?.offer || labels.some(x => x.includes('DASH-Stream mit Helper')),
                    sends: k.commands.filter(op => op === 'dashplan' || op === 'dashstart')};
            }""", [name, fixture])
            check(name + ' bleibt trotz Netzbeobachtung an der Produktgrenze gesperrt',
                  outcome == dict(reason=reason, level=level, candidate=cand,
                                  association=assoc, gate=True, action=False, sends=[]), outcome)
        browser.close()
finally:
    shutdown()
done()
raise SystemExit(exit_code())
