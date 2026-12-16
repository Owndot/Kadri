"""H1 Mutationsprüfer (Auftrag H1 §8): die 51 Entwicklermutationen des P0-B-Prüfers (tests/p0b_mutation_check.py, UNVERÄNDERT
eingebunden: Maschinerie, Texte, Prüfer, benannte Zusicherungen) gegen den H1-Endstand, vier davon als semantische Ports, plus
neue H1-Mutationen für die Cookie-Vertrauensgrenze (P2-2/P3-2), die Nutzerinteraktion (P3-1) und den Produktartefakt-Wächter.
Die Auditmutationen Y1–Y9 laufen mit dem unveränderten Auditprüfer y_own_mutations.py (siehe Bericht), nicht hier.

Bewertung wie P0-B (§10): ERKANNT nur, wenn eine im Voraus benannte Zusicherung (Prüfer + Namenspräfix) im unmutierten
Kontrolllauf (CTRL, derselbe Endstand) OK ist und im aktivierten Mutanten als FAIL erscheint. Absturz, Zeitgrenze, fremde
FAILs oder schon in der Kontrolle bestehende FAILs zählen nicht. Je Mutation: Wegwerf-Worktree des Endstands, exakte
Textersetzung (jede genau 1×), Diff + SHA-256, Aktivierungsnachweis (Worktree UND gebaute Testfassung; für Bau-/Wächter-
Mutationen: Worktree, da sie nur den Bau der Produktfassung betreffen), Prüfer, danach Aufräumen. Keine Mutation in Commits.

PORT (H1 hat die Stelle umgebaut, der Originaltext kommt im Endstand nicht mehr vor – der Prüfer weist das je Lauf nach):
  M8   Original: „credentials: m.anonymous ? 'omit' : 'include'“ → Probe immer angemeldet. Port: dieselbe Schwächung auf der
       zentralen Entscheidung („credentials: session ? …“ → „(session || probe) ? …“); Site-Prüfung entfällt wie im Original.
  MB2  Original: „function firstPartyContext(sender, from) {“ + return true. Port: neue Signatur „firstPartyContext(sender)“.
  MA3  Original: Zeile „if (sender.origin === 'null') return false;“ entfernt. Port: Teilbedingung „|| sender.origin === 'null'“
       in senderDocument entfernt. Erwartung (vorab): ÄQUIVALENT – der neue Origin-Abgleich (d.origin !== sender.origin)
       lehnt 'null' zusätzlich ab (eine http(s)-Adresse hat nie die Origin 'null'); beide zusammen entfernt H1-O1.
  MA5  Original: „…concat(STRIP);“ → ohne STRIP. Port: „…concat(STRIP, STRIP_PLAIN);“ → „…concat(STRIP_PLAIN);“ (übrige zwei
       Ersetzungen unverändert).

Aufruf (aus dem Repository; e2e-Prüfer nutzen feste Ports – parallele Läufe nur in getrennten Netz-Namespaces):
  AUDIT_DIR=<dir> H1_END=<commit> python3 tests/h1_mutation_check.py CTRL | <ID> [<ID> …] | ALL | DEV | H1 | ORIG | EVAL
ORIG weist für die Ports nach, dass der Originaltext im Endstand fehlt (ohne Lauf). Protokolle: AUDIT_DIR/logs/mut/<ID>/."""
import json, os, subprocess, sys

END = os.environ.get('H1_END', '')
os.environ['P0B_END'] = END
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p0b_mutation_check as P   # noqa: E402  (Maschinerie unverändert)

BG, FF, C100, C260 = P.BG, 'firefox/background.js', 'src/100-knopf-oberflaeche.js', 'src/260-player-schliessen.js'
PRE, BUILD, GUARD = 'chrome/prelude.js', 'tools/build.js', 'tools/artifact-guard.js'

P.TESTERS.update({
    'h1ctx': ('node', 'tests/h1_bridge_context_check.js', BG),
    'h1ctxff': ('node', 'tests/h1_bridge_context_check.js', FF),
    'guard': ('node', 'tests/guard_check.js', BG),
    'h1guard': ('nodewt', 'tests/h1_artifact_guard_check.js'),
    'h1ck': ('e2e', 'test_h1_cookie_context_ext.py', False),
    'h1tap': ('e2e', 'test_h1_trusted_tap_ext.py', False),
})

# ---------- Ports (Originaltexte zum Nachweis, dass sie im Endstand fehlen) ----------
ORIGINAL = {k: P.M[k][0] for k in ('M8', 'MB2', 'MA3', 'MA5')}
P.M['M8'] = ([(BG, "if (m.anonymous || !m.site || baseDomain(a.hostname) !== baseDomain(b.hostname)) return 'andere Site';", ""),
              (BG, "credentials: session ? 'include' : 'omit'", "credentials: (session || probe) ? 'include' : 'omit'")], [])
P.M['MB2'] = ([(BG, "function firstPartyContext(sender) {\n", "function firstPartyContext(sender) {\n  return true;\n")], [])
P.M['MA3'] = ([(BG, "  if (typeof sender.url !== 'string' || typeof sender.origin !== 'string' || sender.origin === 'null') return null;",
                "  if (typeof sender.url !== 'string' || typeof sender.origin !== 'string') return null;")], [])
P.M['MA5'] = ([(BG, "    const want = NET_RULES.map((r) => r.id).concat(STRIP, STRIP_PLAIN);", "    const want = NET_RULES.map((r) => r.id).concat(STRIP_PLAIN);"),
               (BG, "        addRules: NET_RULES.concat(stripRule()),\n", "        addRules: NET_RULES,\n"),
               (BG, "          NET_RULES.concat(stripRule()).every(", "          NET_RULES.every(")], [])
PORTS = {'M8', 'MB2', 'MA3', 'MA5'}
# Ports: zusätzlich der H1-Kontextprüfer (Erwartungen des Originals bleiben unverändert benannt)
for k in ('M8', 'MB2', 'MA3'):
    P.PLAN[k] = (P.PLAN[k][0] + ['h1ctx'], [])
P.EXPECT['MB2'] = P.EXPECT['MB2'] + [('h1ctx', 'iframe derselben Origin, Zweck attachment-probe → keine Sitzung')]

# ---------- neue H1-Mutationen ----------
CTX_IFRAME = 'iframe A unter fremder Hauptseite B (A→B), Zweck attachment-probe → keine Sitzung'
H1 = {
    # P2-2: zentrale Grenze fehlt – jede Anfrage, die eine Sitzung wollte, erhält sie
    'H1-G1': ('zentrale Sitzungsgrenze fehlt (Sitzung, sobald der Aufrufer sie will)',
              [(BG, "    const session = !no && sessionAllowed(m, port.sender);", "    const session = !no && asked;")],
              ['h1ctx', 'guard', 'h1ck'],
              [('h1ctx', CTX_IFRAME), ('h1ctx', 'Zweck leer aus dem Hauptfenster → anonym (omit)'),
               ('h1ck', 'P2-2: iframe A unter fremder Hauptseite B (https), Zweck "subtitle" → keine Cookies beim Server')]),
    'H1-G2': ('Zweck-Umgehung: jeder (auch leere/unbekannte) Zweck darf die Sitzung mitnehmen',
              [(BG, "  if (m.anonymous === true || typeof m.purpose !== 'string' || !Object.prototype.hasOwnProperty.call(SESSION_PURPOSES, m.purpose)) return false;",
                "  if (m.anonymous === true) return false;")],
              ['h1ctx', 'h1ck'],
              [('h1ctx', 'Zweck leer aus dem Hauptfenster → anonym (omit)'), ('h1ctx', 'Zweck unbekannt aus dem Hauptfenster → anonym (omit)'),
               ('h1ck', 'P2-2: Hauptfenster https (Erstkontext), Zweck "" → keine Cookies beim Server')]),
    'H1-G3': ('Diagnose „mit Browsersitzung“ fällt außerhalb des Erstkontexts auf anonym zurück statt abgelehnt zu werden',
              [(BG, "    if (!no && !session && asked && SESSION_PURPOSES[m.purpose] === 'refuse') no = 'keine Sitzung in diesem Kontext';\n", "")],
              ['h1ctx', 'h1ck'],
              [('h1ctx', 'iframe A unter fremder Hauptseite B (A→B), Diagnose „mit Browsersitzung“ → gar keine Anfrage'),
               ('h1ck', 'P2-2: iframe A unter fremder Hauptseite B (https), Diagnose „mit Browsersitzung“ → keine Anfrage')]),
    # P3-2: Absenderangaben
    'H1-O1': ('Origin-Prüfung fehlt (opake Herkunft und Abgleich Origin ↔ Dokumentadresse entfernt)',
              [(BG, "  if (typeof sender.url !== 'string' || typeof sender.origin !== 'string' || sender.origin === 'null') return null;",
                "  if (typeof sender.url !== 'string' || typeof sender.origin !== 'string') return null;"),
               (BG, "  if (d.origin !== sender.origin) return null;   // Origin mit der Adresse abgleichen (nicht nur die Site)\n", "")],
              ['h1ctx', 'probe', 'h1ck'],
              [('h1ctx', 'opakes Hauptfenster (CSP sandbox, origin "null"), Zweck attachment-probe → keine Sitzung'),
               ('probe', 'B-2 Typprobe abgelehnt ohne Abruf: Hauptfenster mit opaker Herkunft'),
               ('h1ck', 'P2-2: opakes Hauptfenster (CSP sandbox, https), Zweck "subtitle" → keine Cookies beim Server')]),
    'H1-O2': ('inkonsistente Origin akzeptiert (Abgleich Origin ↔ Dokumentadresse entfernt, opak bleibt abgelehnt)',
              [(BG, "  if (d.origin !== sender.origin) return null;   // Origin mit der Adresse abgleichen (nicht nur die Site)\n", "")],
              ['h1ctx'],
              [('h1ctx', 'origin einer anderen Site als sender.url, Zweck attachment-probe → keine Sitzung'),
               ('h1ctx', 'origin derselben Site, andere Origin als sender.url, Zweck attachment-probe → keine Sitzung')]),
    'H1-L1': ('Lebenszyklus-Prüfung fehlt (prerender, Back/Forward-Cache, Entladen gelten als aktiv)',
              [(BG, "  if (sender.documentLifecycle !== 'active') return null;\n", "")],
              ['h1ctx'],
              [('h1ctx', 'documentLifecycle prerender, Zweck attachment-probe → keine Sitzung'),
               ('h1ctx', 'documentLifecycle cached (Back/Forward-Cache), Zweck attachment-probe → keine Sitzung')]),
    'H1-U1': ('URL-Prüfung fehlt: Rückfall auf die Tab-Adresse, wenn sender.url fehlt',
              [(BG, "  if (typeof sender.url !== 'string' || typeof sender.origin !== 'string' || sender.origin === 'null') return null;",
                "  if (typeof sender.origin !== 'string' || sender.origin === 'null') return null;"),
               (BG, "  try { d = new URL(sender.url); } catch (e) { return null; }", "  try { d = new URL(sender.url || tab.url); } catch (e) { return null; }"),
               # (H1-Abschluss: Port in sessionRefusal)
               (BG, "  try { d = new URL(sender && typeof sender.url === 'string' ? sender.url : ''); u = new URL(m.url); } catch (e) { return 'Dokument unbekannt'; }",
                "  try { d = new URL(sender && typeof sender.url === 'string' ? sender.url : sender.tab.url); u = new URL(m.url); } catch (e) { return 'Dokument unbekannt'; }"),
               (BG, "    const from = port.sender && typeof port.sender.url === 'string' ? port.sender.url : '';",
                "    const from = (port.sender && (port.sender.url || (port.sender.tab && port.sender.tab.url))) || '';")],
              ['h1ctx'],
              [('h1ctx', 'Hauptfenster ohne sender.url (kein Rückfall auf tab.url), Zweck attachment-probe → keine Sitzung')]),
    'H1-T1': ('Tab-Abgleich nur über die Site statt die Origin (Navigation/inkonsistenter Schnappschuss derselben Site)',
              [(BG, "  return t.origin === d.origin;\n", "  return baseDomain(t.hostname) === baseDomain(d.hostname);\n")],
              ['h1ctx'],
              [('h1ctx', 'Tab-Adresse dieselbe Site, andere Origin, Zweck attachment-probe → keine Sitzung')]),
    'H1-F1': ('Frame-Prüfung fehlt (eingebettete Dokumente mit Tab derselben Origin gelten als Erstkontext)',
              [(BG, "  if (!d || sender.frameId !== 0) return false;", "  if (!d) return false;")],
              ['h1ctx', 'probe', 'h1ck'],
              [('h1ctx', 'iframe derselben Origin, Zweck attachment-probe → keine Sitzung'),
               ('h1ck', 'P2-2: verschachtelt A→B→A (https), Zweck "subtitle" → keine Cookies beim Server')]),
    'H1-R1': ('Weiterleitungs-Umgehung: keine Streichregel für http-Schritte während einer https-Sitzung (Regel 81)',
              [(BG, "addRules: [stripRule()].concat(plain.length ? [plainRule(plain)] : [])", "addRules: [stripRule()]")],
              ['h1ctx', 'h1ck'],
              [('h1ctx', 'https-Sitzung: während der Kopfphase entfernt eine Regel Cookie/Authorization für http-Schritte zur selben Site'),
               ('h1ck', 'P2-2 Weiterleitung https → http derselben Site (Herabstufung): Zielschritt mit genau []')]),
    'H1-C1': ('Cookie-/Anmelde-Köpfe des Aufrufers werden weitergereicht (Authorization als Ersatzsitzung)',
              [(BG, " else if (CRED_HEADERS.test(k)) delete headers[k];", "")],
              ['h1ctx'],
              [('h1ctx', 'Aufrufer-Köpfe Authorization/Cookie/Proxy-Authorization/Cookie2 (iframe) werden nicht gesendet')]),
    'H1-N1': ('Port-/Navigations-Wettlauf: Trennen des Ports bricht die wartende Anfrage nicht ab',
              [(BG, "  port.onDisconnect.addListener(() => { gone = true; ac.abort(); clearTimeout(tm); clearTimeout(phaseTimer); });",
                "  port.onDisconnect.addListener(() => { gone = true; clearTimeout(tm); clearTimeout(phaseTimer); });")],
              ['h1ck'],
              [('h1ck', 'P3-2 Navigation zwischen Port/Anfrage und Abruf')]),
    'H1-FF': ('Firefox: zentrale Sitzungsgrenze fehlt',
              [(FF, "    const session = !no && sessionAllowed(m, port.sender);", "    const session = !no && asked;")],
              ['h1ctxff'],
              [('h1ctxff', 'Firefox: Hauptfenster mit Firefox-Absenderangaben (ohne origin/documentLifecycle), Zweck "subtitle" → keine Sitzung'),
               ('h1ctxff', CTX_IFRAME)]),
    # P3-1: Nutzerinteraktion und Produktartefakt
    'H1-I1': ('Nutzerinteraktion nicht geprüft: jeder Klick auf Kadris Knopf (auch synthetisch) gibt die angemeldete Probe frei',
              [(C100, "onPlayerTap(!!e && e.isTrusted === true)", "onPlayerTap(true)")],
              ['h1tap'],
              [('h1tap', 'P3-1 synthetisch (offene Testoberfläche): HTMLElement.click() auf Kadris Knopf → keine angemeldete Typprobe'),
               ('h1tap', 'P3-1 synthetisch (offene Testoberfläche): Zeiger-/Mausfolge')]),
    'H1-I2': ('Nutzerinteraktion im Player-Öffner ignoriert (userTap immer wahr)',
              [(C260, "openBrowserPlayer(v, { userTap: trusted === true })", "openBrowserPlayer(v, { userTap: true })")],
              ['h1tap'],
              [('h1tap', 'P3-1 synthetisch (offene Testoberfläche): HTMLElement.click() auf Kadris Knopf → keine angemeldete Typprobe')]),
    'H1-A1': ('Testöffnungen in der Produktfassung (offenes Shadow-DOM, Markierung, Seitenbrücke auch ohne --test)',
              [(BUILD, "  if (test) {\n    // nur für die Tests: Oberfläche", "  if (true) {\n    // nur für die Tests: Oberfläche")],
              ['h1guard'],
              [('h1guard', 'Produktfassung dieses Arbeitsbaums: Bau gelingt')]),
    'H1-A2': ('Bauwächter fehlt und Testöffnungen in der Produktfassung (Auslieferung mit offenem Shadow-DOM)',
              [(BUILD, "  if (test) {\n    // nur für die Tests: Oberfläche", "  if (true) {\n    // nur für die Tests: Oberfläche"),
               (BUILD, "  if (!test) {\n    const bad = require(", "  if (false) {\n    const bad = require(")],
              ['h1guard'],
              [('h1guard', 'Produktfassung dieses Arbeitsbaums: unabhängig gezählt ohne Testmerkmale')]),
    'H1-A3': ('Bauwächter nicht eingebunden (Bau aus verunreinigter Quelle läuft durch)',
              [(BUILD, "  if (!test) {\n    const bad = require(", "  if (false) {\n    const bad = require(")],
              ['h1guard'],
              [('h1guard', 'Bau (build_unpacked, Produktfassung) aus Quelle mit „offenes Shadow-DOM in der Quelle“'),
               ('h1guard', 'Bau (tools/build.js, vollständig) aus Quelle mit „offenes Shadow-DOM in der Quelle“')]),
    'H1-A4': ('Wächter abgeschwächt: offenes Shadow-DOM und Shadow-Zählung nicht geprüft',
              [(GUARD, "    if (closed !== 1 || all !== 1) out.push(", "    if (false) out.push("),
               (GUARD, "  ['offenes Shadow-DOM', /attachShadow\\s*\\(\\s*\\{\\s*mode\\s*:\\s*['\"`]open['\"`]/],\n", "")],
              ['h1guard'],
              [('h1guard', 'Verunreinigung „offenes statt geschlossenes Shadow-DOM in content.js“ → Wächter meldet Befund'),
               ('h1guard', 'Positivkontrolle Testfassung: offenes Shadow-DOM erkannt')]),
}
# Ergänzung nach Lauf 1: M2, M8 und M10 sind seit H1 äquivalent – die Typprobe ist ein 'refuse'-Zweck und wird ohne zulässige
# Sitzung gar nicht ausgeführt. Site: dreifach geschützt (typeProbeRefusal; guard() setzt für fremde Sites m.anonymous, schon
# an der Basis; sessionAllowed vergleicht die Site). Schema: doppelt (typeProbeRefusal; sessionAllowed). Belegt durch: S1/S2
# entfernen nur die neue Prüfung (S1 bleibt wegen guard() äquivalent), S1g zusätzlich die guard()-Zeile, M2x/M8x/M10x alle
# Stellen (Originalersetzungen von M2/M8/M10 + S1+G bzw. S2).
# (H1 A2-1: Zielprüfung heißt jetzt inSessionBoundary – dieselbe Schwächung: Site-Prüfung des Ziels entfernt)
# (H1-Abschluss: die Prüfungen stehen in sessionRefusal – Port: dieselben Zeilen dort entfernt)
S1 = (BG, "  if (!inSessionBoundary(site, u.hostname)) return 'Ziel außerhalb der Sitzungsgrenze';\n", "")
S2 = (BG, "  if (u.protocol !== d.protocol) return 'Ziel außerhalb der Sitzungsgrenze (Schema)';\n", "")
G = (BG, "  if (!site || baseDomain(site) !== baseDomain(u.hostname)) m.anonymous = true;\n", "")
H1.update({
    'H1-S1': ('zentrale Grenze: Site-Prüfung des Ziels fehlt (Typprobe weiter durch typeProbeRefusal geschützt)', [S1], ['h1ctx', 'probe'],
              [('h1ctx', 'Ziel fremde Site → keine Sitzung'), ('h1ctx', 'Ziel PSL: github.io-Nachbar → keine Sitzung')]),
    'H1-S1g': ('Site-Prüfung in sessionAllowed und anonym-Setzung für fremde Sites in guard() entfernt', [S1, G], ['h1ctx', 'probe'],
               [('h1ctx', 'Ziel fremde Site → keine Sitzung'), ('h1ctx', 'Ziel PSL: github.io-Nachbar → keine Sitzung')]),
    'H1-S2': ('zentrale Grenze: Schema-Prüfung des Ziels fehlt', [S2], ['h1ctx', 'probe'],
              [('h1ctx', 'Ziel https-Dokument → http-Ziel derselben Site → keine Sitzung')]),
    'M2x': ('M2 (Original) + H1-S1g: Site-Prüfung an allen drei Stellen entfernt', P.M['M2'][0] + [S1, G], ['probe', 'atpe', 'h1ctx'],
            P.EXPECT['M2'] + [('h1ctx', 'Ziel fremde Site → keine Sitzung')]),
    'M8x': ('M8 (Port) + H1-S1g', P.M['M8'][0] + [S1, G], ['probe', 'h1ctx'], P.EXPECT['M8'] + [('h1ctx', 'Ziel fremde Site → keine Sitzung')]),
    'M10x': ('M10 (Original) + H1-S2: Schema-Prüfung in beiden Stellen entfernt', P.M['M10'][0] + [S2], ['probe', 'h1ctx'],
             P.EXPECT['M10'] + [('h1ctx', 'Ziel https-Dokument → http-Ziel derselben Site → keine Sitzung')]),
})
for k, (desc, edits, testers, expect) in H1.items():
    P.M[k] = (edits, [])
    P.PLAN[k] = (testers, [])
    P.EXPECT[k] = expect
H1_IDS = list(H1)
DEV = list(P.ALL_IDS)
P.ALL_IDS = DEV + H1_IDS   # CTRL führt alle Prüfer aller Mutationen aus
# Aktivierung im Worktree statt in der gebauten Chrome-Testfassung: Bau-/Wächtermutationen wirken nur auf den Produktbau
# (h1guard baut selbst), der Firefox-Hintergrund ist nicht Teil der Chrome-Testfassung (h1ctxff liest ihn aus dem Worktree).
WT_ACT = {'H1-A1': 'Bau', 'H1-A2': 'Bau', 'H1-A3': 'Bau', 'H1-A4': 'Bau', 'H1-FF': 'Firefox'}

def orig_absent():
    """Nachweis für die Ports: Originaltext im Endstand nicht (genau einmal) vorhanden."""
    out = {}
    for k, edits in ORIGINAL.items():
        out[k] = []
        for f, a, b in edits:
            t = subprocess.run(['git', '-C', P.REPO, 'show', END + ':' + f], capture_output=True, text=True).stdout
            out[k].append({'file': f, 'original': a[:80], 'countInEnd': t.count(a)})
    return out


_run = P.run


def diff_activation(mid):
    """Aktivierung aus dem Diff des Worktrees: jede Ersetzung erscheint als hinzugefügte (bzw. bei Löschung entfernte) Zeile."""
    d = open(P.S + '/logs/mut/' + mid + '/diff.patch', encoding='utf-8').read().splitlines()
    plus = [l[1:] for l in d if l.startswith('+') and not l.startswith('+++')]
    minus = [l[1:] for l in d if l.startswith('-') and not l.startswith('---')]
    act = {}
    for i, (f, a, b) in enumerate(P.M[mid][0]):
        al, bl = a.split('\n'), b.split('\n')
        changed = [x for x in bl if x.strip() and x not in al] if b else [x for x in al if x.strip() and x not in bl]
        probe = changed[0].strip() if changed else ''
        act[f + ':' + str(i)] = bool(probe) and any(probe in l for l in (plus if b else minus))
    return act


def run(mid):
    if mid not in WT_ACT:
        return _run(mid)
    orig_finish = P.finish

    def finish(m, res):
        if m == mid:
            res['activation'] = diff_activation(mid)
            res['activationNote'] = ('Bau-/Wächtermutation: Aktivierung im Worktree-Diff; die Wirkung auf die Produktfassung prüft h1guard'
                                     if WT_ACT[mid] == 'Bau' else 'Firefox-Hintergrund: Aktivierung im Worktree-Diff; h1ctxff prüft firefox/background.js des Worktrees')
        return orig_finish(m, res)
    P.finish = finish
    try:
        _run(mid)
    finally:
        P.finish = orig_finish

if __name__ == '__main__':
    if not END:
        raise SystemExit('H1_END fehlt (Endstand, gegen den mutiert wird)')
    ids = sys.argv[1:]
    if ids == ['ORIG']:
        print(json.dumps(orig_absent(), ensure_ascii=False, indent=1))
        raise SystemExit(0)
    if ids == ['EVAL']:
        orig_finish = P.finish

        def finish(m, res):
            if m in WT_ACT and os.path.exists(P.S + '/logs/mut/' + m + '/diff.patch'):
                res['activation'] = diff_activation(m)
            return orig_finish(m, res)
        P.finish = finish
        P.reeval()
        raise SystemExit(0)
    ids = {'ALL': ['CTRL'] + DEV + H1_IDS, 'DEV': DEV, 'H1': H1_IDS}.get(' '.join(ids), ids)
    for mid in ids:
        run(mid)
