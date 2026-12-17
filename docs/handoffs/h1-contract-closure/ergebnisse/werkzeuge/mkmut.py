import os, shutil, subprocess, sys
# Kopie des Arbeitsbaums mit genau einer Ersetzung je Paar, dann Bau --test
ROOT='<repo>'; SP='<scratch>'
MUT = {
 # Inhaltsskript wieder mit der alten Heuristik (PSL nicht benutzt)
 'B-heuristic': [('src/070-extern-ytdlnis.js', "    if (typeof pslBase === 'function') return pslBase(host);\n", "")],
 # Download: Ersatzabruf über die Seite bei jedem Brückenfehler (Stand vor dem Vertragsabschluss)
 'B-viapage': [('src/090-oeffnen-download.js', "        onerror: refused, ontimeout: refused, onabort: fail });", "        onerror: viaPage, ontimeout: viaPage, onabort: fail });")],
}
k = sys.argv[1]
d = os.path.join(SP, 'mutb', k)
shutil.rmtree(d, ignore_errors=True)
shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns('.git', 'dist', 'node_modules', '__pycache__'))
for f, a, b in MUT[k]:
    p = os.path.join(d, f); s = open(p).read()
    assert s.count(a) == 1, (k, f, s.count(a)); open(p, 'w').write(s.replace(a, b))
r = subprocess.run(['node', 'tools/build.js', '--test'], cwd=d, capture_output=True, text=True)
print(k, 'build', r.returncode)
