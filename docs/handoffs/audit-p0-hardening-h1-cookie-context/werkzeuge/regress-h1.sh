#!/bin/bash
# regress-h1.sh <name> <worktree> – Vollregression H1-Audit, seriell, in EINEM eigenen Netz-Namespace (über ns.sh aufrufen).
# Übernommen aus dem P0-B-Re-Audit (tools/regress2.sh, 4d39227), ergänzt um die H1-Prüfer, die Gegenprobe test_mp4.py mit der
# Basis-common.py (e5ec02f), die P0-B-Auditprüfer x_b1..x_b4 und die Playermatrix. Protokolle unter $OUT/<name>/.
# Umgebung: AUDIT_DIR (Helfer-Harness unter harness/, Auditprüfer fee02fc unter auditchecks/), Y (P0-B-Auditprüfer), OUT,
#           MP4ORIG (Arbeitsbaum = Endstand mit tests/common.py aus e5ec02f), S4A_FIXTURES, S4A_PLAYERS
S=${AUDIT_DIR:?}; W=$(dirname "$0"); N=$1; WT=$2; ET=$WT/dist/test; EP=$WT/dist/chrome; L=${OUT:?}/$N; mkdir -p $L/comp $L/ext $L/py
export KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness
echo "== $N $(git -C $WT rev-parse HEAD) $(date +%T)" | tee $L/summary.txt
(cd $WT && node tools/build.js --test > $L/build.log 2>&1; echo "Bau (dist/chrome, dist/firefox, dist/test) exit $?") | tee -a $L/summary.txt
COMP="test_p0a_capture_fallback.py test_p0a_frame_share_lifecycle.py test_p0a_hls_variant_guard.py test_p0a_manifest_identity.py test_p0a_native_hls_completeness.py test_p0a_nocors_type.py test_p0a_page_link_budget.py test_p0a_player_classification.py test_p0a_preview_alternative.py test_p0a_redirect_provenance.py test_p0a_source_type.py test_p0a_type_eviction.py test_p0a_type_overflow.py test_p1_external_seek.py test_p1_handback_seek.py test_p1_hls_reparse.py test_p1_media_playlist.py test_p1_probe_lifecycle.py test_p1_stall_watch.py test_p2_hls_url_length.py test_p2_probe_effects.py test_p0a_auth_type_probe.py test_p0a_auth_probe_binding.py test_dash_wrong_video.py test_dash_mpd.py test_dash_gate.py test_dash_fp.py test_dash_backfill.py test_dash_alt.py test_dash_urlparam.py test_dash_start_unknown.py test_dash_plan_window.py"
echo "-- Komponenten (32)" | tee -a $L/summary.txt
$W/suite.sh $WT $ET $L/comp $COMP | tee -a $L/summary.txt
echo "-- Erweiterung (Testfassung)" | tee -a $L/summary.txt
$W/suite.sh $WT $ET $L/ext test_p0a_auth_nogo_ext.py test_p0a_auth_dnr_ext.py test_p0a_auth_type_probe_ext.py test_p0a_nocors_extension.py test_basic.py test_mp4.py test_hls.py test_frame_ui.py test_direct_dl.py test_dash_bind.py test_helper.py s3d_dash_page_e2e.py s3d_dash_page_redirect_e2e.py test_dash_dl.py test_p0b_m9_header_lifetime_ext.py test_h1_cookie_context_ext.py test_h1_trusted_tap_ext.py test_dash_msg.py | tee -a $L/summary.txt
if [ -n "$MP4ORIG" ]; then
  echo "-- Gegenprobe: test_mp4.py mit Basis-common.py (e5ec02f), Erweiterung des Endstands" | tee -a $L/summary.txt
  $W/suite.sh $MP4ORIG $ET $L/mp4orig test_mp4.py | tee -a $L/summary.txt
fi
echo "-- Produktfassung" | tee -a $L/summary.txt
$W/suite.sh $WT $EP $L/prod test_p0a_auth_prod_ext.py | tee -a $L/summary.txt
echo "-- Python-Prüfer mit eigenem Abschluss" | tee -a $L/summary.txt
$W/suite.sh $WT $ET $L/py exit_contract_check.py dash_plan_helper_check.py s3d_dash_page_check.py p4_device_page_check.py media_fixture_match.py | tee -a $L/summary.txt
echo "-- Auditprüfer P0-A (fee02fc, unverändert)" | tee -a $L/summary.txt
(cd $WT && node $S/auditchecks/x_bridge_audit.js chrome/background.js > $L/x_bridge_audit.log 2>&1; echo "x_bridge_audit exit=$? $(grep ERGEBNIS $L/x_bridge_audit.log)") | tee -a $L/summary.txt
(cd $WT/tests && KADRI_EXT=$EP timeout -k 15 2400 xvfb-run -a python3 -u $S/auditchecks/x_audit_ext.py > $L/x_audit_ext.log 2>&1; echo "x_audit_ext exit=$? $(grep ERGEBNIS $L/x_audit_ext.log)") | tee -a $L/summary.txt
if [ -n "$Y" ]; then
  echo "-- Auditprüfer P0-B (82ffe8c/4d39227, unverändert): B1–B4" | tee -a $L/summary.txt
  (cd $WT/tests && KADRI_EXT=$ET timeout -k 15 3600 xvfb-run -a python3 -u $Y/auditchecks/x_b1_e2e.py $Y/fx/b1 > $L/x_b1.log 2>&1; echo "x_b1 exit=$? $(grep -E '^ERGEBNIS' $L/x_b1.log)") | tee -a $L/summary.txt
  (node $Y/auditchecks/x_b2_async.js $WT > $L/x_b2.log 2>&1; echo "x_b2 exit=$? $(grep -E '^ERGEBNIS' $L/x_b2.log)") | tee -a $L/summary.txt
  (timeout -k 15 1800 xvfb-run -a python3 -u $Y/auditchecks/x_b3_epoch.py $WT $Y/fx/b1 > $L/x_b3.log 2>&1; echo "x_b3 exit=$? $(grep -E '^ERGEBNIS' $L/x_b3.log)") | tee -a $L/summary.txt
  (timeout -k 15 3600 xvfb-run -a python3 -u $Y/auditchecks/x_b4_planwin.py $WT $S/harness $Y/auditchecks/java $Y/auditchecks/b4mpd > $L/x_b4.log 2>&1; echo "x_b4 exit=$? $(grep -E '^ERGEBNIS' $L/x_b4.log)") | tee -a $L/summary.txt
fi
echo "-- Node (alle tests/*_check.js, tests/channel/*_check.js)" | tee -a $L/summary.txt
AUDIT_DIR=$S $W/nodeall2.sh $WT $L/node | tee -a $L/summary.txt
if [ -n "$S4A_PLAYERS" ]; then
  echo "-- Playermatrix (voll)" | tee -a $L/summary.txt
  (cd $WT && KADRI_EXT=$ET timeout -k 15 5400 xvfb-run -a python3 -u tests/s4a_dash_player_matrix.py > $L/matrix.log 2>&1; echo "matrix exit=$? fail=$(grep -c '^FAIL' $L/matrix.log) $(grep ERGEBNIS $L/matrix.log)") | tee -a $L/summary.txt
fi
echo "== FERTIG $(date +%T)" | tee -a $L/summary.txt
