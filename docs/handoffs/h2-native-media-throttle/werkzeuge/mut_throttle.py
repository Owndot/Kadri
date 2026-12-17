# Gegenmutationen der Drossel: je eine exakte Ersetzung in einer Kopie von chrome/background.js, danach derselbe Prüfer.
# Aufruf aus der Wurzel des Repos: python3 docs/handoffs/h2-native-media-throttle/werkzeuge/mut_throttle.py
import subprocess, sys, os, re, tempfile
R=os.getcwd(); D=tempfile.mkdtemp()
src=open(R+'/chrome/background.js').read()
M=[
 ('T-1 Site-Kürzel nur Stringtyp', "if (typeof e.s !== 'string' || !/^[0-9a-f]{16}$/.test(e.s)) return false;", "if (typeof e.s !== 'string') return false;"),
 ('T-2 unbekannte Felder zugelassen', "if (Object.keys(e).some((f) => f !== 'at' && f !== 's' && f !== 't' && f !== 'ok')) return false;", ""),
 ('T-3 Widerspruch ok+t zugelassen', "return !('t' in e && 'ok' in e);", "return true;"),
 ('T-4 Zeit nur Zahl', "if (!Number.isSafeInteger(e.at) || e.at < 0) return false;", "if (typeof e.at !== 'number' || !isFinite(e.at)) return false;"),
 ('T-5 Platzzahl je Site nicht geprüft', "if (n > TYPE_PROBE_SITE_SLOTS) throw new Error('Tabelle beschädigt');", ""),
 ('T-6 Gesamtzahl nicht geprüft', "if (keys.length > TYPE_PROBE_SLOTS) throw new Error('Tabelle beschädigt');", ""),
 ('T-7 Wiederöffnen ohne Site-Grenze', "if (hit.s !== s && Object.keys(t).filter((k) => t[k].s === s).length >= TYPE_PROBE_SITE_SLOTS) { if (dirty) await save(); return { ok: false, type: 'unknown' }; }", ""),
 ('T-8 Ergebnis darf widersprechen', "if (type === 'file') { if (e.t) return; e.ok = 1; } else { delete e.ok; e.t = type; }", "if (type === 'file') e.ok = 1; else e.t = type;"),
 ('T-9 Ergebnisfeld t beliebig', "if ('t' in e && e.t !== 'hls' && e.t !== 'dash') return false;", ""),
 ('T-10 Merkmal ok beliebig', "if ('ok' in e && e.ok !== 1) return false;", ""),
]
for name,a,b in M:
    assert src.count(a)==1, name
    f=D+'/'+name.split()[0]+'.js'; open(f,'w').write(src.replace(a,b))
    out=subprocess.run(['node',R+'/tests/h2n_throttle_store_check.js',f],capture_output=True,text=True).stdout
    fails=[l[5:90] for l in out.splitlines() if l.startswith('FAIL')]
    res=[l for l in out.splitlines() if l.startswith('RESULT')]
    print(('ERKANNT ' if fails else 'NICHT ERKANNT ')+name, '|', res[0] if res else '?', '|', fails[:2])
