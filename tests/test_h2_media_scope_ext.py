"""H2 P2-1 – Medienabruf-Eingrenzung jedes nativen Starts, End-zu-Ende in der echten Erweiterung.

Ungepackter Test-Bau (KADRI_EXT), echter Service Worker, echte Server (tests/auth_probe_servers.py: http 8791) mit
Hostabbildung *.kadri-a.test → 127.0.0.1, --no-proxy-server. Chromium spielt HLS nativ (canPlayType wird gemessen).
Serverseitig je Anfrage: Herkunftsklasse (ext = Typprobe der Erweiterung, page = Seite/Inhaltsskript mit Origin, none =
nativer Elementabruf), Range, Status. Gezählt wird, was das Element tatsächlich abruft – nicht, was Kadri glaubt.

T1  angemeldeter Beleg, danach liefert dieselbe Adresse dem Element einen HLS-Master (P2-1): 0 native Variantenabrufe
T2  dasselbe mit unangemeldetem (eigenem) Beleg: 0 native Variantenabrufe
P1  Positivkontrolle MP4 (eigener Beleg): dekodiert, Eingrenzungsregeln stehen (Sperre + genau diese Adresse), fetch der
    Seite unberührt, Vorschau lädt dieselbe Adresse; nach dem Schließen keine Regeln mehr
P2  Positivkontrolle angemeldete MP4: dekodiert; die Vorschau erbt den verbrauchten Einmalbeleg nicht (P3-4)
S1  andere Medien der Seite im selben Tab während der Eingrenzung: 0 Abrufe (bewusster Funktionsverlust), danach wieder
S2  Lebenszeichen: nach 40 s Wiedergabe stehen die Regeln noch, die Wiedergabe läuft
R0  sofortiges Wiederöffnen einer angemeldeten Adresse: kein weiterer angemeldeter Abruf
R1  Wiederöffnen nach 31 s (nach bestätigter Datei): genau ein neuer angemeldeter Abruf, dekodiert
M1  Datenmenge bei ignorierter Range (angemeldete und eigene Probe): gemessen, abgebrochen
D1  Weiterleitung A → B: genau eine Freigabe (B), das Element lädt B direkt, dekodiert (H2-Korrektur)
D2  die Endadresse leitet den nativen Abruf weiter: gesperrt;  D2a Startadresse leitet um: A nativ nie abgerufen
D3  zweistufig A → B → C: Element lädt C direkt, dekodiert;  D3b Endadresse leitet weiter: gesperrt
S3  Neustart des Service Workers während der Wiedergabe: Eingrenzung übernommen (Regeln bestehen, neuer Port ersetzt sie in
    einem Schritt), Wiedergabe läuft weiter, andere Medien weiter gesperrt; nach dem Schließen keine Regeln
S4  Erweiterung während der Wiedergabe neu geladen (kein neuer Port möglich): natives Laden endet (fail closed)
W1  Dokument von einem Service Worker der Seite kontrolliert: kein nativer Start (Gegenkontrolle: gleiche Seite ohne SW)
Gegenprobe: Mit dem Stand 9f0502f ergeben T1/T2 native Variantenabrufe > 0 (siehe Bericht H2-H3)."""
import json, os, time, urllib.parse

import auth_probe_servers as S
from common import R, check, done, exit_code, guarded, invalid, launch, results, shutdown, sync_playwright, real_tap

A = 'http://www.kadri-a.test:8791/'
CA = 'http://cdn.kadri-a.test:8791/'
OPEN = "button[aria-label='Im Videoplayer öffnen']"
SCOPE = (900001, 999999)
# Teilauswahl für Mutationsläufe (H2_ONLY=T1,P1,…); ohne Angabe alle Fälle
ONLY = set(x for x in os.environ.get('H2_ONLY', '').split(',') if x)


MEMO = {}


def want(case):
    return not ONLY or case in ONLY


def q(sel, root=R):
    return '%s.querySelector("%s")' % (root, sel.replace('"', '\\"'))


def page_for(src, base=A, path='page'):
    return base + path + '?src=' + urllib.parse.quote(src, safe='')


def report(label, **kv):
    print('MEAS %s: %s' % (label, json.dumps(kv, ensure_ascii=False, sort_keys=True)), flush=True)


def open_page(pg, url):
    pg.goto(url)
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.evaluate('() => { document.getElementById("v").muted = false; }')
    pg.wait_for_function('() => !!%s' % q(OPEN), timeout=15000)


def tap(pg):
    if not real_tap(pg):
        raise RuntimeError('echter Tipp erreicht Kadris Knopf nicht')


def own_src(pg):
    return pg.evaluate('() => { const v = %s; return v ? (v.getAttribute("src") || "") : ""; }' % q('.vv'))


def prev_src(pg):
    return pg.evaluate('() => { const v = %s; return v ? (v.getAttribute("src") || "") : ""; }' % q('.vpv'))


def decoded(pg, secs=15):
    try:
        pg.wait_for_function('() => { const v = %s; return !!v && v.videoWidth > 0 && v.currentTime > 0.3; }' % q('.vv'), timeout=secs * 1000)
        return True
    except Exception:
        return False


def playing_on(pg, secs=2.0):
    t0 = pg.evaluate('() => { const v = %s; return v ? v.currentTime : -1; }' % q('.vv'))
    time.sleep(secs)
    t1 = pg.evaluate('() => { const v = %s; return v ? v.currentTime : -1; }' % q('.vv'))
    return t0 >= 0 and t1 > t0 + 0.5


def close(pg):
    pg.evaluate('() => { const b = %s; if (b) b.click(); }' % q('.vp button[aria-label=Schließen]'))
    time.sleep(0.8)


def native(i, path):
    return [e for e in S.LOG[i:] if e['path'] == path and e['origin'] == 'none' and not e['helper'] and e['range'] != 'bytes=0-1']


_OPT = {}


def scope_rules(ctx, sw):
    # über eine Erweiterungsseite (nicht über den Service Worker – der kann gerade gestoppt sein und soll dadurch nicht geweckt werden)
    pg = _OPT.get(id(ctx))
    if pg is None or pg.is_closed():
        pg = ctx.new_page()
        pg.goto('chrome-extension://%s/options.html' % sw.url.split('/')[2])
        _OPT[id(ctx)] = pg
    rules = pg.evaluate('() => chrome.declarativeNetRequest.getSessionRules()')
    return [r for r in rules if SCOPE[0] <= r['id'] <= SCOPE[1]], sw


def stop_worker(ctx, pg, sw):
    cdp = ctx.new_cdp_session(pg)
    versions = []
    cdp.on('ServiceWorker.workerVersionUpdated', lambda e: versions.extend(e.get('versions', [])))
    cdp.send('ServiceWorker.enable')
    for _ in range(100):
        if any(v.get('scriptURL') == sw.url and v.get('status') == 'activated' for v in versions):
            break
        pg.wait_for_timeout(50)
    c = [v for v in versions if v.get('scriptURL') == sw.url and v.get('status') == 'activated']
    if not c:
        return False
    cdp.send('ServiceWorker.stopWorker', {'versionId': c[-1]['versionId']})
    for _ in range(100):
        if any(v.get('scriptURL') == sw.url and v.get('runningStatus') == 'stopped' for v in versions):
            return True
        pg.wait_for_timeout(50)
    return False


def toctou(pg, label, src, var_path, master_path):
    open_page(pg, page_for(src))
    i = len(S.LOG)
    tap(pg)
    time.sleep(7)
    own = own_src(pg)
    close(pg)
    time.sleep(1)
    nm, nv = native(i, master_path), native(i, var_path)
    probes = S.cls([e for e in S.LOG[i:] if e['path'] == master_path and e['origin'] in ('ext', 'page')])
    report(label, ownSrcSet=bool(own), nativeMaster=len(nm), nativeVariant=len(nv), probes=probes)
    return nm, nv, probes


def run(ctx, sw):
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    ctx.add_cookies([{'name': 'lax', 'value': '1', 'domain': '.kadri-a.test', 'path': '/'}])
    pg.goto(A + 'page?src=')
    hls = pg.evaluate('() => document.createElement("video").canPlayType("application/vnd.apple.mpegurl")')
    report('Browser', nativeHls=hls)
    if not hls:
        invalid('Dieser Browser spielt HLS nicht nativ – die Eingrenzung wird nicht benötigt, P2-1 hier nicht prüfbar', hls)
        return

    # ---------- T1 angemeldeter Beleg → Element erhält HLS-Master ----------
    if want('T1'):
      nm, nv, probes = toctou(pg, 'T1', CA + 'tt/t1.mp4', '/v2/t1.m3u8', '/tt/t1.mp4')
      reached = any(p['origin'] == 'ext' and p['status'] == 206 for p in probes)
      if not reached or not nm:
          invalid('T1: Fall nicht erreicht (angemeldete Probe 206 und nativer Startversuch nötig)', dict(probes=probes, nativeMaster=len(nm)))
      else:
          check('T1 (P2-1): angemeldeter Dateibeleg, Element erhält HLS-Master – 0 native Variantenabrufe', not nv,
                dict(nativeMaster=len(nm), nativeVariant=len(nv)))

    # ---------- T2 unangemeldeter (eigener) Beleg → Element erhält HLS-Master ----------
    if want('T2'):
      nm, nv, probes = toctou(pg, 'T2', CA + 'tta/t2.mp4', '/v2/t2.m3u8', '/tta/t2.mp4')
      reached = any(p['origin'] == 'page' and p['status'] == 206 for p in probes)
      if not reached or not nm:
          invalid('T2: Fall nicht erreicht (eigene Probe 206 und nativer Startversuch nötig)', dict(probes=probes, nativeMaster=len(nm)))
      else:
          check('T2: eigener Dateibeleg, Element erhält HLS-Master – 0 native Variantenabrufe', not nv, dict(nativeMaster=len(nm), nativeVariant=len(nv)))

    # ---------- P1 Positivkontrolle (eigener Beleg) + S1 Seitenmedien + S2 Lebenszeichen ----------
    if want('P1'):
      src = CA + 'videos/p1.mp4'
      open_page(pg, page_for(src))
      i = len(S.LOG)
      tap(pg)
      ok = decoded(pg, 20)
      time.sleep(2.5)   # Vorwärmen der Vorschau (src/230 prevWarm, 1,5 s nach loadedmetadata)
      rules, sw = scope_rules(ctx, sw)
      tab_ids = sorted({t for r in rules for t in r['condition'].get('tabIds', [])})
      blocks = [r for r in rules if r['action']['type'] == 'block']
      allows = [r for r in rules if r['action']['type'] == 'allow']
      exact = bool(allows) and all(r['condition'].get('regexFilter') == '^' + src.replace('.', '\\.').replace('?', '\\?') + '$' for r in allows)
      media_only = all(r['condition'].get('resourceTypes') == ['media'] for r in rules)
      pv = prev_src(pg)
      pre1 = [e for e in S.LOG[i:] if e['path'] == '/videos/p1.mp4' and e['range'] == 'bytes=0-1']
      pfetch = pg.evaluate('(u) => fetch(u, { headers: { Range: "bytes=0-99" } }).then((r) => r.status, () => 0)', CA + 'videos/pagefetch.mp4')
      report('P1', decoded=ok, rules=len(rules), tabIds=tab_ids, block=len(blocks), allow=len(allows), exact=exact, mediaOnly=media_only, previewSrcSame=(pv == src), pageFetch=pfetch)
      check('P1: Positivkontrolle MP4 – dekodiert; Regeln: 1 Sperre + 1 Freigabe genau dieser Adresse, nur Medienabrufe, nur dieser Tab',
            ok and len(blocks) == 1 and len(allows) == 1 and exact and media_only and len(tab_ids) == 1, dict(decoded=ok, rules=rules))
      check('P1: fetch der Seite bleibt unberührt (206); Vorschau lädt dieselbe Adresse unter der Eingrenzung', pfetch == 206 and pv == src,
            dict(pageFetch=pfetch, previewSrc=pv))
      report('P1 Vorababruf (player-resolve, 2 Bytes)', n=len(pre1))
      MEMO['pre1'] = len(pre1)   # Positivkontrolle für P2 (P3-6): ohne Einmalbeleg findet der Vorababruf statt
      # S1: andere Medien der Seite im selben Tab
      j = len(S.LOG)
      pg.evaluate('(u) => { const v = document.createElement("video"); v.muted = true; v.src = u; document.body.append(v); v.play().catch(() => {}); window.__other = v; }', CA + 'videos/other.mp4')
      time.sleep(2.5)
      other = [e for e in S.LOG[j:] if e['path'] == '/videos/other.mp4']
      report('S1 während', otherRequests=len(other), otherError=pg.evaluate('() => window.__other.error && window.__other.error.code'))
      check('S1: andere Medien der Seite im selben Tab während der Eingrenzung – 0 Abrufe (bewusster Funktionsverlust)', not other, S.cls(other))
      # S2: Lebenszeichen über das Leerlaufende des Service Workers hinaus (Clip kürzer als 40 s: gemessen wird, dass das
      # Element seine Quelle behält, fehlerfrei ist und weiterhin abspielen kann – nach erneutem Start an Position 0)
      time.sleep(40)
      rules2, sw = scope_rules(ctx, sw)
      pg.evaluate('() => { const v = %s; v.currentTime = 0; v.play().catch(() => {}); }' % q('.vv'))
      still = playing_on(pg, 2.0)
      err = pg.evaluate('() => { const v = %s; return v.error ? v.error.code : 0; }' % q('.vv'))
      report('S2', rulesAfter40s=len(rules2), playing=still, ownSrc=own_src(pg) == src, error=err)
      check('S2: nach 40 s stehen die Regeln noch, das Element behält seine Quelle und spielt fehlerfrei', len(rules2) == 2 and still and own_src(pg) == src and not err,
            dict(rules=len(rules2), playing=still, error=err))
      close(pg)
      time.sleep(1)
      rules3, sw = scope_rules(ctx, sw)
      j = len(S.LOG)
      pg.evaluate('() => { const v = window.__other; if (v) { v.src = v.src + "?nach"; v.play().catch(() => {}); } }')
      time.sleep(2.5)
      after = [e for e in S.LOG[j:] if e['path'] == '/videos/other.mp4']
      report('P1 nach Schließen', rules=len(rules3), otherRequests=len(after))
      check('P1/S1: nach dem Schließen keine Eingrenzungsregeln mehr; andere Medien der Seite laden wieder', not rules3 and len(after) >= 1,
            dict(rules=rules3, other=len(after)))

    # ---------- P2 angemeldete MP4 (Einmalbeleg) ----------
    if want('P2'):
      src = CA + 'videos/p2.mp4?auth=lax&nocors=1'
      open_page(pg, page_for(src))
      i = len(S.LOG)
      tap(pg)
      ok = decoded(pg, 25)
      time.sleep(2.5)
      pv = prev_src(pg)
      ext_n = [e for e in S.LOG[i:] if e['path'] == '/videos/p2.mp4' and e['origin'] == 'ext']
      pre2 = [e for e in S.LOG[i:] if e['path'] == '/videos/p2.mp4' and e['range'] == 'bytes=0-1']
      rules, sw = scope_rules(ctx, sw)
      nat = native(i, '/videos/p2.mp4')
      close(pg)
      report('P2', decoded=ok, ext=len(ext_n), previewSrc=bool(pv), rules=len(rules), native=len(nat))
      if not ext_n:
          invalid('P2: keine angemeldete Probe – Fall nicht erreicht', S.cls(ext_n))
      else:
          check('P2: angemeldete MP4 – genau eine angemeldete Probe, dekodiert unter Eingrenzung (2 Regeln)', ok and len(ext_n) == 1 and len(rules) == 2,
                dict(decoded=ok, ext=len(ext_n), rules=len(rules)))
          check('P2 (P3-4): die Vorschau erbt den verbrauchten Einmalbeleg nicht (kein src am Vorschauelement)', ok and not pv, dict(previewSrc=pv))
          guarded('P2 (P3-6): kein zusätzlicher Vorababruf (2 Bytes) der Quelle mit angemeldetem Einmalbeleg', ok and not pre2,
                  MEMO.get('pre1', 0) >= 1, S.cls(pre2), why='Positivkontrolle P1 (Vorababruf ohne Einmalbeleg) nicht erfüllt oder nicht gelaufen')

      # ---------- R0/R1 Wiederöffnen derselben angemeldeten Adresse (H2: frühestens 30 s nach bestätigter Datei) ----------
      if ext_n and ok:
          t_probe = ext_n[0]['t']
          open_page(pg, page_for(src))
          i = len(S.LOG)
          tap(pg)
          ok0 = decoded(pg, 6)
          e0 = [e for e in S.LOG[i:] if e['path'] == '/videos/p2.mp4' and e['origin'] == 'ext']
          close(pg)
          report('R0 sofort', decoded=ok0, ext=len(e0), seit=round(time.time() - t_probe, 1))
          check('R0: sofortiges Wiederöffnen (< 30 s) – kein weiterer angemeldeter Abruf, kein Start mit dem früheren Beleg', not e0 and not ok0,
                dict(decoded=ok0, ext=len(e0)))
          time.sleep(max(0.0, 31.0 - (time.time() - t_probe)))
          open_page(pg, page_for(src))
          i = len(S.LOG)
          tap(pg)
          ok1 = decoded(pg, 25)
          e1 = [e for e in S.LOG[i:] if e['path'] == '/videos/p2.mp4' and e['origin'] == 'ext']
          close(pg)
          report('R1 nach 31 s', decoded=ok1, ext=len(e1))
          check('R1: Wiederöffnen nach 31 s – genau ein neuer angemeldeter Abruf (echter Tipp), dekodiert', ok1 and len(e1) == 1, dict(decoded=ok1, ext=len(e1)))
      else:
          invalid('R0/R1: Voraussetzung (P2 dekodiert mit angemeldeter Probe) fehlt', dict(ext=len(ext_n), decoded=ok))

    # ---------- D1–D3 Weiterleitung ----------
    # H2-Korrektur (Audit be274d5): Freigegeben wird nur noch EINE Adresse – nach einer Weiterleitung die von der eigenen
    # Probe beobachtete Endadresse, die das Element dann direkt lädt. Die Startadresse ruft das Element nativ nicht mehr ab;
    # ein beim nativen Abruf geändertes Ziel der Startadresse (früheres D2) ist damit gegenstandslos (D2a: gemessen, dass A
    # nativ nicht abgerufen wird). Die frühere Sperrabdeckung „geändertes Ziel“ ersetzt D2: Die freigegebene Endadresse
    # selbst leitet den nativen Abruf weiter → das neue Ziel bleibt gesperrt. Früheres D3 (zweistufig: Zwischenstation
    # gesperrt, Funktionsverlust) wird zur Positivkontrolle D3 (Element lädt die Endadresse direkt); D3b ersetzt die
    # Sperrabdeckung (Endadresse leitet weiter). D2/D2a/D3b hängen an der Positivkontrolle D1.
    if want('D'):
      q_ = lambda x: urllib.parse.quote(x, safe='')
      cases = [('D1', CA + 'r/d1?to=' + q_(CA + 'videos/d1.mp4'), '/videos/d1.mp4', [], ['/r/d1']),
               ('D2', CA + 'r/d2?to=' + q_(CA + 'videos/d2.mp4?nativeto=' + q_(CA + 'videos/d2x.mp4')), '/videos/d2.mp4', ['/videos/d2x.mp4'], ['/r/d2']),
               ('D2a', CA + 'r/d2a?to=' + q_(CA + 'videos/d2a.mp4') + '&nativeto=' + q_(CA + 'videos/d2ax.mp4'), '/videos/d2a.mp4', ['/videos/d2ax.mp4'], ['/r/d2a']),
               ('D3', CA + 'r/d3a?to=' + q_(CA + 'r/d3b?to=' + q_(CA + 'videos/d3.mp4')), '/videos/d3.mp4', [], ['/r/d3a', '/r/d3b']),
               ('D3b', CA + 'r/d3c?to=' + q_(CA + 'r/d3d?to=' + q_(CA + 'videos/d3e.mp4?nativeto=' + q_(CA + 'videos/d3x.mp4'))), '/videos/d3e.mp4', ['/videos/d3x.mp4'], ['/r/d3c', '/r/d3d'])]
      res = {}
      for label, src, fin_path, other_paths, start_paths in cases:
          open_page(pg, page_for(src))
          i = len(S.LOG)
          tap(pg)
          ok = decoded(pg, 12)
          rules, sw = scope_rules(ctx, sw)
          allows = sorted(r['condition'].get('regexFilter', '') for r in rules if r['action']['type'] == 'allow')
          blocks = [r for r in rules if r['action']['type'] == 'block']
          probe_fin = [e for e in S.LOG[i:] if e['path'] == fin_path and e['origin'] != 'none']
          nat_fin = native(i, fin_path)
          nat_other = [e for p_ in other_paths for e in native(i, p_)]
          nat_start = [e for p_ in start_paths for e in native(i, p_)]
          close(pg)
          res[label] = dict(decoded=ok, allows=len(allows), blocks=len(blocks), probeFinal=len(probe_fin), nativeFinal=len(nat_fin), nativeOther=len(nat_other),
                            nativeStart=len(nat_start), finalAllowed=any(fin_path.replace('.', '\\.') in a for a in allows))
          report(label, **res[label])
      d1 = res['D1']
      # (Ob B dabei das Netz erreicht, hängt vom Mediencache des Renderers ab: Das Original der Seite spielte dieselbe Datei
      #  schon vor dem Tipp – nativeFinal wird darum nur berichtet.)
      check('D1: Weiterleitung A → B (eigene Probe liest B) – dekodiert; genau EINE Freigabe (B), 1 Sperre; A nativ nie abgerufen',
            d1['decoded'] and d1['allows'] == 1 and d1['blocks'] == 1 and d1['finalAllowed'] and d1['nativeStart'] == 0, d1)
      # (nativeFinal >= 1: Der Server hat den nativen Abruf von B tatsächlich weitergeleitet – ein abgebrochener Player allein
      #  belegt keine Sperre.)
      guarded('D2: freigegebene Endadresse B leitet den nativen Abruf auf C weiter (am Server belegt) – C gesperrt (0 native Abrufe), kein Start',
              not res['D2']['decoded'] and res['D2']['nativeOther'] == 0 and res['D2']['probeFinal'] >= 1 and res['D2']['nativeFinal'] >= 1 and res['D2']['nativeStart'] == 0, d1['decoded'], res['D2'],
              why='Positivkontrolle D1 nicht erfüllt')
      guarded('D2a: früheres D2 (Startadresse A leitet den nativen Abruf um) – A wird nativ nicht abgerufen, das andere Ziel nie; dekodiert über B',
              res['D2a']['decoded'] and res['D2a']['nativeStart'] == 0 and res['D2a']['nativeOther'] == 0, d1['decoded'], res['D2a'], why='Positivkontrolle D1 nicht erfüllt')
      check('D3: zweistufige Weiterleitung A → B → C – dekodiert; Element lädt C direkt (eine Freigabe), A und B nativ nie',
            res['D3']['decoded'] and res['D3']['allows'] == 1 and res['D3']['finalAllowed'] and res['D3']['nativeStart'] == 0, res['D3'])
      guarded('D3b: zweistufig, die Endadresse leitet den nativen Abruf weiter (am Server belegt) – neues Ziel gesperrt (0 native Abrufe), kein Start',
              not res['D3b']['decoded'] and res['D3b']['nativeOther'] == 0 and res['D3b']['nativeFinal'] >= 1 and res['D3b']['nativeStart'] == 0, res['D3']['decoded'] and d1['decoded'], res['D3b'],
              why='Positivkontrollen D1/D3 nicht erfüllt')

    # ---------- M1 Datenmenge bei ignorierter Range (gemessen, Loopback) ----------
    if want('M1'):
      for label, src_m, origin in (('angemeldet', CA + 'videos/bigA.mp4?auth=lax&big=1&norange=1&nocors=1', 'ext'),
                                   ('eigene Probe', CA + 'videos/bigB.mp4?big=1&norange=1', 'page')):
          open_page(pg, page_for(src_m))
          i = len(S.LOG)
          tap(pg)
          time.sleep(6)
          close(pg)
          path = urllib.parse.urlsplit(src_m).path
          pr = [e for e in S.LOG[i:] if e['path'] == path and e['origin'] == origin]
          report('M1 ' + label, sent=[e['sent'] for e in pr], status=[e['status'] for e in pr], aborted=[bool(e.get('aborted')) for e in pr], total=S.BIG)
          # Durchsetzbar ist nur: ein Abruf, Lesen nach 4096 Bytes beendet, Verbindung vor dem Ende abgebrochen. Wie viel der Server
          # bis zum Abbruch noch senden kann, bestimmen Netzwerkpuffer des Browsers und des Systems – gemessen und berichtet (MEAS),
          # keine Zusage. (Eine erste Erwartung „< 2 MiB“ war über Loopback nicht erfüllt: Bericht H2-H3, Abschnitt Datenmenge.)
          check('M1 %s: Range ignoriert (200, 32 MiB) – genau ein Probeabruf, vor dem Ende abgebrochen (übertragen: MEAS)' % label,
                len(pr) == 1 and pr[0]['status'] == 200 and pr[0].get('aborted') and pr[0]['sent'] < S.BIG,
                dict(sent=[e['sent'] for e in pr]))

    # ---------- S3 Neustart des Service Workers während der Wiedergabe ----------
    if want('S3'):
      src = CA + 'videos/s3.mp4'
      open_page(pg, page_for(src))
      tap(pg)
      ok = decoded(pg, 20)
      before, sw = scope_rules(ctx, sw)
      stopped = stop_worker(ctx, pg, sw)
      VV = q('.vv')
      t0 = pg.evaluate('() => %s.currentTime' % VV)
      time.sleep(4.0)
      own = own_src(pg)
      playing = playing_on(pg)
      t1 = pg.evaluate('() => %s.currentTime' % VV)
      err = pg.evaluate('() => (%s.error || {}).code || 0' % VV)
      after, sw = scope_rules(ctx, sw)   # (Optionsseite: weckt den Service Worker nicht)
      i = len(S.LOG)
      pg.evaluate("""(u) => { const x = document.createElement('video'); x.muted = true; x.src = u; document.body.appendChild(x); x.play().catch(() => {}); }""",
                  CA + 'videos/other3.mp4')
      time.sleep(2.0)
      other = [e for e in S.LOG[i:] if e['path'] == '/videos/other3.mp4']
      close(pg)
      time.sleep(1.0)
      closed, sw = scope_rules(ctx, sw)
      ids0 = sorted(r['id'] for r in before)
      ids1 = sorted(r['id'] for r in after)
      shape = lambda rs: sorted((r['action']['type'], r['condition'].get('regexFilter', ''), tuple(r['condition']['tabIds'])) for r in rs)
      report('S3', decoded=ok, rulesBefore=len(before), stopped=stopped, ownSrcAfter=own == src, playing=playing, t0=t0, t1=t1, error=err,
             rulesAfter=len(after), newIds=not set(ids0) & set(ids1), otherRequests=len(other), rulesClosed=len(closed))
      if not (ok and stopped and before):
          invalid('S3: Voraussetzung fehlt (Wiedergabe unter Eingrenzung, echter Stopp des Service Workers)', dict(decoded=ok, stopped=stopped, rules=len(before)))
      else:
          # H2 (Übernahme): Sitzungsregeln überleben den Neustart; der Player verbindet sich neu, der neue Hintergrund ersetzt
          # die verwaisten Regeln des Tabs in einem Schritt. Wiedergabe läuft weiter, Eingrenzung unverändert wirksam.
          check('S3: Neustart des Service Workers – Wiedergabe läuft unter übernommener Eingrenzung weiter (gleiche Regeln, neue Kennungen, keine verwaisten)',
                own == src and playing and not err and t1 > t0 and shape(after) == shape(before) and not set(ids0) & set(ids1),
                dict(ownSrc=own, playing=playing, t=(t0, t1), error=err, before=ids0, after=ids1))
          check('S3: nach dem Neustart andere Medien des Tabs weiter gesperrt (0 Abrufe); nach dem Schließen keine Regeln', not other and not closed,
                dict(other=S.cls(other), closed=closed))


def run_reload(ctx, sw):
    """S4 (zuletzt, beendet die Erweiterungsseiten): Erweiterung wird während der Wiedergabe neu geladen – das Inhaltsskript
    verwaist, ein neuer Port ist unmöglich: die Eingrenzung endet und mit ihr das native Laden (fail closed)."""
    if not want('S4'):
        return
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    src = CA + 'videos/s4.mp4'
    open_page(pg, page_for(src))
    tap(pg)
    ok = decoded(pg, 20)
    before, sw = scope_rules(ctx, sw)
    ext = sw.url.split('/')[2]
    opt = _OPT.get(id(ctx))
    try:
        opt.evaluate('() => { setTimeout(() => chrome.runtime.reload(), 50); return true; }')
    except Exception:
        pass
    time.sleep(3.0)
    own = own_src(pg)
    i = len(S.LOG)
    time.sleep(2.0)
    nat = native(i, '/videos/s4.mp4')
    after = None
    try:
        p2 = ctx.new_page()
        p2.goto('chrome-extension://%s/options.html' % ext)
        after = [r for r in p2.evaluate('() => chrome.declarativeNetRequest.getSessionRules()') if SCOPE[0] <= r['id'] <= SCOPE[1]]
        p2.close()
    except Exception as e:
        after = 'nicht lesbar: %s' % type(e).__name__
    report('S4', decoded=ok, rulesBefore=len(before), ownSrcAfter=own, nativeAfter=len(nat), rulesAfter=after)
    if not (ok and before):
        invalid('S4: Voraussetzung fehlt (Wiedergabe unter Eingrenzung)', dict(decoded=ok, rules=len(before)))
    else:
        check('S4: Erweiterung neu geladen (kein neuer Port möglich) – natives Laden endet (kein src, keine weiteren nativen Abrufe)',
              own != src and not nat, dict(ownSrc=own, native=len(nat), rulesAfter=after))


def run_sw(ctx, sw):
    """W1: kontrollierender Service Worker der Seite (eigener Kontext mit vertrauenswürdig behandelter Testherkunft)."""
    if not want('W1'):
        return
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    src = A + 'videos/w1.mp4'
    ctl = False
    for _ in range(4):   # erster Aufruf registriert; ein späterer Aufruf ist vom Service Worker kontrolliert
        pg.goto(page_for(src, path='swpage'))
        time.sleep(2.0)
        try:
            ctl = pg.evaluate('window.swctl === true && !!navigator.serviceWorker.controller')
        except Exception:
            ctl = False
        if ctl:
            break
    if not ctl:
        invalid('W1: Service Worker der Seite kontrolliert das Dokument nicht – Fall nicht erreicht', ctl)
        return
    pg.wait_for_function('document.getElementById("v").currentTime > 0.8', timeout=20000)
    pg.wait_for_function('() => !!%s' % q(OPEN), timeout=15000)
    i = len(S.LOG)
    tap(pg)
    time.sleep(6)
    own = own_src(pg)
    close(pg)
    report('W1 mit SW', ownSrc=own)
    # Gegenkontrolle: dieselbe Adresse auf einer Seite ohne Service Worker (andere Herkunft, keine Registrierung)
    pg2 = ctx.new_page()
    src2 = CA + 'videos/w1b.mp4'
    open_page(pg2, page_for(src2, base='http://www2.kadri-a.test:8791/'))
    tap(pg2)
    ok = decoded(pg2, 20)
    close(pg2)
    report('W1 Gegenkontrolle', decoded=ok)
    if not ok:
        invalid('W1: Gegenkontrolle ohne Service Worker dekodiert nicht – Negativergebnis kein Beleg', ok)
    else:
        check('W1: Dokument von einem Service Worker der Seite kontrolliert – kein nativer Start (Gegenkontrolle ohne SW dekodiert)', not own, dict(ownSrc=own))


S.start()
try:
    with sync_playwright() as p:
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server'])
        try:
            if ONLY - {'W1'} or not ONLY:
                run(ctx, sw)
                run_reload(ctx, sw)
        finally:
            ctx.close()
        ctx, sw, _ = launch(p, extra_args=['--host-resolver-rules=MAP *.kadri-a.test 127.0.0.1', '--no-proxy-server',
                                           '--unsafely-treat-insecure-origin-as-secure=http://www.kadri-a.test:8791'])
        try:
            run_sw(ctx, sw)
        finally:
            ctx.close()
finally:
    S.stop()
    shutdown()
done()
raise SystemExit(exit_code())
