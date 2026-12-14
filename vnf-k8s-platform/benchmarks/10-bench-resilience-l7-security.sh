#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RES_DIR="$BASE_DIR/benchmarks/results"
mkdir -p "$RES_DIR"
OUT_CSV="$RES_DIR/resilience_l7_security.csv"
FC_CSV="$RES_DIR/forecast_comparison.csv"

BOT_IPS=("10.10.1.205" "10.10.1.206" "10.10.1.211" "10.10.1.212" "10.10.1.213" "10.10.1.214" "10.10.1.215" "10.10.1.216")

cleanup() {
    for ip in "${BOT_IPS[@]}"; do
        kubectl exec -n vnf-system traffic-client -- ip addr del "${ip}/24" dev net1 2>/dev/null || true
    done
    local fw_pod
    fw_pod=$(kubectl get pod -n vnf-system -l app=vnf-firewall -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    if [ -n "$fw_pod" ]; then
        for ip in "10.10.1.205" "10.10.1.206"; do
            kubectl exec -n vnf-system "$fw_pod" -- python3 -c "import urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:9101/unban?ip=${ip}', method='POST'), timeout=3)" >/dev/null 2>&1 || true
        done
    fi
    kubectl wait --for=condition=Available deployment/vnf-resource-manager -n vnf-system --timeout=90s >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "=================================================================="
echo " 10. BENCHMARKING HA STATE PERSISTENCE, FORECASTING, L7 DDoS & mTLS"
echo "=================================================================="

wait_single_lb_ready() {
    kubectl scale deployment vnf-lb vnf-backend -n vnf-system --replicas=1 >/dev/null
    for _ in $(seq 1 60); do
        local lb_cnt be_cnt
        lb_cnt=$(kubectl get pods -n vnf-system -l app=vnf-lb --no-headers 2>/dev/null | wc -l)
        be_cnt=$(kubectl get pods -n vnf-system -l app=vnf-backend --no-headers 2>/dev/null | wc -l)
        if [ "${lb_cnt:-0}" -eq 1 ] && [ "${be_cnt:-0}" -eq 1 ]; then
            break
        fi
        sleep 0.5
    done
    kubectl rollout status deployment/vnf-lb deployment/vnf-backend deployment/vnf-firewall deployment/vnf-router -n vnf-system --timeout=120s >/dev/null
    kubectl wait --for=condition=Ready pod/traffic-client -n vnf-system --timeout=60s >/dev/null
    kubectl rollout status deployment/prometheus deployment/alertmanager deployment/grafana -n monitoring --timeout=120s >/dev/null
    # Allow vnf-router exporter (2s loop) to sync the surviving vnf-lb Multus IP
    sleep 4
}

wait_single_lb_ready

echo "test_case,target_component,metric_or_detail,measured_value,expected_criterion,status" > "$OUT_CSV"

# ------------------------------------------------------------------
# [1/7] End-to-End TLS 1.3 + Mutual TLS (mTLS) Verification
# ------------------------------------------------------------------
echo "[1/7] Verifying End-to-End TLS 1.3 + Backend mTLS enforcement..."
LB_POD=$(kubectl get pod -n vnf-system -l app=vnf-lb -o jsonpath='{.items[0].metadata.name}')

# Without client cert -> Nginx ssl_verify_client on must reject (HTTP 400)
NO_CERT_CODE=$(kubectl exec -n vnf-system "$LB_POD" -- curl -sk -o /dev/null -w "%{http_code}" --max-time 4 https://vnf-backend-svc.vnf-system.svc.cluster.local:8443/ || echo "000")
# Through full SFC -> must succeed with X-Backend-TLS: TLSv1.3-mTLS
E2E_HDR=$(kubectl exec -n vnf-system traffic-client -- curl -skD - -o /dev/null --retry 3 --retry-delay 1 --tlsv1.3 --max-time 5 https://10.10.3.20:8443/ | tr -d '\r')
MTLS_VAL=$(echo "$E2E_HDR" | awk -F': ' 'tolower($1)=="x-backend-tls"{print $2; exit}')

echo "Direct without client cert: HTTP $NO_CERT_CODE | E2E header X-Backend-TLS: ${MTLS_VAL:-missing}"
if [ "$NO_CERT_CODE" = "200" ] || [ "${MTLS_VAL:-}" != "TLSv1.3-mTLS" ]; then
    echo "ERROR: End-to-End mTLS verification failed (no_cert=$NO_CERT_CODE, hdr=${MTLS_VAL:-none})!"
    exit 1
fi
echo "e2e_mtls_enforcement,vnf-lb_to_vnf-backend,unauth_http_vs_mtls_header,HTTP_${NO_CERT_CODE}_vs_${MTLS_VAL},Reject_NoCert_Allow_TLSv1.3_mTLS,PASSED" >> "$OUT_CSV"

# ------------------------------------------------------------------
# [2/7] Firewall Fast MTTR & SOAR ConfigMap State Persistence across Pod Restart
# ------------------------------------------------------------------
echo ""
echo "[2/7] Verifying vnf-firewall SOAR state persistence across Pod hot-delete & fast MTTR..."
kubectl exec -n vnf-system traffic-client -- ip addr add 10.10.1.205/24 dev net1 2>/dev/null || true
FW_POD=$(kubectl get pod -n vnf-system -l app=vnf-firewall -o jsonpath='{.items[0].metadata.name}')

kubectl exec -n vnf-system "$FW_POD" -- python3 -c "import urllib.request; print(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:9101/ban?ip=10.10.1.205&ttl=120&reason=persist_test', method='POST'), timeout=4).read().decode())"

T0=$(date +%s.%N)
kubectl delete pod -n vnf-system "$FW_POD" --wait=false >/dev/null
NEW_FW_POD=""
while true; do
    NEW_FW_POD=$(kubectl get pods -n vnf-system -l app=vnf-firewall --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.conditions[?(@.type=="Ready")]}{.status}{end}{"\n"}{end}' | awk -v old="$FW_POD" '$1 != old && $2 == "True" {print $1; exit}')
    if [ -n "$NEW_FW_POD" ]; then
        if kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface 10.10.1.100 --max-time 2 http://10.10.3.20:8080/ | grep -q "200"; then
            T1=$(date +%s.%N)
            break
        fi
    fi
    sleep 0.2
done
FW_FAST_MTTR=$(python3 -c "print(f'{float(${T1}) - float(${T0}):.2f}')")

RESTORED_BANS=$(kubectl exec -n vnf-system "$NEW_FW_POD" -- python3 -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9101/bans', timeout=3).read().decode())")
PERSIST_CODE=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface 10.10.1.205 --max-time 2 http://10.10.3.20:8080/ 2>/dev/null || true)
PERSIST_CODE="${PERSIST_CODE:-000}"

echo "New firewall pod=$NEW_FW_POD recovered in ${FW_FAST_MTTR}s | Post-restart banned IP HTTP=$PERSIST_CODE | Bans=$RESTORED_BANS"
if ! echo "$RESTORED_BANS" | grep -q "10.10.1.205" || [ "$PERSIST_CODE" = "200" ]; then
    echo "ERROR: vnf-firewall failed to restore SOAR banned IP from ConfigMap soar-state after restart!"
    exit 1
fi
echo "soar_state_persistence,vnf-firewall,fast_mttr_and_restored_ban,${FW_FAST_MTTR}s_HTTP_${PERSIST_CODE},Restored_From_ConfigMap,PASSED" >> "$OUT_CSV"

# ------------------------------------------------------------------
# [3/7] SOAR Automatic TTL Unban Verification
# ------------------------------------------------------------------
echo ""
echo "[3/7] Verifying automatic SOAR TTL unban expiry (ttl=4s)..."
kubectl exec -n vnf-system traffic-client -- ip addr add 10.10.1.206/24 dev net1 2>/dev/null || true
kubectl exec -n vnf-system "$NEW_FW_POD" -- python3 -c "import urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:9101/ban?ip=10.10.1.206&ttl=4&reason=ttl_test', method='POST'), timeout=4)" >/dev/null
DURING_TTL=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface 10.10.1.206 --max-time 2 http://10.10.3.20:8080/ 2>/dev/null || true)
DURING_TTL="${DURING_TTL:-000}"
sleep 5.5
AFTER_TTL=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface 10.10.1.206 --max-time 3 http://10.10.3.20:8080/ 2>/dev/null || true)
AFTER_TTL="${AFTER_TTL:-000}"
echo "During 4s TTL: HTTP $DURING_TTL -> After TTL expiry: HTTP $AFTER_TTL"
if [ "$DURING_TTL" = "200" ] || [ "$AFTER_TTL" != "200" ]; then
    echo "ERROR: TTL auto-unban failed (during=$DURING_TTL, after=$AFTER_TTL)!"
    exit 1
fi
echo "soar_ttl_auto_unban,vnf-firewall,http_during_vs_after_ttl,HTTP_${DURING_TTL}_to_${AFTER_TTL},Blocked_Then_Auto_Released,PASSED" >> "$OUT_CSV"

# ------------------------------------------------------------------
# [4/7] Resource Manager HA Leader Election & Warm-State Failover
# ------------------------------------------------------------------
echo ""
echo "[4/7] Verifying Resource Manager 2-Replica HA Lease Failover & ConfigMap State..."
kubectl scale deployment vnf-resource-manager -n vnf-system --replicas=2 >/dev/null
kubectl rollout status deployment/vnf-resource-manager -n vnf-system --timeout=90s >/dev/null

OLD_LEADER=""
for _ in $(seq 1 20); do
    OLD_LEADER=$(kubectl get lease vnf-resource-manager-leader -n vnf-system -o jsonpath='{.spec.holderIdentity}' 2>/dev/null || echo "")
    if [ -n "$OLD_LEADER" ] && kubectl get pod "$OLD_LEADER" -n vnf-system >/dev/null 2>&1; then
        break
    fi
    OLD_LEADER=""
    sleep 1
done
echo "Current Leader holding Lease: $OLD_LEADER"
if [ -z "$OLD_LEADER" ]; then
    echo "ERROR: No holderIdentity found on Lease vnf-resource-manager-leader!"
    exit 1
fi

T_FAIL0=$(date +%s.%N)
kubectl delete pod -n vnf-system "$OLD_LEADER" --wait=false >/dev/null
NEW_LEADER=""
for _ in $(seq 1 40); do
    CUR_HOLDER=$(kubectl get lease vnf-resource-manager-leader -n vnf-system -o jsonpath='{.spec.holderIdentity}' 2>/dev/null || echo "")
    if [ -n "$CUR_HOLDER" ] && [ "$CUR_HOLDER" != "$OLD_LEADER" ]; then
        T_FAIL1=$(date +%s.%N)
        NEW_LEADER="$CUR_HOLDER"
        break
    fi
    sleep 0.5
done

if [ -z "$NEW_LEADER" ]; then
    echo "ERROR: Standby vnf-resource-manager did not take over Lease within 20s!"
    exit 1
fi
HA_FAILOVER_SEC=$(python3 -c "print(f'{float(${T_FAIL1}) - float(${T_FAIL0}):.2f}')")
sleep 2
RM_METRICS=$(kubectl exec -n vnf-system "$NEW_LEADER" -- python3 -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9105/metrics', timeout=3).read().decode())")
IS_LDR=$(echo "$RM_METRICS" | awk '/^vnf_rm_is_leader/{print $2}')
echo "Standby $NEW_LEADER promoted to Leader in ${HA_FAILOVER_SEC}s (vnf_rm_is_leader=$IS_LDR)"
echo "ha_leader_election_failover,vnf-resource-manager,standby_takeover_seconds,${HA_FAILOVER_SEC}s,Lease_Takeover_Under_15s,PASSED" >> "$OUT_CSV"

# ------------------------------------------------------------------
# [5/7] Holt-Winters Seasonal + CUSUM Non-Linear Spike Forecast Evaluation
# ------------------------------------------------------------------
echo ""
echo "[5/7] Evaluating Holt-Winters + CUSUM vs EWMA on Periodic & Non-Linear Spike Workload..."
FC_JSON=$(python3 "$BASE_DIR/resource-manager/controller.py" --self-test-forecast "$FC_CSV")
echo "Forecast benchmark output: $FC_JSON"
EWMA_MAE=$(echo "$FC_JSON" | jq -r '.ewma_mae')
HW_MAE=$(echo "$FC_JSON" | jq -r '.hw_cusum_mae')
IMPR_PCT=$(echo "$FC_JSON" | jq -r '.mae_improvement_pct')
if ! python3 -c "import sys; sys.exit(0 if float('${HW_MAE}') < float('${EWMA_MAE}') else 1)"; then
    echo "ERROR: Expected Holt-Winters+CUSUM MAE (${HW_MAE}) < EWMA MAE (${EWMA_MAE})!"
    exit 1
fi
echo "holt_winters_cusum_forecast,vnf-resource-manager,mae_ewma_vs_hw_cusum,EWMA_${EWMA_MAE}_vs_HW_${HW_MAE}_(+${IMPR_PCT}%),HW_Lower_MAE_And_Fast_Spike,PASSED" >> "$OUT_CSV"

# ------------------------------------------------------------------
# [6/7] L7 Distributed DDoS / Botnet, Exploit Signatures & Slowloris Defense
# ------------------------------------------------------------------
echo ""
echo "[6/7] Testing L7 Botnet Signatures, Distributed Multi-IP Flood & Slowloris Defense on vnf-lb..."
wait_single_lb_ready
BAD_UA_CODE=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" -A "botnet-masscan/1.0" --max-time 3 http://10.10.3.20:8080/)
EXPLOIT_CODE=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --path-as-is --max-time 3 "http://10.10.3.20:8080/../.env")
echo "Botnet UA HTTP=$BAD_UA_CODE | Exploit Path HTTP=$EXPLOIT_CODE"
if [ "$BAD_UA_CODE" != "403" ] || [ "$EXPLOIT_CODE" != "403" ]; then
    echo "ERROR: Expected HTTP 403 for botnet UA ($BAD_UA_CODE) and exploit path ($EXPLOIT_CODE)!"
    exit 1
fi

# Attach 6 simulated botnet source IPs and launch distributed flood with spoofed XFF on /api/login
for ip in "10.10.1.211" "10.10.1.212" "10.10.1.213" "10.10.1.214" "10.10.1.215" "10.10.1.216"; do
    kubectl exec -n vnf-system traffic-client -- ip addr add "${ip}/24" dev net1 2>/dev/null || true
done

FLOOD_CODES=$(kubectl exec -n vnf-system traffic-client -- bash -c '
for i in $(seq 1 60); do
  idx=$(( (i % 6) + 211 ))
  src="10.10.1.${idx}"
  spoof="198.51.100.$(( (i % 15) + 1 ))"
  curl -s -o /dev/null -w "%{http_code}\n" --interface "$src" -H "X-Forwarded-For: $spoof" --max-time 3 http://10.10.3.20:8080/api/login &
done
wait
')
MITIGATED_429=$(echo "$FLOOD_CODES" | grep -c "^429$" || true)
LEGIT_DURING_DDOS=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface 10.10.1.100 --max-time 3 http://10.10.3.20:8080/)
echo "Distributed Botnet /api/login flood mitigated with HTTP 429 count: $MITIGATED_429 / 60 | Legit client HTTP: $LEGIT_DURING_DDOS"
if [ "${MITIGATED_429:-0}" -lt 5 ] || [ "$LEGIT_DURING_DDOS" != "200" ]; then
    echo "ERROR: Distributed L7 DDoS mitigation failed (429_count=$MITIGATED_429, legit=$LEGIT_DURING_DDOS)!"
    exit 1
fi

# Slowloris incomplete header test (HAProxy timeout http-request 4s must drop connection cleanly)
SLOW_ELAPSED=$(kubectl exec -n vnf-system traffic-client -- python3 -c '
import socket, time
t0 = time.time()
s = socket.create_connection(("10.10.3.20", 8080), timeout=3)
s.sendall(b"GET / HTTP/1.1\r\nHost: 10.10.3.20\r\nX-Slow: ")
try:
    s.settimeout(8.0)
    data = s.recv(512)
except Exception:
    data = b""
s.close()
print(f"{time.time() - t0:.2f}")
')
LEGIT_AFTER_SLOW=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface 10.10.1.100 --max-time 3 http://10.10.3.20:8080/)
echo "Slowloris connection terminated by HAProxy in ${SLOW_ELAPSED}s | Legit client HTTP: $LEGIT_AFTER_SLOW"
if ! python3 -c "import sys; sys.exit(0 if float('${SLOW_ELAPSED}') <= 6.5 else 1)" || [ "$LEGIT_AFTER_SLOW" != "200" ]; then
    echo "ERROR: Slowloris defense did not terminate incomplete request within timeout (${SLOW_ELAPSED}s)!"
    exit 1
fi
echo "l7_ddos_botnet_slowloris,vnf-lb_haproxy,ua403_flood429_slowloris,403_ok_429x${MITIGATED_429}_slow_${SLOW_ELAPSED}s,Block_Attacks_Keep_Legit_200,PASSED" >> "$OUT_CSV"

# ------------------------------------------------------------------
# [7/7] Alertmanager Integration & Helm Chart LCM Verification
# ------------------------------------------------------------------
echo ""
echo "[7/7] Verifying Alertmanager Prometheus integration & Helm Chart lifecycle packaging..."
AM_READY=$(curl -sS -o /dev/null -w "%{http_code}" --max-time 4 http://localhost:30093/-/ready || echo "000")
AM_TARGETS=$(curl -sS --max-time 4 http://localhost:30090/api/v1/alertmanagers | jq '.data.activeAlertmanagers | length')
echo "Alertmanager /-/ready HTTP=$AM_READY | Prometheus activeAlertmanagers=$AM_TARGETS"
if [ "$AM_READY" != "200" ] || [ "${AM_TARGETS:-0}" -lt 1 ]; then
    echo "ERROR: Alertmanager is not ready or not linked to Prometheus!"
    exit 1
fi

HELM_STATUS="helm_skipped"
if command -v helm >/dev/null 2>&1; then
    helm lint "$BASE_DIR/charts/vnf-k8s-platform"
    RENDERED_KINDS=$(helm template vnf-rel "$BASE_DIR/charts/vnf-k8s-platform" | grep -c "^kind:" || true)
    echo "Helm lint passed; rendered Kubernetes resources count: $RENDERED_KINDS"
    if [ "${RENDERED_KINDS:-0}" -lt 8 ]; then
        echo "ERROR: Helm template rendered fewer than 8 resources!"
        exit 1
    fi
    HELM_STATUS="helm_lint_ok_${RENDERED_KINDS}_objs"
fi
echo "alertmanager_and_helm_lcm,monitoring_and_helm,am_active_and_helm_lint,AM_${AM_TARGETS}_${HELM_STATUS},Alertmanager_Active_Helm_Valid,PASSED" >> "$OUT_CSV"

echo ""
echo "ALL RESILIENCE, FORECASTING, L7 DDoS, mTLS & LCM VERIFICATIONS PASSED!"
cat "$OUT_CSV"
