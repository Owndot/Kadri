"""Mutationen H2/H3: je Mutation Kopie des Arbeitsbaums, jede Ersetzung genau einmal, Neubau (Testfassung), benannte Prüfer.
Erkannt = mindestens ein benannter Prüfer endet mit Exit != 0 und meldet mindestens ein FAIL (Absturz ohne FAIL zählt nicht).
Browserprüfer laufen je in einem eigenen Netz-Namespace (ns.sh), daher parallel."""
import os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
ROOT = '<repo>'
SC = '<scratch>'
SP = SC + '/mut5'
HB = SC + '/helperbuild'
C170, C040, C230, C180, C038, C060, C065, BG, PRE = ('src/170-player-laden.js', 'src/040-quellen-netzwerk.js', 'src/230-player-vorschau.js',
    'src/180-player-bedienung.js', 'src/038-dash-manifest.js', 'src/060-quellen-zuordnung.js', 'src/065-media-registry.js', 'chrome/background.js', 'chrome/prelude.js')
MUT = {
  # ---------- H3 ----------
  'H3-1 N-B3-1 Treffer trotz gebrochener Uhr': ([(C038, '    if (dashClockBroken || !h', '    if (!h')], ['node:tests/dash_epoch_b3_check.js']),
  'H3-2 N-B3-2 keine neue Epoche nach Navigation': ([(C060, "    else if (r.nav !== dashNavGen) r = dashEpochNew(v, 'navigation', r.safe, r.src);\n", '')], ['node:tests/dash_epoch_b3_check.js']),
  'H3-3 N-B4-1 Kombination nicht geprüft': ([(C038, 'function dashComboAdmitted(combos, pick, reps) {\n', 'function dashComboAdmitted(combos, pick, reps) {\n    return true;\n')], ['node:tests/dash_bind_check.js']),
  'H3-4 R-PERF Budget wirkungslos': ([(C038, '  function dashBudgetSpent() {\n', '  function dashBudgetSpent() {\n    return false;\n'),
                                      (C038, '  function dashBudgetLate() {\n', '  function dashBudgetLate() {\n    return false;\n')], ['br:tests/h3_dash_budget_check.py']),
  'H3-5 N-T-1 Node-Exitvertrag ohne Prozessende-Prüfung': ([('tests/channel/lib.js', "process.on('exit', ", "process.on('beforeExit_unused', ")], ['py:tests/exit_contract_check.py']),
  'H3-6 N-T-1 Python ohne Thread-Ausnahmen': ([('tests/common.py', "def _thread_excepthook(a):\n    _RUN['exc'] = True\n", "def _thread_excepthook(a):\n")], ['py:tests/exit_contract_check.py']),
  'H3-7 bc830c8 Diagnose: Manifest ohne Endung nicht beobachtet (kein Nachtragen nach dem Lesen)': ([(C040, "        mpdPending.forEach((t, x) => { if (keys.has(mediaIdentityKey(x))) { mpdPending.delete(x); if (!sources.some((s) => s.u === x)) addSource(x, t); } });\n", "")], ['br:tests/test_dash_msg.py']),
  'H3-8 bc830c8 Diagnose: gesperrtes Manifest nicht in die Registry': ([(C065, "      if (m && m[1] === 'network') mediaPut(", "      if (false) mediaPut(")], ['br:tests/test_dash_msg.py']),
  'H3-9 Beobachtung auch ohne gelesenes MPD': ([(C060, "mediaIsDashManifest(url) && dashSummaryOf(url) && dashSeen.length", "mediaIsDashManifest(url) && dashSeen.length")], ['br:tests/test_dash_bind.py']),
  # ---------- H2 ----------
  'H2-1 nativer Start ohne Eingrenzung': ([(C170, "      if (!scopeNeeded) { nativeStart(); return; }", "      { nativeStart(); return; }")], ['e2e:T1,T2,P1']),
  'H2-2 Freigaberegel nicht exakt (Präfix)': ([(BG, "condition: Object.assign({ regexFilter: '^' + esc(u) + '$', isUrlFilterCaseSensitive: true }, cond),",
                                               "condition: Object.assign({ regexFilter: '^' + esc(new URL(u).origin) + '/', isUrlFilterCaseSensitive: true }, cond),")], ['e2e:T1,P1']),
  'H2-3 keine Sperrregel (nur Freigaben)': ([(BG, "      const rules = [{ id: nids[0], priority: 2, action: { type: 'block' }, condition: cond }].concat(",
                                             "      const rules = [{ id: nids[0], priority: 1, action: { type: 'allow' }, condition: cond }].concat(")], ['e2e:T1,P1']),
  'H2-4 Service Worker der Seite nicht geprüft': ([(C170, "    const swControlled = () => { try { return !!(navigator.serviceWorker && navigator.serviceWorker.controller); } catch (e) { return true; } };",
                                                   "    const swControlled = () => false;")], ['e2e:W1']),
  'H2-5 Trennung stoppt natives Laden nicht': ([(C170, "        try { vid.removeAttribute('src'); vid.load(); } catch (e) {}\n        tryNext();\n", "")], ['e2e:S4']),
  'H2-6 Einmalbeleg nicht verbraucht': ([(C040, "    st.authFile.used = true;\n", "")], ['e2e:P2']),
  'H2-7 Vorababruf trotz Einmalbeleg': ([(C180, "      if (vp !== st || !u || st.curViaSession || !playbackAllowed(u)", "      if (vp !== st || !u || !playbackAllowed(u)")], ['e2e:P1,P2']),
  'H2-8 Übernahme ersetzt verwaiste Regeln nicht': ([(BG, "      const remove = Array.from(new Set(ids.concat(scopeOrphans(before, tab).map((r) => r.id))));", "      const remove = ids.slice();")], ['node:tests/h2_scope_bg_check.js', 'e2e:S3']),
  'H2-13 keine Frist-Bereinigung verwaister Regeln': ([(BG, "setTimeout(scopePurgeOrphans, SCOPE_GRACE_MS);\n", "")], ['node:tests/h2_scope_bg_check.js']),
  'H2-14 Hook ohne Wiederaufbau nach Trennen': ([(PRE, "          if (refused || !urls || resuming) { gone(); return; }", "          { gone(); return; }")], ['node:tests/h2_scope_hook_check.js', 'e2e:S3']),
  'H2-15 Übernahme ohne Bestätigung': ([(PRE, "ask(urls, true).then((ok) => { if (dead) return; if (ok) resuming = false; else gone(); });", "ask(urls, true).then(() => { if (dead) return; resuming = false; });")], ['node:tests/h2_scope_hook_check.js']),
  'H2-16 Weiterleitungsziel nicht freigegeben': ([(C170, "const scopeTargets = (u) => { const f = mediaProbeFinal(u); return f ? [u, f] : [u]; };", "const scopeTargets = (u) => [u];")], ['e2e:D']),
  'H2-17 Übernahme mit Lücke (erst bereinigen, dann setzen)': ([(BG, "      const remove = Array.from(new Set(ids.concat(scopeOrphans(before, tab).map((r) => r.id))));",
      "      const orph = scopeOrphans(before, tab).map((r) => r.id); if (orph.length) await dnr.updateSessionRules({ removeRuleIds: orph });\n      const remove = ids.slice();")], ['node:tests/h2_scope_bg_check.js']),
  'H2-18 keine Lebendprüfung (verwaistes Inhaltsskript)': ([(PRE, "        if (!alive) { gone(); return; }\n", "")], ['node:tests/h2_scope_hook_check.js', 'e2e:S4']),
  'H3-10 Beobachtung bloßer Typbehauptung (Content-Type, verworfener Text)': ([(C040, "const mpd = dashIdentityHasSuffix(key) || dashInfo.has(mediaIdentityKey(u));", "const mpd = dashIdentityHasSuffix(key) || knownMpdIdentity(u);")], ['br:tests/test_dash_bind.py']),
  'H2-9 Drossel: Zukunftseinträge verworfen': ([(BG, "    if (e.at > now + TYPE_PROBE_SKEW_MS) { t[k] = Object.assign({}, e, { at: now }); delete t[k].ok; dirty = true; }",
                                                 "    if (e.at > now + TYPE_PROBE_SKEW_MS) { dirty = true; }")], ['node:tests/h2_probe_throttle_check.js']),
  'H2-10 Drossel: keine Plätze je Site': ([(BG, " || keys.filter((k) => t[k].s === s).length >= TYPE_PROBE_SITE_SLOTS", "")], ['node:tests/h2_probe_throttle_check.js']),
  'H2-11 Drossel: Wiederöffnen ohne Mindestabstand': ([(BG, "      if (!(hit.ok === 1 && now - hit.at >= TYPE_PROBE_REOPEN_MS))", "      if (!(hit.ok === 1))")], ['node:tests/h2_probe_throttle_check.js']),
  'H2-12 Drossel: beschädigte Einträge übersprungen': ([(BG, "        typeof e.s !== 'string') throw new Error('Eintrag beschädigt');", "        typeof e.s !== 'string') continue;")], ['node:tests/h2_probe_throttle_check.js']),
}


def run_check(d, chk):
    kind, arg = chk.split(':', 1)
    env = dict(os.environ, KADRI_EXT=d + '/dist/test', HELPER_HOST_DIR=HB)
    if kind == 'node':
        cmd, cwd = ['node', arg], d
    elif kind == 'py':
        cmd, cwd = ['python3', arg], d
    elif kind == 'br':
        cmd, cwd = ['bash', SC + '/ns.sh', 'python3', '-u', os.path.basename(arg)], d + '/tests'
    else:
        env.update(H2_ONLY=arg, H2_FAST='1')
        cmd, cwd = ['bash', SC + '/ns.sh', 'python3', '-u', 'test_h2_media_scope_ext.py'], d + '/tests'
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env, timeout=900)
        out, rc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = (e.stdout or b'').decode() if isinstance(e.stdout, bytes) else (e.stdout or ''), 124
    # FAIL-Zeilen bzw. eine benannte Zusicherung (assert-Prüfer wie dash_bind_check.js)
    fails = [l for l in out.splitlines() if re.match(r'^\s*FAIL', l) or l.startswith('AssertionError')]
    res = [l for l in out.splitlines() if re.match(r'^(ERGEBNIS|RESULT|SUMMARY)', l)]
    return rc, fails, (res[-1] if res else ''), out


def one(name):
    reps, checks = MUT[name]
    d = os.path.join(SP, re.sub(r'\W+', '_', name.split()[0]))
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run('git ls-files -co --exclude-standard -z | grep -zv "^dist/" | xargs -0 tar -cf - | tar -xf - -C ' + d, shell=True, cwd=ROOT, check=True)
    for f, a, b in reps:
        p = os.path.join(d, f); s = open(p).read()
        if s.count(a) != 1:
            return 'ANKER %s | %s | %s %d' % (name, f, a[:60], s.count(a))
        open(p, 'w').write(s.replace(a, b))
    b = subprocess.run(['node', 'tools/build.js', '--test'], cwd=d, capture_output=True, text=True)
    if b.returncode:
        return 'BAU-FEHLER | ' + name + ' | ' + b.stderr[-200:]
    # Aktivierungsnachweis: mutierter Text im gebauten Inhalts- bzw. Hintergrundskript (für src/ und chrome/)
    act = []
    for f, a, bb in reps:
        if f.startswith('src/') or f.startswith('chrome/'):
            built = open(os.path.join(d, 'dist/test', 'background.js' if f == BG else 'content.js')).read()
            act.append(bb.strip()[:40] in built if bb.strip() else a.strip()[:40] not in built)
    parts, det = [], False
    os.makedirs(SP + '/logs', exist_ok=True)
    for c in checks:
        rc, fails, res, out = run_check(d, c)
        open(SP + '/logs/' + re.sub(r'\W+', '_', name.split()[0]) + '_' + re.sub(r'\W+', '_', c) + '.txt', 'w').write(out)
        if rc != 0 and fails:
            det = True
        parts.append('%s rc=%d %s FAIL=%d%s' % (c, rc, res, len(fails), (' [' + fails[0][5:90] + ']') if fails else ''))
    shutil.rmtree(d, ignore_errors=True)
    return ('ERKANNT' if det else 'NICHT ERKANNT') + ' | ' + name + ' | aktiv=' + str(all(act) if act else 'n/a') + ' | ' + ' | '.join(parts)


if __name__ == '__main__':
    only = sys.argv[1:] or list(MUT)
    names = [n for n in MUT if any(n.startswith(o) for o in only)]
    with ThreadPoolExecutor(3) as ex:
        for line in ex.map(one, names):
            print(line, flush=True)
