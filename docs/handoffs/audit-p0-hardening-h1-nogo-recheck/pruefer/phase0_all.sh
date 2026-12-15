#!/bin/bash
A=${AUD:?Auditordner in AUD setzen}
P=$A/tools/phase0.sh
for st in dc5ddf7:wt-dc5ddf7 end:wt-end base:wt-e5ec02f; do
  n=${st%%:*}; w=${st#*:}
  $P $n $w orig a_auth_redirect_e2e.py
  $P $n $w orig a_auth_redirect_ui_e2e.py
  $P $n $w orig a_hops_e2e.py
  SUFFIX=-bcookies $P $n $w orig a_hops_e2e.py AUD_B_COOKIES=1
  $P $n $w orig a_auth_reference_e2e.py
  $P $n $w orig a_swstop_e2e.py
  $P $n $w orig a_prod_ui_e2e.py
  $P $n $w orig a_tap_synth_e2e.py
  if [ $n != base ]; then
    $P $n $w port a_auth_redirect_e2e.py
    $P $n $w port a_auth_redirect_ui_e2e.py
    $P $n $w port a_hops_e2e.py
    SUFFIX=-bcookies $P $n $w port a_hops_e2e.py AUD_B_COOKIES=1
  fi
done
echo PHASE0-FERTIG >> $A/logs/phase0/summary.txt
