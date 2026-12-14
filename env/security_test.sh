#!/usr/bin/env bash
# Comprehensive 11-point Security & End-to-End Test Suite for brocade_fos_rest
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONTAINER_CLI="${CONTAINER_CLI:-podman}"
PLUGIN_DIR="${PLUGIN_DIR:-$REPO_ROOT/plugin/brocade_fos_rest}"
MKP_FILE="${MKP_FILE:-$REPO_ROOT/dist/brocade_fos_rest-1.0.3.mkp}"
AGENT="~/local/lib/python3/cmk_addons/plugins/brocade_fos_rest/libexec/agent_brocade_fos_rest"

PASS_COUNT=0
FAIL_COUNT=0

pass() {
  echo "  [PASS] $1"
  PASS_COUNT=$((PASS_COUNT + 1))
}

fail() {
  echo "  [FAIL] $1"
  FAIL_COUNT=$((FAIL_COUNT + 1))
}

echo "================================================================="
echo " BROCADE FOS REST — SECURITY & END-TO-END AUDIT SUITE"
echo "================================================================="

echo ""
echo "[1/11] Static code security scan (no eval/exec/subprocess/os.system/pickle/.unsafe)"
if grep -rnE "(eval\(|exec\(|subprocess|os\.system|pickle|\.unsafe\()" "$PLUGIN_DIR" >/dev/null 2>&1; then
  fail "Dangerous call found in plugin code!"
else
  pass "Static security scan clean (0 dangerous calls)"
fi

echo "[2/11] Password masking in cmk -D (Checkmk 2.3 & Checkmk 2.5)"
for C in cmk-23 cmk-dev; do
  OUT=$("$CONTAINER_CLI" exec -u cmk "$C" bash -lc 'cmk -D brocade-sim-91 | grep "Program:"')
  if echo "$OUT" | grep -q -- "--password-id" && ! echo "$OUT" | grep -q "brocade123"; then
    pass "$C: --password-id used, zero plaintext password in cmk -D"
  else
    fail "$C: password masking check failed ($OUT)"
  fi
done

echo "[3/11] Hostname / URL authority injection rejected"
if "$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 --no-cert-check -- 'evil.com@brocade-sim-91'" >/dev/null 2>&1; then
  fail "Authority injection was NOT rejected!"
else
  pass "Authority injection ('evil.com@brocade-sim-91') rejected"
fi
if "$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 --no-cert-check -- 'brocade-sim-91/evil'" >/dev/null 2>&1; then
  fail "Path injection in hostname was NOT rejected!"
else
  pass "Path injection in hostname rejected"
fi

echo "[4/11] Arbitrary file read & path traversal in --password-id rejected"
if "$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password-id 'root:/etc/passwd' --no-cert-check -- brocade-sim-91" >/dev/null 2>&1; then
  fail "Direct arbitrary file read (/etc/passwd) was NOT rejected!"
else
  pass "Direct arbitrary file read (/etc/passwd) rejected"
fi
if "$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password-id 'root:/omd/sites/cmk/var/check_mk/../../../../etc/passwd' --no-cert-check -- brocade-sim-91" >/dev/null 2>&1; then
  fail "Path traversal in --password-id was NOT rejected!"
else
  pass "Path traversal in --password-id rejected"
fi

echo "[5/11] Default TLS certificate verification rejects self-signed cert"
if "$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 -- brocade-sim-91" >/dev/null 2>&1; then
  fail "Self-signed certificate was accepted with verify_ssl=True!"
else
  pass "Self-signed certificate rejected when TLS verification is enabled"
fi

echo "[6/11] Debug & error output leak check (no password / Basic base64 / Custom_Basic token)"
B64_CREDS=$(printf "monitoring:brocade123" | base64)
DBG_OK=$("$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 --no-cert-check --debug -- brocade-sim-91" 2>&1)
DBG_ERR=$("$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password wrongsecretpass --no-cert-check --debug -- brocade-sim-91" 2>&1 || true)
if echo "$DBG_OK" | grep -qE "(brocade123|$B64_CREDS|Custom_Basic)" || echo "$DBG_ERR" | grep -qE "(wrongsecretpass|Custom_Basic)"; then
  fail "Credential or session token leaked in debug/error output!"
else
  pass "Zero password, Basic-Auth, or Custom_Basic token leaks in stdout/stderr"
fi

echo "[7/11] Proxy-hijacking protection (ignores HTTPS_PROXY / HTTP_PROXY)"
if "$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "HTTPS_PROXY=http://127.0.0.1:9999 HTTP_PROXY=http://127.0.0.1:9999 $AGENT --username monitoring --password brocade123 --no-cert-check -- brocade-sim-91 | grep -q '^<<<brocade_fos_rest_chassis'" ; then
  pass "Agent ignored hostile HTTPS_PROXY/HTTP_PROXY (trust_env=False)"
else
  fail "Agent was affected by HTTPS_PROXY/HTTP_PROXY!"
fi

echo "[8/11] Parameter boundary & injection tests (port, timeout, vf-ids)"
BOUND_FAIL=0
"$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 --port 99999 --no-cert-check -- brocade-sim-91" >/dev/null 2>&1 && BOUND_FAIL=1
"$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 --timeout 9999 --no-cert-check -- brocade-sim-91" >/dev/null 2>&1 && BOUND_FAIL=1
"$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 --vf-ids 999 --no-cert-check -- brocade-sim-91" >/dev/null 2>&1 && BOUND_FAIL=1
"$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 --vf-ids ';id' --no-cert-check -- brocade-sim-91" >/dev/null 2>&1 && BOUND_FAIL=1
if [ "$BOUND_FAIL" -eq 0 ]; then
  pass "Invalid port, timeout, and vf-ids cleanly rejected"
else
  fail "One or more invalid boundary parameters were accepted!"
fi

echo "[9/11] NaN / Infinity safety in common.safe_float & safe_int"
if "$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc 'python3 -c "from cmk_addons.plugins.brocade_fos_rest.agent_based.common import safe_float, safe_int; assert safe_float(\"nan\") is None; assert safe_float(\"inf\") is None; assert safe_float(\"-inf\") is None; assert safe_int(\"nan\") is None; assert safe_float(\"42.5\") == 42.5"'; then
  pass "NaN / Inf values safely neutralized"
else
  fail "NaN / Inf handling failed!"
fi

echo "[10/11] Session exhaustion / Switch DoS protection (15 rapid runs > max_sessions=10)"
SESS_OK=1
for i in $(seq 1 15); do
  if ! "$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc "$AGENT --username monitoring --password brocade123 --no-cert-check -- brocade-sim-91 >/dev/null"; then
    SESS_OK=0
    break
  fi
done
ACTIVE_91=$(curl -sk https://127.0.0.1:8441/_sim/status | grep -o '"active_sessions": [0-9]*' | awk '{print $2}')
if [ "$SESS_OK" -eq 1 ] && [ "$ACTIVE_91" = "0" ]; then
  pass "15/15 rapid runs succeeded and active_sessions=$ACTIVE_91 (zero leaked sessions)"
else
  fail "Session exhaustion test failed (ok=$SESS_OK, active_sessions=$ACTIVE_91)"
fi

echo "[11/11] MKP archive audit (no world-writable files, no .pyc, no test passwords)"
if ! INNER_LIST=$(tar -xzOf "$MKP_FILE" cmk_addons_plugins.tar 2>/dev/null | tar -tvf - 2>/dev/null) || [ -z "$INNER_LIST" ]; then
  fail "Unable to read MKP archive ($MKP_FILE)!"
elif echo "$INNER_LIST" | grep -qE "(\.pyc|__pycache__|^.{8}w)"; then
  fail "Found .pyc or world-writable file in MKP archive!"
elif ! echo "$INNER_LIST" | grep -qE "^-.{2}x.*brocade_fos_rest/libexec/agent_brocade_fos_rest$"; then
  fail "Special agent binary in MKP archive is missing executable permission!"
elif tar -xzOf "$MKP_FILE" cmk_addons_plugins.tar | grep -qa "brocade123"; then
  fail "Found test password inside MKP archive!"
else
  pass "MKP archive clean (no .pyc, no world-writable files, no test credentials)"
fi

echo ""
echo "================================================================="
echo " END-TO-END SCENARIO MATRIX (Checkmk 2.3 & Checkmk 2.5)"
echo "================================================================="
for SCENARIO in healthy degraded critical healthy; do
  curl -sk -X POST https://127.0.0.1:8441/_sim/scenario -d "{\"scenario\":\"$SCENARIO\"}" >/dev/null
  curl -sk -X POST https://127.0.0.1:8442/_sim/scenario -d "{\"scenario\":\"$SCENARIO\"}" >/dev/null
  R23_91=$("$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc 'cmk -nv brocade-sim-91 2>&1')
  R23_92=$("$CONTAINER_CLI" exec -u cmk cmk-23 bash -lc 'cmk -nv brocade-sim-92 2>&1')
  R25_91=$("$CONTAINER_CLI" exec -u cmk cmk-dev bash -lc 'cmk -nv brocade-sim-91 2>&1')
  R25_92=$("$CONTAINER_CLI" exec -u cmk cmk-dev bash -lc 'cmk -nv brocade-sim-92 2>&1')
  S91=$(curl -sk https://127.0.0.1:8441/_sim/status | grep -o '"active_sessions": [0-9]*' | awk '{print $2}')
  S92=$(curl -sk https://127.0.0.1:8442/_sim/status | grep -o '"active_sessions": [0-9]*' | awk '{print $2}')

  if echo "$R23_91$R23_92$R25_91$R25_92" | grep -qiE "(crash report|check failed|ERROR -|Agent exited with code)"; then
    fail "Scenario '$SCENARIO': check error or crash detected!"
  elif ! echo "$R23_91" | grep -q "\[special_brocade_fos_rest\] Success" \
    || ! echo "$R23_92" | grep -q "\[special_brocade_fos_rest\] Success" \
    || ! echo "$R25_91" | grep -q "\[special_brocade_fos_rest\] Success" \
    || ! echo "$R25_92" | grep -q "\[special_brocade_fos_rest\] Success"; then
    fail "Scenario '$SCENARIO': one or more hosts did not report [special_brocade_fos_rest] Success!"
  elif [ "$S91" != "0" ] || [ "$S92" != "0" ]; then
    fail "Scenario '$SCENARIO': unexpected active_sessions (91=$S91, 92=$S92)!"
  else
    pass "Scenario '$SCENARIO': cmk-23 & cmk-25 passed on FOS 9.1 & 9.2 (active_sessions: 91=$S91, 92=$S92)"
  fi
done

echo ""
echo "================================================================="
echo " SUMMARY: PASS=$PASS_COUNT  FAIL=$FAIL_COUNT"
echo "================================================================="
[ "$FAIL_COUNT" -eq 0 ]
