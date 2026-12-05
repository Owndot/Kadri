"""Audit P0-B: eigene Mutationen (OM*) gegen den veröffentlichten Endstand, unabhängig vom Entwickler-Mutationsprüfer.

Je Mutation: Wegwerf-Worktree des Endstands, exakte Textersetzung (genau 1×), Diff + SHA-256, Aktivierung (mutierter Text
im Worktree UND im gebauten content.js der Testfassung), Prüfer, Aufräumen. Gewertet als ERKANNT nur, wenn eine im Voraus
benannte Zusicherung (Namenspräfix) im unmutierten Kontrolllauf OK ist und im Mutantenlauf als FAIL erscheint.
Absturz, Importfehler, Zeitgrenze oder ein fremdes FAIL gelten NICHT als Erkennung.
  AUDIT_DIR=<dir> python3 x_own_mutations.py <kadri-repo> <commit> CTRL|<ID> [...]
"""
import hashlib, json, os, shutil, subprocess, sys

S = os.environ['AUDIT_DIR']; REPO = os.path.abspath(sys.argv[1]); END = sys.argv[2]
A = S + '/auditchecks'
C038, C046, C060, C105, C180 = 'src/038-dash-manifest.js', 'src/046-dash-ebenen.js', 'src/060-quellen-zuordnung.js', 'src/105-download-knopf.js', 'src/180-player-bedienung.js'
FX = S + '/fx'

def T_node(rel): return ('node', rel)                    # node <wt>/<rel> <wt>
def T_mine(script, *extra): return ('mine', script) + extra  # eigener Prüfer mit <wt> als 1. Argument
def T_comp(t): return ('comp', t)

TESTERS = {
    'fresh': T_node('tests/dash_fresh_check.js'),
    'b2': ('mine-node', 'x_b2_async.js'),
    'b3dev': T_node('tests/dash_epoch_b3_check.js'),
    'epoch': T_node('tests/dash_epoch_check.js'),
    'bind': T_node('tests/dash_bind_check.js'),
    'b3': T_mine('x_b3_epoch.py', FX),
    'b4': T_mine('x_b4_planwin.py', S + '/harness', A + '/java', A + '/b4mpd'),
    'planwin': T_comp('test_dash_plan_window.py'),
    'alt': T_comp('test_dash_alt.py'),
    'startunk': T_comp('test_dash_start_unknown.py'),
    'wrong': T_comp('test_dash_wrong_video.py'),
    'diag': T_node('tests/dash_diag_check.js'),
}

# id: (Beschreibung, [(Datei, alt, neu)], [Prüfer], [(Prüfer, erwartetes FAIL-Präfix)])
M = {
    'OM1': ('B2 Kontext/Epoche: Epochenvergleich in dashOfferStill entfernt',
            [(C105, "    if (!ep || !(ep.at === d.epoch) || ep.by !== d.epochBy) return false;", "    if (!ep) return false;")],
            ['fresh', 'b2'], [('b2', 'K5 gleiche Epochenzeit'), ('fresh', 'B2 Komparator: Quellenwechsel')]),
    'OM2': ('B2 Ablauf: pageDlDashGo ohne Ablauf-Scope (abgebrochener Ablauf bei offener Auswahl)',
            [(C105, "!dashOfferStill(d, bind, () => pageDlFlowOk(planRid))", "!dashOfferStill(d, bind)")],
            ['fresh', 'b2'], [('b2', 'W2 Ablauf abgebrochen bei offener Auswahl')]),
    'OM2b': ('B2 veraltete Entscheidung im async-Zweig: „läuft schon“ (Player) vor der Nachprüfung übernommen',
             [(C180, "        if (!dashOfferStill(d, sel.bind, scope)) { toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl\n"
                     "        if (p.job && hdlActive(p.job)) { st.hdl.url = d.offer.url; hdlSet(p.job, true); toast(tr('Läuft schon') + ': ' + hdlText(p.job)); return; }\n",
               "        if (p.job && hdlActive(p.job)) { st.hdl.url = d.offer.url; hdlSet(p.job, true); toast(tr('Läuft schon') + ': ' + hdlText(p.job)); return; }\n"
               "        if (!dashOfferStill(d, sel.bind, scope)) { toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl\n")],
             ['fresh', 'b2'], [('fresh', 'B2 Player: „läuft schon“')]),
    'OM3': ('B3 Grenze: Anfragebeginn genau an der Grenze zählt (s >= from) im Entscheider',
            [(C038, "      const hs = valid.filter((h) => known(h) && h.s > from);", "      const hs = valid.filter((h) => known(h) && h.s >= from);")],
            ['b3dev', 'bind'], [('b3dev', 'B3: Anfragebeginn genau an der Grenze')]),
    'OM3b': ('B3 inkonsistente Grenze zwischen Verbrauchern: Ebenen-Klassifikation (046) zählt 1 s vor der Grenze mit',
             [(C046, "        if (st === null || st <= from) return;   // (unbekannter Anfragebeginn: nicht der aktuellen Epoche zugerechnet)",
               "        if (st === null || st <= from - 1000) return;   // (unbekannter Anfragebeginn: nicht der aktuellen Epoche zugerechnet)")],
             ['b3dev', 'bind', 'diag', 'wrong', 'startunk'], []),   # keine benannte Erwartung: Erkennung offen (Lückenprüfung)
    'OM4': ('B3 alte Epoche wiederverwendet: loadstart/emptied am bereits beobachteten Element erzeugt keine neue Grenze',
            [(C060, "    dashEpochSet(v, cur && cur.t > t ? cur.t : t, ty);", "    dashEpochSet(v, cur ? cur.t : t, ty);")],
            ['epoch', 'b3dev', 'b3'], [('epoch', 'neues loadstart'), ('b3', 'B3 real: Wiederverwendung desselben Elements')]),
    'OM5': ('B4 falsche Fensterzuordnung: Fenster der ersten Darstellung für alle',
            [(C038, "            const w = win[g];", "            const w = win[0];")],
            ['planwin', 'b4'], [('b4', 's04-windows-differ.mpd: REF')]),
    'OM6': ('B4 Projektionsverwechslung: Treffer verlieren ihre Alternative (als Standardprojektion gewertet)',
            [(C038, "(r.alt ? Object.assign(x, { alt: r.alt }) : x)", "x")],
            ['alt', 'planwin', 'b4'], [('b4', 's14-rep-alts.mpd: SOUND'), ('b4', 's13-identical-alts.mpd: SOUND')]),
}

def sh(cmd, **k): return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **k)

def run_testers(wt, names, ld):
    out = {}
    for n in names:
        t = TESTERS[n]
        if t[0] == 'node': r = sh(['node', os.path.join(wt, t[1]), wt], cwd=wt, timeout=900)
        elif t[0] == 'mine-node': r = sh(['node', A + '/' + t[1], wt], timeout=900)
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
    wt = S + '/omut/' + mid
    sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
    r = sh(['git', '-C', REPO, 'worktree', 'add', '-q', '--detach', wt, END]); assert r.returncode == 0, r.stderr
    return wt

def match(lines, prefix):
    return [l for l in lines if l.split(' ', 1)[-1].lstrip().startswith(prefix) or (' ' + prefix) in l]

def main():
    ids = sys.argv[3:]
    if ids == ['ALL']: ids = ['CTRL'] + list(M)
    os.makedirs(S + '/logs/omut', exist_ok=True)
    ctrl_path = S + '/logs/omut/CTRL/result.json'
    for mid in ids:
        ld = S + '/logs/omut/' + mid; shutil.rmtree(ld, ignore_errors=True); os.makedirs(ld)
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
            ext = S + '/omut-ext/' + mid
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
        res['cleanedUp'] = not os.path.exists(wt) and wt not in sh(['git', '-C', REPO, 'worktree', 'list']).stdout and not os.path.exists(S + '/omut-ext/' + mid)
        json.dump(res, open(ld + '/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps({k: res.get(k) for k in ('id', 'diffSha256', 'activation', 'detected', 'expected', 'cleanedUp')}, ensure_ascii=False))
        for tn, x in res['tests'].items():
            print('   %-9s exit %s %s %s' % (tn, x['exit'], x['ergebnis'], ('| ' + x['fails'][0]) if x['fails'] else ''))
        if mid != 'CTRL': print('   neue FAILs ggü. Kontrolle:', json.dumps({k: len(v) for k, v in res['newFailsVsControl'].items()}))
        sys.stdout.flush()

main()
