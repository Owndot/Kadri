"""Detail zu N-H1-3: Abbruch in der Frühphase (Bereinigung alter Ausgaben). Je Versuch: alter Vollbau, dann neuer Bau mit
Signal nach t ms; danach Dateizahl je veröffentlichtem Ordner, ZIP-Integrität und Wächterurteil der verbleibenden dist/chrome.
  python3 g8b_abort_detail.py <arbeitsbaum>"""
import os, signal, subprocess, sys, time, json, zipfile
W = os.path.abspath(sys.argv[1]); DIST = os.path.join(W, 'dist')
def count(d): return sum(len(f) for _, _, f in os.walk(d))
ref = None
for sig in (signal.SIGINT, signal.SIGKILL):
    for ms in (5, 10, 15, 20, 25, 30, 35, 40, 50):
        subprocess.run(['node', 'tools/build.js'], cwd=W, capture_output=True)
        if ref is None: ref = {d: count(os.path.join(DIST, d)) for d in ('chrome', 'firefox')}
        p = subprocess.Popen(['node', 'tools/build.js'], cwd=W, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(ms / 1000.0); p.send_signal(sig); p.wait()
        names = sorted(os.listdir(DIST)); r = {'sig': sig.name, 'ms': ms, 'code': p.returncode, 'names': names}
        for d in ('chrome', 'firefox'):
            if d in names: r[d + '_dateien'] = '%d/%d' % (count(os.path.join(DIST, d)), ref[d])
        for z in [n for n in names if n.endswith('.zip')]:
            try: zipfile.ZipFile(os.path.join(DIST, z)).testzip(); r[z] = 'ok'
            except Exception as e: r[z] = 'defekt'
        if 'chrome' in names:
            g = subprocess.run(['node', 'tools/artifact-guard.js', os.path.join(DIST, 'chrome')], cwd=W, capture_output=True, text=True)
            r['waechter_chrome'] = g.returncode
        partial = any(k.endswith('_dateien') and k and r[k].split('/')[0] != r[k].split('/')[1] for k in r)
        print(('TEIL ' if partial else 'GANZ ' if 'chrome' in names else 'LEER ') + json.dumps(r), flush=True)
