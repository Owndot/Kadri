"""pack.py <ziel> – stellt den Auditordner zusammen (Redaktion: Container-Pfade → <S>, Proxy-Umgebungsmeldungen der
Java-Laufzeit entfernt; nur nicht ignorierte Dateiendungen: .txt, .md, .patch, .py, .js, .sh, .java)."""
import glob, json, os, re, shutil, sys

S = '<S>'
D = os.path.abspath(sys.argv[1])
REDACT = [(re.compile(r'^.*Picked up (JAVA_TOOL_OPTIONS|_JAVA_OPTIONS):.*$', re.M), '[redigiert: Proxy-/Laufzeit-Umgebungsmeldung der Java-Laufzeit]')]
def clean(t):
    for r, s in REDACT: t = r.sub(s, t)
    t = t.replace(S, '<S>').replace('<home>', '<home>')
    return t
def put(src, rel):
    dst = os.path.join(D, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
    t = open(src, encoding='utf-8', errors='replace').read()
    open(dst, 'w', encoding='utf-8').write(clean(t))

shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
for f in glob.glob(S + '/audit/pruefer/*.py') + glob.glob(S + '/audit/pruefer/*.js'):
    put(f, 'pruefer/' + os.path.basename(f))
for f in glob.glob(S + '/audit/werkzeuge/*'):
    put(f, 'werkzeuge/' + os.path.basename(f))
# eigene und nachgefahrene Ergebnisse
for f in glob.glob(S + '/audit/ergebnisse/*.txt'):
    put(f, 'ergebnisse/' + os.path.basename(f))
for f in glob.glob(S + '/audit/ergebnisse/survivor/*.txt'):
    put(f, 'ergebnisse/ueberlebende/' + os.path.basename(f))
# Entwicklermutationen (76): Läufe, ORIG, EVAL, Zusammenfassung, Diffs
for n in ('ctrl1', 'laneA', 'laneB', 'laneH'):
    put(S + '/kaudit/runlogs/%s.log' % n, 'mutationen/entwickler/lauf-%s.txt' % n)
put(S + '/kaudit/runlogs/orig.txt', 'mutationen/entwickler/orig.txt')
put(S + '/kaudit/runlogs/eval.txt', 'mutationen/entwickler/eval.txt')
put(S + '/kaudit/logs/mut/summary.json', 'mutationen/entwickler/summary-json.txt')
for d in sorted(glob.glob(S + '/kaudit/logs/mut/*/')):
    i = os.path.basename(d.rstrip('/'))
    if os.path.exists(d + 'diff.patch') and i != 'CTRL': put(d + 'diff.patch', 'mutationen/entwickler/diffs/%s.patch' % i)
for f in glob.glob(S + '/kaudit/logs/mut/CTRL/*.log'):
    put(f, 'mutationen/entwickler/ctrl/' + os.path.basename(f)[:-4] + '.txt')
# Y1–Y9
put(S + '/yaudit/logs/ymut-all-run1.log', 'mutationen/y/ymut-alle-lauf1.txt')
put(S + '/yaudit/logs/ymut-yb4.log', 'mutationen/y/ymut-ctrl-y5-y7-mit-browserzuordnung.txt')
for d in ('ymut-run1', 'ymut'):
    for f in glob.glob(S + '/yaudit/logs/%s/*/diff.patch' % d):
        i = f.split('/')[-2]; put(f, 'mutationen/y/diffs/%s.patch' % i)
# Z1–Z13
for base, tag in (('zmut', 'lauf1'), ('zmut2', 'lauf2')):
    for d in sorted(glob.glob(S + '/%s/Z*/' % base) + glob.glob(S + '/%s/CTRL/' % base)):
        i = os.path.basename(d.rstrip('/'))
        for f in glob.glob(d + '*'):
            b = os.path.basename(f)
            if b == 'diff.patch': put(f, 'mutationen/z/%s/%s.patch' % (tag, i))
            else: put(f, 'mutationen/z/%s/%s/%s' % (tag, i, re.sub(r'\.(log|json)$', '.txt', b)))
put(S + '/zmut-all.log', 'mutationen/z/lauf1.txt'); put(S + '/zmut-z7.log', 'mutationen/z/lauf2-ctrl-z7.txt'); put(S + '/zmut-z10.log', 'mutationen/z/lauf2-z10-z13.txt')
# Regression
for v in ('end', 'base', 'end-nachlauf'):
    for f in glob.glob(S + '/regr/%s/**/*' % v, recursive=True):
        if os.path.isfile(f):
            rel = os.path.relpath(f, S + '/regr/' + v)
            put(f, 'ergebnisse/regression/%s/%s' % (v, re.sub(r'\.log$', '.txt', rel)))
for n in ('regr-end.out', 'regr-base.out', 'regr-nachlauf.out'):
    if os.path.exists(S + '/' + n): put(S + '/' + n, 'ergebnisse/regression/%s.txt' % n[:-4])
print('gepackt', sum(len(f) for _, _, f in os.walk(D)), 'Dateien')
