"""Echter Player im mobilen Chromium-Profil. Alle Medien kommen vom lokalen Testserver."""
from common import B, R, check, done, launch, open_player, shutdown, sync_playwright


def focus():
    return pg.evaluate("""() => {
        const b = %s.activeElement;
        return b && (b.getAttribute('aria-label') || b.firstChild?.textContent);
    }""" % R)


def show_controls():
    # Nur die Ausgangslage herstellen, keine Menüfunktion aus dem Test auslösen.
    pg.evaluate('() => %s.querySelector(".vp").classList.add("ctl")' % R)


with sync_playwright() as p:
    ctx, sw, _ = launch(p)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    errors = []
    pg.on('pageerror', lambda e: errors.append(e.name))
    try:
        open_player(pg, B + 'direct.html')
        more = pg.locator('.vp button[aria-label="Mehr"]')
        menu = pg.locator('.vmenu.on')
        keys = pg.keyboard
        show_controls()
        more.press('Enter')
        menu.wait_for(timeout=3000)
        check('Enter auf Mehr setzt Fokus ins Menü', focus() == 'Link teilen')
        keys.press('ArrowDown')
        check('Pfeil ab fokussiert zweite Zeile', focus() == menu.locator('.vmi').nth(1).evaluate('b => (b.getAttribute("aria-label") || (b.querySelector("span > span") || b.firstChild).textContent)'))
        keys.press('Home')
        check('Pos1 erreicht erste Zeile', focus() == 'Link teilen')
        keys.press('End')
        check('Ende erreicht Einstellungen', focus() == 'Einstellungen')
        keys.press('Enter')
        menu.locator('.vmb').wait_for(timeout=3000)
        check('Untermenü erhält Fokus', focus() == 'Design')
        keys.press('ArrowDown')
        before = menu.locator('.vmi').nth(1).inner_text()
        keys.press('Enter')
        check('Aktualisierung hält Fokus auf umgeschalteter Zeile',
              focus() == 'Ambient' and menu.locator('.vmi').nth(1).inner_text() != before)
        keys.press('Enter')
        keys.press('Escape')
        check('Escape geht eine Ebene zurück', menu.count() == 1 and not menu.locator('.vmb').count())
        keys.press('Escape')
        check('Zweites Escape gibt Fokus an Mehr zurück', not menu.count() and focus() == 'Mehr')
        pg.locator('.vmi').first.focus()
        check('Verborgene Menüzeilen nehmen keinen Fokus an', focus() == 'Mehr')
        pg.wait_for_timeout(3500)
        check('Steuerung bleibt bei Tastaturfokus über die Ausblendfrist sichtbar',
              more.is_visible() and focus() == 'Mehr' and pg.locator('.vv').evaluate('v => !v.paused'))
        more.press('Enter')
        keys.press('Tab')
        check('Tab verlässt Menü ohne Fokusfalle', not menu.count() and focus() != 'Mehr')

        for w, h in [(320, 480), (480, 300)]:
            pg.set_viewport_size({'width': w, 'height': h})
            show_controls()
            more.tap(timeout=4000)
            menu.locator('.vmi').last.tap(timeout=4000)
            back = menu.locator('.vmb')
            back.wait_for(timeout=3000)
            pg.wait_for_timeout(300)
            check('Menüziele mindestens 48 Pixel bei %d × %d' % (w, h), menu.evaluate("""m =>
                [...m.querySelectorAll('button')].every(b => b.offsetWidth >= 48 && b.offsetHeight >= 48)"""))
            last = menu.locator('.vmi').last
            last.scroll_into_view_if_needed()
            check('Letzte Zeile und Zurück erreichbar bei %d × %d' % (w, h), menu.evaluate("""m => {
                const l = m.querySelector('.vmlist'), r = l.getBoundingClientRect();
                const b = l.lastElementChild.getBoundingClientRect(), a = m.querySelector('.vmb').getBoundingClientRect();
                return l.scrollHeight > l.clientHeight && l.scrollWidth <= l.clientWidth && b.bottom <= r.bottom + 1 &&
                    b.top >= r.top - 1 && b.bottom <= innerHeight && a.top >= 0 && a.bottom <= r.top + 1;
            }"""))
            back.tap(timeout=4000)
            check('Zurücktipp öffnet Hauptmenü bei %d × %d' % (w, h),
                  menu.count() == 1 and not menu.locator('.vmb').count())
            if w == 320:
                more.tap(timeout=4000)
        check('Player bleibt offen, keine Seitenfehler', pg.locator('.vv').count() == 1 and not errors)
    finally:
        ctx.close()
        shutdown()
done()
