"""Read preserved inputs only. Do not infer a historical disk hash from a Git revision."""
import collections
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from desktop_results import totals

root, out = map(Path, sys.argv[1:])
out.mkdir(exist_ok=True)
published = Path('docs/handoffs/desktop-integration-after-h2/programme.tsv')
old = {r[0]: r[1:] for r in list(csv.reader(published.open(), delimiter='\t'))[1:]}
changed = set(subprocess.check_output(['git', 'log', '--format=', '--name-only', '6aeee65..fe17bab',
                                       '--', 'tests']).decode().splitlines())
last, records, builds = {}, [], set()
incomplete = {'full': {'test_metadata_seek', 'test_h1f_diag_reset_ext', 'passive_player_capture',
                       'browser_download_feasibility'}, 'times': {'test_metadata_seek'}}
order = 'full add control guard times meta lifetime ssim serial guard-final ui-final'
for d in order.split():
    plan = json.loads((root / d / 'plan.json').read_text())
    builds.add(json.dumps(plan['hashes'], sort_keys=True))
    for n in plan['chosen']:
        stat = json.loads((root / d / (n + '.json')).read_text())
        log = (root / d / (n + '.log')).read_bytes()
        script = next(a for a in plan['jobs'][n] if a.startswith('tests/'))
        counts = totals(log.decode(errors='replace'))
        status = 'Teilprotokoll' if n in incomplete.get(d, set()) else 'Exit'
        rec = [d, n, plan['commit'], script, 'variiert' if script in changed else 'gleich',
               'unbekannt', stat['code'], *counts, status, hashlib.sha256(log).hexdigest()]
        records.append(rec)
        last[n] = rec
        if d == 'full':
            assert 'START ' + n + '\n' in (root / 'progress').read_text()
            assert 'END ' + str(stat) + '\n' in (root / 'progress').read_text()
assert len(builds) == 1 and last.keys() == old.keys()
assert all(list(map(int, old[n][3:])) == rec[7:11] and int(old[n][1]) == rec[6] for n, rec in last.items())
print('Plan hashes', len(plan['hashes']))
for tag, group in [('first', records[:165]), ('repeats-and-additions', records[165:]), ('published', list(last.values()))]:
    print(tag, len(group), collections.Counter(r[4] for r in group), collections.Counter(r[6] for r in group),
          [sum(r[i] for r in group) for i in (7, 8, 9)])
    if tag == 'published':
        continue
    with (out / ('historical-' + tag + '.tsv')).open('x') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow('Ordner Programm PlanCommit Einstieg GitVergleich DiskSHA256 Exit PASS FAIL INVALID NOT_RUN Abschluss LogSHA256 InBilanz'.split())
        for rec in group:
            w.writerow([*rec, int(last[rec[1]] is rec)])
