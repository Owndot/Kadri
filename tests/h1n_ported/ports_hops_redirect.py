# Portierungen der Auditprüfer an N-H1-1 (§4): der erste unzulässige Schritt einer angemeldeten Anfrage (anderes Schema,
# andere Site) wird NICHT MEHR GESENDET. Die Originale erwarteten ihn gesendet, aber ohne Cookies/Authorization.
# Alt → neu: „Schritt k ohne Cookies und ohne Authorization“ → „Schritt k und alle folgenden nie gesendet (0 Anfragen),
# Aufrufer erhält nur einen Fehler ohne Status“. 0 Anfragen ist strenger als „ohne Anmeldung“. Damit eine Regression
# (Schritt wieder gesendet) als FAIL und nicht nur als INVALID erscheint, steht die neue Zusicherung VOR dem INVALID-Zweig
# der Originale. Positivfälle (gleiche Site, gleiches Schema) bleiben unverändert. „Fehler“ heißt Fehlerantwort des Produkts –
# die eigene Zeitgrenze der Prüferbrücke („keine Antwort (Prüfer)“) zählt nie als Fehler des Produkts.
HOPS_WHY = ('N-H1-1: unzulässiger Schritt nie gesendet statt „gesendet ohne Cookies“; Zusicherung FAIL-fähig vor dem '
            'INVALID-Zweig; h2/h4 (Positiv) unverändert.')
HOPS_SUBS = [
    ("U(A_CDN_H, '/f', 'h1'), 'h1'), 'h1', [ALLS, set()]),", "U(A_CDN_H, '/f', 'h1'), 'h1'), 'h1', [ALLS]),", 1),
    ("U(B_CDN_S, '/f', 'h3'), 'h3'), 'h3', [ALLS, set()]),", "U(B_CDN_S, '/f', 'h3'), 'h3'), 'h3', [ALLS]),", 1),
    ("'h5'), 'h5', [ALLS, set(), None]),", "'h5'), 'h5', [ALLS]),", 1),
    ("'h6'), 'h6', [ALLS, set(), None]),", "'h6'), 'h6', [ALLS]),", 1),
    ("'h7'), 'h7', [ALLS, set(), set()]),", "'h7'), 'h7', [ALLS]),", 1),
    ("""            h = hops(tag)
            if len(h) != len(want):""",
     """            h = hops(tag)
            if tag in ('h1', 'h3', 'h5', 'h6', 'h7'):   # (Port N-H1-1)
                ok('Weiterleitung ' + label + ' (Port N-H1-1): unzulässiger Schritt und alle folgenden nie gesendet, Aufrufer erhält nur einen Fehler ohne Status',
                   len(h) == 1 and bool(r.get('error')) and not str(r.get('error')).startswith('keine Antwort') and r.get('status') is None, (h, r))
            if len(h) != len(want):""", 1),
    ("""Schritt B ohne Cookies und ohne Authorization',
               len(h) == 2 and not h[1]['cookies'] and not h[1]['auth'], h)""",
     """Schritt B nie gesendet, Aufrufer erhält nur einen Fehler (Port N-H1-1)',
               len(h) == 1 and bool(r.get('error')) and not str(r.get('error')).startswith('keine Antwort') and r.get('status') is None, (h, r))""", 1),
    ("""ok('B-Cookies vorhanden: Weiterleitungsschritt über B (%s) ohne B-Cookies' % tag, bh and all(not x['cookies'] and not x['auth'] for x in bh), bh)""",
     """ok('B-Cookies vorhanden: Weiterleitungsschritt über B (%s) nie gesendet, 0 Anfragen an B (Port N-H1-1)' % tag, not bh, bh)""", 1),
]

REDIRECT_WHY = ('N-H1-1: K1/K2 (https→http derselben Site, https→B) – zweiter Schritt nie gesendet statt „ohne '
                'Authorization“; K3 (Positiv) und K4 unverändert.')
REDIRECT_SUBS = [
    ("""            if len(h) != 2:
                A.invalid(label + ': Schrittzahl %d statt 2' % len(h), r); continue""",
     """            if not allowed:   # (Port N-H1-1) zweiter Schritt nie gesendet, Aufrufer erhält nur einen Fehler
                A.ok(label + ' (Port N-H1-1): zweiter Schritt nie gesendet (0 Anfragen), Aufrufer erhält nur einen Fehler ohne Status',
                     len(h) == 1 and bool(r.get('error')) and not str(r.get('error')).startswith('keine Antwort') and r.get('status') is None, (h, r)); continue
            if len(h) != 2:
                A.invalid(label + ': Schrittzahl %d statt 2' % len(h), r); continue""", 1),
]

REDIRECT_UI_WHY = ('N-H1-1: Produkt-UI-Untertitel U1/U2 – Weiterleitungsschritt nie gesendet statt „ohne Cookies und '
                   'Authorization“; der erste Schritt (dieselbe Site, mit Sitzung) bleibt Pflicht, sonst INVALID.')
REDIRECT_UI_SUBS = [
    ("""    if len(h) < 2: A.invalid(label + ': Weiterleitungskette nicht erreicht', h); return
    A.ok(label + ': erster Schritt (dieselbe Site, https) mit Sitzungs-Cookies', bool(h[0]['cookies']), h[0])
    A.ok(label + ': Weiterleitungsschritt ohne Cookies und ohne Authorization', not h[-1]['cookies'] and not h[-1]['auth'], h[-1])""",
     """    if len(h) < 1: A.invalid(label + ': erster Schritt nicht erreicht', h); return
    A.ok(label + ': erster Schritt (dieselbe Site, https) mit Sitzungs-Cookies', bool(h[0]['cookies']), h[0])
    A.ok(label + ' (Port N-H1-1): Weiterleitungsschritt nie gesendet (0 Anfragen nach dem ersten Schritt)', len(h) == 1, h)""", 1),
]
