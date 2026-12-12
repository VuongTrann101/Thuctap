#!/usr/bin/env bash
set -euo pipefail

# Run on Worker Nodes (worker-1, worker-2) with sudo/root
if [ "$#" -lt 2 ]; then
    echo "Usage: sudo bash $0 <K3S_URL> <NODE_TOKEN> [NODE_IP]"
    echo "Example: sudo bash $0 https://10.0.0.10:6443 K10xxx::server:yyy 10.0.0.11"
    exit 1
fi

K3S_URL="$1"
K3S_TOKEN="$2"
NODE_IP="${3:-$(hostname -I | awk '{print $1}')}"

echo "[1/3] Preparing kernel modules and sysctl on Worker ($NODE_IP)..."
export DEBIAN_FRONTEND=noninteractive
if ! modprobe sch_tbf 2>/dev/null; then
    apt-get update -qq && apt-get install -y -qq "linux-modules-extra-$(uname -r)" || true
fi
for mod in overlay br_netfilter ip_tables iptable_filter iptable_nat sch_htb sch_tbf sch_netem; do
    modprobe "$mod" || true
done

cat <<'EOF' >/etc/sysctl.d/99-vnf-k3s.conf
net.ipv4.ip_forward = 1
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.conf.all.rp_filter = 0
net.ipv4.conf.default.rp_filter = 0
EOF
sysctl --system >/dev/null

iptables -P FORWARD ACCEPT || true
for iface in "br-+" "cni0"; do
    iptables -C FORWARD -i "$iface" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i "$iface" -j ACCEPT
    iptables -C FORWARD -o "$iface" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -o "$iface" -j ACCEPT
done

echo "[2/3] Joining Worker ($NODE_IP) to Master ($K3S_URL)..."
curl -sfL https://get.k3s.io | K3S_URL="$K3S_URL" K3S_TOKEN="$K3S_TOKEN" INSTALL_K3S_EXEC="agent --node-ip=${NODE_IP}" sh -

echo "[3/3] Worker joined successfully! Verify on Master with: kubectl get nodes -o wide"
