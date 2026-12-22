#!/usr/bin/env bash
# Alle künstlichen Änderungen ausschließlich in einer neuen lokalen Kopie.
set -eu
: "${OUT:?Absoluten Pfad für einen neuen Ordner außerhalb des Repositorys angeben}"
case "$OUT" in /*) ;; *) exit 2 ;; esac
mkdir -m700 "$OUT"
git clone -q --local --no-checkout --no-tags . "$OUT/copy"
cd "$OUT/copy"
git switch -q --detach 93f8737d763d986bed7d52a0e661da252cfe97f0
unset KADRI_PRODUCT_COMMIT KADRI_REPEAT_OF
node tools/build.js --test
export PYTHONPATH="$PWD/tests" PYTHONDONTWRITEBYTECODE=1
probe() {
    python3 tests/desktop_integration.py "$OUT/$1" h2c_app_output_check
}
probe clean
printf '\n# Local helper fingerprint control\n' >> tests/h2c_ui.py
export KADRI_REPEAT_OF="$OUT/clean"
probe helper
printf '\nconsole.log("FAIL synthetic control"); process.exitCode = 1;\n' >> tests/h2c_app_output_check.js
export KADRI_REPEAT_OF="$OUT/helper"
code=0
probe forced || code=$?
test "$code" = 1
python3 tests/desktop_results.py "$OUT/report" "$OUT/clean" "$OUT/helper" "$OUT/forced"
python3 - <<'PY'
import csv, os
from pathlib import Path
out = Path(os.environ['OUT'])
def rows(name):
    with (out / 'report' / (name + '.tsv')).open() as f:
        return list(csv.DictReader(f, delimiter='\t'))
a,b,c = rows('attempts')
assert a['dirty'] == 'False' and b['dirty'] == c['dirty'] == 'True'
assert a['suite'] != b['suite'] and a['checker'] == b['checker'] != c['checker']
assert a['code'] == b['code'] == '0' and c['code'] == c['FAIL'] == '1'
assert rows('first') == [a] and rows('consolidated') == [c]
print('PASS dirty helper, checker, first and latest failure')
PY
python3 - <<'PY'
import os
from pathlib import Path
import desktop_evidence as e
out = Path(os.environ['OUT'])
helper = Path('tests/h2c_ui.py')
original = helper.read_bytes()
row = e.start(out, 'temporary', ['tests/h2c_app_output_check.js'], {}, None)
(out / 'temporary.log').write_text('PASS\n')
helper.write_bytes(original + b'\n# temporary edit\n')
helper.write_bytes(original)
assert e.snapshot(None)[0]['suite'] == row['suite']
try:
    e.finish(out, row, 0, 0, None, True)
except ValueError as ex:
    assert 'Stand während' in str(ex)
else:
    raise AssertionError('temporary change missed')
print('PASS temporary change detected')
for name, sources in [('missing', ['helper']), ('duplicate', ['clean', 'clean'])]:
    target = out / name
    target.mkdir()
    try:
        e.export(target, [out / d for d in sources])
    except ValueError:
        print('PASS rejected', name)
    else:
        raise AssertionError(name)
PY
