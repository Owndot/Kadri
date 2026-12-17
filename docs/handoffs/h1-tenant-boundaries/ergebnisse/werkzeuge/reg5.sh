#!/bin/bash
# gezielte Browserregression H1-Mandantengrenzen; $1 = Ausgabeordner; je Prüfer eigenes Netz (unshare), 3 parallel
S=<scratch>; O=$1; mkdir -p $O
one() {
  t=$1; s=$(date +%s)
  cd <repo>/tests
  timeout -k 15 1200 env KADRI_EXT=<repo>/dist/test HELPER_HOST_DIR=$S/helperbuild H1N_ACCEPT_NO_IPV6=1 $S/ns.sh python3 -u $t > $O/${t%.py}.txt 2>&1; c=$?
  echo "$c $t $(grep -E '^(ERGEBNIS|SUMMARY|RESULT)' $O/${t%.py}.txt | tail -1) FAIL=$(grep -cE '^ *FAIL' $O/${t%.py}.txt) INVALID=$(grep -cE '^ *(INVALID|UNGÜLTIG)' $O/${t%.py}.txt) $(( $(date +%s)-s ))s"
}
export -f one; export O S
printf "%s\n" test_h1c_download_contract_ext.py test_h1p_psl_boundary_ext.py test_h1_cookie_context_ext.py test_h1n_redirect_boundary_ext.py test_h1n_redirect_ui_ext.py test_p0a_auth_type_probe_ext.py | xargs -P3 -I{} bash -c 'one {}'
echo FERTIG
