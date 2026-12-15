"""Prüferbefund zur Entwickler-N6 (test_h1n_redirect_boundary_ext.py sw_restart): stoppt
ServiceWorker.enable + ServiceWorker.stopAllWorkers in einer SEITEN-CDP-Sitzung den Erweiterungs-Worker tatsächlich?
Nachweis über eine Markierung im Worker-Global (fehlt sie danach, wurde neu gestartet) und die Worker-Ziele.
Bedingungen: (L) Leerlauf, (H) wie N6 – angemeldeter Abruf in gehaltener Kopfphase (Server-Gate, keine Sleeps für die
Synchronisation; die 3,5 s Wartezeit ist die der Entwickler-N6). Kontrolle: Target.closeTarget (swctl) stoppt nachweislich.
Lauf 1 dieser Datei hatte einen Kontrollfehler (Kontrolle nach bereits gestopptem Worker), siehe *-lauf1-*.txt.
  run_ns.sh python g10_stopall_e2e.py"""
import os, sys, time, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a2_common as C, a2_server as S
from swctl import SW
from playwright.sync_api import sync_playwright
S.start(os.environ['A2_CERTS'])
A = 'https://www.kadri-a.test:28443'
def one(p, rep, held):
    ctx, ud = C.launch(p, os.environ['A2_EXT'])
    lab = 'Lauf %d %s' % (rep, 'H (gehaltene Kopfphase)' if held else 'L (Leerlauf)')
    try:
        pg = C.open_page(ctx, A)
        if not pg: C.invalid(lab + ': Brücke nicht bereit'); return
        s = SW(ctx, pg); m = 'a2m%d%d' % (rep, held)
        if held:
            t = 'sa%d' % rep
            pg.evaluate(C.FIRE, {'id': 'h' + t, 'url': A + '/m?tag=' + t + '&hold=' + t, 'method': 'GET', 'kadriPurpose': 'subtitle', 'anonymous': False})
            if not S.gate(t)['arrived'].wait(15): C.invalid(lab + ': Kopfphase nicht erreicht'); return
        st = s.eval('self.__a2mark = %r; self.__a2mark' % m)
        if st != ('ok', m): C.invalid(lab + ': Markierung nicht gesetzt', st); return
        cdp = ctx.new_cdp_session(pg); cdp.send('ServiceWorker.enable'); cdp.send('ServiceWorker.stopAllWorkers')
        time.sleep(3.5)
        n_after = len(s.targets()); st2 = s.eval('self.__a2mark || null')
        stopped = n_after == 0 or st2 == ('ok', None)
        C.info(lab + ': nach stopAllWorkers (Worker-Ziele, Markierung)', [n_after, st2])
        C.info(lab + ': stopAllWorkers hat den Erweiterungs-Worker gestoppt', stopped)
        if held: S.gate(t)['go'].set()
        if not stopped:
            C.check(lab + ' Kontrolle: Target.closeTarget stoppt denselben Worker', s.stop(), '')
        return stopped
    finally:
        try: ctx.close()
        except Exception: pass
        shutil.rmtree(ud, ignore_errors=True)
res = {'L': [], 'H': []}
with sync_playwright() as p:
    for rep in (1, 2, 3):
        res['L'].append(one(p, rep, False)); res['H'].append(one(p, rep, True))
C.info('Zusammenfassung stopAllWorkers gestoppt je Bedingung', res)
sys.exit(C.summary())
