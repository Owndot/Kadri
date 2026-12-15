"""Unabhängiges H1-Audit: eigene Mutationen Z1–Z13 gegen den veröffentlichten Stand (dc5ddf7), ausschließlich mit EIGENEN
Prüfern (a_bridge_probe.js, a_guard_edges.js, a_hops_e2e.py, a_swstop_e2e.py, a_tap_synth_e2e.py, a_prod_ui_e2e.py).
Ablauf je Mutation: Wegwerf-Worktree (git worktree add --detach), exakte Ersetzung GENAU 1× (sonst Abbruch), Diff + SHA-256,
vollständiger Bau (node tools/build.js --test --test-firefox), Aktivierung (neuer Text in Quelle UND im gebauten Artefakt, wo
gebaut wird), Prüfer, Aufräumen (Worktree weg, nicht mehr in `git worktree list`).
ERKANNT nur, wenn eine VORAB benannte Zusicherung (Namenspräfix) im unmutierten Kontrolllauf (CTRL) OK ist und im Mutanten
als FAIL erscheint. Ein INVALID/Timeout/Absturz zählt weder als erkannt noch als überlebt (Status UNVOLLSTÄNDIG).
  python3 z_own_mutations.py <kadri-repo> <commit> <ausgabeordner> CTRL|<ID> [...]|ALL     (im eigenen Netz-Namespace)
"""
import hashlib, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO, END, OUT = os.path.abspath(sys.argv[1]), sys.argv[2], os.path.abspath(sys.argv[3])
BG, PRE100, GUARD, BUILD = 'chrome/background.js', 'src/100-knopf-oberflaeche.js', 'tools/artifact-guard.js', 'tools/build.js'

TESTERS = {   # name: (art, Skript, Fassung)
    'probe': ('node', 'a_bridge_probe.js', 'chrome'),
    'guard': ('node', 'a_guard_edges.js', None),
    'hops': ('py', 'a_hops_e2e.py', 'test'),
    'swstop': ('py', 'a_swstop_e2e.py', 'test'),
    'tap': ('py', 'a_tap_synth_e2e.py', 'test'),
    'ui': ('py', 'a_prod_ui_e2e.py', 'chrome'),
}
# id: (Beschreibung, [(Datei, alt, neu)], [Prüfer], [(Prüfer, erwartete FAIL-Zusicherung (Präfix))], gebautes Artefakt zur Aktivierungsprüfung)
M = {
    'Z1': ('P3-2 Dokument-Lebenszyklus nicht geprüft (prerender/cached/pending_deletion gelten als aktiv)',
           [(BG, "  if (sender.documentLifecycle !== 'active') return null;\n", "")],
           ['probe'], [('probe', 'P3-2 documentLifecycle prerender → keine Sitzung'), ('probe', 'P3-2 documentLifecycle cached → keine Sitzung'),
                       ('probe', 'P3-2 documentLifecycle pending_deletion → keine Sitzung')], 'test/background.js'),
    'Z2': ('P2-2 anonyme Ablehnung für refuse-Zwecke entfernt (Diagnose C läuft im Fremdkontext anonym statt abgelehnt)',
           [(BG, "    if (!no && !session && asked && SESSION_PURPOSES[m.purpose] === 'refuse') no = 'keine Sitzung in diesem Kontext';\n", "")],
           ['probe'], [('probe', 'P3-2 iframe frameId 4 (sonst vollständig, Tab derselben Origin) → Diagnose C: kein Abruf'),
                       ('probe', 'P3-2 documentLifecycle prerender → Diagnose C: kein Abruf')], 'test/background.js'),
    'Z3': ('Regel 81: Aufräumen verwaister Regel 81 nach SW-Neustart entfernt (netGuard entfernt/prüft 81 nicht mehr)',
           [(BG, "const want = NET_RULES.map((r) => r.id).concat(STRIP, STRIP_PLAIN, BOUND_IDS);", "const want = NET_RULES.map((r) => r.id).concat(STRIP, BOUND_IDS);"),
            (BG, "(r.id >= 1000 && r.id <= 900000) || r.id === STRIP_PLAIN || BOUND_IDS.includes(r.id)) &&", "(r.id >= 1000 && r.id <= 900000) || BOUND_IDS.includes(r.id)) &&")],
           ['probe', 'swstop'], [('probe', 'Neustart: hängende Regel 81'), ('swstop', 'Runde 0: nach dem Neustart keine Regel 81')], 'test/background.js'),
    'Z4': ('Abbruch zwischen Freigabe (Regel 80/81) und Senden wirkungslos: fetch ohne AbortSignal',
           [(BG, "credentials: session ? 'include' : 'omit', signal: ac.signal, redirect:", "credentials: session ? 'include' : 'omit', redirect:")],
           ['probe'], [('probe', 'Lebensdauer: Trennung während der DNR-Installation (Regel 80/81) → keine gesendete Anfrage'),
                       ('probe', 'Lebensdauer: Trennung nach der DNR-Installation, vor Referer-Regel → keine gesendete Anfrage')], 'test/background.js'),
    'Z5': ('Regel 81 wird nie gesetzt (https→http-Schritt derselben Site trägt wieder Cookies)',
           [(BG, "const want = [stripRule()].concat(plain.length ? [plainRule(plain)] : [], boundRules());", "const want = [stripRule()].concat([], boundRules());")],
           ['probe', 'hops'], [('probe', 'Regel 81 während der Kopfphase'), ('hops', 'Weiterleitung https→http dieselbe Site Schritt 2')], 'test/background.js'),
    'Z6': ('P3-1 Quellbindung des Tipps entfernt: jeder Klick auf Kadris Knopf gilt als echt',
           [(PRE100, "onPlayerTap(!!e && e.isTrusted === true);", "onPlayerTap(true);")],
           ['tap'], [('tap', 'P3-1 synthetisch auf dem Knopf: HTMLElement.click()'), ('tap', 'P3-1 synthetisch auf dem Knopf: dispatchEvent MouseEvent click')],
           'test/content.js'),
    'Z7': ('Artefaktwächter: Muster für offenes Shadow-DOM nur noch mit einfachen Anführungszeichen',
           [(GUARD, "/attachShadow\\s*\\(\\s*\\{\\s*mode\\s*:\\s*['\"`]open['\"`]/", "/attachShadow\\s*\\(\\s*\\{\\s*mode\\s*:\\s*'open'/")],
           ['guard'], [('guard', 'offen mit doppelten Anführungszeichen mode:"open" → abgewiesen'),
                       ('guard', 'offenes Shadow-DOM in sub.js mit doppelten Anführungszeichen mode:"open" → abgewiesen')], None),
    'Z8': ('P3-2 Tab-Origin-Abgleich im Erstkontext entfernt (Hauptfenster gilt unabhängig von der Tab-Adresse)',
           [(BG, "  return t.origin === d.origin;\n}", "  return true;\n}")],
           ['probe'], [('probe', 'P3-2 Tab-Adresse andere Origin derselben Site → keine Sitzung'), ('probe', 'P3-2 tab.url about:blank → keine Sitzung')],
           'test/background.js'),
    'Z9': ('Aufräumen nach der Kopfphase entfernt: Ausnahme in Regel 80 und Regel 81 bleiben nach dem Abruf stehen',
           [(BG, "        credSites.clear();\n        await stripUpdate();\n        unlock(true);", "        unlock(true);")],
           ['probe', 'hops'], [('probe', 'Positiv: nach dem Abruf Regel 80 ohne Ausnahme, keine Regel 81'), ('probe', 'Regel 81 nach der Kopfphase entfernt'),
                               ('hops', 'Körperphase (M9): Regeln während des Körpers ohne Ausnahme/Regel 81')], 'test/background.js'),
    'Z10': ('P3-2 Lebenszyklus nur teilweise geprüft: nur prerender abgelehnt (Back/Forward-Cache und Entladen gelten als aktiv)',
           [(BG, "  if (sender.documentLifecycle !== 'active') return null;\n", "  if (sender.documentLifecycle === 'prerender') return null;\n")],
           ['probe'], [('probe', 'P3-2 documentLifecycle cached → keine Sitzung'), ('probe', 'P3-2 documentLifecycle pending_deletion → keine Sitzung'),
                       ('probe', 'P3-2 documentLifecycle fehlt → keine Sitzung')], 'test/background.js'),
    'Z11': ('P2-2 Zweck „diagnose“ als anon statt refuse eingestuft (Diagnose C läuft außerhalb des Erstkontexts anonym und gilt als „mit Sitzung“)',
           [(BG, "diagnose: 'refuse'", "diagnose: 'anon'")],
           ['probe'], [('probe', 'P3-2 iframe frameId 4 (sonst vollständig, Tab derselben Origin) → Diagnose C: kein Abruf'),
                       ('probe', 'P3-2 tab.url about:blank → Diagnose C: kein Abruf')], 'test/background.js'),
    'Z12': ('Regel 81 an das falsche Dokumentschema gebunden (nur für http-Dokumente statt für https-Sitzungen)',
           [(BG, "const plain = Array.from(credSites).filter((e) => e[1] === 'https:')", "const plain = Array.from(credSites).filter((e) => e[1] === 'http:')")],
           ['probe', 'hops'], [('probe', 'Regel 81 während der Kopfphase'), ('hops', 'Weiterleitung https→http dieselbe Site Schritt 2')], 'test/background.js'),
    'Z13': ('P3-1 Quellbindung im Player-Öffner gelockert: jeder übergebene Wert (auch false) gilt als echter Tipp',
           [('src/260-player-schliessen.js', "openBrowserPlayer(v, { userTap: trusted === true });", "openBrowserPlayer(v, { userTap: trusted !== undefined });")],
           ['tap'], [('tap', 'P3-1 synthetisch auf dem Knopf: HTMLElement.click()'), ('tap', 'P3-1 synthetisch auf dem Knopf: dispatchEvent MouseEvent click')],
           'test/content.js'),
}

def sh(cmd, **k): return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **k)

def run_testers(wt, names, ld):
    out = {}
    for n in names:
        kind, script, ext = TESTERS[n]
        try:
            if kind == 'node':
                args = ['node', os.path.join(HERE, script), wt] + ([ext] if ext else [])
                r = sh(args, timeout=900)
            else:
                r = sh('cd %s && KADRI_EXT=%s/dist/%s KADRI_CHROMIUM=/opt/pw-browsers/chromium timeout -k 10 1500 xvfb-run -a python3 -u %s'
                       % (HERE, wt, ext, script), timeout=1600)
            txt, code = r.stdout + r.stderr, r.returncode
        except subprocess.TimeoutExpired as e:
            txt, code = 'TIMEOUT ' + str(e), 124
        open(ld + '/' + n + '.log', 'w', encoding='utf-8').write(txt)
        lines = txt.splitlines()
        out[n] = {'exit': code, 'ergebnis': ([l for l in lines if l.startswith('ERGEBNIS')] or [None])[-1],
                  'fails': [l[:240] for l in lines if l.startswith('FAIL')], 'oks': [l[:240] for l in lines if l.startswith('OK')],
                  'invalid': [l[:240] for l in lines if l.startswith('INVALID')]}
    return out

def match(lines, prefix): return [l for l in lines if l[5:].startswith(prefix)]

def main():
    ids = sys.argv[4:]
    if ids == ['ALL']: ids = ['CTRL'] + list(M)
    os.makedirs(OUT, exist_ok=True)
    for mid in ids:
        ld = os.path.join(OUT, mid); shutil.rmtree(ld, ignore_errors=True); os.makedirs(ld)
        wt = os.path.join(OUT, '.wt-' + mid)
        sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
        r = sh(['git', '-C', REPO, 'worktree', 'add', '-q', '--detach', wt, END]); assert r.returncode == 0, r.stderr
        head = sh(['git', '-C', wt, 'rev-parse', 'HEAD']).stdout.strip()
        edits = [] if mid == 'CTRL' else M[mid][1]
        for f, a, b in edits:
            p = os.path.join(wt, f); t = open(p, encoding='utf-8').read()
            assert t.count(a) == 1, (mid, f, t.count(a))
            open(p, 'w', encoding='utf-8').write(t.replace(a, b, 1))
        diff = sh(['git', '-C', wt, 'diff']).stdout
        open(ld + '/diff.patch', 'w', encoding='utf-8').write(diff)
        b = sh('cd %s && node tools/build.js --test --test-firefox' % wt, timeout=600)
        open(ld + '/build.log', 'w', encoding='utf-8').write(b.stdout + b.stderr)
        art = None if mid == 'CTRL' else M[mid][4]
        act = {}
        for i, (f, a, bb) in enumerate(edits):
            src = open(os.path.join(wt, f), encoding='utf-8').read()
            in_src = (bb in src) if bb else (a not in src)
            if art:
                built = open(os.path.join(wt, 'dist', art), encoding='utf-8').read()
                in_art = (bb in built) if bb else (a not in built)
            else:
                in_art = None
            act['%s:%d' % (f, i)] = {'quelle': in_src, 'artefakt': in_art}
        names = sorted(set(n for m in M.values() for n in m[2])) if mid == 'CTRL' else M[mid][2]
        tests = run_testers(wt, names, ld) if b.returncode == 0 else {}
        res = {'id': mid, 'commit': head, 'buildExit': b.returncode, 'diffSha256': hashlib.sha256(diff.encode()).hexdigest(), 'activation': act, 'tests': tests}
        if mid != 'CTRL':
            ctrl = json.load(open(os.path.join(OUT, 'CTRL', 'result.json')))
            exp = []
            for tn, pre in M[mid][3]:
                exp.append({'tester': tn, 'assertion': pre, 'okInControl': bool(match(ctrl['tests'].get(tn, {}).get('oks', []), pre)),
                            'failInMutant': bool(match(tests.get(tn, {}).get('fails', []), pre))})
            res['desc'] = M[mid][0]; res['expected'] = exp
            res['detected'] = any(e['okInControl'] and e['failInMutant'] for e in exp)
            res['incomplete'] = any(x['invalid'] or x['exit'] not in (0, 1) for x in tests.values()) or not tests
            res['newFailsVsControl'] = {tn: [l for l in x['fails'] if l not in set(ctrl['tests'].get(tn, {}).get('fails', []))] for tn, x in tests.items()}
        sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
        res['cleanedUp'] = not os.path.exists(wt) and wt not in sh(['git', '-C', REPO, 'worktree', 'list']).stdout
        json.dump(res, open(ld + '/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps({k: res.get(k) for k in ('id', 'commit', 'buildExit', 'diffSha256', 'activation', 'detected', 'incomplete', 'cleanedUp')}, ensure_ascii=False))
        for tn, x in tests.items():
            print('   %-7s exit %s %s %s' % (tn, x['exit'], x['ergebnis'], ('| ' + x['fails'][0][:160]) if x['fails'] else ''))
        sys.stdout.flush()

main()
