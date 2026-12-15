"""N-H1-2 Folgeprüfung: Lädt Chromium die vom Wächter als „sauber“ eingestuften Wegwerf-Fassungen aus g6_guard_edges.js
und führt die darin enthaltene Seitenbrücken-Markierung aus? Gemessen: typeof window.kadriTestXhr in der Seite (MAIN-Welt).
Nur Wegwerfkopien (g6tmp), eigener Server auf Loopback. Aufruf: run_ns.sh python g6b_load_e2e.py <g6tmp>"""
import os, sys, time, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a2_server as S, a2_common as C
from playwright.sync_api import sync_playwright
base = os.path.abspath(sys.argv[1])
S.start(os.environ['A2_CERTS'])
cases = [('g6-pos', False, 'Positivkontrolle unveränderte Produktfassung: keine Brücke'),
         ('g6-realdir', True, 'Kontrolle echtes Unterverzeichnis (Wächter: Befund): Brücke im Browser aktiv'),
         ('g6-mjs', True, 'x.mjs (Wächter: sauber): Brücke im Browser aktiv'),
         ('g6-symd', True, 'symlinktes Verzeichnis (Wächter: sauber): Brücke im Browser aktiv')]
with sync_playwright() as p:
    for d, want, label in cases:
        ext = os.path.join(base, d)
        try:
            ctx, ud = C.launch(p, ext)
        except Exception as e:
            C.invalid(label + ' – Start', str(e)[:200]); continue
        try:
            pg = ctx.new_page(); pg.goto('https://kadri-a.test:28443/page', timeout=10000); time.sleep(1.0)
            t = pg.evaluate('() => typeof window.kadriTestXhr')
            C.info(label + ' typeof kadriTestXhr', t)
            if want: C.check(label, t == 'function', t)
            else: C.check(label, t == 'undefined', t)
        except Exception as e:
            C.invalid(label, str(e)[:200])
        finally:
            ctx.close(); shutil.rmtree(ud, ignore_errors=True)
sys.exit(C.summary())
