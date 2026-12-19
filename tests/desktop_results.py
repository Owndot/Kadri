"""Aggregate individual reported verdicts without copying raw logs or identifiers."""
import csv
import json
from pathlib import Path
import re
import sys

from desktop_integration import ROOT, commands, hashes


def rows(log):
    return [(s, name.split('  – ')[0].strip()) for s, name in
            re.findall(r'^(FAIL|INVALID) +([^\n]+)', log, re.M)]


def totals(log):
    # Normale Zähler haben Vorrang vor der Zahl der Ausgabezeilen.
    summary = re.findall(r'^ERGEBNIS: (\d+) von (\d+)', log, re.M)
    pairs = re.findall(r'^RESULT .*? (?:PASS|FAIL) (\d+)/(\d+)', log, re.M)
    status = re.findall(r'^STATUS: PASS (\d+), FAIL (\d+), INVALID (\d+), NICHT AUSGEFÜHRT (\d+)', log, re.M)
    if status:
        return tuple(map(int, status[-1]))
    if summary or pairs:
        a, b = map(int, (summary or pairs)[-1])
        return a, b - a, 0, 0
    explicit = re.search(r'RESULT .*?EVIDENCE_PASS (\d+)|MUTATION RESULT PASS (\d+) mutants', log)
    if explicit:
        return int(explicit[1] or explicit[2]), 0, 0, 0
    # Ein explizites Sammelurteil zählt einmal, falls die Suite keine
    # Einzelzahl nennt. Mutationszähler ersetzen die jeweilige PASS-Zeile.
    passed = 0
    for line in log.splitlines():
        if re.match(r'^(?:PASS|OK|ok)(?:\s|:|$)|^RESULT download-predecessor PASS', line):
            count = re.search(r'mutations: (\d+)/\d+|media registry: (\d+) checks', line)
            passed += int(count[1] or count[2]) if count else 1
    return (passed, *(len(re.findall(r'^' + pattern + r'(?:\s|:|$)', log, re.M))
                      for pattern in ('FAIL', 'INVALID', 'NICHT AUSGEFÜHRT')))


def main(target, *dirs):
    out = Path(target)
    out.mkdir(exist_ok=True)
    files = {}
    current = hashes()
    for d in map(Path, dirs):
        plan = json.loads((d / 'plan.json').read_text())
        if current != plan['hashes']:
            raise ValueError('Bauabweichung ' + str(d))
        for name in plan['chosen']:
            stat = d / (name + '.json')
            if stat.exists():
                files[name] = (json.loads(stat.read_text()), (d / (name + '.log')).read_text(errors='replace'))
    programs = dict(commands(out))
    missing = programs.keys() - files.keys()
    if missing:
        raise ValueError(sorted(missing))
    old = ROOT / 'docs/handoffs/h2c-r1-hls-session-boundary/ergebnisse/regression'
    with (out / 'historie.tsv').open('w') as f:
        tab = csv.writer(f, delimiter='\t', lineterminator='\n')
        tab.writerow(['Programm', 'Alt', 'Prüfung', 'Heute'])
        for part in ('p0a_auth_prod_ext', 'p0a_auth_nogo_ext', 'p0a_auth_type_probe_ext',
                     'p0a_auth_type_probe', 'h1n_redirect_ui_ext'):
            name = 'test_' + part
            now = {key: status for status, key in rows(files[name][1])}
            for status, key in rows((old / (name + '.txt')).read_text()):
                today = now.pop(key, 'separat prüfen')
                if today == 'separat prüfen' and name == 'test_h1n_redirect_ui_ext' and 'player-resolve' in key:
                    prefix = key.split(': player-resolve')[0]
                    controls = [line for line in files[name][1].splitlines()
                                if line.startswith('OK   ' + prefix + ': player-resolve – ')]
                    if len(controls) >= 2:
                        today = 'neue UI-Kontrollen belegt'
                tab.writerow([name, status, key, today])
            if now:
                print('Zusätzliche Befunde', name, len(now))
    with (out / 'programme.tsv').open('w') as f:
        tab = csv.writer(f, delimiter='\t', lineterminator='\n')
        tab.writerow(['Programm', 'Gruppe', 'Exit', 'Sekunden', 'PASS', 'FAIL', 'INVALID', 'Nicht ausgeführt'])
        for name, cmd in programs.items():
            stat, log = files[name]
            group = ('Kanal' if any(s.startswith('tests/channel/') for s in cmd) else
                     'Node' if cmd[0] == 'node' else 'Matrix' if name.startswith('s4a_') else
                     'Regression' if any(s == 'tests/' + name + '.py' and name.startswith('test_') for s in cmd)
                     else 'Ergänzung')
            tab.writerow([name, group, stat['code'], stat['seconds'], *totals(log)])


if __name__ == '__main__':
    main(*sys.argv[1:])
