import os, shutil, subprocess, sys, json
# Gegenproben H1-Abschluss: je Mutation Kopie des Arbeitsbaums, genau eine Ersetzung (je 1x), Modellprüfer
ROOT='<repo>'; SP='<scratch>'
BG='chrome/background.js'
MUT = {
 # alter Vertrag: Sitzungsauftrag ohne darstellbare Grenze/Kontext läuft anonym (beide Ablehnungszeilen entfernt)
 'C1-anon-fallback': [(BG, "    if (!no && asked && contracted && m.anonymous === false) no = sessionRefusal(m, port.sender);\n", ""),
                      (BG, "    if (!no && asked && contracted && m.anonymous === false && !session) no = 'keine Sitzung in diesem Kontext';\n", "")],
 # nur die Grenzprüfung ersetzt (Kontextzeile bleibt): Ablehnung nur noch generisch
 'C2-no-boundary-reason': [(BG, "  if (!site || !pslBoundary(site)) return 'Sitzungsgrenze nicht darstellbar';\n", "")],
 # unklarer Wunsch läuft wieder anonym für 'anon'-Zwecke
 'C3-unclear-anon': [(BG, "    if (!no && unclear && contracted) no = 'Sitzungswunsch unklar';", "    if (!no && unclear && SESSION_PURPOSES[m.purpose] === 'refuse') no = 'Sitzungswunsch unklar';")],
 # Platzhalterknoten-Ziel nicht mehr abgelehnt
 'C4-no-target-boundary': [(BG, "  if (!inSessionBoundary(site, u.hostname)) return 'Ziel außerhalb der Sitzungsgrenze';\n", "")],
 # Rücksetzfehler wieder roh gemeldet
 'C5-reset-raw': [(BG, "        throw new Error('Schutzregeln konnten nicht zurückgesetzt werden');", "        throw e;")],
 # Oberfläche: Ablehnungstext nicht zugeordnet
 'C6-ui-text': [('src/080-helper-app.js', "    const s = sessionRefusalText(t);\n    if (s) return s;\n", "")],
}
which = sys.argv[1:] or list(MUT)
for k in which:
    d = os.path.join(SP, 'mut2', k)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns('.git', 'dist', 'node_modules'))
    for f, a, b in MUT[k]:
        p = os.path.join(d, f); s = open(p).read()
        assert s.count(a) == 1, (k, f, s.count(a)); open(p, 'w').write(s.replace(a, b))
    res = {}
    for t, arg in [('h1n_bridge_boundary_check.js', BG), ('h1p_psl_boundary_check.js', BG), ('type_probe_bridge_check.js', BG), ('h1_bridge_context_check.js', BG)]:
        r = subprocess.run(['node', 'tests/' + t, arg], cwd=d, capture_output=True, text=True)
        fails = [l for l in r.stdout.splitlines() if l.startswith('FAIL')]
        res[t] = (r.returncode, len(fails), [x[:120] for x in fails[:2]])
    print(k, json.dumps(res, ensure_ascii=False), flush=True)
