#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RES_DIR="$BASE_DIR/benchmarks/results"
mkdir -p "$RES_DIR"
OUT_CSV="$RES_DIR/qos_throughput.csv"

FW_POD=$(kubectl get pod -n vnf-system -l app=vnf-firewall -o jsonpath='{.items[0].metadata.name}')

echo "mode,configured_limit_mbps,measured_sender_mbps,measured_receiver_mbps,retransmits" > "$OUT_CSV"

run_iperf_case() {
    local mode="$1"
    local limit_mbps="$2"
    echo "--- Running iperf3 benchmark: $mode (limit=${limit_mbps} Mbps) ---"
    if [ "$limit_mbps" = "unlimited" ]; then
        kubectl exec -n vnf-system "$FW_POD" -- tc qdisc del dev net2 root 2>/dev/null || true
    else
        kubectl exec -n vnf-system "$FW_POD" -- tc qdisc replace dev net2 root tbf rate "${limit_mbps}mbit" burst 64kbit latency 50ms
    fi
    sleep 1

    JSON_OUT=$(kubectl exec -n vnf-system traffic-client -- iperf3 -c 10.10.3.100 -t 8 -J)
    LINE=$(python3 - <<PY
import json
d = json.loads("""$JSON_OUT""")
s_mbps = d["end"]["sum_sent"]["bits_per_second"] / 1e6
r_mbps = d["end"]["sum_received"]["bits_per_second"] / 1e6
retrans = d["end"]["sum_sent"].get("retransmits", 0)
print(f"${mode},${limit_mbps},{s_mbps:.2f},{r_mbps:.2f},{retrans}")
PY
)
    echo "$LINE"
    echo "$LINE" >> "$OUT_CSV"
}

run_iperf_case "baseline_unlimited" "unlimited"
run_iperf_case "tc_tbf_50mbit" "50"
run_iperf_case "tc_tbf_10mbit" "10"

UDP_CSV="$RES_DIR/qos_udp_jitter.csv"
echo "mode,configured_limit_mbps,target_udp_mbps,measured_mbps,jitter_ms,lost_percent" > "$UDP_CSV"

run_udp_case() {
    local mode="$1"
    local limit_mbps="$2"
    local target_udp="20"
    echo "--- Running iperf3 UDP jitter benchmark: $mode (limit=${limit_mbps} Mbps, target=${target_udp} Mbps) ---"
    kubectl exec -n vnf-system "$FW_POD" -- tc qdisc replace dev net2 root tbf rate "${limit_mbps}mbit" burst 64kbit latency 50ms
    sleep 1
    JSON_UDP=$(kubectl exec -n vnf-system traffic-client -- iperf3 -c 10.10.3.100 -u -b "${target_udp}M" -t 5 -J)
    LINE=$(python3 - <<PY
import json
d = json.loads("""$JSON_UDP""")
s = d.get("end", {}).get("sum") or d.get("end", {}).get("sum_received") or {}
mbps = float(s.get("bits_per_second", 0.0)) / 1e6
jitter = float(s.get("jitter_ms", 0.0))
lost = float(s.get("lost_percent", 0.0))
print(f"${mode},${limit_mbps},${target_udp},{mbps:.2f},{jitter:.3f},{lost:.2f}")
PY
)
    echo "$LINE"
    echo "$LINE" >> "$UDP_CSV"
}

run_udp_case "tc_tbf_50mbit" "50"
run_udp_case "tc_tbf_10mbit" "10"

echo "Restoring unlimited QoS on vnf-firewall..."
kubectl exec -n vnf-system "$FW_POD" -- tc qdisc del dev net2 root 2>/dev/null || true

echo ""
echo "QoS Benchmark saved to $OUT_CSV:"
cat "$OUT_CSV"
echo ""
echo "QoS UDP Jitter Benchmark saved to $UDP_CSV:"
cat "$UDP_CSV"
