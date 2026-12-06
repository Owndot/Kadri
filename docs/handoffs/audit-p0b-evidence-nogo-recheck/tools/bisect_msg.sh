#!/bin/bash
# test_dash_msg.py (Fassung 085c79d, unverändert) gegen die gebauten Testfassungen von bc830c8~1 und bc830c8, eigener Netz-Namespace
S=${AUDIT_DIR:?}
for v in good bad; do
  (cd $S/base/tests && KADRI_EXT=$S/ext/bis-$v-test KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness timeout -k 15 900 xvfb-run -a python3 -u test_dash_msg.py) > $S/logs/bisect/msg-$v.log 2>&1
  echo "$v exit=$? $(grep -c '^FAIL' $S/logs/bisect/msg-$v.log) $(grep ERGEBNIS $S/logs/bisect/msg-$v.log)" >> $S/logs/bisect/summary.txt
done
