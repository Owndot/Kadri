"""Wertet nur die im Kandidaten abgelegten Ergebnisse aus."""
from pathlib import Path
from collections import Counter
import re

root = Path('docs/handoffs/h2c-controlled-mp4/ergebnisse')
text = (root/'regression.txt').read_text()
a,b = text.split('## Abweichend:')
same = re.findall(r'^\s*(\d+) (\S+\.py) (.*)$',a,re.M)
delta = re.findall(r'^  (\S+\.py)\n    ad25493: .*\n    neu: +(.+)$',b,re.M)
assert (len(same), len(delta)) == (73,12)
rows = []
for code,name,line in same + [('',name,row) for name,row in delta]:
    fail,invalid = map(int,re.search(r'FAIL=(\d+) INVALID=(\d+)',line).groups())
    abort = code=='1' and 'ERGEBNIS:' not in line
    if not code or abort:
        log = (root/'regression-roh-auszug'/(name[:-3]+'.txt')).read_text()
        if abort:
            assert 'TimeoutError' in log
        else:
            assert line.split(' FAIL=')[0] in log
            assert len(re.findall('^FAIL ',log,re.M))==fail
            assert len(re.findall('^INVALID ',log,re.M))==invalid
    rc = int(code) if code else 1 if fail else 2 if invalid else 0
    rows.append((name,rc,fail,invalid,int(abort)))
    if rc:
        print('protokolliert' if code else 'abgeleitet',name,rc,fail,invalid,int(abort))
for k,group in [('gleich',rows[:73]),('delta',rows[73:]),('gesamt',rows),
                ('ohne Matrix',[row for row in rows if not row[0].startswith('s4a_dash_player_matrix')])]:
    print(k,'Exit',dict(sorted(Counter(r[1] for r in group).items())),
          'FAIL / INVALID / Abbruch',*[sum(r[i] for r in group) for i in [2,3,4]])
