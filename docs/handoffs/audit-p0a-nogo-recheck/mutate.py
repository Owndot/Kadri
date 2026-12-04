"""Mutationsläufe des Audits. Je Mutation: Wegwerf-Worktree von f6a0d75, exakte Textersetzung (jede genau 1×),
Diff + SHA-256, Aktivierungsnachweis (mutierter Text im gebauten content.js/background.js), Prüfer, danach Worktree entfernt.
Aufruf: python3 mutate.py <ID> [<ID> ...]   (Protokolle: logs/mut/<ID>/)"""
import hashlib, os, shutil, subprocess, sys, json
S = os.environ.get('AUDIT_DIR', '/tmp/kadri-audit')
REPO = S + '/audit/kadri'; END = 'f6a0d75efb3b60aecdb8b8e2d348daa27574abe6'
BG, C040, C170, C125, C130 = 'chrome/background.js', 'src/040-quellen-netzwerk.js', 'src/170-player-laden.js', 'src/125-player-hls.js', 'src/130-player-aufbau.js'
NODE = ('node', 'tests/type_probe_bridge_check.js', BG)
AUD = ('node', S + '/auditchecks/x_bridge_audit.js', BG)
def comp(t): return ('comp', t)
def e2e(t, *a, prod=False): return ('e2e', t, prod) + a
M = {
 # ---- Entwicklermutationen (rekonstruiert aus der Beschreibung im Handoff §8) ----
 'M1': ([(C170, "if (type !== 'file') { tryNext(); return; }", "if (type !== 'file' && type !== 'claimed-file') { tryNext(); return; }"),
         (C125, "return type === 'file';", "return type === 'file' || type === 'claimed-file';")], [comp('test_p0a_nocors_type.py')]),
 'M2': ([(BG, "if (m.anonymous || !m.site || baseDomain(a.hostname) !== baseDomain(b.hostname)) return 'andere Site';", ""),
         (C040, "return u.protocol === location.protocol && baseDomain(u.hostname) === baseDomain(location.hostname);", "return u.protocol === location.protocol;")],
        [NODE, e2e('test_p0a_auth_type_probe_ext.py')]),
 'M3': ([(BG, "    while (n < TYPE_PROBE_BYTES) {", "    for (;;) {"), (BG, "      const k = Math.min(value.length, TYPE_PROBE_BYTES - n);\n      buf.set(value.subarray(0, k), n); n += k;", "      const k = Math.min(value.length, TYPE_PROBE_BYTES - n); if (k > 0) { buf.set(value.subarray(0, k), n); n += k; }")], [NODE]),
 'M4': ([(BG, "redirect: probe ? 'error' : 'follow'", "redirect: 'follow'")], [NODE]),
 'M6': ([(BG, "    if (hit) return { ok: false, type: hit.t === 'hls' || hit.t === 'dash' ? hit.t : 'unknown' };\n    if (Object.keys(t).length >= TYPE_PROBE_SLOTS) return { ok: false, type: 'unknown' };", "")],
        [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
 'M7': ([(C040, "return u.protocol === location.protocol && baseDomain(u.hostname) === baseDomain(location.hostname);", "return true;")], [comp('test_p0a_auth_type_probe.py')]),
 'M8': ([(BG, "if (m.anonymous || !m.site || baseDomain(a.hostname) !== baseDomain(b.hostname)) return 'andere Site';", ""),
         (BG, "credentials: m.anonymous ? 'omit' : 'include'", "credentials: (m.anonymous && !probe) ? 'omit' : 'include'")], [NODE]),
 'M9': ([(BG, "      await resetHeaders();   // fetch resolved at final headers, before consuming the response body\n", ""),
         (BG, "      if (probe) { const type = await typeProbeRead(res, ac); typeProbeNote", "      if (probe) { const type = await typeProbeRead(res, ac); await resetHeaders(); typeProbeNote")], [NODE]),
 'M10': ([(BG, "  if (a.protocol !== b.protocol || (b.protocol !== 'https:' && b.protocol !== 'http:')) return 'anderes Schema';", ""),
          (C040, "return u.protocol === location.protocol && baseDomain", "return baseDomain")], [NODE]),
 'MB1a': ([(BG, "if (!key || (type !== 'hls' && type !== 'dash')) return Promise.resolve();", "if (!key || (type !== 'hls' && type !== 'dash' && type !== 'file')) return Promise.resolve();"),
           (BG, "if (hit) return { ok: false, type: hit.t === 'hls' || hit.t === 'dash' ? hit.t : 'unknown' };", "if (hit) return { ok: false, type: hit.t || 'unknown' };")],
          [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
 'MB1b': ([(C040, "if (type === 'hls' || type === 'dash') noteMediaType(u, type);   // einschränkend: dokumentweit", "if (type) noteMediaType(u, type);")],
          [comp('test_p0a_auth_probe_binding.py')]),
 'MB2': ([(BG, "function firstPartyContext(sender, from) {\n", "function firstPartyContext(sender, from) {\n  return true;\n")],
         [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
 'MB3a': ([(C170, "          ap.left = 0;\n", "")], [comp('test_p0a_auth_probe_binding.py')]),
 'MB3b': ([(C170, "          if (t || !current() || !ap || ap.left < 1 || !ap.key || mediaEvidenceKey(u) !== ap.key) return t;\n          ap.left = 0;\n",
            "          const os = srcOf(orig);\n          if (t || !current() || !ap || !os || dashUrlKey(os) !== dashUrlKey(u)) return t;\n")], [comp('test_p0a_auth_probe_binding.py')]),
 'MB4': ([(BG, "  const store = api.storage && api.storage.session;", "  const store = globalThis.__mem || (globalThis.__mem = { _m: {}, get: async (k) => ({ [k]: globalThis.__mem._m[k] }), set: async (o) => Object.assign(globalThis.__mem._m, o) });")],
         [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
 'M9b': ([(BG, "        credSites.clear();\n        await stripUpdate();\n        unlock(true);", "        unlock(true);")], [NODE]),   # Variante: Ausnahme wird nach dem Abruf nie zurückgenommen
 # ---- eigene Gegenproben ----
 'MA1': ([(C040, "    const t = mediaTypeOf(u);\n    if ((t === 'claimed-file' || t === '') && st && st.authFile",
           "    if (st && st.authFile && st.authFile === mediaEvidenceKey(u)) return 'file';\n    const t = mediaTypeOf(u);\n    if ((t === 'claimed-file' || t === '') && st && st.authFile")],
         [comp('test_p0a_auth_type_probe.py'), comp('test_p0a_auth_probe_binding.py')]),
 'MA2': ([(C130, "    st.authProbe = opts && opts.userTap", "    st.authFile = (typeof __lastAuth !== 'undefined' && __lastAuth.f) || '';\n    st.authProbe = opts && opts.userTap"),
          (C170, "if (r === 'file' && current()) st.authFile = mediaEvidenceKey(u);", "if (r === 'file' && current()) { st.authFile = mediaEvidenceKey(u); globalThis.__lastAuth = { f: st.authFile }; }")],
         [comp('test_p0a_auth_probe_binding.py'), e2e('test_p0a_auth_nogo_ext.py')]),
 'MA3': ([(BG, "  if (sender.origin === 'null') return false;\n", "")], [NODE, AUD, e2e('x_audit_ext.py', 'b2')]),
 'MA4': ([('tools/build.js', "write(path.join(DIST, 'chrome'), 'chrome', false);", "write(path.join(DIST, 'chrome'), 'chrome', false); /*MA4*/")],   # Platzhalter, eigentliche Mutation: Produktfassung mit offenem Shadow-DOM
         [e2e('x_audit_ext.py', 'b3', prod=True)]),
 'MA5': ([(BG, "    const want = NET_RULES.map((r) => r.id).concat(STRIP);", "    const want = NET_RULES.map((r) => r.id);"),
          (BG, "        addRules: NET_RULES.concat(stripRule()),\n", "        addRules: NET_RULES,\n"),
          (BG, "          NET_RULES.concat(stripRule()).every(", "          NET_RULES.every(")],
         [AUD, e2e('test_p0a_auth_dnr_ext.py')]),
 'MA6': ([(BG, "function typeProbeSerial(fn) { const p = typeProbeChain.then(fn, fn); typeProbeChain = p.catch(() => {}); return p; }",
           "function typeProbeSerial(fn) { return Promise.resolve().then(fn); }")], [NODE, AUD, e2e('x_audit_ext.py', 'b4')]),
}
def sh(cmd, **k): return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **k)
def run(mid):
    edits, testers = M[mid]
    wt = S + '/mut/' + mid; ld = S + '/logs/mut/' + mid
    shutil.rmtree(ld, ignore_errors=True); os.makedirs(ld)
    sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt]); sh(['git', '-C', REPO, 'worktree', 'add', '-q', '--detach', wt, END])
    for f, a, b in edits:
        p = os.path.join(wt, f); t = open(p).read()
        assert t.count(a) == 1, (mid, f, t.count(a), a[:60])
        open(p, 'w').write(t.replace(a, b))
    diff = sh(['git', '-C', wt, 'diff']).stdout
    open(ld + '/diff.patch', 'w').write(diff)
    sha = hashlib.sha256(diff.encode()).hexdigest()
    res = {'id': mid, 'diffSha256': sha, 'files': sorted(set(e[0] for e in edits)), 'tests': []}
    ext_test, ext_prod = S + '/mut-ext/' + mid + '-test', S + '/mut-ext/' + mid + '-prod'
    for mode, out in (('test', ext_test), ('prod', ext_prod)):
        r = sh(['node', S + '/tools/buildext.js', wt, out, mode]); assert r.returncode == 0, r.stderr
    if mid == 'MA4':   # Vertrauensgrenze brechen: Produktfassung mit offenem Shadow-DOM (sonst identisch)
        c = open(ext_prod + '/content.js').read(); a = "root = hostEl.attachShadow({ mode: 'closed' });"
        assert c.count(a) == 1; open(ext_prod + '/content.js', 'w').write(c.replace(a, "root = hostEl.attachShadow({ mode: 'open' });"))
        res['activation'] = {'prodOpenShadow': "attachShadow({ mode: 'open' })" in open(ext_prod + '/content.js').read()}
    else:   # Aktivierung: jede Ersetzung (falls nicht leer) steht im gebauten Artefakt bzw. der Originaltext fehlt
        built = open(ext_test + '/content.js').read() + open(ext_test + '/background.js').read()
        res['activation'] = {f + ':' + str(i): ((b in built) if b.strip() else (a not in built)) for i, (f, a, b) in enumerate(edits) if f != 'tools/build.js'}
    for t in testers:
        if t[0] == 'node':
            r = sh([t[0], t[1] if t[1].startswith('/') else os.path.join(wt, t[1]), os.path.join(wt, t[2])], cwd=wt, timeout=600)
            name = os.path.basename(t[1])
        elif t[0] == 'comp':
            r = sh('cd %s/tests && KADRI_CHROMIUM=/opt/pw-browsers/chromium timeout -k 10 900 xvfb-run -a python3 -u %s' % (wt, t[1]), timeout=1000); name = t[1]
        else:
            ext = ext_prod if t[2] else ext_test
            scr = t[1] if not t[1].startswith('x_') else S + '/auditchecks/' + t[1]
            r = sh('cd %s/tests && KADRI_EXT=%s KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=%s/harness timeout -k 10 1500 xvfb-run -a python3 -u %s %s'
                   % (wt, ext, S, scr, ' '.join(t[3:])), timeout=1600); name = t[1] + ('[' + ' '.join(t[3:]) + ']' if t[3:] else '') + (' (prod)' if t[2] else '')
        out = r.stdout + r.stderr
        open(ld + '/' + name.replace('/', '_').replace(' ', '_') + '.log', 'w').write(out)
        lines = out.splitlines()
        erg = [l for l in lines if l.startswith('ERGEBNIS')]
        fails = [l[:170] for l in lines if l.startswith('FAIL')]
        res['tests'].append({'tester': name, 'exit': r.returncode, 'ergebnis': erg[-1] if erg else None, 'fails': fails})
    res['detected'] = any(x['fails'] for x in res['tests'])
    res['crashOnly'] = (not res['detected']) and any(x['exit'] not in (0, 1) or not x['ergebnis'] for x in res['tests'])
    sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt]); shutil.rmtree(ext_test, ignore_errors=True); shutil.rmtree(ext_prod, ignore_errors=True)
    res['cleanedUp'] = not os.path.exists(wt)
    json.dump(res, open(ld + '/result.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps({k: res[k] for k in ('id', 'diffSha256', 'activation', 'detected', 'crashOnly', 'cleanedUp')}, ensure_ascii=False))
    for x in res['tests']: print('   ', x['tester'], 'exit', x['exit'], x['ergebnis'], ('| ' + x['fails'][0]) if x['fails'] else '')
    sys.stdout.flush()
for mid in sys.argv[1:]: run(mid)
