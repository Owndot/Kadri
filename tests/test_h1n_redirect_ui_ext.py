"""H1-NOGO N-H1-1 über die ECHTE Oberfläche: Typprobe, player-resolve, Untertitel und „Hier speichern“, ausgelöst nur durch
echte Eingaben (CDP-Knopfmitte + Playwright-Maus, isTrusted). Die Quellen der Seite liegen auf derselben Site wie das
Dokument (Erstkontext https www.kadri-a.test) und leiten weiter – zu einer fremden Site B bzw. auf http derselben Site, für
die eine HTTP-Anmeldung im Browser hinterlegt ist (Kontrolle wie im Brückenprüfer). Gemessen beim Server je Schritt, nur
Kadris eigene Abrufe des Service Workers (Herkunft chrome-extension:// bzw. ohne Origin, kein Medienelement):
  - gesperrter Schritt: NULL Anfragen (Typprobe: kein Sitzungsersatz nach CORS-Fehler; übrige Sitzungszwecke: Sperrgrenze vor dem Senden)
  - Positivkontrolle derselben Site: Schritte mit Sitzung und Anmeldung
  - die synthetische Marke der gesperrten Antwort erscheint nirgends in Kadris Oberfläche; kein Download aus ihr
Die Wiedergabe der Seite selbst (ihr <video>, Tab-Anfragen) ist Browserverhalten und wird nur gezählt, nicht bewertet.
Emulierte Eingabe: Desktop-Chromium mit mobiler Emulation (has_touch), echte Mausereignisse; physische Geräte: Gate 2.

  KADRI_EXT=<dist/test> python3 tests/test_h1n_redirect_ui_ext.py   (im isolierten Netz: nur Loopback)"""
import json, os, time, urllib.parse

import h1n_hop_servers as S
import test_h1n_redirect_boundary_ext as N
from common import R, _cdp, _find, check, done, exit_code, invalid, launch, real_tap, shutdown, sync_playwright

AW, AH, AHP, BH = N.AW, N.AH, N.AHP, N.BH


def kadri(entries):
    """Nur Kadris Hintergrund-Abrufe (kein Medienelement, keine Seite)."""
    return [e for e in entries if e['org'] != 'page' and e['dest'] not in ('video', 'audio', 'document', 'iframe', 'track')]


def box(pg, pred):
    cdp = _cdp(pg)
    root = cdp.send('DOM.getDocument', {'depth': -1, 'pierce': True})['root']
    lv = cdp.send('Page.getLayoutMetrics')['cssLayoutViewport']
    for n in _find(root, pred, []):
        try:
            q = cdp.send('DOM.getBoxModel', {'nodeId': n['nodeId']})['model']['border']
        except Exception:
            continue
        x, y = sum(q[0::2]) / 4, sum(q[1::2]) / 4
        if 0 < x < lv['clientWidth'] and 0 < y < lv['clientHeight']:
            return (x, y)
    return None


def attrs(n):
    a = n.get('attributes') or []
    return dict(zip(a[0::2], a[1::2]))


def label_prefix(p):
    return lambda n: n.get('nodeName') == 'BUTTON' and (attrs(n).get('aria-label') or '').startswith(p)


def menu_item(text):
    def pred(n):
        if n.get('nodeName') != 'BUTTON' or 'vmi' not in (attrs(n).get('class') or '').split():
            return False
        def words(x): return [c.get('nodeValue') for c in x.get('children') or [] if c.get('nodeName') == '#text'] + [w for c in x.get('children') or [] for w in words(c)]
        return attrs(n).get('aria-label') == text or words(n)[:1] == [text]
    return pred


def tap(pg, pred, secs=8):
    t0 = time.time()
    while time.time() - t0 < secs:
        b = box(pg, pred)
        if b:
            time.sleep(0.3)
            b2 = box(pg, pred)   # stabile Lage abwarten
            if b2 and abs(b2[0] - b[0]) < 2 and abs(b2[1] - b[1]) < 2:
                pg.mouse.click(b2[0], b2[1])
                return True
        time.sleep(0.25)
    return False


def show_controls(pg):
    v = box(pg, lambda n: n.get('nodeName') == 'VIDEO' and 'vv' in (attrs(n).get('class') or '').split())
    if v:
        pg.mouse.click(v[0], v[1])
        time.sleep(0.6)
    return bool(v)


def ui_text(pg):
    try:
        return pg.evaluate('''() => { const r = %s; const v = r.querySelector(".vv"); let cues = "";
          if (v) for (const t of v.textTracks) for (const c of Array.from(t.cues || [])) cues += c.text + "\\n";
          return (r.innerHTML || "") + "\\n" + cues; }''' % R)
    except Exception:
        return ''


def open_page(pg, label, url):
    pg.goto(url)
    try:
        pg.wait_for_function('document.getElementById("v").currentTime > 0.6', timeout=20000)
        pg.evaluate('() => { document.getElementById("v").muted = false; }')
    except Exception as e:
        invalid('U %s: Video der Seite spielt nicht (Voraussetzung)' % label, str(e)[:120]); return False
    time.sleep(1.0)
    if not real_tap(pg):
        invalid('U %s: Kadris Knopf „Im Videoplayer öffnen“ nicht erreicht' % label, ''); return False
    return True


def steps(entries):
    return [(e['org'], e['dest'], e['range'], e['cookies'], e['auth'], e['status']) for e in entries]


def probe_stage(ctx, pg, label, dest):
    """Fremde Origin ohne CORS: eine anonyme Probe der Seite, dann höchstens eine anonyme Probe im Hintergrund (media-range).
    Verlangt das Ziel den Referer (401/403), fragt der Hintergrund es genau einmal direkt. Nie Cookies oder Anmeldung."""
    tv, tv2 = N.tag('up'), N.tag('up')
    v = AH + '/r.mp4?' + urllib.parse.urlencode({'code': '302', 'tag': tv, 'nocors': '1', 'to': dest + '/b/x.mp4?nocors=1&tag=' + tv2})
    if not open_page(pg, label + ' Typprobe', N.page(AW, v=v)):
        return
    time.sleep(4)
    v1, v2 = kadri(S.by_tag(tv)), kadri(S.by_tag(tv2))
    probe1 = [e for e in S.by_tag(tv) if e['dest'] == 'empty' and e['range'] == 'bytes=0-4095']
    N.report('U %s: Typprobe (alle Anfragen je Schritt)' % label, step1=steps(S.by_tag(tv)), step2=steps(S.by_tag(tv2)))
    check('U %s: genau eine anonyme Probe der Seite an A' % label, len([e for e in probe1 if e['org'] == 'page']) == 1 and
          probe1[0]['org'] == 'page' and not probe1[0]['cookies'] and not probe1[0]['auth'] and
          probe1[0]['status'] == 302, steps(probe1))
    check('U %s: Hintergrund höchstens eine Probe an A und zwei am Ziel, je 64 KiB (erster Bereich des Lesers), ohne Cookies und Anmeldung' % label,
          len(v1) <= 1 and len(v2) <= 2 and all(e['range'] == 'bytes=0-65535' and not e['cookies'] and not e['auth'] for e in v1 + v2)
          and not any(e['org'] == 'page' and e['dest'] == 'empty' for e in S.by_tag(tv2)), steps(v1 + v2))
    pg.keyboard.press('Escape')


def player_stage(ctx, pg, label, mdest, sdest, mblocked, sblocked, cookies=N.ALL_HTTPS):
    """Lesbare Quelle (CORS) → Kadris Player startet: player-resolve (Range 0-1), Untertitel, „Hier speichern“."""
    tv, tv2, ts, ts2 = N.tag('uv'), N.tag('uv'), N.tag('us'), N.tag('us')
    # expose=1: Teilbereichsangaben lesbar – seit H2-C spielt Kadri eine fremde MP4 nur mit lesbarem Content-Range
    # kontrolliert ab; ohne diese Freigabe lehnt der Player ab und dieser Aufrufpfad bliebe unerreichbar.
    v = AH + '/r.mp4?' + urllib.parse.urlencode({'code': '302', 'tag': tv, 'expose': '1', 'to': mdest + '/m/x.mp4?expose=1&tag=' + tv2})
    sub = AH + '/r.vtt?' + urllib.parse.urlencode({'code': '302', 'tag': ts, 'to': sdest + '/b/x.vtt?tag=' + ts2})
    downloads = []
    pg.on('download', lambda d: downloads.append(d))
    if not open_page(pg, label, N.page(AW, v=v, sub=sub)):
        return
    try:
        pg.wait_for_function('() => { const v = %s.querySelector(".vv"); return v && v.currentTime > 0.3; }' % R, timeout=25000)
        playing = True
    except Exception:
        playing = False
    time.sleep(1.0)
    v1, v2 = kadri(S.by_tag(tv)), kadri(S.by_tag(tv2))
    resolve1 = [e for e in v1 if e['range'] == 'bytes=0-1']
    N.report('U %s: Öffnen (alle Anfragen je Schritt)' % label, playing=playing, step1=steps(S.by_tag(tv)), step2=steps(S.by_tag(tv2)))
    check('U %s: kein automatischer player-resolve' % label,
          not resolve1 and not any(e['range'] == 'bytes=0-1' for e in v2), steps(v1))
    if not playing:
        invalid('U %s: Kadris Player spielt nicht – Untertitel/Speichern nicht prüfbar' % label, ''); return
    # Untertitel über die echte Oberfläche
    show_controls(pg)
    if not tap(pg, label_prefix('Untertitel')):
        invalid('U %s: Knopf „Untertitel“ nicht erreicht' % label, '')
    else:
        t0 = time.time()
        while time.time() - t0 < 12 and not kadri(S.by_tag(ts)):
            time.sleep(0.3)
        time.sleep(1.5)
        s1, s2 = kadri(S.by_tag(ts)), kadri(S.by_tag(ts2))
        N.report('U %s: Untertitel (alle Anfragen je Schritt)' % label, step1=steps(S.by_tag(ts)), step2=steps(S.by_tag(ts2)))
        if not s1:
            invalid('U %s: Untertitelsuche lud die Datei nicht (Aufrufpfad nicht erreicht)' % label, '')
        else:
            check('U %s: Untertitel – erster Schritt mit Sitzung' % label, all(e['cookies'] == cookies for e in s1), steps(s1))
            txt = ui_text(pg)
            if sblocked:
                check('U %s: Untertitel – gesperrtes Ziel NULL Anfragen' % label, not s2, steps(s2))
                check('U %s: Untertitel – Marke der gesperrten Antwort nicht in Kadris Oberfläche/Spuren' % label, S.MARK not in txt, '')
            else:
                check('U %s: Untertitel – Ziel derselben Site mit Sitzung und Anmeldung (Positivkontrolle)' % label,
                      s2 and all(e['cookies'] == cookies and e['auth'] for e in s2), steps(s2))
        pg.keyboard.press('Escape')
        time.sleep(0.5)
    # „Mit deiner Anmeldung speichern“ (Zweck browser-download, unter „Mehr“)
    n1 = len([e for e in kadri(S.by_tag(tv)) if not e['range']])
    show_controls(pg)
    if not tap(pg, label_prefix('Herunterladen')):
        invalid('U %s: Knopf „Herunterladen“ nicht erreicht' % label, ''); return
    time.sleep(0.5)
    tap(pg, menu_item('Mehr'))
    time.sleep(0.4)
    if not tap(pg, menu_item('Mit deiner Anmeldung speichern')):
        invalid('U %s: Eintrag „Mit deiner Anmeldung speichern“ nicht erreicht' % label, ''); return
    time.sleep(4)
    d1 = [e for e in kadri(S.by_tag(tv)) if not e['range']][n1:]
    d2 = [e for e in kadri(S.by_tag(tv2)) if not e['range']]
    N.report('U %s: Hier speichern (Kadri-Abrufe je Schritt)' % label, step1=steps(d1), step2=steps(d2), downloads=len(downloads))
    if not d1:
        invalid('U %s: „Hier speichern“ – Abruf nicht erreicht' % label, '')
    else:
        check('U %s: Hier speichern – erster Schritt mit Sitzung' % label, all(e['cookies'] == cookies for e in d1), steps(d1))
        if mblocked:
            check('U %s: Hier speichern – gesperrtes Ziel NULL Anfragen, kein Download' % label, not d2 and not downloads, (steps(d2), len(downloads)))
        else:
            check('U %s: Hier speichern – Ziel derselben Site mit Sitzung (Positivkontrolle)' % label, d2 and all(e['cookies'] == cookies for e in d2), steps(d2))
    # Die App-Aktion schließt den Player. Daher erst nach den übrigen Kontrollen auslösen.
    if pg.evaluate('() => !!%s.querySelector(".vmenu.on")' % R):
        pg.keyboard.press('Escape')
    if not tap(pg, label_prefix('Mehr'), 1):
        show_controls(pg)
        if not tap(pg, label_prefix('Mehr')):
            invalid('U %s: Mehr nicht erreicht' % label, ''); return
    before = [e for tag in (tv, tv2) for e in kadri(S.by_tag(tag)) if e['range'] == 'bytes=0-1']
    check('U %s: kein player-resolve durch andere Bedienung oder Menüaufbau' % label, not before, steps(before))
    if not tap(pg, menu_item('In App öffnen')):
        invalid('U %s: App-Aktion nicht erreicht' % label, ''); return
    time.sleep(4)
    v1, v2 = kadri(S.by_tag(tv)), kadri(S.by_tag(tv2))
    resolve1 = [e for e in v1 if e['range'] == 'bytes=0-1']
    if not resolve1:
        invalid('U %s: player-resolve nicht ausgelöst (Voraussetzung)' % label, steps(v1))
    else:
        check('U %s: player-resolve – erster Schritt mit Sitzung' % label, len(resolve1) == 1 and all(e['cookies'] == cookies for e in resolve1), steps(resolve1))
        r2 = [e for e in v2 if e['range'] == 'bytes=0-1']
        if mblocked:
            check('U %s: player-resolve – gesperrtes Ziel NULL Anfragen' % label, not r2, steps(r2))
        else:
            check('U %s: player-resolve – Ziel derselben Site mit Sitzung (Positivkontrolle)' % label, r2 and all(e['cookies'] == cookies for e in r2), steps(r2))


def main():
    S.start()
    try:
        with sync_playwright() as p:
            ctx, sw, _ = launch(p, extra_args=N.ARGS)
            try:
                N.cookies(ctx)
                N.seed(ctx)
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                fresh = lambda pg: (lambda old, new: (old.close(), new)[1])(pg, ctx.new_page())   # erst öffnen, dann schließen: ohne offenes Fenster verwirft Chromium Sitzungs-Cookies
                # Typprobe: zu B (gesperrt) und zu derselben Site (ebenfalls kein Folgeschritt)
                for label, dest in [('U1 Typprobe A → B', BH), ('U3 Typprobe A → www.A', AW)]:
                    if N.need(label, dest):
                        pg = fresh(pg); probe_stage(ctx, pg, label, dest)
                # Player: Medium A → B bzw. dieselbe Site; Untertitel A → B, https A → http A (Anmeldung hinterlegt), A → www.A
                # (Ein https-Dokument kann ein http-Medium nicht selbst abspielen – gemischte Inhalte –, darum bleibt das Medium bei U2 https.)
                for label, md, sd, mb, sb in [('U1 A → fremde Site B', BH, BH, True, True),
                                              ('U2 Untertitel https A → http A', AH, AHP, False, True),
                                              ('U3 Positivkontrolle A → www.A', AW, AW, False, False)]:
                    if N.need(label, sd):
                        pg = fresh(pg); player_stage(ctx, pg, label, md, sd, mb, sb)
                # H2: Die Medienabruf-Eingrenzung (900001–999999) lebt so lange wie Kadris Player – zuerst die letzte Seite
                # schließen; danach gilt weiterhin: nur Grundstellung (also auch keine Eingrenzungsregel mehr)
                pg = fresh(pg); time.sleep(1.5)
                N.final_rules(sw, 'U')
            finally:
                ctx.close()
    finally:
        S.stop()
    done()


if __name__ == '__main__':
    main()
    shutdown()
    raise SystemExit(exit_code())
