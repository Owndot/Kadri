"""Device fixture preflight, without an installed extension or Android device."""
import http.client
import os
import time
from urllib.parse import urlsplit

import common as C
from android_readiness import addresses, local_test


def check_network(url):
    address = urlsplit(url).netloc

    def request(path, status, **headers):
        conn = http.client.HTTPConnection(address, timeout=5)
        try:
            conn.request('GET', path, headers=headers)
            response = conn.getresponse()
            body = response.read()
            return response.status == status and (status != 206 or len(body) == 2)
        finally:
            conn.close()

    C.check('Nur Testdateien und korrekter Host', request('/tests/common.py', 404)
            and request('/', 403, Host='foreign.test'))
    C.check('Bereiche und unveränderte Parameter', request('/file?check=demo&part=1&part=2', 206, Range='bytes=0-1')
            and request('/file?check=demo&part=2', 403) and request('/film.webm', 416, Range='bytes=9-3'))
    for bind, device in [('0.0.0.0', None), ('192.168.10.1', None), ('192.168.10.1', '203.0.113.1')]:
        try:
            addresses(bind, device)
        except ValueError:
            continue
        raise AssertionError('Unsichere Bindung')
    C.check('Testgerät explizit', addresses('192.168.10.1', '192.168.10.2') == {'192.168.10.1', '192.168.10.2'})


def exercise(browser, url, mobile):
    label = 'Touch-Emulation' if mobile else 'Desktop'
    ctx = browser.new_context(is_mobile=mobile, has_touch=mobile, viewport=dict(
        width=390 if mobile else 1200, height=844 if mobile else 900))
    pg = ctx.new_page()
    errors = []
    pg.on('pageerror', lambda e: errors.append(type(e).__name__))

    def click(key):
        button = pg.locator('#' + key)
        button.tap() if mobile else button.click()

    def reaches(condition, seconds=10):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if pg.evaluate(condition):
                return True
            pg.wait_for_timeout(100)
        return False

    try:
        pg.goto(url)
        C.check(label + ' ohne Überbreite', pg.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        for key in ('a', 'ha', 'hb', 'single', 'bundled', 'webm', 'file', 'login'):
            click(key)
            playing = reaches("""v.currentTime > .4 && !v.paused && v.readyState >= 2 &&
                              v.videoWidth > 0 && v.webkitAudioDecodedByteCount > 0""")
            C.check(label + ' Bild und Ton ' + key, playing and pg.evaluate(
                """key => document.getElementById(key).getAttribute('aria-pressed') === 'true' &&
                   (key === 'webm' ? v.currentSrc.endsWith('/film.webm') :
                    hls ? v.currentSrc.startsWith('blob:') :
                    v.currentSrc.endsWith(document.getElementById(key).dataset.src))""", key))
            if key == 'a':
                click('seek')
                C.check(label + ' Sprung', reaches('!v.seeking && v.currentTime >= 10 && v.currentTime < 12'))
                click('address')
                C.check(label + ' Nur Adresse', reaches(
                    "location.search === '?ansicht=2' && v.currentSrc.endsWith('/a/source.mp4') && v.currentTime>16 && !v.muted", 12))
                if mobile:
                    click('later')
                    pg.set_viewport_size(dict(width=844, height=390))
                    C.check(label + ' Wechsel beim Drehen', reaches(
                        "v.currentSrc.endsWith('/b/source.mp4') && v.currentTime > .2 && v.currentTime < 3 && !v.muted", 14))
                    pg.set_viewport_size(dict(width=390, height=844))
        C.check(label + ' HTML statt Datei bei Zielprüfung', pg.evaluate("""async () => {
          const r = await fetch('/expired.mp4', {headers:{Range:'bytes=0-1'}});
          return r.headers.get('Content-Type') === 'text/html' && (await r.text()).startsWith('<html>');
        }"""))
        C.check(label + ' keine Seitenfehler', not errors, errors)
    finally:
        ctx.close()


if __name__ == '__main__':
    with local_test() as address, C.sync_playwright() as pw:
        check_network(address)
        browser = pw.chromium.launch(executable_path=os.environ.get('KADRI_CHROMIUM'), headless=True,
                                     args=['--no-proxy-server'])
        try:
            for mobile in (False, True):
                exercise(browser, address, mobile)
        finally:
            browser.close()
            C.shutdown()
    C.done()
