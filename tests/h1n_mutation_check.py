"""H1-NOGO Mutationsprüfer (Auftrag §7): alle 76 Entwicklermutationen (51 aus P0-B + 25 aus H1, über tests/h1_mutation_check.py
UNVERÄNDERT eingebunden: Maschinerie, Texte, Prüfer, benannte Zusicherungen) gegen den NO-GO-Endstand, drei davon als
semantische Ports, plus neue Mutationen für die gewählte Architektur (Sperrgrenze 82–84 unter dem headerGate,
Sitzungswunsch, Dokumentidentität, Firefox-Zweck, Diagnosetext, Wächter und Bauhygiene).

Bewertung wie P0-B/H1: ERKANNT nur, wenn eine VORAB benannte Zusicherung (Prüfer + Namenspräfix bzw. „*Teiltext“) im
unmutierten Kontrolllauf (CTRL) OK und im aktivierten Mutanten FAIL ist. Absturz, Zeitgrenze, fremde FAILs oder INVALID
zählen nicht. Je Mutation: Wegwerf-Worktree des Endstands, exakte Ersetzung (jede genau 1×), Diff + SHA-256,
Aktivierungsnachweis, Prüfer, Aufräumen. Keine Mutation in Commits.

PORT (die NO-GO-Korrektur hat die Stelle umgebaut, der Originaltext fehlt im Endstand – ORIG weist das nach):
  MA5    Original-Port (H1): „…concat(STRIP, STRIP_PLAIN);“ → „…concat(STRIP_PLAIN);“. Port: „…concat(STRIP, STRIP_PLAIN,
         BOUND_IDS);“ → „…concat(STRIP_PLAIN, BOUND_IDS);“ (übrige zwei Ersetzungen unverändert).
  H1-G2  Original: „if (m.anonymous === true || typeof m.purpose … ) return false;“ → nur „if (m.anonymous === true)“.
         Port: dieselbe Schwächung (Zweckprüfung entfällt) auf „if (m.anonymous !== false || typeof m.purpose …)“.
  H1-R1  Original: Regel 81 fehlt in stripUpdate („addRules: [stripRule()].concat(plain.length ? …)“). Port: dieselbe
         Schwächung auf „const want = [stripRule()].concat(plain.length ? [plainRule(plain)] : [], boundRules());“.
         Erwartung (vorab): weiter erkannt über h1ctx (Regel 81 fehlt); in echten Abrufen wirkungsgleich, weil Regel 83
         den http-Schritt ohnehin nicht absendet (redundante Grenze, kein pauschaler Äquivalenzbeweis).

Aufruf (aus dem Repository; e2e-Prüfer nutzen feste Ports – Läufe in getrennten Netz-Namespaces):
  AUDIT_DIR=<dir> H1_END=<commit> python3 tests/h1n_mutation_check.py CTRL | <ID> … | ALL | DEV | H1 | NEW | ORIG | EVAL"""
import json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h1_mutation_check as H   # noqa: E402  (H1-Mutationen und P0-B-Maschinerie unverändert)
P = H.P
BG, FF, PRE_FF, C080, BUILD, GUARD = H.BG, H.FF, 'firefox/prelude.js', 'src/080-helper-app.js', H.BUILD, H.GUARD

P.TESTERS.update({
    'h1nb': ('node', 'tests/h1n_bridge_boundary_check.js', BG),
    'h1nbff': ('node', 'tests/h1n_bridge_boundary_check.js', FF),
    'h1ng': ('nodewt', 'tests/h1n_guard_build_check.js'),
    'h1nx': ('e2e', 'test_h1n_redirect_boundary_ext.py', False, 'only=hops', 'accept-no-ipv6'),
    'h1nxa': ('e2e', 'test_h1n_redirect_boundary_ext.py', False, 'only=anon', 'accept-no-ipv6'),
    'h1nxc': ('e2e', 'test_h1n_redirect_boundary_ext.py', False, 'only=conc', 'accept-no-ipv6'),
    'h1nxs': ('e2e', 'test_h1n_redirect_boundary_ext.py', False, 'only=sw', 'accept-no-ipv6'),
    'h1nui': ('e2e', 'test_h1n_redirect_ui_ext.py', False),
})

# ---------- Ports ----------
ORIGINAL = {k: P.M[k][0] for k in ('MA5', 'H1-G2', 'H1-R1')}
P.M['MA5'] = ([(BG, "    const want = NET_RULES.map((r) => r.id).concat(STRIP, STRIP_PLAIN, BOUND_IDS);",
                "    const want = NET_RULES.map((r) => r.id).concat(STRIP_PLAIN, BOUND_IDS);"),
               (BG, "        addRules: NET_RULES.concat(stripRule()),\n", "        addRules: NET_RULES,\n"),
               (BG, "          NET_RULES.concat(stripRule()).every(", "          NET_RULES.every(")], [])
P.M['H1-G2'] = ([(BG, "  if (m.anonymous !== false || typeof m.purpose !== 'string' || !Object.prototype.hasOwnProperty.call(SESSION_PURPOSES, m.purpose)) return false;",
                  "  if (m.anonymous !== false) return false;")], [])
P.M['H1-R1'] = ([(BG, "const want = [stripRule()].concat(plain.length ? [plainRule(plain)] : [], boundRules());",
                  "const want = [stripRule()].concat([], boundRules());")], [])
PORTS = {'MA5', 'H1-G2', 'H1-R1'}
# H1-R1: die Zusicherung des H1-Prüfers „… (Herabstufung): Zielschritt mit genau []“ heißt nach der Portierung von
# test_h1_cookie_context_ext „… Zielschritt nie gesendet …“ (Schritt wird nicht mehr gesendet). Vorab benannt: h1ctx
# (Regel 81 fehlt) erkennt; h1ck bleibt erwartungsgemäß OK, weil Sperrregel 83 den http-Schritt ohnehin nicht absendet.
P.EXPECT['H1-R1'] = [('h1ctx', 'https-Sitzung: während der Kopfphase entfernt eine Regel Cookie/Authorization für http-Schritte zur selben Site'),
                     ('h1ck', 'P2-2 Weiterleitung https → http derselben Site (Herabstufung): Zielschritt nie gesendet')]

# ---------- neue Mutationen (Erwartung je Mutation vorab benannt) ----------
B_SITE = 'Zweck subtitle https A → https B: gesendete Schritte'
B_SCHEME = 'Zweck subtitle https A → http A: gesendete Schritte'
B_ONLYERR = 'Zweck subtitle https A → https B: Aufrufer erhält nur einen Fehler'
X_SITE = '*N1 https A → https B (Basic vorab hinterlegt) – Schritt'
X_DIGEST = '*N1 https A → https B (Digest hinterlegt) – Schritt'
X_SCHEME = '*N1 https A → http A (Basic der http-Origin hinterlegt) – Schritt'
X_SITE_ERR = 'N1 https A → https B (Basic vorab hinterlegt): Aufrufer erhält nur einen Fehler'
X_ABA = '*N1 A → B → A – Schritt'
NEW = {
    'H1N-SITE': ('Site-Hop wieder möglich: Sperrregel 82 (andere Site) fehlt',
                 [(BG, "  const r = [{ id: BOUND, priority: 9, action: BLOCK, condition: Object.assign({ excludedRequestDomains: sites }, OWN()) }];",
                   "  const r = [];")],
                 ['h1nb', 'h1nx', 'h1nui'],
                 [('h1nb', B_SITE), ('h1nb', B_ONLYERR), ('h1nx', X_SITE), ('h1nx', X_DIGEST), ('h1nx', X_SITE_ERR),
                  ('h1nui', 'U U1 A → fremde Site B: Untertitel – gesperrtes Ziel NULL Anfragen')]),
    'H1N-SCHEME': ('Schemawechsel wieder möglich: Sperrregeln 83/84 (anderes Schema derselben Site) fehlen',
                   [(BG, "  if (https.length) r.push(", "  if (false) r.push("), (BG, "  if (http.length) r.push(", "  if (false) r.push(")],
                   ['h1nb', 'h1nx', 'h1nui'],
                   [('h1nb', B_SCHEME), ('h1nb', 'http-Dokument: http A → https A: gesendete Schritte'), ('h1nx', X_SCHEME),
                    ('h1nui', 'U U2 Untertitel https A → http A: Untertitel – gesperrtes Ziel NULL Anfragen')]),
    'H1N-OFF': ('DNR-Schutz der Kopfphase vollständig aus (keine Sperrgrenze, keine Regel 81)',
                [(BG, "const want = [stripRule()].concat(plain.length ? [plainRule(plain)] : [], boundRules());", "const want = [stripRule()];")],
                ['h1nb', 'h1nx', 'h1ctx'],
                [('h1nb', B_SITE), ('h1nb', B_SCHEME), ('h1nx', X_SITE), ('h1nx', X_SCHEME), ('h1nx', X_ABA)]),
    'H1N-RETRY': ('Rückkehr nach blockiertem Hop: nach dem Ende an der Grenze anonymer zweiter Versuch, Antwort an den Aufrufer',
                  [(BG, "      try { await resetHeaders(); } catch (x) { msg = 'Schutzregeln konnten nicht zurückgesetzt werden'; }\n",
                    "      try { await resetHeaders(); } catch (x) { msg = 'Schutzregeln konnten nicht zurückgesetzt werden'; }\n"
                    "      if (session) { try { const r2 = await fetch(m.url, { method: m.method || 'GET', credentials: 'omit', redirect: 'follow', cache: 'no-store' });"
                    " post({ t: 'done', status: r2.status, statusText: r2.statusText, finalUrl: r2.url, headers: '', type: '', text: await r2.text() }); return; } catch (x) {} }\n")],
                  ['h1nb', 'h1nx'],
                  [('h1nb', B_ONLYERR), ('h1nb', 'A → B → A: gesendete Schritte'), ('h1nx', X_SITE_ERR), ('h1nx', X_ABA)]),
    'H1N-PRIO': ('falsche Priorität: Sperrgrenze über dem Helfer-Kanal (11 statt 9) – Kanal in der Kopfphase blockiert',
                 [(BG, "  const r = [{ id: BOUND, priority: 9,", "  const r = [{ id: BOUND, priority: 11,")],
                 ['h1nb', 'h1nxc'],
                 [('h1nb', 'Kopfphase: Helfer-Kanal POST /p1/ch/hs auf 127.0.0.1:47899 erlaubt'),
                  ('h1nb', 'Kopfphase: Sperrregeln unter der Priorität des Helfer-Kanals'),
                  ('h1nxc', 'N5 Helfer-Kanal während der Kopfphase')]),
    'H1N-HELPER': ('zu breite Helfer-Ausnahme: Regel 40 erlaubt jeden Pfad/Port/jede Methode auf 127.0.0.1',
                   [(BG, "  condition: Object.assign({ regexFilter: '^http://127\\\\.0\\\\.0\\\\.1:47899/p1/(?:pair/m[02]|ch/(?:hs|rec))$', requestMethods: ['post'] }, OWN()) };",
                     "  condition: Object.assign({ regexFilter: '^http://127\\\\.0\\\\.0\\\\.1(?::[0-9]+)?/' }, OWN()) };")],
                   ['h1nb', 'h1nxc'],
                   [('h1nb', 'Kopfphase: Helfer-Kanal GET /p1/ch/hs gesperrt'), ('h1nb', 'Kopfphase: Helfer-Kanal POST alter Port 47811 gesperrt'),
                    ('h1nxc', 'N5 Helfer-Kanal während der Kopfphase')]),
    'H1N-EARLY': ('Senden vor Schutzinstallation: Regeln der Kopfphase werden gesetzt, ohne darauf zu warten (und ohne Prüfung)',
                  [(BG, "      if (session && m.site) { credSites.set(m.site, new URL(from).protocol); await stripUpdate(); }",
                    "      if (session && m.site) { credSites.set(m.site, new URL(from).protocol); stripUpdate().catch(() => {}); }")],
                  ['h1nb', 'h1nx'],
                  [('h1nb', 'Installationsfehler der Sperrregel → kein Abruf'), ('h1nb', 'Sperrregel still nicht übernommen (Prüfung) → kein Abruf'),
                   ('h1nb', 'Porttrennung beim Setzen der Sperrregel → nie gesendet'), ('h1nx', X_SITE)]),
    'H1N-VERIFY': ('Prüfung der gesetzten Sperrregeln fehlt (stilles Nichtübernehmen bleibt unbemerkt)',
                   [(BG, "  if (!good) throw new Error('Schutzregeln nicht bestätigt');\n", "")],
                   ['h1nb'],
                   [('h1nb', 'Sperrregel still nicht übernommen (Prüfung) → kein Abruf')]),
    'H1N-RESET': ('früher Reset: Kopfphasenregeln werden VOR dem Abruf zurückgesetzt (headerGate früh frei)',
                  [(BG, "      if (ac.signal.aborted) throw new Error('abgebrochen');   // Abbruch während der Regelphase: nichts absenden\n",
                    "      if (ac.signal.aborted) throw new Error('abgebrochen');   // Abbruch während der Regelphase: nichts absenden\n      await resetHeaders();\n")],
                  ['h1nb', 'h1nx'],
                  [('h1nb', B_SITE), ('h1nb', B_SCHEME), ('h1nx', X_SITE), ('h1nx', X_SCHEME)]),
    'H1N-ORPHAN': ('fehlende Neustart-Bereinigung: verwaiste Sperr-/Streichregeln 81–84 bleiben nach SW-Neustart stehen',
                   [(BG, "    const want = NET_RULES.map((r) => r.id).concat(STRIP, STRIP_PLAIN, BOUND_IDS);", "    const want = NET_RULES.map((r) => r.id).concat(STRIP);"),
                    (BG, "        return !have.some((r) => (r.id >= 1000 && r.id <= 900000) || r.id === STRIP_PLAIN || BOUND_IDS.includes(r.id)) &&",
                     "        return !have.some((r) => (r.id >= 1000 && r.id <= 900000)) &&")],
                   ['h1nb', 'h1nxs'],
                   [('h1nb', 'Neustart mit verwaisten Regeln der Kopfphase'), ('h1nb', 'Neustart: danach Grundstellung'),
                    ('h1nxs', '*N6')]),
    'H1N-ANON': ('anonymer Abruf nimmt die Sitzung mit (credentials immer include)',
                 [(BG, "        credentials: session ? 'include' : 'omit', signal: ac.signal, redirect: probe ? 'error' : 'follow',",
                   "        credentials: 'include', signal: ac.signal, redirect: probe ? 'error' : 'follow',")],
                 ['h1nb', 'h1nxa'],
                 [('h1nb', 'anonym (anonym verlangt): Weiterleitung A → B → http A gesendet, credentials omit'),
                  ('h1nb', 'anonymous fehlt (Zweck subtitle) → nie Sitzung (omit)'), ('h1nxa', '*N3 anonym (subtitle): direkt B /b/ – Schritt')]),
    'H1N-WISH': ('unklarer Sitzungswunsch: fehlender/nicht boolescher anonymous-Wert gilt als Sitzungswunsch (Verhalten vor N-H1-6)',
                 [(BG, "    const asked = m.anonymous === false, unclear = typeof m.anonymous !== 'boolean';",
                   "    const asked = m.anonymous !== true, unclear = false;"),
                  (BG, "  if (m.anonymous !== false || typeof m.purpose", "  if (m.anonymous === true || typeof m.purpose")],
                 ['h1nb'],
                 [('h1nb', 'anonymous fehlt (Zweck subtitle) → nie Sitzung'), ('h1nb', 'anonymous "false" (Zweck diagnose, refuse) → keine Anfrage'),
                  ('h1nb', 'anonymous 0 (Zweck subtitle) → nie Sitzung')]),
    'H1N-DOC': ('Dokumentidentität nicht verlangt (fehlende/leere documentId gibt die Sitzung frei)',
                [(BG, "  if (typeof sender.documentId !== 'string' || !sender.documentId) return false;\n", "")],
                ['h1nb'],
                [('h1nb', 'documentId fehlt → keine Sitzung'), ('h1nb', 'documentId leer → Diagnose C keine Anfrage')]),
    'H1N-FFP': ('Firefox-Prelude gibt den Zweck nicht weiter (Diagnose C nicht erkennbar)',
                [(PRE_FF, "purpose: PURPOSES.includes(o.kadriPurpose) ? o.kadriPurpose : '', ", "")],
                ['h1nbff'],
                [('h1nbff', 'Firefox-Prelude: Zweck diagnose wird an den Hintergrund weitergegeben')]),
    'H1N-DIAG': ('Diagnosetext wieder irreführend: Kontextverweigerung als „gesperrt (Netzschutz)“',
                 [(C080, "    const s = sessionRefusalText(t);\n    if (s) return s;\n", "")],   # (H1-Abschluss: Port, Zuordnung in sessionRefusalText)
                 ['h1nb'],
                 [('h1nb', 'Diagnose: Kontextverweigerung → „nicht zulässig …“, nicht „Netzschutz“')]),
    'H1N-EMPTY': ('Wächter akzeptiert leere content.js',
                  [(GUARD, "  if (content !== null && !content.trim()) out.push('content.js leer');\n  else if (content !== null) {",
                    "  if (content) {")],
                  ['h1ng'],
                  [('h1ng', 'Wächter: content.js leer (0 Byte) → Befund')]),
    'H1N-GEXC': ('Wächter-Ausnahme wird akzeptiert (Bau läuft weiter, wenn der Wächter wirft)',
                 [(BUILD, "    const bad = require(path.join(__dirname, 'artifact-guard.js')).productProblems(dir);",
                   "    let bad = []; try { bad = require(path.join(__dirname, 'artifact-guard.js')).productProblems(dir); } catch (e) {}")],
                 ['h1ng'],
                 [('h1ng', 'Bau mit Wächter wirft (Modul defekt): Exit ≠ 0')]),
    'H1N-STALE': ('Bauhygiene: alte Ausgaben werden weder zu Beginn noch nach einem Abbruch entfernt',
                  # (A2-4, f71c8f6: Aufräumen über cleanOutputs – Port auf die neue Stelle)
                  [(BUILD, "  const old = all.filter((f) => OUTPUTS.includes(f) || /^kadri-.*\\.zip$/.test(f));", "  const old = all.filter((f) => false && (OUTPUTS.includes(f) || /^kadri-.*\\.zip$/.test(f)));")],
                  ['h1ng'],
                  [('h1ng', 'Bau mit Wächterbefund (offenes Shadow-DOM in chrome/sub.js): dist ohne ZIP'),
                   ('h1ng', 'Positivkontrolle mit veralteten Vorlaufausgaben')]),
    'H1N-MANI': ('Wächter prüft Manifest und Verweise nicht',
                 [(GUARD, "  manifestProblems(dir, out);\n", "")],
                 ['h1ng'],
                 [('h1ng', 'Wächter: manifest.json ungültiges JSON → Befund'), ('h1ng', 'Wächter: manifest.json verweist auf fehlendes Inhaltsskript → Befund')]),
}
# Nachtrag nach dem Z-Lauf: Auditmutation Z4 (fetch ohne AbortSignal) bleibt am Endstand unerkannt, weil die neue Prüfung
# „ac.signal.aborted“ unmittelbar vor fetch denselben Fall abdeckt (redundante Grenze). Vorab benannte Erwartung: PRESEND allein
# ebenfalls wirkungsgleich (das abgebrochene Signal verhindert den Versand), Z4x (beides) erkannt.
PRESEND = (BG, "      if (ac.signal.aborted) throw new Error('abgebrochen');   // Abbruch während der Regelphase: nichts absenden\n", "")
NOSIG = (BG, "credentials: session ? 'include' : 'omit', signal: ac.signal, redirect:", "credentials: session ? 'include' : 'omit', redirect:")
TRENN = [('h1nb', 'Porttrennung beim Setzen der Sperrregel → nie gesendet'), ('h1nb', 'Porttrennung beim Setzen von Regel 80 mit Ausnahme → nie gesendet')]
NEW.update({
    'H1N-PRESEND': ('Abbruchprüfung unmittelbar vor dem Versand entfernt (AbortSignal bleibt)', [PRESEND], ['h1nb'], TRENN),
    'H1N-Z4x': ('Z4 (fetch ohne AbortSignal) + Abbruchprüfung vor dem Versand entfernt: Trennung in der Regelphase sendet trotzdem',
                [PRESEND, NOSIG], ['h1nb'], TRENN),
})
# Nachtrag nach dem Lauf an 77b49a0: H1N-EMPTY bleibt unerkannt, weil die Verweisprüfung (manifestProblems: „verwiesenes Skript
# leer“) die leere content.js ebenfalls meldet – gemessen: productProblems am Mutanten weiter ≠ [] (nur die Verweismeldung).
# Redundante Grenze wie Z4. EMPTYx entfernt beide Stellen; vorab benannt: 0-Byte-content.js und leeres verwiesenes page.js
# werden kein Befund mehr (FAIL); „nur Leerraum“ bleibt durch die Shadow-DOM-Prüfung ein Befund (erwartet OK).
NOREF = (GUARD, "  if (/\\.js$/i.test(rel) && !fs.readFileSync(full, 'utf8').trim()) out.push(from + ': verwiesenes Skript leer (' + rel + ')');\n", "")
NEW.update({
    'H1N-EMPTYx': ('Wächter akzeptiert leere content.js und leere verwiesene Skripte (beide Prüfungen entfernt)',
                   [NEW['H1N-EMPTY'][1][0], NOREF], ['h1ng'],
                   [('h1ng', 'Wächter: content.js leer (0 Byte) → Befund'), ('h1ng', 'Wächter: manifest.json verweist auf leeres Skript → Befund')]),
})
H.WT_ACT['H1N-EMPTYx'] = 'Bau'
for k, (desc, edits, testers, expect) in NEW.items():
    P.M[k] = (edits, [])
    P.PLAN[k] = (testers, [])
    P.EXPECT[k] = expect
NEW_IDS = list(NEW)
P.ALL_IDS = H.DEV + H.H1_IDS + NEW_IDS
# Aktivierung im Worktree: Bau/Wächter (nur Produktbau) und Firefox-Dateien (nicht Teil der Chrome-Testfassung)
H.WT_ACT.update({'H1N-FFP': 'Firefox', 'H1N-EMPTY': 'Bau', 'H1N-GEXC': 'Bau', 'H1N-STALE': 'Bau', 'H1N-MANI': 'Bau'})
DESC = {k: v[0] for k, v in list(H.H1.items()) + list(NEW.items())}


def orig_absent():
    out = {}
    for k, edits in ORIGINAL.items():
        out[k] = []
        for f, a, b in edits:
            t = subprocess.run(['git', '-C', P.REPO, 'show', H.END + ':' + f], capture_output=True, text=True).stdout
            out[k].append({'file': f, 'original': a[:80], 'countInEnd': t.count(a)})
    return out


if __name__ == '__main__':
    if not H.END:
        raise SystemExit('H1_END fehlt (Endstand, gegen den mutiert wird)')
    ids = sys.argv[1:]
    if ids == ['ORIG']:
        print(json.dumps(orig_absent(), ensure_ascii=False, indent=1))
        raise SystemExit(0)
    if ids == ['EVAL']:
        orig_finish = P.finish

        def finish(m, res):
            if m in H.WT_ACT and os.path.exists(P.S + '/logs/mut/' + m + '/diff.patch'):
                res['activation'] = H.diff_activation(m)
            return orig_finish(m, res)
        P.finish = finish
        P.reeval()
        raise SystemExit(0)
    ids = {'ALL': ['CTRL'] + H.DEV + H.H1_IDS + NEW_IDS, 'DEV': H.DEV, 'H1': H.H1_IDS, 'NEW': NEW_IDS}.get(' '.join(ids), ids)
    for mid in ids:
        H.run(mid)
