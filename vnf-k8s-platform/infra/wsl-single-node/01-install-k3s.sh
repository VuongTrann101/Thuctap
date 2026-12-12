#!/usr/bin/env bash
set -euo pipefail

echo "[1/5] Loading Linux kernel modules for NFV networking & QoS..."
export DEBIAN_FRONTEND=noninteractive
if ! modprobe sch_tbf 2>/dev/null; then
    echo "Installing linux-modules-extra-$(uname -r) for tc QoS (sch_tbf/sch_htb)..."
    apt-get update -qq
    apt-get install -y -qq "linux-modules-extra-$(uname -r)" || true
fi
for mod in overlay br_netfilter ip_tables iptable_filter iptable_nat xt_limit xt_conntrack sch_htb sch_tbf sch_netem; do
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
apt-get update -qq
apt-get install -y -qq curl jq iptables iproute2 ca-certificates apt-transport-https

if command -v k3s >/dev/null 2>&1 && systemctl is-active --quiet k3s; then
    echo "[3/5] k3s is already installed and active."
else
    echo "[3/5] Installing k3s (disabling traefik & servicelb to save RAM)..."
    curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server --disable traefik --disable servicelb --write-kubeconfig-mode 644" sh -
fi

echo "[4/5] Configuring kubeconfig and host bridge forwarding rules..."
mkdir -p /root/.kube
cp /etc/rancher/k3s/k3s.yaml /root/.kube/config
chmod 600 /root/.kube/config

TARGET_USER="${SUDO_USER:-tranvuong101}"
if id -u "$TARGET_USER" >/dev/null 2>&1; then
    TARGET_HOME=$(getent passwd "$TARGET_USER" | cut -d: -f6)
    if [ -n "$TARGET_HOME" ] && [ "$TARGET_HOME" != "/root" ]; then
        mkdir -p "$TARGET_HOME/.kube"
        cp /etc/rancher/k3s/k3s.yaml "$TARGET_HOME/.kube/config"
        chown -R "$TARGET_USER:$TARGET_USER" "$TARGET_HOME/.kube"
        chmod 600 "$TARGET_HOME/.kube/config"
    fi
fi

# Prevent Docker's default FORWARD DROP policy from blocking Multus Data Plane bridges (br-*) & Flannel (cni0)
iptables -P FORWARD ACCEPT || true
for iface in "br-+" "cni0"; do
    iptables -C FORWARD -i "$iface" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i "$iface" -j ACCEPT
    iptables -C FORWARD -o "$iface" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -o "$iface" -j ACCEPT
    if iptables -L DOCKER-USER -n >/dev/null 2>&1; then
        iptables -C DOCKER-USER -i "$iface" -j ACCEPT 2>/dev/null || iptables -I DOCKER-USER 1 -i "$iface" -j ACCEPT
        iptables -C DOCKER-USER -o "$iface" -j ACCEPT 2>/dev/null || iptables -I DOCKER-USER 1 -o "$iface" -j ACCEPT
    fi
done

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
