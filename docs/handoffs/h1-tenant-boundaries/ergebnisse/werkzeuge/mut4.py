"""Mutationen der Mandantengrenzen: je Mutation Kopie des Arbeitsbaums, jede Ersetzung genau einmal, Neubau, Prüfer.
Erkannt = mindestens ein Prüfer Exit != 0 (bzw. Generator bricht ab)."""
import os, re, shutil, subprocess, sys
ROOT = '<repo>'
SP = '<scratch>/mut4'
CHECKS = [('h1t', ['node', 'tests/h1t_tenant_boundary_check.js']), ('pslrel', ['node', 'tests/psl_release_check.js']),
          ('h1p', ['node', 'tests/h1p_psl_boundary_check.js']), ('dlsoll', ['node', 'docs/handoffs/h1-contract-closure/gegenproben/download_soll.js'])]
TL = "for (const t of KADRI_TENANT_SUFFIXES.split(',')) R.add(t);"
MUT = {
  'T1 Mandantenregeln aus psl.js entfernt (Stand f39e466)': [('vendor/psl.js', TL, '')],
  'T2 eine Endung (tumblr.com) nur in psl.js gestrichen': [('vendor/psl.js', 'wixsite.com,wordpress.com,tumblr.com,', 'wixsite.com,wordpress.com,')],
  'T3 Inhaltsskript ohne Mandantenregeln (Einbettung verändert)': [('tools/build.js', "const src = fs.readFileSync(path.join(ROOT, 'vendor', 'psl.js'), 'utf8');",
      "const src = fs.readFileSync(path.join(ROOT, 'vendor', 'psl.js'), 'utf8').replace(\"" + TL + "\", '');")],
  'T4 Chrome-Hintergrund ohne Mandantenregeln (eigene psl.js)': [('tools/build.js', "fs.copyFileSync(path.join(ROOT, 'vendor', 'psl.js'), path.join(dir, 'psl.js'));",
      "fs.writeFileSync(path.join(dir, 'psl.js'), fs.readFileSync(path.join(ROOT, 'vendor', 'psl.js'), 'utf8').replace(\"" + TL + "\", ''));")],
  'T5 Chrome baseDomain: Mandantenendung wird zur registrierbaren Domain': [('chrome/background.js', 'const baseDomain = (host) => pslBase(host);',
      "const baseDomain = (host) => { const b = pslBase(host), p = b.split('.'); return p.length > 2 && /^(wordpress\\.com|glitch\\.me)$/.test(p.slice(-2).join('.')) ? p.slice(-2).join('.') : b; };")],
  'T6 Chrome Endadress-/Sperrgrenze: inSessionBoundary nur Suffix': [('chrome/background.js', "  if (!b || !h || baseDomain(h) !== site) return false;", "  if (!b || !h) return false;")],
  'T7 Firefox ohne Mandantenregeln': [('firefox/background.js', 'const baseDomain = (host) => pslBase(host);',
      "const baseDomain = (host) => { const b = pslBase(host), p = b.split('.'); return p.length > 2 && p.slice(-2).join('.') === 'tumblr.com' ? 'tumblr.com' : b; };")],
  'T8 Aufrufer: ownSite ohne PSL (alte Längenregel, Mandanten aus Liste)': [('src/070-extern-ytdlnis.js', "    if (typeof pslBase === 'function') return pslBase(host);\n", '')],
  'T9 Generator: kürzeste statt längste Regel (PSL gewinnt)': [('tools/make-psl.js', "      if (R.has(rest)) return p.length - i;\n      if (i + 1",
      "      if (R.has(rest) && !KADRI_TENANT_SUFFIXES.split(',').includes(rest)) return p.length - i;\n      if (i + 1")],
}
GEN = {'T9 Generator: kürzeste statt längste Regel (PSL gewinnt)', 'G1 PSL-Ausnahme hebt Mandantenendung auf'}
MUT['G1 PSL-Ausnahme hebt Mandantenendung auf'] = [('vendor/public_suffix_list.dat', '// ===END ICANN DOMAINS===', '!glitch.me\n// ===END ICANN DOMAINS===')]
only = sys.argv[1:] or list(MUT)
for name in only:
    d = os.path.join(SP, re.sub(r'\W+', '_', name.split()[0]))
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run('git ls-files -co --exclude-standard -z | grep -zv "^dist/" | xargs -0 tar -cf - | tar -xf - -C ' + d, shell=True, cwd=ROOT, check=True)
    for f, a, b in MUT[name]:
        p = os.path.join(d, f); s = open(p).read()
        assert s.count(a) == 1, (name, f, s.count(a)); open(p, 'w').write(s.replace(a, b))
    res = []
    if name in GEN:
        g = subprocess.run(['node', 'tools/make-psl.js'], cwd=d, capture_output=True, text=True)
        res.append('make-psl=%d' % g.returncode)
        if g.returncode:
            print('ERKANNT' + ' | ' + name + ' | ' + ' '.join(res) + ' | ' + (g.stderr.strip().splitlines() or [''])[0][:90], flush=True); continue
    b = subprocess.run(['node', 'tools/build.js', '--test', '--test-firefox'], cwd=d, capture_output=True, text=True)
    if b.returncode:
        print('BAU-FEHLER | ' + name + ' | ' + b.stderr[-200:], flush=True); continue
    for lab, cmd in CHECKS:
        r = subprocess.run(cmd, cwd=d, capture_output=True, text=True)
        fails = [l[5:70] for l in r.stdout.splitlines() if l.startswith('FAIL')]
        res.append('%s=%d%s' % (lab, r.returncode, (' [' + '; '.join(fails[:2]) + ']') if fails else ''))
    det = any(not x.split('=')[1].startswith('0') for x in res)
    print(('ERKANNT' if det else 'NICHT ERKANNT') + ' | ' + name + ' | ' + ' | '.join(res), flush=True)
