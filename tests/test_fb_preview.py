# Facebook gespiegelt: Vorschaubilder beim Spulen kommen aus der fertigen Datei DESSELBEN Videos (gleiche Video-Kennung wie die
# laufenden Stücke) – nur Inhaltsverzeichnis und einzelne Bilder, anonym, ohne natives Laden. Andere Länge oder unklar, was läuft:
# nichts aus einer Datei. Nachgebaute Seite wie in test_fbown.py.
src = open(__file__.replace('test_fb_preview', 'test_fbown')).read().split('with sync_playwright() as p:')[0]
exec(src)
P = '() => { const p = %s.querySelector(".vprev"); return [+(p.dataset.n || 0), p.className, +(p.dataset.t || -1)]; }' % R
hits = []
def cdn2(route):
    r = route.request; h = r.headers
    if '/m367/' in r.url: hits.append(dict(leaf=r.url.split('/')[-1].split('?')[0], range=h.get('range', ''), cookie=h.get('cookie', ''), auth=h.get('authorization', ''), typ=r.resource_type))
    cdn(route)
shut = lambda pg: (pg.evaluate('() => %s.querySelector("button[aria-label=Schließen]").click()' % R), time.sleep(0.8))
CORS = {'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'Content-Range, Accept-Ranges'}
with sync_playwright() as p:
    ctx, sw, udir = launch(p)
    ctx.add_cookies([dict(name='c_user', value='geheim', domain='.fbcdn.net', path='/', secure=True, sameSite='None'), dict(name='c_user', value='geheim', domain='.facebook.com', path='/', secure=True)])
    ctx.route('https://m.facebook.com/**', fb); ctx.route('https://scontent-ber1-1.xx.fbcdn.net/**', cdn2)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    Q['res'] = 144; state.update(clip=vp9(CLIP30), cors=CORS, order=PLAYING)
    s = run(pg); check('Reel als Datenstrom, fertige Datei unschärfer → gespiegelt', s['mirror'], s)
    end = time.time() + 12
    while time.time() < end and pg.evaluate(P)[0] < 8: pg.wait_for_timeout(200)
    n = pg.evaluate(P)[0]; check('Im Hintergrund sind Bilder über die ganze Länge gemerkt', n >= 8, n)
    pic = [x for x in hits if x['range'].startswith('bytes=')]; size = [int(x['range'][6:].split('-')[1]) - int(x['range'][6:].split('-')[0]) + 1 for x in pic if x['range'][6:].split('-')[1]]
    check('Nur die Datei des laufenden Videos', {x['leaf'] for x in hits} == {A + '.mp4'}, sorted({x['leaf'] for x in hits}))
    check('Immer anonym: keine Cookies, keine Anmeldung', not any(x['cookie'] or x['auth'] for x in hits), hits[:3])
    check('Kein natives Laden: nur begrenzte Teilbereiche', len(size) == len(hits) and max(size) <= 512 << 10 and all(x['typ'] in ('fetch', 'xhr', 'other') for x in hits), [len(hits), max(size), {x['typ'] for x in hits}])
    pg.evaluate('() => %s.querySelector(".vp").classList.add("ctl")' % R); time.sleep(0.2)
    x, y, w = pg.evaluate('() => { const r = %s.querySelector(".vbar").getBoundingClientRect(); return [r.left, r.top + r.height / 2, r.width]; }' % R)
    pg.mouse.move(x + 0.1 * w, y); pg.mouse.down(); res = []
    for f in (0.8, 0.45, 0.62):
        pg.mouse.move(x + f * w, y, steps=3); t0 = time.time(); ok = False
        while time.time() - t0 < 3 and not ok: pg.wait_for_timeout(20); q = pg.evaluate(P); ok = 'img' in q[1] and 'stale' not in q[1] and abs(q[2] - f * 30) < 2.5
        ms = int((time.time() - t0) * 1000); where = pg.evaluate(WHERE); res.append((f, ok, ms, round(q[2], 1), where))
    check('Beim Ziehen gleich das richtige Bild, und es zeigt wirklich diese Stelle', all(r[1] and r[2] < 700 and abs(r[4] - r[3]) <= 1.3 for r in res), res)
    pg.mouse.move(x + 0.5 * w, y - 200, steps=4); pg.mouse.up(); time.sleep(0.4)
    check('Das große Bild bleibt gespiegelt', pg.evaluate('() => !!%s.querySelector(".vv").srcObject' % R))
    shut(pg); k = len(hits); time.sleep(1.5); check('Nach dem Schließen kein Abruf mehr', len(hits) == k, len(hits) - k)

    # gleiche Kennung, aber andere Länge: nach dem Inhaltsverzeichnis ist Schluss
    state['clip'] = vp9(CLIP60); hits.clear(); s = run(pg); pg.wait_for_timeout(4000); m = len(hits)
    i = scrub_img(pg)
    check('Andere Länge → kein Bild aus der Datei', s['mirror'] and len(hits) == m and i[0] and abs(i[2][0] - i[2][1]) <= 1.3, [m, len(hits), i])
    shut(pg)
    # nur vorgeladene Nachbarn: keine Datei anfassen
    state.update(clip=vp9(CLIP30), order=PRELOAD_ONLY); hits.clear(); s = run(pg); pg.wait_for_timeout(3000); scrub_img(pg, False)
    check('Unklar, welches Video läuft → keine Datei für die Vorschau', s['mirror'] and not hits, [s, hits[:2]])
    ctx.close()
done()
