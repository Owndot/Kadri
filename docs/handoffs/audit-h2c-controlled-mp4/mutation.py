"""Nur auf einer temporären, neu ausgepackten Archivkopie anwenden."""
from pathlib import Path
import sys

assert not Path('.git').exists()
assert Path('src/127-player-mp4.js').is_file()
name,old,new = {
    'ziel': ('220', 'to = clamp(to, r.a, r.b);', 'to = clamp(to - 6, r.a, r.b);'),
    'probe': ('040', 'function authProbeUseful() { return NATIVE_NET_START; }',
              'function authProbeUseful() { return true; }')
}[sys.argv[1]]
f, = Path('src').glob(name+'-*.js')
s = f.read_text()
assert s.count(old)==1 and new not in s
f.write_text(s.replace(old,new))
