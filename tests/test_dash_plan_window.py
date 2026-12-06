# P0-B B4: exakte Segmentmitgliedschaft – ein beobachtetes Stück zählt nur, wenn es im Planfenster [first, first+count) seiner
# Darstellung liegt, und zwar aus DEMSELBEN Manifestmodell wie Abdruck, Vorprüfung und Helfer-Plan (src/039 dfpCompute/
# dfpExpand → dashFingerprint(…).win). Zusammensetzung wie im Produkt (src/040 notePlaylist): dashParse → dashFingerprint →
# dashSegmentIndex(parsed, url, urlq, win) → dashMatchSegment → dashBindDecision. Echter DOMParser von Chromium, kein Netz.
# Die Bindung ist nur Kandidatenevidenz; P0-A sperrt jedes Angebot unabhängig davon (A1/A2, tests/test_dash_wrong_video.py).
import os
from common import *   # noqa: E402

ROOT = os.path.join(HERE, '..')
FIX = os.path.join(WEB, 'dash')
SRC = open(os.path.join(ROOT, 'src', '038-dash-manifest.js'), encoding='utf-8').read() + '\n' + open(os.path.join(ROOT, 'src', '039-dash-fingerprint.js'), encoding='utf-8').read()
DOC = 'https://cdn.example/m/manifest.mpd'
NS = 'urn:mpeg:dash:schema:mpd:2011'

JS = r'''
window.__prod = (t, u, keys, opt) => {
  opt = opt || {};
  const pp = dashParse(t);
  if (pp.error) return { error: pp.error };
  const f = dashFingerprint(t, pp, u);
  const uq = f && f.fp ? (f.urlq || { reps: [] }) : { error: (f && f.error) || 'fp' };
  // wie notePlaylist: Fenster aus dem Abdruck; opt.win überschreibt (unvollständige/mehrdeutige Planinfos)
  const win = 'win' in opt ? opt.win : (f && f.fp && Array.isArray(f.win) ? f.win : null);
  const ix = opt.noWinArg ? dashSegmentIndex(pp, u, uq) : dashSegmentIndex(pp, u, uq, win);
  const m = keys.map((k) => dashMatchSegment(ix, dashUrlKey(k)));
  const now = performance.timeOrigin + performance.now(), hits = [];
  m.forEach((x, i) => { if (x && !x.init) hits.push({ rep: x.rep, idx: x.idx, t: now - 3000 + i * 100, s: now - 3050 + i * 100, alt: x.alt || '' }); });
  const r = dashBindDecision({ manifests: [{ key: 'A', hits: hits, duration: 0, checkable: ix.reps.length > 0, overflow: ix.overflow }], from: 1, now: now,
    video: { duration: NaN, othersPlaying: false } }).A;
  return { fpErr: f && f.error || '', win: f && f.win, reps: ix.reps.length, noplan: ix.noplan, m: m.map((x) => (x ? (x.init ? 'init' : x.rep + ':' + x.idx) : null)),
    state: r.state, reason: r.reason, hits: r.hits, run: r.run };
};
'''


def mpd(body, dur='PT20S', extra=''):
    return ('<?xml version="1.0" encoding="UTF-8"?><MPD xmlns="%s" type="static" mediaPresentationDuration="%s" profiles="urn:mpeg:dash:profile:isoff-live:2011"%s>'
            '%s</MPD>') % (NS, dur, extra, body)


def av(vtpl, atpl='<SegmentTemplate timescale="48000" initialization="a/init.mp4" media="a/$Number%05d$.m4s" startNumber="1" duration="192000"/>', period=''):
    return ('<Period id="0"%s><AdaptationSet id="0" contentType="video">%s<Representation id="v0" mimeType="video/mp4" codecs="avc1.4d401e" bandwidth="320000" width="640" height="360"/>'
            '</AdaptationSet><AdaptationSet id="1" contentType="audio" lang="de">%s<Representation id="a0" mimeType="audio/mp4" codecs="mp4a.40.2" bandwidth="48000"/>'
            '</AdaptationSet></Period>') % (period, vtpl, atpl)


with sync_playwright() as p:
    br = p.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM') or None)
    pg = br.new_page()
    pg.set_content('<!doctype html><title>plan</title>')
    pg.add_script_tag(content=SRC + '\n' + JS)
    run = lambda t, keys, u=DOC, **o: pg.evaluate('([t,u,k,o]) => window.__prod(t,u,k,o)', [t, u, keys, o])
    g02 = open(os.path.join(FIX, 'gate', 'g02-number-duration.mpd'), encoding='utf-8').read()
    V = lambda n: 'https://cdn.example/m/v/v0/%05d.m4s' % n

    # ---------- g02-number-duration.mpd: 20 s / 4 s = Stücke 1–5 ----------
    r = run(g02, [V(n) for n in range(1, 9)])
    check('B4 g02: Planfenster aus dem Modell – Stücke 1–5 (Index 0–4) zählen, 6/7/8 nicht', r['m'] == ['0:0', '0:1', '0:2', '0:3', '0:4', None, None, None], r)
    r = run(g02, [V(3), V(4), V(5)])
    check('B4 g02: obere Grenze – 3, 4, 5 (5 ist das letzte Stück im Plan) ergeben die Folge', r['state'] == 'bound' and r['hits'] == 3, r)
    r = run(g02, [V(6), V(7), V(8)])
    check('B4 g02: 6, 7, 8 (außerhalb des Plans) – keine Treffer, keine Folge', r['hits'] == 0 and r['state'] != 'bound', r)
    r = run(g02, [V(4), V(5), V(6)])
    check('B4 g02: 4, 5, 6 – nur zwei Plan-Stücke, keine Folge', r['hits'] == 2 and r['state'] != 'bound', r)
    r = run(g02, [V(0), V(1), V(2)])
    check('B4 g02: untere Grenze – Stück 0 liegt vor startNumber (kein Treffer); 1, 2 allein keine Folge', r['m'][0] is None and r['hits'] == 2 and r['state'] != 'bound', r)
    r = run(g02, [V(1), V(2), V(3)], noWinArg=True)
    check('B4 g02: ohne übergebene Fenster – dieselben Fenster aus demselben Modell (dashPlanWindows), 1–3 binden', r['state'] == 'bound', r)
    r = run(g02, [V(5), V(6), V(7)], noWinArg=True)
    check('B4 g02: ohne übergebene Fenster – 6/7 weiterhin außerhalb', r['m'] == ['0:4', None, None], r)

    # ---------- Periodenfenster first > 0 (PTO), startNumber, $Number$ mit Zeitleiste ----------
    tl = '<SegmentTimeline><S t="0" d="4" r="5"/></SegmentTimeline>'
    t_num = mpd(av('<SegmentTemplate timescale="1" presentationTimeOffset="8" startNumber="10" initialization="v/init.mp4" media="v/n$Number$.m4s">%s</SegmentTemplate>' % tl,
                   '<SegmentTemplate timescale="1" presentationTimeOffset="8" startNumber="10" initialization="a/init.mp4" media="a/n$Number$.m4s">%s</SegmentTemplate>' % tl,
                   ' duration="PT12S"'), dur='PT12S')
    N = lambda n: 'https://cdn.example/m/v/n%d.m4s' % n
    r = run(t_num, [N(n) for n in range(10, 16)])
    check('B4 Periodenfenster first>0 (PTO 8, startNumber 10): nur 12, 13, 14 im Plan; 10, 11, 15 nicht', r['m'] == [None, None, '0:2', '0:3', '0:4', None], r)
    r = run(t_num, [N(11), N(12), N(13)])
    check('B4 falsche Periodenposition: 11 (vor dem Periodenfenster) zählt nicht – 11, 12, 13 ergeben keine Folge', r['hits'] == 2 and r['state'] != 'bound', r)
    r = run(t_num, [N(12), N(13), N(14)])
    check('B4 Periodenfenster: 12, 13, 14 (Positivkontrolle) – gebunden', r['state'] == 'bound' and r['hits'] == 3, r)

    # ---------- $Time$ mit Zeitleiste und PTO ----------
    t_time = mpd(av('<SegmentTemplate timescale="1" presentationTimeOffset="8" initialization="v/init.mp4" media="v/t$Time$.m4s">%s</SegmentTemplate>' % tl,
                    '<SegmentTemplate timescale="1" presentationTimeOffset="8" initialization="a/init.mp4" media="a/t$Time$.m4s">%s</SegmentTemplate>' % tl,
                    ' duration="PT12S"'), dur='PT12S')
    T = lambda n: 'https://cdn.example/m/v/t%d.m4s' % n
    r = run(t_time, [T(x) for x in (0, 4, 8, 12, 16, 20)])
    check('B4 $Time$ mit PTO: nur Zeiten 8, 12, 16 im Plan; 0, 4, 20 nicht', r['m'] == [None, None, '0:2', '0:3', '0:4', None], r)

    # ---------- r=-1 (bis Periodenende) ----------
    t_rm1 = mpd(av('<SegmentTemplate timescale="1" startNumber="1" initialization="v/init.mp4" media="v/r$Number$.m4s"><SegmentTimeline><S t="0" d="4" r="-1"/></SegmentTimeline></SegmentTemplate>',
                   '<SegmentTemplate timescale="1" startNumber="1" initialization="a/init.mp4" media="a/r$Number$.m4s"><SegmentTimeline><S t="0" d="4" r="-1"/></SegmentTimeline></SegmentTemplate>'))
    RM = lambda n: 'https://cdn.example/m/v/r%d.m4s' % n
    r = run(t_rm1, [RM(n) for n in (1, 5, 6, 7, 500)])
    check('B4 r=-1: Plan endet mit der Periode (Stücke 1–5) – 6, 7, 500 nicht (keine unbeschränkte Expansion)', r['m'] == ['0:0', '0:4', None, None, None], r)

    # ---------- SegmentList ----------
    lst = lambda urls, d=4: '<SegmentList timescale="1" duration="%d"><Initialization sourceURL="v/li.mp4"/>%s</SegmentList>' % (d, ''.join('<SegmentURL media="%s"/>' % u for u in urls))
    alst = '<SegmentList timescale="1" duration="4"><Initialization sourceURL="a/li.mp4"/>%s</SegmentList>' % ''.join('<SegmentURL media="a/l%d.m4s"/>' % i for i in range(5))
    t_list = mpd(av(lst(['v/l%d.m4s' % i for i in range(5)]), alst))
    L = lambda n: 'https://cdn.example/m/v/l%d.m4s' % n
    r = run(t_list, [L(1), L(2), L(3)])
    check('B4 SegmentList: drei benachbarte Listeneinträge im Plan – gebunden', r['state'] == 'bound', r)
    t_dup = mpd(av(lst(['v/l0.m4s', 'v/l1.m4s', 'v/l1.m4s', 'v/l2.m4s', 'v/l3.m4s']), alst))
    r = run(t_dup, [L(0), L(1), L(2)])
    check('B4 SegmentList mit wiederholter Listen-URL: Darstellung ohne sicheren Plan – nicht indiziert, keine Treffer', r['m'][:3] == [None, None, None] and r['hits'] == 0, r)
    t_long = mpd(av(lst(['v/l%d.m4s' % i for i in range(9)]), alst))
    r = run(t_long, [L(6), L(7), L(8)])
    check('B4 SegmentList länger als die Periode (Abdeckung widersprüchlich): nicht prüfbar, keine Folge', r['hits'] == 0 and r['state'] != 'bound', r)

    # ---------- Init und Wiederholungen erhöhen die Folge nicht ----------
    r = run(g02, ['https://cdn.example/m/v/v0/init.mp4', V(2), V(2), V(2), V(3), V(3)])
    check('B4: Init und Wiederholungen derselben Stücke ergeben keine Folge von drei', r['m'][0] == 'init' and r['hits'] == 2 and r['state'] != 'bound', r)

    # ---------- Bild/Ton getrennt ----------
    A = lambda n: 'https://cdn.example/m/a/%05d.m4s' % n
    ga = mpd(av('<SegmentTemplate timescale="1" initialization="v/init.mp4" media="v/$Number%05d$.m4s" startNumber="1" duration="4"/>'))
    r = run(ga, [V(1).replace('/v0/', '/'), V(2).replace('/v0/', '/'), A(3)])
    check('B4: zwei Bildstücke und ein Tonstück – keine Folge (Bild und Ton getrennt)', r['state'] != 'bound', r)
    # Darstellungsnummer in Dokumentreihenfolge (wie beim Helfer) mit eigenem Fenster je Darstellung: Bild 5 Stücke (4 s),
    # Ton 10 Stücke (2 s) – Ton 8 liegt im Tonplan (Darstellung 1, Position 7), Bild 8 hinter dem Bildplan
    gn = mpd(av('<SegmentTemplate timescale="1" initialization="v/init.mp4" media="v/$Number%05d$.m4s" startNumber="1" duration="4"/>',
                '<SegmentTemplate timescale="48000" initialization="a/init.mp4" media="a/$Number%05d$.m4s" startNumber="1" duration="96000"/>'))
    r = run(gn, [A(8), A(10), A(11), V(8).replace('/v0/', '/'), V(5).replace('/v0/', '/')])
    check('B4 Nummerierung: Ton 8 und 10 → Darstellung 1 (Position 7, 9); Ton 11 und Bild 8 außerhalb; Bild 5 → Darstellung 0 (Position 4)',
          r['m'] == ['1:7', '1:9', None, None, '0:4'] and r['win'] == [{'first': 0, 'count': 5}, {'first': 0, 'count': 10}], r)

    # ---------- BaseURL-Alternativen, Query-Varianten, doppelte Alternativen ----------
    alt = ('<?xml version="1.0"?><MPD xmlns="%s" type="static" mediaPresentationDuration="PT20S"><BaseURL>https://a.example/x/</BaseURL><BaseURL>https://b.example/x/</BaseURL>%s</MPD>'
           % (NS, av('<SegmentTemplate timescale="1" initialization="v/init.mp4" media="v/$Number$.m4s?k=1" startNumber="1" duration="4"/>')))
    r = run(alt, ['https://b.example/x/v/3.m4s?k=1', 'https://b.example/x/v/4.m4s?k=1', 'https://b.example/x/v/5.m4s?k=1'])
    check('B4 BaseURL-Alternative b: 3, 4, 5 im Plan – gebunden (Kandidatenevidenz)', r['state'] == 'bound', r)
    r = run(alt, ['https://b.example/x/v/4.m4s?k=1', 'https://b.example/x/v/5.m4s?k=1', 'https://b.example/x/v/6.m4s?k=1'])
    check('B4 BaseURL-Alternative b: 6 außerhalb des Plans – keine Folge', r['m'][2] is None and r['state'] != 'bound', r)
    r = run(alt, ['https://a.example/x/v/1.m4s?k=2', 'https://a.example/x/v/2.m4s', 'https://a.example/x/v/3.m4s?k=1&z=1'])
    check('B4 exakte Query-Varianten: abweichende/fehlende/zusätzliche Parameter – keine Treffer', r['m'] == [None, None, None], r)
    r = run(alt, ['https://a.example/x/v/1.m4s?k=1', 'https://b.example/x/v/2.m4s?k=1', 'https://a.example/x/v/3.m4s?k=1'])
    check('B4 gemischte Alternativen in einer Folge: als mehrdeutig verworfen (keine Bindung)', r['state'] != 'bound' and r['reason'] in ('alt-mixed', 'alt-competing'), r)

    # ---------- mehrdeutige / unvollständige Planinfos ----------
    for label, w in (('keine Fenster (null)', None), ('leere Liste', []), ('Fenster count 0', [{'first': 0, 'count': 0}] * 2),
                     ('Fenster ohne Zahlen', [{'first': '0', 'count': '5'}] * 2), ('negatives first', [{'first': -1, 'count': 5}] * 2)):
        r = run(g02, [V(1), V(2), V(3)], win=w)
        check('B4 unvollständige Planinfo (%s): nicht prüfbar, keine Treffer' % label, r['hits'] == 0 and r['state'] != 'bound' and r['reps'] == 0, r)

    # ---------- Budgets: Zeitleiste über der Grenze des Helfers ----------
    big = mpd(av('<SegmentTemplate timescale="1" startNumber="1" initialization="v/init.mp4" media="v/b$Number$.m4s"><SegmentTimeline><S t="0" d="1" r="49999"/></SegmentTimeline></SegmentTemplate>',
                 '<SegmentTemplate timescale="1" startNumber="1" initialization="a/init.mp4" media="a/b$Number$.m4s"><SegmentTimeline><S t="0" d="1" r="49999"/></SegmentTimeline></SegmentTemplate>'),
              dur='PT50000S')
    r = run(big, ['https://cdn.example/m/v/b%d.m4s' % n for n in (1, 2, 3)])
    check('B4 Zeitleisten-/Stückbudget überschritten: kein sicherer Plan – nicht prüfbar, keine Folge', r['hits'] == 0 and r['state'] != 'bound', r)

    br.close()
shutdown()
done()
raise SystemExit(0 if all(results) else 1)
