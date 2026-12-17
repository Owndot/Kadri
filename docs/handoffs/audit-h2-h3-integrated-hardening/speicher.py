"""Originalprüfung unverändert ausführen. Nur Kategorien und Zählungen ausgeben."""
import contextlib, io, json, os, re, runpy, socket, sys
from playwright.sync_api import Worker
import common as c
assert [n for _,n in socket.if_nameindex()] == ['lo']
sink = sys.stdout
def log(*args):
    print(*args, file=sink, flush=True)
def classify(obj):
    out = set()
    def walk(x, group):
        if isinstance(x, dict):
            for k,v in x.items():
                g = ('Rahmen' if 'frame' in k.lower() else 'Download' if 'dl-' in k else
                     'Probe' if 'probe' in k.lower() else group)
                walk(k, 'Feldname')
                walk(v,g)
        elif isinstance(x,list):
            for v in x: walk(v,group)
        else:
            for name,pat in [('Ziffern','8791'), ('Marker','SECRET'), ('Pfad','/videos/'),
                             ('Dateityp',r'\.mp4'), ('Adresse',r'https?://'), ('Parameter',r'(?:token|sig)=')]:
                if re.search(pat,str(x),re.I):
                    out.add((group,name,type(x).__name__))
    walk(obj,'Sonstiges')
    return sorted(out)
pat = r'SECRET|8791|/videos/|\.mp4'
for x in [123879145, 'https://example.test/videos/a.mp4', 'SECRET', 'https://example.test/a?token=x']:
    log('Kontrolle',type(x).__name__,bool(re.search(pat,json.dumps(x))),classify(x))
evaluate = Worker.evaluate
samples = 0
def observe(w, expr, *args, **kwargs):
    global samples
    val = evaluate(w,expr,*args,**kwargs)
    if expr.strip() == 'async () => await chrome.storage.local.get(null)':
        samples += 1
        log('local',classify(val))
        log('session',classify(evaluate(w,'() => chrome.storage.session.get(null)')))
        log('DNR Medienregeln',evaluate(w,'async () => (await chrome.declarativeNetRequest.getSessionRules()).filter(r=>r.id>=900001 && r.id<=999999).length'))
    return val
Worker.evaluate = observe
orig = c.check
def count(label,ok,info=''):
    if label.startswith('Speicher der Erweiterung'): log('Original',bool(ok))
    if not ok: log('FAIL Index',len(c.results)+1)
    orig(label,ok,'')
c.check = count
class Discard(io.TextIOBase):
    def write(self,s): return len(s)
try:
    with contextlib.redirect_stdout(Discard()), contextlib.redirect_stderr(Discard()):
        runpy.run_path('tests/test_mp4.py',run_name='__main__')
    assert samples == 1
except BaseException as exc:
    log('Abbruch',type(exc).__name__,getattr(exc,'lineno',None))
    sys.exit(1)
finally:
    log('OK FAIL INVALID nicht ausgeführt',sum(c.results),len(c.results)-sum(c.results),len(c.INVALID),len(c.NOT_RUN))
