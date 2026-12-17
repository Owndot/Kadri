import os, shutil, subprocess, sys, json
# Gegenproben H1-Vertragsabschluss: je Mutation Kopie des Arbeitsbaums, jede Ersetzung genau 1x, dann alle Modellprüfer
ROOT='<repo>'; SP='<scratch>'
BG, FB = 'chrome/background.js', 'firefox/background.js'
CTX_LINE = "    if (!no && wish === false && !session) { no = 'keine Sitzung in diesem Kontext'; code = 'session'; }\n"
MUT = {
 'V1-guard-deutet-wunsch': [  # alter Fehler: guard setzt anonymous für fremde Site, Wunsch erst danach gelesen
   (BG, "  m.site = site ? baseDomain(site) : '';\n", "  m.site = site ? baseDomain(site) : '';\n  try { if (m.site && baseDomain(u.hostname) !== m.site) m.anonymous = true; } catch (e) {}\n"),
   (BG, "    const wish = m.anonymous;\n", ""),
   (BG, "    let no = guard(m, from), code = no ? 'guard' : '';\n", "    let no = guard(m, from), code = no ? 'guard' : '';\n    const wish = m.anonymous;\n")],
 'V2-unklar-erlaubt': [(BG, "  if (wish !== true && wish !== false) return 'Sitzungswunsch unklar';", "  if (wish !== true && wish !== false) return '';")],
 'V3-fremd-still-anonym': [
   (BG, "    if (!no) { no = sessionContractRefusal(m, wish, port.sender); if (no) code = 'session'; }",
        "    if (!no && (() => { try { return baseDomain(new URL(m.url).hostname) === m.site; } catch (e) { return false; } })()) { no = sessionContractRefusal(m, wish, port.sender); if (no) code = 'session'; }"),
   (BG, CTX_LINE, "")],
 'V4-zweck-still-anonym': [(BG, "  if (typeof m.purpose !== 'string' || !SESSION_PURPOSES.has(m.purpose)) return 'Zweck ohne Sitzungsvertrag';",
                            "  if (typeof m.purpose !== 'string' || !SESSION_PURPOSES.has(m.purpose)) return '';"), (BG, CTX_LINE, "")],
 'V5-kontextzeile-entfernt': [(BG, CTX_LINE, "")],
 'V6-ff-unklar-erlaubt': [(FB, "  if (wish !== true && wish !== false) return 'Sitzungswunsch unklar';", "  if (wish !== true && wish !== false) return '';")],
 'P1-chrome-prelude-bang': [('chrome/prelude.js', "anonymous: o.anonymous === true || o.anonymous === false ? o.anonymous : null,", "anonymous: !!o.anonymous,")],
 'P2-ff-prelude-bang': [('firefox/prelude.js', "anonymous: o.anonymous === true || o.anonymous === false ? o.anonymous : null,", "anonymous: !!o.anonymous,")],
 'P3-chrome-prelude-code-weg': [('chrome/prelude.js', "fail(m.timeout ? 'timeout' : 'error', m.msg, typeof m.code === 'string' ? m.code : '');", "fail(m.timeout ? 'timeout' : 'error', m.msg, '');")],
 'E1-reset-code-weg': [(BG, "throw Object.assign(new Error('Schutzregeln konnten nicht zurückgesetzt werden'), { kadriCode: 'protection' });", "throw new Error('Schutzregeln konnten nicht zurückgesetzt werden');")],
 'E2-regelphase-code-weg': [(BG, "ac.signal.aborted ? 'aborted' : !sent ? 'protection' : bounded ?", "ac.signal.aborted ? 'aborted' : bounded ?")],
 'D1-viapage-bei-fehler': [('src/090-oeffnen-download.js', "        onerror: refused, ontimeout: refused, onabort: fail });", "        onerror: viaPage, ontimeout: viaPage, onabort: fail });")],
 'D2-viapage-bei-wurf': [('src/090-oeffnen-download.js', "    } catch (e) { refused({ kadriError: 'protection', error: 'senden' }); }", "    } catch (e) { viaPage(); }")],
 'D3-viapage-bei-http-fehler': [('src/090-oeffnen-download.js', "if (r && r.status >= 200 && r.status < 300 && big(b)) ok(b, target); else fail();", "if (r && r.status >= 200 && r.status < 300 && big(b)) ok(b, target); else viaPage();")],
 'D4-download-ohne-psl': [('src/070-extern-ytdlnis.js', "    if (typeof pslBase === 'function') return pslBase(host);\n", "")],
 'D5-player-resolve-ohne-wunsch': [('src/080-helper-app.js', "          anonymous: !ownSite(u),\n", "")],
 'D6-ui-sitzungstext-weg': [('src/080-helper-app.js', "    if (k === 'session') return sessionRefusalText(r);\n", "")],
 'B1-bau-ohne-psl': [('tools/build.js', "JSON.stringify(VERSION) + ';' + pslInline());", "JSON.stringify(VERSION) + ';');")],
}
CHECKS = [('h1n', ['tests/h1n_bridge_boundary_check.js', BG]), ('h1n-ff', ['tests/h1n_bridge_boundary_check.js', FB]),
          ('h1ctx', ['tests/h1_bridge_context_check.js', BG]), ('h1ctx-ff', ['tests/h1_bridge_context_check.js', FB]),
          ('guard', ['tests/guard_check.js', BG]), ('guard-ff', ['tests/guard_check.js', FB]), ('ffnet', ['tests/ff_net_check.js', FB]),
          ('h1p', ['tests/h1p_psl_boundary_check.js', BG]), ('typeprobe', ['tests/type_probe_bridge_check.js', BG]),
          ('header', ['tests/header_context_check.js']), ('player', ['tests/player_priority_check.js']), ('dldiag', ['tests/download_diag_check.js']),
          ('dlsoll', ['docs/handoffs/h1-contract-closure/gegenproben/download_soll.js']), ('pslrel', ['tests/psl_release_check.js'])]
which = sys.argv[1:] or list(MUT)
for k in which:
    d = os.path.join(SP, 'mut3', k)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns('.git', 'dist', 'node_modules', '__pycache__'))
    for f, a, b in MUT[k]:
        p = os.path.join(d, f); s = open(p).read()
        assert s.count(a) == 1, (k, f, s.count(a)); open(p, 'w').write(s.replace(a, b))
    b = subprocess.run(['node', 'tools/build.js', '--test', '--test-firefox'], cwd=d, capture_output=True, text=True)
    res = {}
    for name, cmd in CHECKS:
        r = subprocess.run(['node'] + cmd, cwd=d, capture_output=True, text=True)
        lines = (r.stdout + r.stderr).splitlines()
        fails = [l for l in lines if l.startswith('FAIL') or 'AssertionError' in l or 'Error:' in l[:40]]
        res[name] = [r.returncode, len(fails), fails[0][:110] if fails else '']
    caught = [n for n, v in res.items() if v[0] != 0]
    print(json.dumps({'mutation': k, 'build': b.returncode, 'erkannt_von': caught, 'detail': {n: v for n, v in res.items() if v[0] != 0}}, ensure_ascii=False), flush=True)
