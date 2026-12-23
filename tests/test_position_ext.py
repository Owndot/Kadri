"""Closed product build. Only page media change, real taps, frame time and colour via CDP."""
import time

from android_readiness import local_test
import common as C
import h2c_ui as U


def wait_until(pg, predicate):
    until = time.monotonic() + 12
    while not pg.evaluate(predicate):
        if time.monotonic() >= until:
            raise TimeoutError(predicate)
        pg.wait_for_timeout(80)


def start(pg, key, target):
    pg.locator('#' + key).tap()
    wait_until(pg, 'v.readyState >= 3 && v.currentTime > .6')
    pg.evaluate('t => { v.currentTime=t }', target)
    wait_until(pg, '!v.seeking && v.readyState >= 2')
    pg.wait_for_timeout(450)


def observe(pg, label, colour, target):
    elapsed, m = U.wait_play(pg, time.time() + 12, near=target)
    if elapsed is None:
        return C.check(label + ' laufendes Bild am Ziel', False, [m.get('t'), m.get('src')])
    frame = U.frame_now(pg) or {}
    C.check(label + ' eigene Quelle', m['src'] == 'blob' and not m['obj'] and U.color(frame.get('rgb')) == colour,
            [m['src'], U.color(frame.get('rgb'))])
    C.check(label + ' Präsentationszeit', abs(frame.get('mt', -30) - target) < 2, [target, frame.get('mt')])


def run(pg, url):
    pg.goto(url)
    start(pg, 'a', 10)
    position = pg.evaluate('v.currentTime')
    if not C.real_tap(pg):
        return C.invalid('Start A fehlt')
    observe(pg, 'A fortgesetzt', 'rot', position)
    plan = U.seek_plan(pg, .60, 36)
    if not plan:
        return C.invalid('Positionsleiste fehlt')
    pg.mouse.click(plan['x'], plan['y'])
    pg.wait_for_timeout(350)
    observe(pg, 'Manueller Sprung', 'rot', plan['target'])
    # Real reload of the page element while Kadri still owns the old player.
    pg.evaluate("""() => { v.src='/b/source.mp4'; v.load(); }""")
    wait_until(pg, "v.currentSrc.endsWith('/b/source.mp4') && v.readyState >= 2")
    pg.wait_for_timeout(450)
    closed = not U.kadri(pg).get('vp')
    C.check('Alte Wiedergabe endet nach Wechsel im selben Seitenelement', closed)
    if not closed:
        U.click(pg, 'Schließen')
        pg.wait_for_timeout(450)
    C.check('B übernimmt weder 10 s noch den letzten manuellen Sprung', pg.evaluate('v.currentTime < 1'))
    C.check('Ton bei B vor Seiteneingriff zurück', pg.evaluate('!v.muted'))
    pg.evaluate('v.play()')
    wait_until(pg, 'v.currentTime > .7')
    pg.wait_for_timeout(450)
    position = pg.evaluate('v.currentTime')
    if not C.real_tap(pg):
        return C.invalid('Start B fehlt')
    observe(pg, 'B neu', 'blau', position)
    if not U.click(pg, 'Schließen'):
        return C.invalid('Schließen fehlt')
    pg.wait_for_timeout(700)
    C.check('Ton nach manuellem Schließen', pg.evaluate('!v.muted'))
    pg.evaluate("""() => { v.src='/a/source.mp4'; v.load(); v.src='/b/source.mp4'; v.load();
        v.src='/a/source.mp4'; return v.play(); }""")
    wait_until(pg, "v.currentSrc.endsWith('/a/source.mp4') && v.readyState>=3 && v.currentTime>.7")
    pg.evaluate('v.currentTime=5')
    wait_until(pg, '!v.seeking')
    pg.wait_for_timeout(450)
    position = pg.evaluate('v.currentTime')
    if not C.real_tap(pg):
        return C.invalid('Schneller Wechsel, Tipp fehlt')
    observe(pg, 'A nach A/B/A', 'rot', position)


with local_test() as address, C.sync_playwright() as pw:
    ctx, _, _ = C.launch(pw)
    try:
        run(ctx.pages[0], address)
    finally:
        ctx.close()
        C.shutdown()
C.done()
