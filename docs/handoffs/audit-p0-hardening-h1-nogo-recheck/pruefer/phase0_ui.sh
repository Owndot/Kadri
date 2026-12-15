#!/bin/bash
# Wiederholung der UI-Prüfer der Phase 0 mit dem per make_a_mp4.sh erzeugten Prüfvideo (Lauf 1 brach ohne a.mp4 ab).
A=${AUD:?Auditordner in AUD setzen}
P=$A/tools/phase0.sh
export AUD_MP4=$A/fixtures-mp4/a.mp4
for st in dc5ddf7:wt-dc5ddf7 end:wt-end base:wt-e5ec02f; do
  n=${st%%:*}; w=${st#*:}
  $P $n $w orig a_auth_redirect_ui_e2e.py AUD_MP4=$AUD_MP4
  $P $n $w orig a_prod_ui_e2e.py AUD_MP4=$AUD_MP4
  $P $n $w orig a_tap_synth_e2e.py AUD_MP4=$AUD_MP4
  if [ $n != base ]; then $P $n $w port a_auth_redirect_ui_e2e.py AUD_MP4=$AUD_MP4; fi
done
echo PHASE0-UI-FERTIG >> $A/logs/phase0/summary.txt
