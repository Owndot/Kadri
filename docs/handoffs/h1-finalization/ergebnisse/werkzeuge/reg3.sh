#!/bin/bash
# $1 = Arbeitsbaum, $2 = Ausgabeordner; feste Liste, jeder Lauf protokolliert
cd $1/tests; mkdir -p $2
for t in test_abort.py test_attack.py test_basic.py test_guard.py test_dnr_scope.py test_dl_sheet.py test_direct_dl.py test_dash_dl.py test_helper.py test_hls.py test_mp4.py test_p0a_auth_dnr_ext.py test_p0a_auth_nogo_ext.py test_p0a_auth_prod_ext.py test_p0a_auth_probe_binding.py test_p0a_auth_type_probe.py test_p0a_auth_type_probe_ext.py test_p0a_redirect_provenance.py test_p0a_nocors_extension.py test_p0b_m9_header_lifetime_ext.py test_redirect.py test_scheduling.py test_worker_restart.py test_diag_prod_ext.py test_diag_privacy.py test_h1n_redirect_ui_ext.py test_h1_cookie_context_ext.py test_h1_trusted_tap_ext.py test_h1p_psl_boundary_ext.py test_h1n_redirect_boundary_ext.py test_h1f_bfcache_ext.py test_h1f_diag_reset_ext.py; do
  s=$(date +%s)
  timeout -k 15 900 env KADRI_EXT=$1/dist/test HELPER_HOST_DIR=<scratch>/helperbuild H1N_ACCEPT_NO_IPV6=1 python3 -u $t > $2/${t%.py}.log 2>&1; c=$?
  echo "$c $t $(grep -E '^ERGEBNIS' $2/${t%.py}.log | tail -1) FAIL=$(grep -cE '^ *FAIL' $2/${t%.py}.log) INVALID=$(grep -cE '^ *INVALID' $2/${t%.py}.log) $(( $(date +%s)-s ))s"
done
echo FERTIG
