"""Re-Audit P0-B (NO-GO-Korrekturen): eigene Mutationen Y1–Y9 gegen den Endstand c525ddd, unabhängig vom
Entwickler-Mutationsprüfer (Struktur aus x_own_mutations.py, 82ffe8c, unverändert übernommen: Wegwerf-Worktree, exakte
Ersetzung genau 1×, Diff + SHA-256, Aktivierung im Worktree UND im gebauten content.js, Prüfer, Aufräumen). ERKANNT nur, wenn
eine im Voraus benannte Zusicherung (Namenspräfix) im unmutierten Kontrolllauf OK ist und im Mutanten als FAIL erscheint.
  AUDIT_DIR=<dir> python3 y_own_mutations.py <kadri-repo> <commit> CTRL|<ID> [...]|ALL
"""
import hashlib, json, os, shutil, subprocess, sys

S = os.environ['AUDIT_DIR']; REPO = os.path.abspath(sys.argv[1]); END = sys.argv[2]
A = S + '/auditchecks'
C038, C046, C060, C105, C180 = 'src/038-dash-manifest.js', 'src/046-dash-ebenen.js', 'src/060-quellen-zuordnung.js', 'src/105-download-knopf.js', 'src/180-player-bedienung.js'
FX = S + '/fx'

def T_node(rel): return ('node', rel)                    # node <wt>/<rel> <wt>
def T_mine(script, *extra): return ('mine', script) + extra  # eigener Prüfer mit <wt> als 1. Argument
def T_comp(t): return ('comp', t)
C039 = 'src/039-dash-fingerprint.js'

TESTERS = {
    'fresh': T_node('tests/dash_fresh_check.js'),
    'b3dev': T_node('tests/dash_epoch_b3_check.js'),
    'contract': T_node('tests/dash_evidence_contract_check.js'),
    'bind': T_node('tests/dash_bind_check.js'),
    'yb2': ('mine-node2', 'y_b2_fresh.js', A + '/x_b2_async.js'),
    'yb3': T_mine('y_b3_contract.py', FX + '/b1'),
    'yb4': T_mine('y_b4_projections.py', S + '/harness', A + '/y4java', A + '/y4m'),
    'xb3': T_mine('x_b3_epoch.py', FX + '/b1'),
    'xb4': T_mine('x_b4_planwin.py', S + '/harness', A + '/java', A + '/b4mpd'),
    'planhelper': ('helper', 'dash_plan_helper_check.py'),
}

# id: (Beschreibung, [(Datei, alt, neu)], [Prüfer], [(Prüfer, erwartetes FAIL-Präfix)])
M = {
    'Y1': ('B3 Vertrauensgrenze: synthetische Medienereignisse (isTrusted false) erzeugen wieder eine sichere Epoche',
           [(C060, "    if (e.isTrusted === false) dashEpochNew(", "    if (e.isTrusted === 'nie') dashEpochNew(")],
           ['yb3', 'b3dev'], [('yb3', 'C6 synthetisches loadstart')]),
    'Y2': ('B3 Achsenbruch beim Lesen ignoriert (Epoche bleibt sicher, wenn die Achse nach ihrer Entstehung zurückläuft)',
           [(C060, "const safe = r.safe && !dashClockBroken && isFinite(r.t) && r.t > 0;", "const safe = r.safe && isFinite(r.t) && r.t > 0;")],
           ['yb3', 'b3dev', 'xb3'], [('yb3', 'C8 Rücksprung der Dokumentachse'), ('yb3', 'C9b nach dem Bruch')]),
    'Y3': ('B2 Generation nicht verglichen (nur at/by)',
           [(C105, "ep.safe === false || ep.gen !== d.epochGen || !(ep.at === d.epoch)", "ep.safe === false || !(ep.at === d.epoch)")],
           ['yb2', 'fresh'], [('yb2', 'K5b-hart'), ('yb2', 'A1 neue Generation')]),
    'Y4': ('B2 Scope nur noch wahrheitswertig geprüft (1, "true", {} gelten als gültig)',
           [(C105, "try { if (scopeOk() !== true) return false; } catch (e) { return false; }", "try { if (!scopeOk()) return false; } catch (e) { return false; }")],
           ['yb2', 'fresh'], [('yb2', 'K9b-hart scopeOk liefert 1'), ('yb2', 'K9b-hart scopeOk liefert "true"')]),
    'Y5': ('B4 Projektionsgrenze aufgehoben (DFP_PROJ 64 -> 1e9)',
           [(C039, "  const DFP_PROJ = 64;", "  const DFP_PROJ = 1e9;")],
           ['yb4', 'planhelper'], [('yb4', 'y03 Grenze')]),
    'Y6': ('B4 Planschlüssel ohne Teilauswahl der Kette (alle Alternativen einer Darstellung zusammengelegt)',
           [(C039, "const key = o.index + '|' + chainOf(m, r, pick);", "const key = o.index + '|' + chainOf(m, r, new Map());")],
           ['yb4', 'planhelper', 'xb4'], [('yb4', 'y01 SCHLUESSEL'), ('yb4', 'y02 SCHLUESSEL'), ('yb4', 'y07 SCHLUESSEL')]),
    'Y7': ('B4 abgelehnte Projektionen tragen bei (P7a, Prüfung mit den Auditprüfern wiederholt)',
           [(C039, "      if (!gate || !gate.ok) return;\n", "      if (!gate) return;\n")],
           ['yb4', 'xb4', 'planhelper'], [('yb4', 'y01 FIRST'), ('yb4', 'y01 SCHLUESSEL'), ('yb4', 'y07 SCHLUESSEL')]),
    'Y8': ('B3 Zukunftstoleranz wieder eingeführt (t <= now + 1000)',
           [(C038, "&& s > from && s <= t && t <= now;", "&& s > from && s <= t && t <= now + 1000;")],
           ['yb3', 'contract', 'b3dev'], [('yb3', 'C12 Pflichtfälle')]),
    'Y9': ('B3 Seitenmeldung kadri-ls setzt wieder eine (sichere) Epoche',
           [(C060, "    dashEpochLs.set(v, d);   // nur Diagnose (Anzahl der Seitenmeldungen), nie für die Epoche\n",
             "    dashEpochLs.set(v, d);   // nur Diagnose (Anzahl der Seitenmeldungen), nie für die Epoche\n    if (!dashEpoch.get(v)) dashEpochNew(v, 'kadri-ls', true, dashSrcOf(v));\n")],
           ['yb3', 'xb3', 'b3dev'], [('yb3', 'C5 unterdrücktes loadstart')]),
}

def sh(cmd, **k): return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **k)

def run_testers(wt, names, ld):
    out = {}
    for n in names:
        t = TESTERS[n]
        if t[0] == 'node': r = sh(['node', os.path.join(wt, t[1]), wt], cwd=wt, timeout=900)
        elif t[0] == 'mine-node2': r = sh(['node', A + '/' + t[1], wt, t[2]], timeout=900)
        elif t[0] == 'helper': r = sh('cd %s/tests && KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=%s/harness timeout -k 10 1500 python3 -u %s' % (wt, S, t[1]), timeout=1600)
        elif t[0] == 'mine': r = sh('cd %s && KADRI_CHROMIUM=/opt/pw-browsers/chromium timeout -k 10 1200 xvfb-run -a python3 -u %s/%s %s %s' % (S, A, t[1], wt, ' '.join(t[2:])), timeout=1300)
        else: r = sh('cd %s/tests && KADRI_CHROMIUM=/opt/pw-browsers/chromium timeout -k 10 900 xvfb-run -a python3 -u %s' % (wt, t[1]), timeout=1000)
        txt = r.stdout + r.stderr
        open(ld + '/' + n + '.log', 'w', encoding='utf-8').write(txt)
        lines = txt.splitlines()
        out[n] = {'exit': r.returncode, 'ergebnis': ([l for l in lines if l.startswith('ERGEBNIS')] or [None])[-1],
                  # (assert-basierte Prüfer: „AssertionError [ERR_ASSERTION]: <Name> …“ gilt als FAIL dieser Zusicherung)
                  'fails': [l[:220] for l in lines if l.startswith('FAIL')] +
                           ['FAIL ' + l.split(']: ', 1)[1][:215] for l in lines if l.startswith('AssertionError') and ']: ' in l],
                  'oks': [l[:220] for l in lines if l.startswith('OK') or l.startswith('PASS')],
                  'assert': [l[:220] for l in lines if 'AssertionError' in l][:2]}
    return out

def wt_for(mid):
    wt = S + '/ymut/' + mid
    sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
    r = sh(['git', '-C', REPO, 'worktree', 'add', '-q', '--detach', wt, END]); assert r.returncode == 0, r.stderr
    return wt

def match(lines, prefix):
    return [l for l in lines if l.split(' ', 1)[-1].lstrip().startswith(prefix) or (' ' + prefix) in l]

def main():
    ids = sys.argv[3:]
    if ids == ['ALL']: ids = ['CTRL'] + list(M)
    os.makedirs(S + '/logs/ymut', exist_ok=True)
    ctrl_path = S + '/logs/ymut/CTRL/result.json'
    for mid in ids:
        ld = S + '/logs/ymut/' + mid; shutil.rmtree(ld, ignore_errors=True); os.makedirs(ld)
        wt = wt_for(mid)
        if mid == 'CTRL':
            names = sorted(set(n for m in M.values() for n in m[2]))
            res = {'id': 'CTRL', 'end': END, 'tests': run_testers(wt, names, ld)}
        else:
            desc, edits, names, expect = M[mid]
            for f, a, b in edits:
                p = os.path.join(wt, f); t = open(p, encoding='utf-8').read()
                assert t.count(a) == 1, (mid, f, t.count(a))
                open(p, 'w', encoding='utf-8').write(t.replace(a, b))
            diff = sh(['git', '-C', wt, 'diff']).stdout
            ext = S + '/ymut-ext/' + mid
            b = sh(['node', os.path.join(wt, 'tests', 'build_unpacked.js'), ext, 'test']); assert b.returncode == 0, b.stderr
            built = open(ext + '/content.js', encoding='utf-8').read()
            act = {f + ':' + str(i): (b_ in open(os.path.join(wt, f), encoding='utf-8').read() and b_ in built) for i, (f, a_, b_) in enumerate(edits)}
            open(ld + '/diff.patch', 'w', encoding='utf-8').write(diff)
            tests = run_testers(wt, names, ld)
            ctrl = json.load(open(ctrl_path)) if os.path.exists(ctrl_path) else None
            exp = []
            for tn, pre in expect:
                ok_ctrl = bool(ctrl and match(ctrl['tests'].get(tn, {}).get('oks', []), pre))
                fail_mut = bool(match(tests[tn]['fails'], pre))
                exp.append({'tester': tn, 'assertion': pre, 'okInControl': ok_ctrl, 'failInMutant': fail_mut})
            new_fails = {}
            for tn, x in tests.items():
                cf = set(ctrl['tests'].get(tn, {}).get('fails', [])) if ctrl else set()
                nf = [l for l in x['fails'] if l not in cf]
                if nf: new_fails[tn] = nf
            res = {'id': mid, 'desc': desc, 'end': END, 'diffSha256': hashlib.sha256(diff.encode()).hexdigest(), 'activation': act,
                   'expected': exp, 'detected': bool(exp) and any(e['okInControl'] and e['failInMutant'] for e in exp),
                   'newFailsVsControl': new_fails, 'tests': tests}
            shutil.rmtree(ext, ignore_errors=True)
        sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
        res['cleanedUp'] = not os.path.exists(wt) and wt not in sh(['git', '-C', REPO, 'worktree', 'list']).stdout and not os.path.exists(S + '/ymut-ext/' + mid)
        json.dump(res, open(ld + '/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps({k: res.get(k) for k in ('id', 'diffSha256', 'activation', 'detected', 'expected', 'cleanedUp')}, ensure_ascii=False))
        for tn, x in res['tests'].items():
            print('   %-9s exit %s %s %s' % (tn, x['exit'], x['ergebnis'], ('| ' + x['fails'][0]) if x['fails'] else ''))
        if mid != 'CTRL': print('   neue FAILs ggü. Kontrolle:', json.dumps({k: len(v) for k, v in res['newFailsVsControl'].items()}))
        sys.stdout.flush()

main()
