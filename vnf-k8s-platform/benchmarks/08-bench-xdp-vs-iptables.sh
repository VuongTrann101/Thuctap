#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RES_DIR="$BASE_DIR/benchmarks/results"
mkdir -p "$RES_DIR"
OUT_CSV="$RES_DIR/xdp_vs_iptables.csv"

XDP_SRC="$BASE_DIR/vnfs/vnf-firewall/xdp_filter.c"
XDP_OBJ="/tmp/vnf_xdp_filter.o"
NS_SRC="ns_xdp_src"
NS_DST="ns_xdp_dst"
IPERF_PID=""

cleanup() {
    if [ -n "$IPERF_PID" ]; then
        kill "$IPERF_PID" >/dev/null 2>&1 || true
    fi
    ip netns del "$NS_SRC" >/dev/null 2>&1 || true
    ip netns del "$NS_DST" >/dev/null 2>&1 || true
    ip link del veth-xdp0 >/dev/null 2>&1 || true
    rm -f "$XDP_OBJ"
}
trap cleanup EXIT

echo "============================================================"
echo " 8. BENCHMARKING PACKET FILTERING: eBPF/XDP VS IPTABLES"
echo "============================================================"

cleanup

ARCH_INC="/usr/include/$(uname -m)-linux-gnu"
echo "[1/4] Compiling eBPF/XDP C program ($XDP_SRC)..."
clang -O2 -g -target bpf -I"$ARCH_INC" -c "$XDP_SRC" -o "$XDP_OBJ"

echo "[2/4] Creating isolated veth network namespaces ($NS_SRC <-> $NS_DST)..."
ip netns add "$NS_SRC"
ip netns add "$NS_DST"
ip link add veth-xdp0 type veth peer name veth-xdp1
ip link set veth-xdp0 netns "$NS_SRC"
ip link set veth-xdp1 netns "$NS_DST"

ip netns exec "$NS_SRC" ip link set lo up
ip netns exec "$NS_SRC" ip link set veth-xdp0 up
ip netns exec "$NS_SRC" ip addr add 10.10.99.1/24 dev veth-xdp0
ip netns exec "$NS_SRC" ip addr add 10.10.99.250/24 dev veth-xdp0

ip netns exec "$NS_DST" ip link set lo up
ip netns exec "$NS_DST" ip link set veth-xdp1 up
ip netns exec "$NS_DST" ip addr add 10.10.99.2/24 dev veth-xdp1

ip netns exec "$NS_DST" iperf3 -s >/dev/null 2>&1 &
IPERF_PID=$!
sleep 1

echo "engine,blocked_port23,blocked_blacklist,measured_mbps,retransmits,host_cpu_pct,status" > "$OUT_CSV"

verify_and_measure() {
    local engine="$1"
    echo "--- Testing policy enforcement & throughput under: $engine ---"

    set +e
    ip netns exec "$NS_SRC" nc -s 10.10.99.1 -zv -w 1 10.10.99.2 23 >/dev/null 2>&1
    local p23_rc=$?
    ip netns exec "$NS_SRC" ping -c 1 -W 1 -I 10.10.99.250 10.10.99.2 >/dev/null 2>&1
    local bl_rc=$?
    set -e

    if [ "$p23_rc" -eq 0 ] || [ "$bl_rc" -eq 0 ]; then
        echo "ERROR: Filter engine $engine failed to block port 23 ($p23_rc) or blacklist IP ($bl_rc)!"
        exit 1
    fi

    local json_out
    json_out=$(ip netns exec "$NS_SRC" iperf3 -c 10.10.99.2 -B 10.10.99.1 -t 6 -J)
    local line
    line=$(python3 - <<PY
import json
d = json.loads("""$json_out""")
mbps = d["end"]["sum_received"]["bits_per_second"] / 1e6
retrans = d["end"]["sum_sent"].get("retransmits", 0)
cpu_pct = d["end"].get("cpu_utilization_percent", {}).get("host_total", 0.0)
print(f"${engine},BLOCKED,BLOCKED,{mbps:.2f},{retrans},{cpu_pct:.2f},VERIFIED")
PY
)
    echo "$line"
    echo "$line" >> "$OUT_CSV"
}

echo "[3/4] Running iptables baseline..."
ip netns exec "$NS_DST" iptables -F INPUT
ip netns exec "$NS_DST" iptables -A INPUT -p tcp --dport 23 -j DROP
ip netns exec "$NS_DST" iptables -A INPUT -s 10.10.99.250 -j DROP
verify_and_measure "iptables"

echo "[4/4] Flushing iptables and attaching eBPF/XDP program..."
ip netns exec "$NS_DST" iptables -F INPUT
ip netns exec "$NS_DST" ip link set dev veth-xdp1 xdpgeneric obj "$XDP_OBJ" sec xdp
verify_and_measure "ebpf_xdp"

echo ""
echo "eBPF/XDP vs iptables benchmark saved to $OUT_CSV:"
cat "$OUT_CSV"
