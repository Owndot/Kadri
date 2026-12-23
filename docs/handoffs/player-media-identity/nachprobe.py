"""Unveränderte Auditfälle und gezielte Gegenproben, nur mit Loopback.

Aufruf im Projektstamm nach dem Build. GA_LANG enthält die Ausgabe von medien.sh.
Ein Rohprotokoll pro Aufruf. Historische Sollwerte werden nicht umgeschrieben.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

AUDIT = 'a32a865789ad6ee558c912545a3b9db132274f4c'
CASES = {
    'url': ('ga_url', 'url-mp4,url-gross,zu-url,naechster,datei-tausch,url-erst,url-wieder,zurueck-app,url-wieder-vorgeladen,recover-app'),
    'kombi': ('ga_kombi', 'url-menue,mp4-dann-hls,hls-dann-mp4,menue-wechsel,spaet,blob-datei'),
    'app': ('ga_a1', 'GRENZE-json,GRENZE-anderes-element,GRENZE-html-spaet,GRENZE-206-ohne-typ'),
}
MUTATIONS = {
    'document': ('url-mp4-warten', "const docOf = opt.docKey || (() => typeof document === 'undefined' ? null : document);",
                 "const docOf = opt.docKey || (() => location.href.split('#')[0]);"),
    'identity': ('zurueck-app,url-wieder-vorgeladen', 'const master = elementStream(v);',
                 "const master = recent().filter(u => u.endsWith('/index.m3u8')).pop() || elementStream(v);"),
    'mute': ('naechster', 'releaseOriginalMute(st);\n    if (st.playbackCurrent', 'if (st.playbackCurrent'),
    'notice': ('', 'toastEl.textContent = tr(msg);',
               "toastEl.textContent = tr(msg) + ' https://example.invalid/synthetic.mp4?sig=SECRET';"),
}


def run(name, tmp, only=None):
    root = Path.cwd()
    media = Path(os.environ['GA_LANG']).resolve()
    tests = root / 'tests'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    hosts = tmp / 'hosts'
    hosts.write_text('127.0.0.1 localhost www.kadri-a.test www.kadri-b.test\n')
    build = root / 'dist' / ('test' if name == 'notice' else 'chrome')
    if name in MUTATIONS:
        cases, old, new = MUTATIONS[name]
        script = 'ga_url'
        build = Path(shutil.copytree(build, tmp / 'mutation'))
        content = build / 'content.js'
        text = content.read_text()
        if text.count(old) != 1:
            raise ValueError('Mutationsstelle nicht eindeutig')
        content.write_text(text.replace(old, new))
    else:
        script, cases = CASES[name]
        if only:
            if not set(only.split(',')) <= set(cases.split(',')):
                raise ValueError(only)
            cases = only
    if name == 'notice':
        test = tests / 'test_mp4.py'
    else:
        test = tmp / (script + '.py')
        test.write_bytes(subprocess.check_output([
            'git', 'show', AUDIT + ':docs/handoffs/audit-player-download-android-readiness/' + test.name]))
    env.update(GA_ONLY=cases, GA_LANG=str(media), GA_ANDRO=str(media / 'geraet'),
               GA_HLSJS=str(root / 'vendor/hls.min.js'), KADRI_EXT=str(build),
               JAVA_TOOL_OPTIONS='-Djdk.net.hosts.file=' + str(hosts), TMPDIR=str(tmp),
               PYTHONPATH=str(tests), PYTHONDONTWRITEBYTECODE='1')
    return subprocess.call(['unshare', '-Urn', sys.executable, str(tests / 'desktop_integration.py'),
                            '--isolated', sys.executable, '-u', str(test)], env=env)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        sys.exit(run(sys.argv[1], Path(folder), *sys.argv[2:]))
