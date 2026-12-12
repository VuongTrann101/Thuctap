#!/usr/bin/env bash
set -euo pipefail

echo "[1/5] Loading Linux kernel modules for NFV networking & QoS..."
for mod in overlay br_netfilter ip_tables iptable_filter iptable_nat sch_htb sch_tbf sch_netem; do
    modprobe "$mod" || echo "Warning: modprobe $mod returned non-zero (may be built-in)"
done

cat <<'EOF' >/etc/sysctl.d/99-vnf-k3s.conf
net.ipv4.ip_forward = 1
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.conf.all.rp_filter = 0
net.ipv4.conf.default.rp_filter = 0
EOF
sysctl --system >/dev/null

echo "[2/5] Installing required OS packages..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq curl jq iptables iproute2 ca-certificates apt-transport-https

if command -v k3s >/dev/null 2>&1 && systemctl is-active --quiet k3s; then
    echo "[3/5] k3s is already installed and active."
else
    echo "[3/5] Installing k3s (disabling traefik & servicelb to save RAM)..."
    curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server --disable traefik --disable servicelb --write-kubeconfig-mode 644" sh -
fi

echo "[4/5] Configuring kubeconfig for root and tranvuong101..."
mkdir -p /root/.kube /home/tranvuong101/.kube
cp /etc/rancher/k3s/k3s.yaml /root/.kube/config
cp /etc/rancher/k3s/k3s.yaml /home/tranvuong101/.kube/config
chown -R tranvuong101:tranvuong101 /home/tranvuong101/.kube
chmod 600 /root/.kube/config /home/tranvuong101/.kube/config

echo "[5/5] Waiting for k3s node to become Ready..."
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
for i in $(seq 1 30); do
    if kubectl get nodes 2>/dev/null | grep -q " Ready"; then
        kubectl get nodes -o wide
        exit 0
    fi
    sleep 3
done

echo "ERROR: k3s node did not become Ready in time."
exit 1
