"""Linux Desktop-Chromium. Ein Netz-Namespace und ein temporäres Verzeichnis pro Programm."""
import concurrent.futures
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time

import desktop_evidence as evidence

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / 'tests'
PY = [sys.executable, '-u']
PROD = set('hls_identity_download_ext address_playback_ext media_identity_ext mp4_to_hls_ext position_ext hls_reopen_ext h2c_webm_ext app_html_ext app_completion_ext activation_current_ext mp4_origin_ext diag_prod_ext p0a_auth_prod_ext h2b_mp4_function_ext h2c_app_output_ext h2c_guard_ext h2c_hls_session_ext h2c_mp4_ext h2c_session_ext h2n_native_roles_ext media_compat_ext'.split())
PLAYERS = {
    'dashjs-4.7.4/package/dist/dash.all.min.js': '3a1db51ed00412c16f9edb304db69ac84f1ffce8aa2d61caf4895aa9c9bdf0df',
    'dashjs-5.2.1/package/dist/modern/umd/dash.all.min.js': '3a22b1f4576ab294f41e56f156cec7972a5f83edda379416778293ff22d2eb49',
    'shaka-player-4.11.7/package/dist/shaka-player.compiled.js': 'd2df92072b51dafdd322fbeb8635f75defe3bf7fd81905780d818f78b98d8553',
}


def isolated():
    if {n for _, n in socket.if_nameindex()} != {'lo'}:
        raise RuntimeError('isoliertes Netz erforderlich')
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        flags = struct.unpack('16sH', fcntl.ioctl(s, 0x8913, struct.pack('16sH', b'lo', 0)))[1]
        fcntl.ioctl(s, 0x8914, struct.pack('16sH', b'lo', flags | 1))
    os.execvp(sys.argv[2], sys.argv[2:])


def commands(out):
    yield 's4a_dash_player_matrix', PY + ['tests/s4a_dash_player_matrix.py']
    for p in sorted(TEST.glob('test_*.py'), key=lambda p: (not p.name.endswith('_ext.py'), p.name)):
        yield p.stem, PY + [str(p.relative_to(ROOT))]
    for p in sorted(TEST.glob('*_check.js')) + sorted((TEST / 'channel').glob('*_check.js')):
        opts = ['--expose-gc', '--max-old-space-size=32'] if p.stem == 'proxy_memory_check' else []
        args = {'guard_check': ['chrome/background.js'], 'ff_net_check': ['firefox/background.js']}.get(p.stem, [])
        if p.stem in ('download_source_check', 'media_registry_check', 'popup_downloads_check'):
            args = ['--mutations']
        yield p.stem, ['node', *opts, str(p.relative_to(ROOT)), *args]
    for name in ('media_fixture_match passive_player_capture p4_device_page_check exit_contract_check '
                 'dash_plan_helper_check h3_dash_budget_check s3d_dash_page_check s3d_dash_page_e2e '
                 's3d_dash_page_redirect_e2e h1p_build_lock_check dnr_scope_mutation').split():
        yield name, PY + ['tests/' + name + '.py']
    yield 'm9_diagnostic_bridge', PY + ['tests/test_p0b_m9_header_lifetime_ext.py', '--diagnostic-bridge']
    yield 'privacy_browser', PY + ['tests/privacy_browser.py', '--kadri']
    yield 'browser_download_feasibility', PY + ['tests/browser_download_feasibility.py', '--extension',
                                              'dist/test', '--output', str(out / 'feasibility.json')]
    yield 'test_lock', PY + ['tests/delivery/test_lock.py', '.github/workflows/p4-test-extension.yml',
                             'feature/c3-helper-mp4', 'SOURCE_SHA HELPER_SHA WASM_CORE_ORIGIN_SHA']
    for name in ('package_upload_gate_check', 'sync_src_check'):
        yield name, ['bash', 'tests/' + name + '.sh']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def hashes():
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted((ROOT / 'dist').rglob('*')) if p.is_file()
            and p.relative_to(ROOT).as_posix() not in {
                'dist/' + d + '/_metadata/generated_indexed_rulesets/_ruleset1' for d in ('test', 'chrome')}}


def preflight():
    for cmd in 'ffmpeg ffprobe node java javac openssl git unshare timeout zip'.split():
        if not shutil.which(cmd):
            raise RuntimeError(cmd)
    subprocess.run(['node', '-e', "require('playwright')"], check=True)
    subprocess.run(PY + ['-c', 'import playwright, yaml'], check=True)
    pin = subprocess.check_output(['git', '-C', os.environ['HELPER_SRC'], 'rev-parse', 'HEAD'], text=True).strip()
    if 'helper_commit=' + pin not in (ROOT / 'vendor/dash-harness/SOURCE').read_text().splitlines():
        raise RuntimeError('Helper-Pin')
    host = Path(os.environ['HELPER_HOST_DIR'])
    fx = Path(os.environ['S4A_FIXTURES'])
    files = [Path(os.environ['KADRI_CHROMIUM']), Path(os.environ['FIXTURE_MEDIA']) / 'clip.mp4',
             TEST / 'web/public/s3d-dash/manifest.mpd']
    files += [fx / d / 'manifest.mpd' for d in ('sb', 'wm', 'vm')]
    files += [host / 'classes/de/evp/helfer' / (c + '.class') for c in ('ChannelHarness', 'dash/DashPlan', 'dashdl/DashEngine')]
    files += [host / 'lib' / ('libkadri_pairing_poc' + s + '.so') for s in ('', '_testinit')]
    files += [ROOT / 'dist' / d / f for d in ('chrome', 'test') for f in ('manifest.json', 'content.js', 'background.js')]
    for p in files:
        if not p.is_file() or not p.stat().st_size:
            raise RuntimeError(p)
    for name, digest in PLAYERS.items():
        if sha(Path(os.environ['S4A_PLAYERS']) / name) != digest:
            raise RuntimeError(name)
    subprocess.run(['sha256sum', '--quiet', '-c', 'SHA256SUMS'], cwd=fx, check=True)
    subprocess.run(['git', 'cat-file', '-e', 'e044acad5b427ea4a008fed468201e6c6f19cb8a:channel/channel-downloads.js'], check=True)
    subprocess.run(['unshare', '-Urn', sys.executable, __file__, '--isolated', 'true'], check=True)


def main():
    os.chdir(ROOT)
    out = Path(sys.argv[1]).resolve()
    items = list(commands(out))
    jobs = dict(items)
    if len(items) != len(jobs):
        raise ValueError('Doppelter Programmname')
    chosen = sys.argv[2:] or list(jobs)
    for name in set(chosen) & evidence.CASES.keys():
        jobs[name] = PY + [str(out / 'grenze.py')]
    if not set(chosen) <= jobs.keys() or len(chosen) != len(set(chosen)):
        raise ValueError(chosen)
    preflight()
    before = hashes()
    out.mkdir(mode=0o700)
    (out / 'matrix').mkdir()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    common, audit = evidence.prepare(out, chosen, before)
    evidence.write(out / 'plan.json', dict(common, commit=commit, hashes=before, jobs=jobs, chosen=chosen))

    def run(name):
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')
               and not k.endswith('_ONLY') and k not in ('S4A_MEASURE', 'TESTS')}
        prod = name.removeprefix('test_') in PROD or name in evidence.CASES
        reference = audit if name in evidence.CASES else None
        if reference:
            env['GR_ONLY'] = evidence.CASES[name]
        if before != hashes():
            raise RuntimeError('Bau vor Start verändert')
        row = evidence.start(out, name, jobs[name], common, reference)
        start = time.monotonic()
        print('START', name, flush=True)
        with tempfile.TemporaryDirectory(prefix='kadri-') as tmp, (out / (name + '.log')).open('x') as log:
            env.update(TMPDIR=tmp, PRIVACY_OUT=str(out), PYTHONPATH=str(TEST), PYTHONDONTWRITEBYTECODE='1',
                       KADRI_EXT=str(ROOT / ('dist/chrome' if prod else 'dist/test')),
                       KADRI_PROD_EXT=str(ROOT / 'dist/chrome'), EXT_DIR=str(ROOT / 'dist/test'),
                       KADRI_CAPTURE_CHROMIUM=env['KADRI_CHROMIUM'], S4A_OUT=str(out / 'matrix'))
            cmd = ['timeout', '-k', '15', '3600', 'unshare', '-Urn', sys.executable, __file__, '--isolated', *jobs[name]]
            result = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT)
        seconds = round(time.monotonic() - start, 1)
        evidence.finish(out, row, result.returncode, seconds, reference, before == hashes())
        print('END', name, result.returncode, seconds, flush=True)
        return result.returncode

    # Zeitreferenzen und Abrufvergleich bei 8-facher Wiedergabe nicht mit
    # konkurrierenden Browsern messen.
    serial = [n for n in chosen if n in ('test_address_playback_ext', 'test_h2c_av_sync_ext', 'test_h2c_webm_ext', 'passive_player_capture')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(os.getenv('JOBS', '2'))) as pool:
        codes = list(pool.map(run, [n for n in chosen if n not in serial]))
    codes.extend(run(n) for n in serial)
    if before != hashes():
        raise RuntimeError('Bau verändert')
    print('Bau unverändert.', len(codes), 'Programme.', sum(bool(c) for c in codes), 'mit Fehlerstatus.')
    return int(any(codes))


if __name__ == '__main__':
    if sys.argv[1] == '--isolated':
        isolated()
    sys.exit(main())
