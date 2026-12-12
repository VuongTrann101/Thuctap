#!/usr/bin/env bash
set -euo pipefail

# Run on Master Node (e.g., 10.0.0.10) with sudo/root
MASTER_IP="${1:-$(hostname -I | awk '{print $1}')}"

echo "[1/4] Preparing kernel modules and sysctl on Master ($MASTER_IP)..."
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

echo "[2/4] Installing k3s server on Master..."
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server --node-ip=${MASTER_IP} --advertise-address=${MASTER_IP} --disable traefik --disable servicelb --write-kubeconfig-mode 644" sh -

echo "[3/4] Waiting for Master node Ready..."
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
kubectl wait --for=condition=Ready node --all --timeout=120s

echo "[4/4] Master setup complete!"
echo "Use the following command on each Worker node:"
echo "  sudo bash 02-install-worker.sh https://${MASTER_IP}:6443 $(cat /var/lib/rancher/k3s/server/node-token)"
