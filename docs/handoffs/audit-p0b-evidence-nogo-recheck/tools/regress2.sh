#!/bin/bash
# regress2.sh <name> <worktree> <ext-test> <ext-prod> – Vollregression P0-B-Re-Audit, seriell, in EINEM eigenen Netz-Namespace
# (über ns.sh aufgerufen); Protokolle unter logs/<name>/
S=${AUDIT_DIR:?}; N=$1; WT=$2; ET=$3; EP=$4; L=$S/logs/$N; mkdir -p $L/comp $L/ext $L/py
export KADRI_CHROMIUM=/opt/pw-browsers/chromium HELPER_HOST_DIR=$S/harness
echo "== $N $(git -C $WT rev-parse HEAD) $(date +%T) load $(cut -d' ' -f1-3 /proc/loadavg)" | tee $L/summary.txt
COMP="test_p0a_capture_fallback.py test_p0a_frame_share_lifecycle.py test_p0a_hls_variant_guard.py test_p0a_manifest_identity.py test_p0a_native_hls_completeness.py test_p0a_nocors_type.py test_p0a_page_link_budget.py test_p0a_player_classification.py test_p0a_preview_alternative.py test_p0a_redirect_provenance.py test_p0a_source_type.py test_p0a_type_eviction.py test_p0a_type_overflow.py test_p1_external_seek.py test_p1_handback_seek.py test_p1_hls_reparse.py test_p1_media_playlist.py test_p1_probe_lifecycle.py test_p1_stall_watch.py test_p2_hls_url_length.py test_p2_probe_effects.py test_p0a_auth_type_probe.py test_p0a_auth_probe_binding.py test_dash_wrong_video.py test_dash_mpd.py test_dash_gate.py test_dash_fp.py test_dash_backfill.py test_dash_alt.py test_dash_urlparam.py test_dash_start_unknown.py test_dash_plan_window.py"
echo "-- Komponenten (32)" | tee -a $L/summary.txt
$S/tools/suite.sh $WT $ET $L/comp $COMP | tee -a $L/summary.txt
echo "-- Erweiterung (Testfassung)" | tee -a $L/summary.txt
$S/tools/suite.sh $WT $ET $L/ext test_p0a_auth_nogo_ext.py test_p0a_auth_dnr_ext.py test_p0a_auth_type_probe_ext.py test_p0a_nocors_extension.py test_basic.py test_mp4.py test_hls.py test_frame_ui.py test_direct_dl.py test_dash_bind.py test_helper.py s3d_dash_page_e2e.py s3d_dash_page_redirect_e2e.py test_p0b_m9_header_lifetime_ext.py test_dash_dl.py test_dash_msg.py | tee -a $L/summary.txt
echo "-- test_mp4.py mit ursprünglichem common.py (f6a0d75)" | tee -a $L/summary.txt
$S/tools/suite.sh $S/mp4orig $ET $L/mp4orig test_mp4.py | tee -a $L/summary.txt
echo "-- Produktfassung" | tee -a $L/summary.txt
$S/tools/suite.sh $WT $EP $L/prod test_p0a_auth_prod_ext.py | tee -a $L/summary.txt
echo "-- Python-Prüfer mit eigenem Abschluss" | tee -a $L/summary.txt
$S/tools/suite.sh $WT $ET $L/py exit_contract_check.py dash_plan_helper_check.py s3d_dash_page_check.py p4_device_page_check.py media_fixture_match.py | tee -a $L/summary.txt
echo "-- Auditprüfer fee02fc" | tee -a $L/summary.txt
(cd $WT && node $S/auditchecks/x_bridge_audit.js chrome/background.js > $L/x_bridge_audit.log 2>&1; echo "x_bridge_audit exit=$? $(grep ERGEBNIS $L/x_bridge_audit.log)") | tee -a $L/summary.txt
(cd $WT/tests && KADRI_EXT=$EP timeout -k 15 2400 xvfb-run -a python3 -u $S/auditchecks/x_audit_ext.py > $L/x_audit_ext.log 2>&1; echo "x_audit_ext exit=$? $(grep ERGEBNIS $L/x_audit_ext.log)") | tee -a $L/summary.txt
echo "-- Node (Build dist/test unmittelbar davor)" | tee -a $L/summary.txt
(cd $WT && node tools/build.js --test > $L/build-dist-test.log 2>&1; echo "dist/test build exit $?") | tee -a $L/summary.txt
$S/tools/nodeall2.sh $WT $L/node | tee -a $L/summary.txt
echo "== FERTIG $(date +%T)" | tee -a $L/summary.txt
