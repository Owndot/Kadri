"""Regler für Lautstärke (rechts) und Helligkeit (links) beim Wischen: folgt dem Finger ohne Nachlauf, stört die Seite nicht,
die letzte Fingerstelle gilt – mit echtem Kanal-Helfer und echten Berührungen.
  HELPER_HOST_DIR=<Helper-Repository: tests/java/channel/build.sh OUT>"""
import math, time
from common import *
from common import _cdp
WATCH = '''() => { const r = %s, s = r.querySelector(".vside"), i = s.querySelector("i"); window.__w = { cls: 0, say: 0, other: 0, fill: 0,  seite: window.__w ? window.__w.seite : 0 };
  if (window.__mo) window.__mo.disconnect();
  window.__mo = new MutationObserver((l) => l.forEach((m) => { const w = window.__w; if (m.target === i) w.fill++; else if (m.target === s && m.attributeName === "class") w.cls++; else if (m.target === s && m.attributeName === "aria-label") w.say++; else if (m.type === "attributes") w.other++; }));
  window.__mo.observe(s, { attributes: true, subtree: true });
  if (!window.__pm) { window.__pm = true; window.__w.seite = 0; ["pointermove"].forEach((t) => document.addEventListener(t, () => window.__w.seite++)); } }''' % R
# sichtbarer Füllstand aus dem Bild (nicht aus dem gesetzten Wert) und Text
SHOW = '''() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(() => { const r = %s, s = r.querySelector(".vside"), a = s.querySelector("i").getBoundingClientRect(), b = s.getBoundingClientRect();
  ok({ fill: (b.bottom - a.top) / b.height, txt: s.querySelector("b").textContent, cls: s.className, lens: s.style.getPropertyValue("--lens"), say: s.getAttribute("aria-label") || "" }); })))''' % R
helper = ChannelHelper()
with sync_playwright() as p:
    ctx, sw, udir = launch(p)
    pg = ctx.pages[0]; errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    check('gekoppelt', pair_helper(ctx, sw.url.split('/')[2], helper) == 'Verbunden')
    open_player(pg, B + 'direct.html'); time.sleep(1.2)
    c = _cdp(pg)
    def touch(k, x=0, y=0): c.send('Input.dispatchTouchEvent', {'type': k, 'touchPoints': [] if k == 'touchEnd' else [{'x': x, 'y': y}]})
    for name, x, key in (('Lautstärke', 330, 'volStep'), ('Helligkeit', 80, 'bright')):
        if key == 'bright':   # beginnt am Gerät weit oben: erst nach unten, damit Weg nach oben da ist
            touch('touchStart', x, 300); touch('touchMove', x, 320)
            for y in (400, 460, 500): touch('touchMove', x, y); time.sleep(0.05)
            touch('touchEnd')
        time.sleep(1.2); pg.evaluate(WATCH)
        touch('touchStart', x, 640); touch('touchMove', x, 620); time.sleep(0.1)
        seen, d0 = [], helper.device()
        for i in range(24):
            touch('touchMove', x, 612 - i * 6)
            if i % 6 == 5: seen.append(pg.evaluate(SHOW))
        ok = all(abs(s['fill'] - float(s['txt'].rstrip('%')) / 100) < 0.012 for s in seen)
        check(name + ': Füllung steht ohne Nachlauf genau auf der angezeigten Zahl', ok and len({s['txt'] for s in seen}) == len(seen), seen)
        w = pg.evaluate('() => window.__w')
        check(name + ': je Bewegung nur die Füllung verschoben, Klasse und Vorlesetext nicht jedes Mal neu', w['fill'] >= 15 and w['cls'] <= 5 and w['say'] == 0 and w['other'] <= 2, w)
        check(name + ': die Seite bekommt die Wischbewegung nicht', w['seite'] == 0, w)
        check(name + ': Regler ohne Lupen-Effekt', all(not s['lens'] for s in seen), seen[-1])
        # letzte Bewegung und Loslassen unmittelbar hintereinander: die letzte Stelle gilt trotzdem
        touch('touchMove', x, 440); touch('touchEnd'); time.sleep(0.5); s = pg.evaluate(SHOW); d = helper.device()
        val = float(s['txt'].rstrip('%')) / 100
        want = d['volStep'] == math.ceil(val * 15 - 1e-6) or d['volStep'] == math.ceil((val + 0.005) * 15 - 1e-6) if key == 'volStep' else None
        if key == 'bright':
            lin = pg.evaluate('(g) => { const r = g <= .5 ? Math.pow(g / .5, 2) : Math.exp((g - .55991073) / .17883277) + .28466892; return Math.min(1, r / 12); }', val); want = abs(d['bright'] - lin) < 0.03
        check(name + ': nach dem Loslassen hat das Gerät genau den angezeigten Wert', want and s['fill'] > seen[-1]['fill'] - 0.001, [s, d])
        check(name + ': vorgelesen wird der Endwert', s['say'] == '%s %s %%' % (name, s['txt'].rstrip('%')), s)
        check(name + ': am Gerät kommen viele Zwischenwerte an', d['brights'] - d0['brights'] >= 8 if key == 'bright' else d['vols'] > d0['vols'], [d0, d])
        time.sleep(1.0); check(name + ': blendet danach aus', ' on' not in pg.evaluate(SHOW)['cls'])
        # am oberen Ende sofort umkehrbar
        touch('touchStart', x, 640); touch('touchMove', x, 620)
        for y in (500, 300, 200, 150, 170): touch('touchMove', x, y); time.sleep(0.03)
        s = pg.evaluate(SHOW); touch('touchEnd'); check(name + ': über 100 % hinausgewischt, Umkehr wirkt sofort', 0.9 < s['fill'] < 0.97, s)
    check('keine Seitenfehler', not errs, errs)
    ctx.close()
helper.stop(); shutdown(); done()
