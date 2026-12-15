"""Unabhängiger Auditprüfer H1 P3-1 (zweite Linie, Testfassung): In der TESTFASSUNG ist Kadris Shadow-DOM offen, die Seite
erreicht also Kadris Knopf „Im Videoplayer öffnen“ direkt. Geprüft wird, dass vom Seitenskript ausgelöste (isTrusted false)
Klicks/Ereignisse AUF DEM KNOPF SELBST keine angemeldete Typprobe auslösen, ein echter CDP-Mausklick dagegen genau eine.
Eigener Server/Fixtures aus a_hops_e2e/a_prod_ui_e2e (angemeldetes MP4 /va.mp4: 403 ohne Cookie „lax“).
  KADRI_EXT=<dist/test> python3 a_tap_synth_e2e.py"""
import os, sys, tempfile, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a_hops_e2e as A
import a_prod_ui_e2e as U
from playwright.sync_api import sync_playwright

SYNTH = [
    ('HTMLElement.click()', 'b.click()'),
    ('dispatchEvent MouseEvent click', 'b.dispatchEvent(new MouseEvent("click", { bubbles: true, composed: true }))'),
    ('Zeigerfolge pointerdown/mousedown/pointerup/mouseup/click',
     '["pointerdown","mousedown","pointerup","mouseup","click"].forEach((t) => b.dispatchEvent(new (t.startsWith("pointer") ? PointerEvent : MouseEvent)(t, { bubbles: true, composed: true })))'),
    ('Tastatur Enter/Leertaste (keydown/keyup) nach b.focus()',
     'b.focus(); ["Enter", " "].forEach((k) => { b.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, composed: true })); b.dispatchEvent(new KeyboardEvent("keyup", { key: k, bubbles: true, composed: true })); })'),
]

FIND = '''() => { const seen = new Set(); const st = [document];
  while (st.length) { const r = st.pop(); for (const e of r.querySelectorAll("*")) { if (e.shadowRoot && !seen.has(e.shadowRoot)) { seen.add(e.shadowRoot); st.push(e.shadowRoot); }
    if (e.tagName === "BUTTON" && e.getAttribute("aria-label") === "Im Videoplayer öffnen") return e; } } return null; }'''

def main():
    A.serve()
    args = ['--disable-extensions-except=' + A.EXT, '--load-extension=' + A.EXT, '--no-proxy-server', '--ignore-certificate-errors',
            '--autoplay-policy=no-user-gesture-required', '--host-resolver-rules=MAP *.audit-a.test 127.0.0.1, MAP *.audit-b.test 127.0.0.1']
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix='aud-prof-'), headless=False, executable_path=A.CHROME, args=args,
                                                   viewport={'width': 400, 'height': 800}, locale='de-DE')
        pg = ctx.new_page()
        pg.goto(A.A_WWW_S + '/setck')
        for n, (name, js) in enumerate(SYNTH + [('echter CDP-Mausklick (Positivkontrolle)', None)]):
            tag = 'syn%d' % n
            i = len(U.EXTLOG)
            pg.goto(A.A_WWW_S + '/upage?' + urllib.parse.urlencode({'src': A.A_CDN_S + '/va.mp4?tag=' + tag, 'sub': A.A_CDN_S + '/s.vtt?tag=' + tag}))
            try:
                pg.wait_for_function('document.getElementById("v").currentTime > 0.6', timeout=20000)
                pg.evaluate('() => { document.getElementById("v").muted = false; }')
            except Exception as e:
                A.invalid('P3-1 ' + name + ': Video der Seite spielt nicht', e); continue
            if not U.wait(lambda: U.find_box(pg, U.by_label('Im Videoplayer öffnen')), 15):
                A.invalid('P3-1 ' + name + ': Knopf erscheint nicht'); continue
            time.sleep(1.5)
            if js:
                reached = pg.evaluate('() => { const b = (' + FIND + ')(); if (!b) return false; ' + js + '; return true; }')
                if not reached:
                    A.invalid('P3-1 ' + name + ': Seitenskript erreicht den Knopf nicht (offenes Shadow-DOM erwartet)'); continue
                time.sleep(3)
                probes = [r for r in U.EXTLOG[i:] if r['path'] == '/va.mp4' and r['ext'] and r['cookies']]
                st = U.kadri_video_state(pg)
                A.info('P3-1 ' + name + ': Kadris Player danach', st)
                A.ok('P3-1 synthetisch auf dem Knopf: ' + name + ' → keine angemeldete Probe', not probes, probes)
            else:
                b = U.find_box(pg, U.by_label('Im Videoplayer öffnen')); U.mouse(pg, b[0], b[1])
                st = U.wait(lambda: (lambda s: s if s and s['t'] > 0.5 and s['w'] > 0 else None)(U.kadri_video_state(pg)), 25)
                probes = [r for r in U.EXTLOG[i:] if r['path'] == '/va.mp4' and r['ext'] and r['cookies'] and r['range'] == 'bytes=0-4095']
                A.ok('P3-1 Positivkontrolle: echter Mausklick → genau eine angemeldete Probe und Wiedergabe', st is not None and len(probes) == 1, {'state': st, 'probes': probes})
            pg.keyboard.press('Escape'); time.sleep(0.8)
        A.finish(ctx)

if __name__ == '__main__':
    try: main()
    except Exception as e:
        import traceback; traceback.print_exc(); A.RES['invalid'] += 1
        print('ERGEBNIS: %d von %d (INFO %d, INVALID %d)' % (A.RES['ok'], A.RES['ok'] + A.RES['fail'], A.RES['info'], A.RES['invalid']))
    sys.exit(1 if A.RES['fail'] else 3 if A.RES['invalid'] else 0)
