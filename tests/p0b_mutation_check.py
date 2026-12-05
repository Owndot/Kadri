"""P0-B Mutationsprüfer: die 22 Mutationen des unabhängigen Re-Audits (fee02fc, docs/handoffs/audit-p0a-nogo-recheck/mutate.py,
Ersetzungstexte unverändert übernommen) plus 8 neue Mutationen für B2–B4 – gegen einen festen Endstand dieses Branches.

Je Mutation: Wegwerf-Worktree des Endstands, exakte Textersetzung (jede genau 1×), Diff + SHA-256, Aktivierungsnachweis
(mutierter Text im gebauten content.js/background.js bzw. – für Prüfer, die Quelltext lesen – im Worktree), Prüfer, danach
Worktree und Bauten entfernt (Aufräumnachweis). Keine Mutation gelangt in einen Commit (nur Wegwerf-Worktrees).

Aufruf (aus dem Repository):
  AUDIT_DIR=<dir> P0B_END=<commit> python3 tests/p0b_mutation_check.py <ID> [<ID> …]   (alle: ALL)
AUDIT_DIR enthält harness/ (Desktop-Helper-Harness), auditchecks/ (x_bridge_audit.js, x_audit_ext.py aus dem Auditbranch,
unverändert) und erhält logs/mut/<ID>/ (diff.patch, result.json, je Prüfer ein Protokoll).
Ergebnis je Mutation: detected (mindestens ein FAIL eines Prüfers), crashOnly (nur Absturz/Zeitgrenze – zählt NICHT als
erkannt), cleanedUp."""
import hashlib, json, os, shutil, subprocess, sys

S = os.environ.get('AUDIT_DIR', '/tmp/kadri-audit')
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
END = os.environ.get('P0B_END', '')
BG, C040, C170, C125, C130 = 'chrome/background.js', 'src/040-quellen-netzwerk.js', 'src/170-player-laden.js', 'src/125-player-hls.js', 'src/130-player-aufbau.js'
C038, C060, C105, C180 = 'src/038-dash-manifest.js', 'src/060-quellen-zuordnung.js', 'src/105-download-knopf.js', 'src/180-player-bedienung.js'
NODE = ('node', 'tests/type_probe_bridge_check.js', BG)
AUD = ('node', S + '/auditchecks/x_bridge_audit.js', BG)
def comp(t): return ('comp', t)
def e2e(t, *a, prod=False): return ('e2e', t, prod) + a
def nodewt(t): return ('nodewt', t)   # node <wt>/<t> <wt>


M = {
    # ---------- Re-Audit (fee02fc mutate.py, Texte unverändert; Prüferlisten um die P0-B-Testkorrekturen ergänzt) ----------
    'M1': ([(C170, "if (type !== 'file') { tryNext(); return; }", "if (type !== 'file' && type !== 'claimed-file') { tryNext(); return; }"),
            (C125, "return type === 'file';", "return type === 'file' || type === 'claimed-file';")], [comp('test_p0a_nocors_type.py')]),
    'M2': ([(BG, "if (m.anonymous || !m.site || baseDomain(a.hostname) !== baseDomain(b.hostname)) return 'andere Site';", ""),
            (C040, "return u.protocol === location.protocol && baseDomain(u.hostname) === baseDomain(location.hostname);", "return u.protocol === location.protocol;")],
           [NODE, e2e('test_p0a_auth_type_probe_ext.py')]),
    'M3': ([(BG, "    while (n < TYPE_PROBE_BYTES) {", "    for (;;) {"), (BG, "      const k = Math.min(value.length, TYPE_PROBE_BYTES - n);\n      buf.set(value.subarray(0, k), n); n += k;",
            "      const k = Math.min(value.length, TYPE_PROBE_BYTES - n); if (k > 0) { buf.set(value.subarray(0, k), n); n += k; }")], [NODE]),
    'M4': ([(BG, "redirect: probe ? 'error' : 'follow'", "redirect: 'follow'")], [NODE]),
    'M6': ([(BG, "    if (hit) return { ok: false, type: hit.t === 'hls' || hit.t === 'dash' ? hit.t : 'unknown' };\n    if (Object.keys(t).length >= TYPE_PROBE_SLOTS) return { ok: false, type: 'unknown' };", "")],
           [NODE, e2e('test_p0a_auth_nogo_ext.py')]),
    'M7': ([(C040, "return u.protocol === location.protocol && baseDomain(u.hostname) === baseDomain(location.hostname);", "return true;")], [comp('test_p0a_auth_type_probe.py')]),
    'M8': ([(BG, "if (m.anonymous || !m.site || baseDomain(a.hostname) !== baseDomain(b.hostname)) return 'andere Site';", ""),
            (BG, "credentials: m.anonymous ? 'omit' : 'include'", "credentials: (m.anonymous && !probe) ? 'omit' : 'include'")], [NODE]),
    'M9': ([(BG, "      await resetHeaders();   // fetch resolved at final headers, before consuming the response body\n", ""),
            (BG, "      if (probe) { const type = await typeProbeRead(res, ac); typeProbeNote", "      if (probe) { const type = await typeProbeRead(res, ac); await resetHeaders(); typeProbeNote")], [NODE, AUD]),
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
    'M9b': ([(BG, "        credSites.clear();\n        await stripUpdate();\n        unlock(true);", "        unlock(true);")], [NODE]),
    'MA1': ([(C040, "    const t = mediaTypeOf(u);\n    if ((t === 'claimed-file' || t === '') && st && st.authFile",
              "    if (st && st.authFile && st.authFile === mediaEvidenceKey(u)) return 'file';\n    const t = mediaTypeOf(u);\n    if ((t === 'claimed-file' || t === '') && st && st.authFile")],
            [comp('test_p0a_auth_type_probe.py'), comp('test_p0a_auth_probe_binding.py')]),
    'MA2': ([(C130, "    st.authProbe = opts && opts.userTap", "    st.authFile = (typeof __lastAuth !== 'undefined' && __lastAuth.f) || '';\n    st.authProbe = opts && opts.userTap"),
             (C170, "if (r === 'file' && current()) st.authFile = mediaEvidenceKey(u);", "if (r === 'file' && current()) { st.authFile = mediaEvidenceKey(u); globalThis.__lastAuth = { f: st.authFile }; }")],
            [comp('test_p0a_auth_type_probe.py'), comp('test_p0a_auth_probe_binding.py'), e2e('test_p0a_auth_nogo_ext.py')]),
    'MA3': ([(BG, "  if (sender.origin === 'null') return false;\n", "")], [NODE, AUD, e2e('x_audit_ext.py', 'b2')]),
    'MA4': ([], [e2e('test_p0a_auth_prod_ext.py', prod=True), e2e('x_audit_ext.py', 'b3', prod=True)]),   # Produktfassung mit offenem Shadow-DOM (nach dem Bau)
    'MA5': ([(BG, "    const want = NET_RULES.map((r) => r.id).concat(STRIP);", "    const want = NET_RULES.map((r) => r.id);"),
             (BG, "        addRules: NET_RULES.concat(stripRule()),\n", "        addRules: NET_RULES,\n"),
             (BG, "          NET_RULES.concat(stripRule()).every(", "          NET_RULES.every(")],
            [NODE, AUD, e2e('test_p0a_auth_dnr_ext.py')]),
    'MA6': ([(BG, "function typeProbeSerial(fn) { const p = typeProbeChain.then(fn, fn); typeProbeChain = p.catch(() => {}); return p; }",
              "function typeProbeSerial(fn) { return Promise.resolve().then(fn); }")], [NODE, AUD]),
    # ---------- P0-B: neue Mutationen ----------
    # N1 veralteter eigener Kandidat akzeptiert (aktuelle Entscheidung muss das eigene MPD binden)
    'N1': ([(C105, "      if (!r || r.state !== 'bound' || (r.alt || '') !== (d.offer.alt || '')) return false;", "      if (!r || (r.alt || '') !== (d.offer.alt || '')) return false;")],
           [nodewt('tests/dash_fresh_check.js')]),
    # N2 Nachprüfung nach der Planantwort fehlt (Webseitenknopf und Player)
    'N2': ([(C105, "    if (!dashOfferStill(d, sel.bind, scope)) { fuiLog(rid, 'plan:ende', 'nicht-mehr-aktuell'); toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl\n", ""),
            (C180, "        if (!dashOfferStill(d, sel.bind, scope)) { toast(DASH_CHANGED); return; }   // Quelle während des Plans gewechselt: keine Auswahl\n", "")],
           [nodewt('tests/dash_fresh_check.js')]),
    # N3 Fremdkandidat ersetzt eigene Frische (irgendein gebundenes MPD genügt)
    'N3': ([(C105, "      const own = mine ? b.list.filter((e) => e.p === mine) : [];\n      if (own.length !== 1) return false;\n      const r = b.res[own[0].key];\n"
             "      if (!r || r.state !== 'bound' || (r.alt || '') !== (d.offer.alt || '')) return false;\n"
             "      if (b.list.some((e) => e.p !== mine && b.res[e.key] && (b.res[e.key].state === 'bound' || b.res[e.key].reason === 'konkurrenz'))) return false;",
             "      if (!b.list.some((e) => b.res[e.key] && b.res[e.key].state === 'bound')) return false;")],
           [nodewt('tests/dash_fresh_check.js')]),
    # N4 500-ms-Rückdatierung wieder eingeführt
    'N4': ([(C060, "    return { from: Math.max(navAt, r.t), by: r.by, at: r.t };",
             "    return { from: Math.max(navAt, dashEpochSeen(r.by) || r.by === 'seite-loadstart' ? r.t - 500 : r.t), by: r.by, at: r.t };")],
           [nodewt('tests/dash_epoch_b3_check.js'), nodewt('tests/dash_epoch_check.js')]),
    # N5 Anfragebeginn ignoriert (Ankunftszeit statt Anfragebeginn)
    'N5': ([(C038, "      const hs = valid.filter((h) => known(h) && h.s > from);", "      const hs = valid.filter((h) => h.t > from);")],
           [nodewt('tests/dash_epoch_b3_check.js'), nodewt('tests/dash_bind_check.js')]),
    # N6 obere Segmentplangrenze fehlt
    'N6': ([(C038, "n >= r.lo && n < r.hi;", "n >= r.lo;")], [comp('test_dash_plan_window.py'), comp('test_dash_fp.py')]),
    # N7 falsche Periodenposition akzeptiert (untere Grenze des Periodenfensters fehlt)
    'N7': ([(C038, "n >= r.lo && n < r.hi;", "n >= 0 && n < r.hi;")], [comp('test_dash_plan_window.py')]),
    # N8 mehrdeutige Alternative als eindeutig behandelt
    'N8': ([(C038, "      if (mixed) { r.reason = 'alt-mixed'; return; }\n", "")], [comp('test_dash_plan_window.py'), comp('test_dash_alt.py')]),
}
AUDIT_IDS = ['M1', 'M2', 'M3', 'M4', 'M6', 'M7', 'M8', 'M9', 'M9b', 'M10', 'MB1a', 'MB1b', 'MB2', 'MB3a', 'MB3b', 'MB4', 'MA1', 'MA2', 'MA3', 'MA4', 'MA5', 'MA6']
NEW_IDS = ['N1', 'N2', 'N3', 'N4', 'N5', 'N6', 'N7', 'N8']


def sh(cmd, **k):
    return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **k)


def run(mid):
    edits, testers = M[mid]
    wt = S + '/mut/' + mid
    ld = S + '/logs/mut/' + mid
    shutil.rmtree(ld, ignore_errors=True)
    os.makedirs(ld)
    sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
    r = sh(['git', '-C', REPO, 'worktree', 'add', '-q', '--detach', wt, END])
    assert r.returncode == 0, r.stderr
    for f, a, b in edits:
        p = os.path.join(wt, f)
        t = open(p, encoding='utf-8').read()
        assert t.count(a) == 1, (mid, f, t.count(a), a[:60])
        open(p, 'w', encoding='utf-8').write(t.replace(a, b))
    diff = sh(['git', '-C', wt, 'diff']).stdout
    ext_test, ext_prod = S + '/mut-ext/' + mid + '-test', S + '/mut-ext/' + mid + '-prod'
    for mode, out in (('test', ext_test), ('prod', ext_prod)):
        b = sh(['node', os.path.join(wt, 'tests', 'build_unpacked.js'), out, mode])
        assert b.returncode == 0, b.stderr
    if mid == 'MA4':   # Vertrauensgrenze brechen: Produktfassung mit offenem Shadow-DOM (sonst identisch)
        c = open(ext_prod + '/content.js', encoding='utf-8').read()
        a = "root = hostEl.attachShadow({ mode: 'closed' });"
        assert c.count(a) == 1
        open(ext_prod + '/content.js', 'w', encoding='utf-8').write(c.replace(a, "root = hostEl.attachShadow({ mode: 'open' });"))
        diff = "--- prod/content.js (nach dem Bau)\n+++ prod/content.js (mutiert)\n-" + a + "\n+root = hostEl.attachShadow({ mode: 'open' });\n"
        activation = {'prodOpenShadow': "attachShadow({ mode: 'open' })" in open(ext_prod + '/content.js', encoding='utf-8').read()}
    else:
        built = open(ext_test + '/content.js', encoding='utf-8').read() + open(ext_test + '/background.js', encoding='utf-8').read()
        activation = {}
        for i, (f, a, b) in enumerate(edits):
            src = open(os.path.join(wt, f), encoding='utf-8').read()
            activation[f + ':' + str(i)] = ((b in built and b in src) if b.strip() else (a not in built and a not in src))
    open(ld + '/diff.patch', 'w', encoding='utf-8').write(diff)
    res = {'id': mid, 'end': END, 'diffSha256': hashlib.sha256(diff.encode()).hexdigest(), 'files': sorted(set(e[0] for e in edits)) or ['(Bau) content.js'],
           'activation': activation, 'tests': []}
    for t in testers:
        if t[0] == 'node':
            r = sh([t[0], t[1] if t[1].startswith('/') else os.path.join(wt, t[1]), os.path.join(wt, t[2])], cwd=wt, timeout=600)
            name = os.path.basename(t[1])
        elif t[0] == 'nodewt':
            r = sh(['node', os.path.join(wt, t[1]), wt], cwd=wt, timeout=600)
            name = os.path.basename(t[1])
        elif t[0] == 'comp':
            r = sh('cd %s/tests && KADRI_CHROMIUM=/opt/pw-browsers/chromium timeout -k 10 900 xvfb-run -a python3 -u %s' % (wt, t[1]), timeout=1000)
            name = t[1]
        else:
            ext = ext_prod if t[2] else ext_test
            scr = S + '/auditchecks/' + t[1] if t[1].startswith('x_') else t[1]
            env = 'KADRI_PROD_EXT=%s ' % ext_prod if t[2] else ''
            r = sh('cd %s/tests && %sKADRI_EXT=%s KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=%s/harness timeout -k 10 1500 xvfb-run -a python3 -u %s %s'
                   % (wt, env, ext, S, scr, ' '.join(t[3:])), timeout=1600)
            name = t[1] + ('[' + ' '.join(t[3:]) + ']' if t[3:] else '') + (' (prod)' if t[2] else '')
        out = r.stdout + r.stderr
        open(ld + '/' + name.replace('/', '_').replace(' ', '_') + '.log', 'w', encoding='utf-8').write(out)
        lines = out.splitlines()
        erg = [l for l in lines if l.startswith('ERGEBNIS') or l.startswith('RESULT')]
        fails = [l[:200] for l in lines if l.startswith('FAIL')]
        if t[0] == 'nodewt' and not fails and r.returncode == 1 and 'AssertionError' in out:   # (assert-basierte Prüfer)
            fails = [l[:200] for l in lines if 'AssertionError' in l or l.strip().startswith('message:')][:2]
        res['tests'].append({'tester': name, 'exit': r.returncode, 'ergebnis': erg[-1] if erg else None, 'fails': fails})
    res['detected'] = any(x['fails'] for x in res['tests'])
    res['crashOnly'] = (not res['detected']) and any(x['exit'] not in (0, 1) or not x['ergebnis'] for x in res['tests'])
    sh(['git', '-C', REPO, 'worktree', 'remove', '--force', wt])
    shutil.rmtree(ext_test, ignore_errors=True)
    shutil.rmtree(ext_prod, ignore_errors=True)
    res['cleanedUp'] = not os.path.exists(wt) and not os.path.exists(ext_test) and not os.path.exists(ext_prod) and \
        wt not in sh(['git', '-C', REPO, 'worktree', 'list']).stdout
    json.dump(res, open(ld + '/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: res[k] for k in ('id', 'diffSha256', 'activation', 'detected', 'crashOnly', 'cleanedUp')}, ensure_ascii=False))
    for x in res['tests']:
        print('   ', x['tester'], 'exit', x['exit'], x['ergebnis'], ('| ' + x['fails'][0]) if x['fails'] else '')
    sys.stdout.flush()


if __name__ == '__main__':
    if not END:
        raise SystemExit('P0B_END fehlt (Endstand, gegen den mutiert wird)')
    ids = sys.argv[1:]
    if ids == ['ALL']:
        ids = AUDIT_IDS + NEW_IDS
    for mid in ids:
        run(mid)
