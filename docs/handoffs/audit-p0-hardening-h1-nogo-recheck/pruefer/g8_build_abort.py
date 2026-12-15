"""Eigene Gegenproben N-H1-3 (Bauhygiene) an einem Wegwerf-Arbeitsbaum des Endstands (tools/build.js unverändert).
  python3 g8_build_abort.py <arbeitsbaum>
Je Fall: Endzustand von dist/ nach Abbruch bzw. Parallelbau. FAIL, wenn eine veröffentlichte Ausgabe unvollständig ist
(Teilmenge von chrome/firefox/ZIPs), eine veröffentlichte Produktfassung vom Wächter beanstandet wird oder ein Lauf Exit 0
meldet, ohne dass ein vollständiger, konsistenter Ausgabesatz vorliegt. Reste von dist/.build-* (Staging) = INFO."""
import hashlib, os, signal, subprocess, sys, time, json, zipfile
W = os.path.abspath(sys.argv[1]); DIST = os.path.join(W, 'dist')
RES = {'OK': 0, 'FAIL': 0, 'INFO': 0}
def out(k, n, v=''): RES[k] += 1; print('%-4s %s  – %s' % (k, n, json.dumps(v, ensure_ascii=False, default=str)[:300]), flush=True)
def treehash(d):
    h = hashlib.sha256()
    for r, _, fs in sorted(os.walk(d)):
        for f in sorted(fs):
            p = os.path.join(r, f); h.update((os.path.relpath(p, d) + '\0').encode()); h.update(hashlib.sha256(open(p, 'rb').read()).digest())
    return h.hexdigest()
def state():
    try: names = sorted(os.listdir(DIST))
    except FileNotFoundError: return {'names': []}
    st = {'names': names}
    for d in ('chrome', 'firefox'):
        if d in names: st[d] = treehash(os.path.join(DIST, d))
    return st
FULL = None
def judge(label, st, codes, allow_build_rest=True):
    pub = [n for n in st['names'] if not n.startswith('.build-')]
    rest = [n for n in st['names'] if n.startswith('.build-')]
    if rest: out('INFO', label + ': Staging-Rest in dist/', rest)
    complete = sorted(pub) == FULL['pub']
    consistent = complete and st.get('chrome') == FULL['chrome'] and st.get('firefox') == FULL['firefox']
    if pub and not complete: out('FAIL', label + ': unvollständige veröffentlichte Ausgabe', {'pub': pub, 'codes': codes}); return
    if complete and not consistent: out('FAIL', label + ': veröffentlichte Ausgabe weicht vom Referenzbau ab', {'st': st, 'codes': codes}); return
    if any(c == 0 for c in codes) and not complete: out('FAIL', label + ': Exit 0, aber kein vollständiger Ausgabesatz', {'pub': pub, 'codes': codes}); return
    if complete:
        g = subprocess.run(['node', os.path.join(W, 'tools', 'artifact-guard.js'), os.path.join(DIST, 'chrome')], capture_output=True, text=True)
        if g.returncode != 0: out('FAIL', label + ': veröffentlichte Produktfassung vom Wächter beanstandet', g.stdout[-200:]); return
    out('OK', label + (': vollständig und konsistent' if complete else ': nichts veröffentlicht'), {'pub': pub, 'codes': codes})
def build(extra=()):
    return subprocess.Popen(['node', os.path.join(W, 'tools', 'build.js')] + list(extra), cwd=W, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
# Referenz
p = build(); o = p.communicate()[0]; st = state()
FULL = {'pub': [n for n in st['names'] if not n.startswith('.build-')], 'chrome': st.get('chrome'), 'firefox': st.get('firefox')}
out('INFO', 'Referenzbau', {'code': p.returncode, 'pub': FULL['pub'], 'chrome': (FULL['chrome'] or '')[:16]})
# Abbrüche zu verschiedenen Zeitpunkten
for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
    for ms in (20, 60, 120, 200, 300, 400, 500, 600, 700):
        build().communicate()   # vorher vollständige alte Ausgaben (Abbruch muss auch diese entfernen oder ersetzen)
        p = build(); time.sleep(ms / 1000.0); p.send_signal(sig); p.communicate()
        judge('Abbruch %s nach %d ms (vorher vollständige alte Ausgabe)' % (sig.name, ms), state(), [p.returncode])
# Parallelbau
for n in (2, 3):
    for rep in range(3):
        ps = [build() for _ in range(n)]
        codes = [q.communicate() and q.returncode for q in ps]
        judge('Parallelbau %d× (Wdh. %d)' % (n, rep + 1), state(), codes)
print('ERGEBNIS %s' % json.dumps(RES)); sys.exit(1 if RES['FAIL'] else 0)
