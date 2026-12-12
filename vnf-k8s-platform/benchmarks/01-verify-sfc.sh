#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml

echo "============================================================"
echo " 1. VERIFYING SERVICE FUNCTION CHAINING (SFC) & SECURITY"
echo "============================================================"

echo "Waiting for all vnf-system pods to be Ready..."
kubectl wait --for=condition=Ready pod --all -n vnf-system --timeout=120s >/dev/null

FW_POD=$(kubectl get pod -n vnf-system -l app=vnf-firewall -o jsonpath='{.items[0].metadata.name}')

echo "[1/7] Testing Data Plane path via traceroute (traffic-client -> vnf-firewall -> vnf-router -> vnf-iperf-server)..."
TR_OUT=$(kubectl exec -n vnf-system traffic-client -- traceroute -n -m 5 -w 1 10.10.3.100)
echo "$TR_OUT"
for hop in "10.10.1.10" "10.10.2.20" "10.10.3.100"; do
    if ! echo "$TR_OUT" | grep -q "$hop"; then
        echo "ERROR: Expected SFC hop $hop missing from traceroute!"
        exit 1
    fi
done

echo ""
echo "[2/7] Testing vnf-firewall stateful policy (blocking TCP/23 Telnet)..."
DROP_BEFORE=$(kubectl exec -n vnf-system "$FW_POD" -- wget -qO- http://127.0.0.1:9101/metrics | awk '/^vnf_firewall_packets_dropped_total/{print $2}')
set +e
kubectl exec -n vnf-system traffic-client -- nc -zv -w 2 10.10.3.100 23
NC_EXIT=$?
set -e
sleep 1.5
DROP_AFTER=$(kubectl exec -n vnf-system "$FW_POD" -- wget -qO- http://127.0.0.1:9101/metrics | awk '/^vnf_firewall_packets_dropped_total/{print $2}')

echo "Telnet exit code (expected non-zero): $NC_EXIT"
echo "Firewall dropped packets counter: before=$DROP_BEFORE -> after=$DROP_AFTER"
if [ "$NC_EXIT" -eq 0 ] || [ "${DROP_AFTER:-0}" -le "${DROP_BEFORE:-0}" ]; then
    echo "ERROR: Port 23 was NOT properly blocked/counted by vnf-firewall!"
    exit 1
fi

echo ""
echo "[3/7] Testing HTTP L7 SFC (traffic-client -> vnf-firewall -> vnf-router -> vnf-lb -> vnf-backend)..."
HTTP_OUT=$(kubectl exec -n vnf-system traffic-client -- curl -sS --retry 2 --retry-delay 2 -m 5 http://10.10.3.20:8080/)
echo "$HTTP_OUT"
if ! echo "$HTTP_OUT" | grep -q "Hello from VNF Backend"; then
    echo "ERROR: Unexpected HTTP L7 SFC response!"
    exit 1
fi

echo ""
echo "[4/7] Testing TLS 1.3 Encrypted L7 SFC (https://10.10.3.20:8443)..."
TLS_OUT=$(kubectl exec -n vnf-system traffic-client -- curl -skv --tlsv1.3 -m 5 https://10.10.3.20:8443/ 2>&1)
echo "$TLS_OUT" | grep -E "TLSv1\.3|SSL connection|subject:|Hello from VNF Backend" || true
if ! echo "$TLS_OUT" | grep -q "Hello from VNF Backend"; then
    echo "ERROR: TLS 1.3 request failed!"
    exit 1
fi

echo ""
echo "[5/7] Testing vnf-firewall source IP blacklist (10.10.1.250)..."
BL_BEFORE=$(kubectl exec -n vnf-system "$FW_POD" -- wget -qO- http://127.0.0.1:9101/metrics | awk '/^vnf_firewall_packets_dropped_total/{print $2}')
kubectl exec -n vnf-system traffic-client -- ip addr add 10.10.1.250/24 dev net1 2>/dev/null || true
set +e
kubectl exec -n vnf-system traffic-client -- curl --interface 10.10.1.250 -sS -m 2 http://10.10.3.20:8080/
BL_EXIT=$?
set -e
kubectl exec -n vnf-system traffic-client -- ip addr del 10.10.1.250/24 dev net1 2>/dev/null || true
sleep 1.5
BL_AFTER=$(kubectl exec -n vnf-system "$FW_POD" -- wget -qO- http://127.0.0.1:9101/metrics | awk '/^vnf_firewall_packets_dropped_total/{print $2}')
echo "Blacklist exit code (expected non-zero): $BL_EXIT | dropped_total: $BL_BEFORE -> $BL_AFTER"
if [ "$BL_EXIT" -eq 0 ] || [ "${BL_AFTER:-0}" -le "${BL_BEFORE:-0}" ]; then
    echo "ERROR: Blacklisted IP 10.10.1.250 was NOT blocked by vnf-firewall!"
    exit 1
fi

echo ""
echo "[6/7] Testing vnf-firewall ICMP flood rate-limit (50/sec, burst 100)..."
kubectl exec -n vnf-system "$FW_POD" -- iptables -S FORWARD | grep -i icmp || true
ICMP_BEFORE=$(kubectl exec -n vnf-system "$FW_POD" -- wget -qO- http://127.0.0.1:9101/metrics | awk '/^vnf_firewall_packets_dropped_total/{print $2}')
kubectl exec -n vnf-system traffic-client -- sh -c 'ping -f -c 350 -W 1 10.10.3.100 >/dev/null 2>&1 || (for i in 1 2 3 4 5 6 7 8; do ping -c 45 -i 0.01 -W 1 10.10.3.100 >/dev/null 2>&1 & done; wait)'
sleep 1.5
ICMP_AFTER=$(kubectl exec -n vnf-system "$FW_POD" -- wget -qO- http://127.0.0.1:9101/metrics | awk '/^vnf_firewall_packets_dropped_total/{print $2}')
echo "ICMP flood dropped_total: $ICMP_BEFORE -> $ICMP_AFTER"
if [ "${ICMP_AFTER:-0}" -le "${ICMP_BEFORE:-0}" ]; then
    echo "ERROR: ICMP flood rate-limit did not drop excess packets!"
    exit 1
fi

echo ""
echo "[7/7] Testing NetworkPolicy isolation (blocking bypass via eth0 to vnf-backend-svc)..."
set +e
kubectl exec -n vnf-system traffic-client -- curl -sS -m 2 http://vnf-backend-svc.vnf-system.svc.cluster.local/ >/dev/null 2>&1
NP_EXIT=$?
set -e
echo "Direct bypass exit code (expected non-zero): $NP_EXIT"
if [ "$NP_EXIT" -eq 0 ]; then
    echo "ERROR: NetworkPolicy did NOT block direct Management Plane bypass to vnf-backend!"
    exit 1
fi

echo ""
echo "ALL SFC & SECURITY VERIFICATIONS PASSED!"
