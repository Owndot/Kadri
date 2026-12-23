"""Local fingerprints and append-only desktop measurements (raw inputs stay private)."""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid

from desktop_results import totals

ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ('src', 'chrome', 'firefox', 'channel', 'vendor', 'tools', 'package.json')
AUDIT = 'b5bc2c9460c263a4dc1e8cb85dbdcbc075dc8ca5'
AUDIT_FILE = 'docs/handoffs/audit-desktop-integration-after-h2/grenze.py'
CASES = {
    'audit_app_html': 'html-200,login-umleitung',
    'audit_app_limits': ('cl-65536,cl-65537,chunk-65536,chunk-65537,riesig-206,bereich-zu-gross,'
                         'teil-dann-abriss,langsam-ok,langsam-spaet,quellwechsel,schliessen-spaet'),
}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(files):
    return digest(json.dumps(files, sort_keys=True, separators=(',', ':')).encode())


def write(path, data):
    with path.open('x') as f:
        json.dump(data, f, sort_keys=True, indent=2)


def inputs(audit=None):
    # Hash actual files including new helpers. No dependency inference from import names.
    paths = {p.relative_to(ROOT).as_posix(): p
             for folder in ('tests', 'tools', '.github/workflows')
             for p in (ROOT / folder).rglob('*')
             if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}
    if os.getenv('KADRI_HLS_FIXTURES'):
        directory = Path(os.environ['KADRI_HLS_FIXTURES'])
        for p in directory.glob('[ab]/*'):
            if p.is_file() and p.suffix in ('.m3u8', '.mp4', '.ts'):
                paths['fixtures/' + p.relative_to(directory).as_posix()] = p
    if audit:
        paths[AUDIT_FILE] = audit
    # ctime is local only. It changes even when a helper is edited then
    # restored byte-for-byte during execution. Keep it out of the suite hash.
    stamps = {}
    for name, path in paths.items():
        stat = path.stat()
        stamps[name] = (stat.st_ino, stat.st_ctime_ns)
    return {name: digest(p.read_bytes()) for name, p in paths.items()}, fingerprint(stamps)


def snapshot(audit):
    files, stamp = inputs(audit)
    return dict(commit=git('rev-parse', 'HEAD').decode().strip(),
                dirty=bool(git('status', '--porcelain', '--untracked-files=all')),
                suite=fingerprint(files), stamp=stamp), files


def prepare(out, chosen, hashes):
    if out.is_relative_to(ROOT / 'tests') or out.is_relative_to(ROOT / 'tools'):
        raise ValueError('Ausgabe außerhalb der Prüferverzeichnisse ablegen')
    audit = None
    if CASES.keys() & set(chosen):
        audit = out / 'grenze.py'
        with audit.open('xb') as f:
            f.write(git('show', AUDIT + ':' + AUDIT_FILE))
    product = git('rev-parse', '--verify', os.getenv('KADRI_PRODUCT_COMMIT', 'HEAD') + '^{commit}').decode().strip()
    subprocess.run(['git', 'diff', '--quiet', product, '--', *PRODUCT], cwd=ROOT, check=True)
    if git('ls-files', '--others', '--exclude-standard', '--', *PRODUCT):
        raise ValueError('Unversionierte Produktdateien')
    parent = os.getenv('KADRI_REPEAT_OF')
    run = uuid.uuid4().hex
    build = fingerprint({p: h for p, h in hashes.items() if not p.endswith('.zip')})
    common = dict(run=run, product=product, build=build, previous='')
    if parent:
        old = json.loads((Path(parent) / 'plan.json').read_text())
        if old['product'] != product or old['build'] != build or not set(chosen) <= set(old['chosen']):
            raise ValueError('Wiederholung braucht denselben Produktstand, Bau und vorhandene Programme')
        common['previous'] = old['run']
    return common, audit


def start(out, name, job, common, audit):
    state, files = snapshot(audit)
    script = AUDIT_FILE if name in CASES else next(arg for arg in job if arg.startswith('tests/'))
    row = dict(common, **state, name=name, checker=files[script], cases=CASES.get(name, ''),
               log=name + '.log')
    write(out / (name + '.start.json'), row)
    # Store the manifest once, even if several jobs start together.
    manifest = out / (state['suite'] + '.inputs.json')
    try:
        write(manifest, files)
    except FileExistsError:
        pass
    return row


def finish(out, row, code, seconds, audit, unchanged):
    state, _ = snapshot(audit)
    log = (out / row['log']).read_bytes()
    row.update(code=code, seconds=seconds, counts=totals(log.decode(errors='replace')),
               log_sha256=digest(log), stable=unchanged and all(row[k] == v for k, v in state.items()))
    write(out / (row['name'] + '.json'), row)
    if not row['stable']:
        raise ValueError('Stand während des Programms geändert: ' + row['name'])


def export(out, dirs):
    """Keep the entire chain. Never prefer a passing measurement over a later failure."""
    rows, first, last = [], {}, {}
    seen = set()
    for d in map(Path, dirs):
        plan = json.loads((d / 'plan.json').read_text())
        run = plan['run']
        if run in seen or fingerprint({p: h for p, h in plan['hashes'].items() if not p.endswith('.zip')}) != plan['build']:
            raise ValueError('Doppelter Lauf oder abweichender Bau')
        seen.add(run)
        for name in plan['chosen']:
            row = json.loads((d / (name + '.json')).read_text())
            start_row = json.loads((d / (name + '.start.json')).read_text())
            script = AUDIT_FILE if name in CASES else next(a for a in plan['jobs'][name] if a.startswith('tests/'))
            log = (d / (name + '.log')).read_bytes()
            files = json.loads((d / (row['suite'] + '.inputs.json')).read_text())
            if (not row['stable'] or row['name'] != name or row['log'] != name + '.log'
                    or any(row[k] != plan[k] for k in ('run', 'product', 'build', 'previous'))
                    or any(row[k] != v for k, v in start_row.items()) or files[script] != row['checker']
                    or fingerprint(files) != row['suite'] or digest(log) != row['log_sha256']
                    or list(totals(log.decode(errors='replace'))) != row['counts']):
                raise ValueError('Inkonsistenter Nachweis: ' + name)
            if row['previous'] != last.get(name, {}).get('run', ''):
                raise ValueError('Erstlauf fehlt oder Wiederholung nicht verkettet: ' + name)
            if rows and (row['product'], row['build']) != (rows[0]['product'], rows[0]['build']):
                raise ValueError('Getrennte Auswertungen für verschiedene Produktstände erforderlich')
            first.setdefault(name, row)
            last[name] = row
            rows.append(row)
    fields = 'name run previous product build commit dirty suite checker cases code log log_sha256'.split()
    for table, data in [('attempts', rows), ('first', first.values()), ('consolidated', last.values())]:
        with (out / (table + '.tsv')).open('x') as f:
            tab = csv.writer(f, delimiter='\t', lineterminator='\n')
            tab.writerow([*fields, 'PASS', 'FAIL', 'INVALID', 'NOT_RUN'])
            for r in data:
                tab.writerow([*(r[k] for k in fields), *r['counts']])
