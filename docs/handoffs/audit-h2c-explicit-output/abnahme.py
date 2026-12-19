"""Unabhängige Abnahme H2-C App-Übergabe (Produktbau, echter Tipp, frische Profile, nur Loopback).

Drei getrennte Beobachter je Fall:
  Server     jede Ankunft mit Rolle (page/probe/hls/resolve/…), Cookie ja/nein, Status, Zeit
  Worker     Browserkontext-Ereignis 'request' mit service_worker (Hintergrund der Erweiterung)
  Ausgabe    CDP Network.requestWillBeSent der Seite mit Schema intent: (App-Übergabe)
Fälle (ABN_ONLY=…): reclose observe app app-plain direct synthetic foreign timeout reopen-same reopen-other double epoch
ABN_HOLDSTART=1: Auflösung ab Seitenstart zurückhalten (Basis: dort läuft die Vorab-Auflösung schon beim Öffnen)
Aufruf: KADRI_EXT=<dist/chrome> TMPDIR=<medien> PYTHONPATH=<repo>/tests <loopback-huelle> python3 -u abnahme.py
"""
import json
import os
import socket
import sys
import threading
import time

import common as C

PG = [None]


def nap(sec):
    if PG[0] is not None:
        PG[0].wait_for_timeout(int(sec * 1000))
    else:
        time.sleep(sec)

import h2c_ui as U
import test_h2c_hls_session_ext as H

CASE = 'ab'
H.CASES[CASE] = dict(pagefetch=[], master='W', level='B', seg=['W/part.ts'])
HOLDSTART = os.environ.get('ABN_HOLDSTART') == '1'
ONLY = [x for x in os.environ.get('ABN_ONLY', '').split(',') if x]
MODE = {'resolve': 'plain'}          # plain | redir (→ W/end.mp4) | foreign (→ B/end.mp4) | hold
HOLD = threading.Event()
T0 = [time.time()]
OUT = []


def ms():
    return int((time.time() - T0[0]) * 1000)


def master_body(host_level='B'):
    return ('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=200000,RESOLUTION=320x180\n%s/%s/level.m3u8\n'
            % (H.BASE[host_level], CASE)).encode()


class Server(H.Srv):
    def do_GET(self):
        path = self.path.split('?')[0]
        host = H.HOSTS.get(self.headers.get('Host', ''), '?')
        if path == '/%s/view' % CASE:
            src = self.path.split('src=', 1)[1] if 'src=' in self.path else 'list.mp4'
            html = ('<!doctype html><meta charset=utf-8><body style="margin:0"><video id=v autoplay loop playsinline muted '
                    'style="width:100%%;height:225px"></video><script>window.pageFetch=async(u)=>{try{await (await fetch(u,'
                    '{headers:{"X-Page":"1"}})).arrayBuffer();}catch(e){}};window.blobPlay=async(c)=>{const b=await (await '
                    'fetch("/%s/blobdata?"+c,{headers:{"X-Page":"1"}})).blob();v.src=URL.createObjectURL(b);v.play();};'
                    '(async()=>{await pageFetch("/%s/%s");await blobPlay("a");})()</script>' % (CASE, CASE, src))
            return self.send(200, html.encode(), {'Content-Type': 'text/html; charset=utf-8'})
        name = path.rsplit('/', 1)[-1]
        if not path.startswith('/%s/' % CASE) or name not in ('list.mp4', 'list2.mp4', 'end.mp4', 'master.m3u8'):
            return super().do_GET()
        rg = self.headers.get('Range', '')
        page = bool(self.headers.get('X-Page'))
        role = 'page' if page else {'bytes=0-4095': 'probe', 'bytes=0-1': 'resolve'}.get(rg, 'other' if rg else 'hls')
        if self.headers.get('Sec-Fetch-Dest') in ('video', 'audio'):
            role = 'native'
        e = dict(case=CASE, step=0, host=host, path=name, role=role, t=time.time(), ms=ms(), status=0,
                 cookie='demo=' in (self.headers.get('Cookie') or ''))
        with H.LOCK:
            H.LOG.append(e)
        hd = {'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'Content-Range, Content-Length'}
        body = master_body()
        if page:
            e['status'] = 200
            return self.send(200, b'fixture', dict(hd, **{'Content-Type': 'application/octet-stream'}))
        if role == 'resolve' and name != 'end.mp4':
            if MODE['resolve'] == 'hold':
                e['held'] = HOLD.wait(30)
                e['reply_ms'] = ms()
            if MODE['resolve'] == 'redir':
                e['status'] = 302
                return self.send(302, b'', dict(hd, Location='%s/%s/end.mp4' % (H.W, CASE)))
            if MODE['resolve'] == 'foreign':
                e['status'] = 302
                return self.send(302, b'', dict(hd, Location='%s/%s/end.mp4' % (H.B, CASE)))
        hd['Content-Type'] = 'application/vnd.apple.mpegurl'
        if rg:
            a, _, b = rg[6:].partition('-')
            part = body[int(a):int(b) + 1]
            hd['Content-Range'] = 'bytes %s-%d/%d' % (a, int(a) + len(part) - 1, len(body))
            e['status'] = 206
            return self.send(206, part, hd)
        e['status'] = 200
        return self.send(200, body, hd)


def menu_item(pg, label='In App öffnen'):
    cdp = C._cdp(pg)
    root = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    for node in C._find(root, lambda x: x.get('nodeName') == 'BUTTON', []):
        if 'menuitemradio' not in node.get('attributes', []):
            continue
        if (node.get('children') or [{}])[0].get('nodeValue') == label:
            obj = cdp.send('DOM.resolveNode', {'nodeId': node['nodeId']})['object']
            vis = cdp.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'returnByValue': True,
                           'functionDeclaration': 'function(){return !!this.closest(".vmenu.on")}'})['result']['value']
            if not vis:
                continue
            q = cdp.send('DOM.getBoxModel', {'nodeId': node['nodeId']})['model']['border']
            return node['nodeId'], (sum(q[0::2]) / 4, sum(q[1::2]) / 4)
    return None, None


def open_menu(pg):
    nid, pt = menu_item(pg)
    if pt:
        return nid, pt
    if not U.click(pg, 'Mehr'):
        return None, None
    nap(0.5)
    return menu_item(pg)


def app_real(pg):
    nid, pt = open_menu(pg)
    if not pt:
        return None
    t = ms()
    pg.mouse.click(*pt)
    return t


def app_synthetic(pg):
    nid, pt = open_menu(pg)
    if not nid:
        return None
    cdp = C._cdp(pg)
    obj = cdp.send('DOM.resolveNode', {'nodeId': nid})['object']
    t = ms()
    cdp.send('Runtime.callFunctionOn', {'objectId': obj['objectId'], 'functionDeclaration': 'function(){this.click()}'})
    return t


def close_menu(pg):
    nid, pt = menu_item(pg)
    if pt:
        U.click(pg, 'Mehr')
        nap(0.4)


def player_open(pg):
    return bool(U.kadri(pg).get('vp'))


class Run:
    def __init__(self, pg):
        self.pg, self.workers, self.intents = pg, [], []
        pg.context.on('request', self.req)
        cdp = C._cdp(pg)
        cdp.send('Network.enable')
        cdp.on('Network.requestWillBeSent', self.net)

    def req(self, r):
        if r.service_worker and '/%s/' % CASE in r.url:
            self.workers.append(dict(ms=ms(), file=r.url.rsplit('/', 1)[-1], range=r.headers.get('range', '')))

    def net(self, e):
        u = e.get('request', {}).get('url', '')
        if u.startswith('intent:'):
            tgt = u.split('intent:', 1)[1].split('#Intent', 1)[0]
            for k, h in (('W', H.W), ('B', H.B)):
                tgt = tgt.replace(h.replace('http:', ''), k)
            wt = e.get('wallTime')
            self.intents.append(dict(ms=int((wt - T0[0]) * 1000) if wt else ms(), target=tgt, type=e.get('type'),
                                     rid=e.get('requestId'), ini=(e.get('initiator') or {}).get('type')))

    def start(self, src='list.mp4'):
        pg = self.pg
        pg.goto('%s/%s/view?src=%s' % (H.W, CASE, src))
        pg.wait_for_function('v.currentTime > 1 && v.readyState >= 3', timeout=20000)
        pg.evaluate('v.muted = false')
        nap(1.2)
        if not any(r['role'] == 'page' and r['host'] == 'W' and r['cookie'] for r in H.LOG):
            return 'Seitenkontrolle ohne W-Sitzung'
        self.tap = ms()
        if not C.real_tap(pg):
            return 'Tipp nicht zugestellt'
        self.color = H.frame(pg)
        return ''

    def rows(self, since=0):
        for r in H.LOG:
            r.setdefault('ms', int((r['t'] - T0[0]) * 1000))
        return [r for r in H.LOG if r.get('ms', 0) >= since and r['role'] != 'page']


def targets(run):
    return sorted({i['target'] for i in run.intents})


def navs(run):
    return len({i['rid'] for i in run.intents})


def fmt(rows):
    return [(r['ms'], r['host'], r['path'], r['role'], 1 if r['cookie'] else 0, r['status']) + ((r['reply_ms'],) if r.get('reply_ms') else ())
            for r in rows]


def report(name, run, extra=None):
    d = dict(case=name, tap=getattr(run, 'tap', None), color=getattr(run, 'color', None), server=fmt(run.rows()),
             worker=run.workers, intents=run.intents)
    d.update(extra or {})
    OUT.append(d)
    print('MESS', json.dumps(d, ensure_ascii=False))
    return d


def anon_ok(rows, upto=None):
    rows = [r for r in rows if upto is None or r['ms'] < upto]
    ia = next((i for i, r in enumerate(rows) if not r['cookie']), None)
    return ia is not None and not any(r['cookie'] for r in rows[ia:])


def case_observe(run):
    """Start bis Schließen ohne App-Aktion: Wiedergabe, Vorschau, Leerlauf, Menü, Qualität-Menü, Schließen."""
    pg = run.pg
    nap(2.8)   # Vorschau wärmt nach 1,5 s
    nap(12)    # Leerlauf
    nid, pt = open_menu(pg)
    menu_seen = bool(pt)
    close_menu(pg)
    nap(1.0)
    close_t = ms()
    U.click(pg, 'Schließen')
    nap(4.0)
    d = report('observe', run, dict(menu=menu_seen, close=close_t, open_after=player_open(pg)))
    rows = run.rows()
    C.check('observe: Gastbild rot', run.color == 'rot', run.color)
    C.check('observe: ab erstem anonymen Kadri-Abruf kein Cookie (Start bis 4 s nach Schließen)', anon_ok(rows), d['server'])
    C.check('observe: kein Auflösungsabruf am Server (0 von %d)' % len(rows), not any(r['role'] == 'resolve' for r in rows), d['server'])
    C.check('observe: kein Worker-Abruf (%d)' % len(run.workers), not run.workers, run.workers)
    C.check('observe: keine App-Übergabe (%d)' % len(run.intents), not run.intents, run.intents)
    C.check('observe: App-Eintrag im Menü vorhanden (Messbarkeit)', menu_seen)


def case_app(run, mode='redir'):
    pg = run.pg
    MODE['resolve'] = mode
    nap(3.0)
    pre = run.rows()
    t = app_real(pg)
    if t is None:
        return C.invalid('app-%s: Menüeintrag' % mode, 'fehlt')
    nap(3.5)
    after = run.rows(t)
    d = report('app-' + mode, run, dict(click=t, open_after=player_open(pg)))
    res = [r for r in after if r['role'] == 'resolve']
    want_target = 'W/ab/end.mp4' if mode == 'redir' else 'W/ab/list.mp4'
    C.check('app-%s: vor der Aktion 0 Auflösungen, 0 Worker' % mode,
            not any(r['role'] == 'resolve' for r in pre) and not [w for w in run.workers if w['ms'] < t])
    hops = sum(r['status'] in (301, 302, 303, 307, 308) for r in res)
    C.check('app-%s: genau ein logischer Auftrag (Einzelanfragen Server %d = Worker %d, Weiterleitungen %d)' % (mode, len(res), len(run.workers), hops),
            len([r for r in res if r['path'] == 'list.mp4']) == 1 and len(res) == len([w for w in run.workers if w['ms'] >= t]) == 1 + hops, d['server'][-4:])
    C.check('app-%s: eine logische Übergabe (Navigationen %d: Weg 1 + höchstens Weg 2 nach 900 ms, gleiches Ziel)' % (mode, navs(run)),
            1 <= navs(run) <= 2 and len(targets(run)) == 1)
    C.check('app-%s: Auftrag nach der Aktion (%s ms nach Klick)' % (mode, res[0]['ms'] - t if res else '-'), bool(res) and res[0]['ms'] >= t)
    C.check('app-%s: Auftrag an W mit Sitzung (H1 eigene Site)' % mode, bool(res) and all(r['host'] == 'W' and r['cookie'] for r in res))
    tg = targets(run)
    C.check('app-%s: Übergabe genau an die aktuelle Zielauswahl %s (%s)' % (mode, want_target, tg), tg == [want_target], run.intents)
    C.check('app-%s: Player nach Übergabe geschlossen' % mode, not d['open_after'])


def case_direct(run):
    pg = run.pg
    nap(3.0)
    t = app_real(pg)
    if t is None:
        return C.invalid('direct: Menüeintrag', 'fehlt')
    nap(3.0)
    d = report('direct', run, dict(click=t, open_after=player_open(pg)))
    tg = targets(run)
    C.check('direct: Playlist-Adresse ohne Auflösung (0 Worker, 0 Auflösungen)', not run.workers and not any(r['role'] == 'resolve' for r in run.rows()))
    C.check('direct: Übergabe an W/ab/master.m3u8 (%s)' % tg, tg == ['W/ab/master.m3u8'], run.intents)


def case_synthetic(run):
    pg = run.pg
    MODE['resolve'] = 'plain'
    nap(3.0)
    t = app_synthetic(pg)
    if t is None:
        return C.invalid('synthetic: Menüeintrag', 'fehlt')
    nap(3.0)
    n_res = sum(r['role'] == 'resolve' for r in run.rows())
    C.check('synthetic: synthetischer Klick (isTrusted false) löst nichts aus (Worker %d, Auflösungen %d, Übergaben %d), Player offen'
            % (len(run.workers), n_res, len(run.intents)), not run.workers and not n_res and not run.intents and player_open(pg))
    close_menu(pg)
    nap(0.5)
    t2 = app_real(pg)
    nap(3.0)
    d = report('synthetic', run, dict(synthetic=t, real=t2, open_after=player_open(pg)))
    C.check('synthetic: Gegenprobe echter Klick im selben Player → ein Auftrag, eine Zielauswahl',
            t2 is not None and len(run.workers) == 1 and targets(run) == ['W/ab/list.mp4'], d['server'][-3:])


def case_foreign(run):
    pg = run.pg
    MODE['resolve'] = 'foreign'
    nap(3.0)
    t = app_real(pg)
    if t is None:
        return C.invalid('foreign: Menüeintrag', 'fehlt')
    nap(5.0)
    d = report('foreign', run, dict(click=t, open_after=player_open(pg)))
    after = run.rows(t)
    C.check('foreign: kein Abruf mit Sitzung an B', not any(r['host'] == 'B' and r['cookie'] for r in after), d['server'][-4:])
    C.check('foreign: kein zusätzlicher Seiten- oder anonymer Ersatzabruf der Auflösung (%d Auflösungen)' % sum(r['role'] == 'resolve' for r in after),
            [(r['host'], r['path']) for r in after if r['role'] == 'resolve'] in ([('W', 'list.mp4')], [('W', 'list.mp4'), ('B', 'end.mp4')]), d['server'][-4:])
    C.check('foreign: keine zweite Worker-Anfrage (%d)' % len(run.workers), len(run.workers) <= 2, run.workers)


def case_timeout(run):
    """Antwort bleibt über die 4-s-Frist der Auflösung hinaus aus, Player bleibt offen."""
    pg = run.pg
    MODE['resolve'] = 'hold'
    HOLD.clear()
    nap(3.0)
    t = app_real(pg)
    if t is None:
        return C.invalid('timeout: Menüeintrag', 'fehlt')
    nap(6.0)
    HOLD.set()
    nap(2.0)
    report('timeout', run, dict(click=t, open_after=player_open(pg)))


def held_click(run):
    MODE['resolve'] = 'hold'
    if not HOLDSTART:
        HOLD.clear()
    nap(3.0)
    return app_real(run.pg)


def case_reopen(run, other=False):
    pg = run.pg
    name = 'reopen-other' if other else 'reopen-same'
    t = held_click(run)
    if t is None:
        return C.invalid(name + ': Menüeintrag', 'fehlt')
    nap(0.4)
    tc = ms()
    U.click(pg, 'Schließen')
    if other:
        pg.evaluate('(async()=>{await pageFetch("/ab/list2.mp4"); await blobPlay("b");})()')
        nap(1.5)
    tr = ms()
    if not C.real_tap(pg, secs=6):
        HOLD.set()
        return C.invalid(name + ': Wiederöffnen', 'Tipp nicht zugestellt')
    col = H.frame(pg, 6)
    open_before = player_open(pg)
    tl = ms()
    HOLD.set()
    nap(5.0)
    open_after = player_open(pg)
    n_intent_old = len(run.intents)
    rows_new = [r for r in run.rows(tr) if r['role'] in ('probe', 'hls', 'resolve')]
    first = rows_new[0] if rows_new else None
    new_src = '%s/ab/%s' % (first['host'], first['path']) if first else ''
    # neue bewusste Aktion im neuen Player
    MODE['resolve'] = 'plain'
    t2 = app_real(pg) if open_after else None
    nap(3.0)
    d = report(name, run, dict(click=t, close=tc, reopen=tr, release=tl, color2=col, open_before_release=open_before,
                               open_after_release=open_after, new_src=new_src, click2=t2, open_end=player_open(pg)))
    res_old = [r for r in run.rows() if r['role'] == 'resolve' and r['ms'] < (t2 or 10 ** 9)]
    C.check('%s: alte Antwort nach Schließen und Wiederöffnen öffnet keine App (%d Übergaben)' % (name, n_intent_old), n_intent_old == 0, run.intents)
    C.check('%s: alte Antwort ersetzt/schließt den neuen Player nicht (offen vor %s / nach %s)' % (name, open_before, open_after), open_before and open_after)
    C.check('%s: kein weiterer Auftrag aus der alten Aktion (%d Auflösungen bis zur neuen Aktion)' % (name, len(res_old)), len(res_old) == 1)
    if t2 is None:
        return C.invalid(name + ': neue Aktion', 'Player nicht offen')
    new = [r for r in run.rows(t2) if r['role'] == 'resolve']
    tg = targets(run)
    need = new_src.endswith('.mp4')
    C.check('%s: neue bewusste Aktion → %s Auftrag für die neue Auswahl %s und genau diese Übergabe (%s, %d Navigationen)'
            % (name, 'genau ein' if need else 'kein (direkt verwendbar)', new_src, tg, navs(run)),
            bool(new_src) and len(new) == (1 if need else 0) and all('%s/ab/%s' % (r['host'], r['path']) == new_src for r in new)
            and tg == [new_src], d['server'][-3:])


def case_double(run):
    pg = run.pg
    t = held_click(run)
    if t is None:
        return C.invalid('double: Menüeintrag', 'fehlt')
    nap(0.5)
    t2 = app_real(pg)   # zweite Bedienung während der erste Auftrag läuft
    nap(0.7)
    tl = ms()
    HOLD.set()
    nap(3.0)
    d = report('double', run, dict(click=t, click2=t2, release=tl, open_after=player_open(pg)))
    res = [r for r in run.rows(t) if r['role'] == 'resolve']
    C.check('double: zweite Bedienung startet keinen zweiten Auftrag (Auflösungen %d, Worker %d, Menü verfügbar %s)'
            % (len(res), len(run.workers), t2 is not None), len(res) == 1 and len(run.workers) == 1)
    C.check('double: genau eine Zielauswahl übergeben (%s)' % targets(run),
            targets(run) == ['W/ab/list.mp4'])


def case_epoch(run):
    """Seite tauscht während des offenen Auftrags die Quelle ihres Videos (neue Medienepoche), Player bleibt offen."""
    pg = run.pg
    t = held_click(run)
    if t is None:
        return C.invalid('epoch: Menüeintrag', 'fehlt')
    nap(0.4)
    pg.evaluate('(async()=>{await pageFetch("/ab/list2.mp4"); await blobPlay("b");})()')
    nap(1.2)
    tl = ms()
    HOLD.set()
    nap(3.0)
    report('epoch', run, dict(click=t, release=tl, open_after=player_open(pg)))
    C.check('epoch: keine Übergabe einer anderen als der gewählten Adresse (%s)' % targets(run),
            set(i['target'] for i in run.intents) <= {'W/ab/list.mp4'})


def case_reclose(run):
    """Vorbestehender Sonderfall (Verlauf): Schließen mit ✕, sofort echter Tipp – bleibt der neue Player offen?"""
    pg = run.pg
    nap(2.0)
    tc = ms()
    U.click(pg, 'Schließen')
    if not C.real_tap(pg, secs=6):
        return C.invalid('reclose: Wiederöffnen', 'Tipp nicht zugestellt')
    tr = ms()
    nap(3.0)
    d = report('reclose', run, dict(close=tc, reopen=tr, gap=tr - tc, open_after=player_open(pg)))
    C.check('reclose: Schließen und sofortiges Wiederöffnen per echtem Tipp (%d ms) – neuer Player bleibt offen' % (tr - tc), d['open_after'])
    C.check('reclose: kein Auflösungsauftrag, keine Übergabe', not any(r['role'] == 'resolve' for r in run.rows()) and not run.intents)


CASES = [('reclose', 'list.mp4', case_reclose), ('observe', 'list.mp4', case_observe), ('app', 'list.mp4', lambda r: case_app(r, 'redir')),
         ('app-plain', 'list.mp4', lambda r: case_app(r, 'plain')), ('direct', 'master.m3u8', case_direct),
         ('synthetic', 'list.mp4', case_synthetic), ('foreign', 'list.mp4', case_foreign), ('timeout', 'list.mp4', case_timeout),
         ('reopen-same', 'list.mp4', lambda r: case_reopen(r)), ('reopen-other', 'list.mp4', lambda r: case_reopen(r, True)),
         ('double', 'list.mp4', case_double), ('epoch', 'list.mp4', case_epoch)]


def main():
    if {n for _, n in socket.if_nameindex()} != {'lo'} or not H.media():
        return C.invalid('Aufbau', 'Nur Loopback und lokale Testmedien erforderlich')
    server = H.http.server.ThreadingHTTPServer(('127.0.0.1', H.P), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with C.sync_playwright() as p:
            for name, src, fn in CASES:
                if ONLY and name not in ONLY:
                    continue
                H.LOG.clear()
                MODE['resolve'] = 'hold' if HOLDSTART else 'plain'
                if HOLDSTART:
                    HOLD.clear()
                else:
                    HOLD.set()
                PG[0] = None
                ctx, _, _ = C.launch(p, extra_args=['--host-resolver-rules=MAP * 127.0.0.1', '--no-proxy-server',
                                                    '--unsafely-treat-insecure-origin-as-secure=' + ','.join(H.BASE.values())])
                try:
                    ctx.add_cookies([dict(url=u, name='demo', value='1') for u in H.BASE.values()])
                    pg = ctx.pages[0]
                    T0[0] = time.time()
                    PG[0] = pg
                    run = Run(pg)
                    why = run.start(src)
                    if why:
                        C.invalid(name + ': Aufbau', why)
                        continue
                    fn(run)
                except Exception as e:   # Prüfstand
                    C.invalid(name + ': Ablauf', type(e).__name__ + ': ' + str(e)[:200])
                finally:
                    HOLD.set()
                    PG[0] = None
                    ctx.close()
    finally:
        server.shutdown()
        server.server_close()
        C.shutdown()


if __name__ == '__main__':
    main()
    C.done()
    raise SystemExit(C.exit_code())
