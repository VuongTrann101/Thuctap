#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RES_DIR="$BASE_DIR/benchmarks/results"
mkdir -p "$RES_DIR"
OUT_CSV="$RES_DIR/security_mitigation.csv"

ATTACKER_IP="10.10.1.200"
FW_POD=$(kubectl get pod -n vnf-system -l app=vnf-firewall -o jsonpath='{.items[0].metadata.name}')

cleanup() {
    kubectl exec -n vnf-system traffic-client -- ip addr del "${ATTACKER_IP}/24" dev net1 2>/dev/null || true
    kubectl exec -n vnf-system "$FW_POD" -- python3 -c "import urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:9101/unban?ip=${ATTACKER_IP}', method='POST'), timeout=3)" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "============================================================"
echo " 7. BENCHMARKING CLOSED-LOOP SECURITY MITIGATION (MINI-SOAR)"
echo "============================================================"

echo "attacker_ip,attack_type,http_before_attack,mitigation_seconds,http_after_ban,legit_client_http,status" > "$OUT_CSV"

# Ensure clean baseline
cleanup
kubectl exec -n vnf-system traffic-client -- ip addr add "${ATTACKER_IP}/24" dev net1

echo "[1/4] Verifying ${ATTACKER_IP} can reach HTTP service normally before attack..."
HTTP_BEFORE=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface "${ATTACKER_IP}" --max-time 3 http://10.10.3.20:8080/ 2>/dev/null || true)
HTTP_BEFORE="${HTTP_BEFORE:-000}"
echo "HTTP status before attack: $HTTP_BEFORE"
if [ "$HTTP_BEFORE" != "200" ]; then
    echo "ERROR: Expected HTTP 200 for ${ATTACKER_IP} before attack, got $HTTP_BEFORE"
    exit 1
fi

echo "[2/4] Launching simulated Telnet port-scan burst (6 probes on TCP/23) from ${ATTACKER_IP}..."
T0=$(date +%s.%N)
kubectl exec -n vnf-system traffic-client -- sh -c "for i in 1 2 3 4 5 6; do nc -s ${ATTACKER_IP} -zv -w 1 10.10.3.100 23 >/dev/null 2>&1 & done; wait"

echo "[3/4] Waiting for Mini-SOAR engine on vnf-firewall to auto-ban ${ATTACKER_IP}..."
BANNED=0
MIT_SEC="0.00"
for _ in $(seq 1 30); do
    BANS_JSON=$(kubectl exec -n vnf-system "$FW_POD" -- python3 -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9101/bans', timeout=2).read().decode())" 2>/dev/null || echo "{}")
    if echo "$BANS_JSON" | grep -q "\"${ATTACKER_IP}\""; then
        T1=$(date +%s.%N)
        MIT_SEC=$(python3 -c "print(f'{max(0.01, float(${T1}) - float(${T0})):.2f}')")
        BANNED=1
        echo "Auto-banned ${ATTACKER_IP} in ${MIT_SEC}s! State: $BANS_JSON"
        break
    fi
    sleep 0.5
done

if [ "$BANNED" -ne 1 ]; then
    echo "ERROR: vnf-firewall Mini-SOAR did not auto-ban ${ATTACKER_IP} within 15s!"
    exit 1
fi

echo "[4/4] Verifying attacker HTTP traffic is blocked while legitimate client (10.10.1.100) stays HTTP 200..."
HTTP_AFTER=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface "${ATTACKER_IP}" --max-time 2 http://10.10.3.20:8080/ 2>/dev/null || true)
HTTP_AFTER="${HTTP_AFTER:-000}"
LEGIT_HTTP=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --interface 10.10.1.100 --max-time 3 http://10.10.3.20:8080/ 2>/dev/null || true)
LEGIT_HTTP="${LEGIT_HTTP:-000}"
echo "Attacker HTTP after ban: $HTTP_AFTER | Legitimate client HTTP: $LEGIT_HTTP"

if [ "$HTTP_AFTER" = "200" ] || [ "$LEGIT_HTTP" != "200" ]; then
    echo "ERROR: Unexpected post-ban isolation result (attacker=$HTTP_AFTER, legit=$LEGIT_HTTP)"
    exit 1
fi

ROW="${ATTACKER_IP},port23_scan_burst,${HTTP_BEFORE},${MIT_SEC},${HTTP_AFTER},${LEGIT_HTTP},MITIGATED"
echo "$ROW" >> "$OUT_CSV"

echo ""
echo "Closed-loop security mitigation benchmark saved to $OUT_CSV:"
cat "$OUT_CSV"
