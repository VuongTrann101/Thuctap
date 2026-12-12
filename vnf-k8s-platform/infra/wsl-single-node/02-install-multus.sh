#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml

echo "[1/5] Inspecting k3s containerd CNI directories..."
CONF_DIR="/var/lib/rancher/k3s/agent/etc/cni/net.d"
BIN_DIR="/var/lib/rancher/k3s/data/current/bin"

CONTAINERD_CFG="/var/lib/rancher/k3s/agent/etc/containerd/config.toml"
if [ -f "$CONTAINERD_CFG" ]; then
    DETECTED_BIN=$(grep -E 'bin_dirs?\s*=' "$CONTAINERD_CFG" | head -n1 | sed -E 's/.*\[\s*"([^"]+)".*/\1/; s/.*=\s*"([^"]+)".*/\1/' || true)
    DETECTED_CONF=$(grep -E 'conf_dir\s*=' "$CONTAINERD_CFG" | head -n1 | sed -E 's/.*=\s*"([^"]+)".*/\1/' || true)
    [ -n "$DETECTED_BIN" ] && BIN_DIR="$DETECTED_BIN"
    [ -n "$DETECTED_CONF" ] && CONF_DIR="$DETECTED_CONF"
fi

echo "Using CNI conf_dir: $CONF_DIR"
echo "Using CNI bin_dir : $BIN_DIR"
mkdir -p "$CONF_DIR" "$BIN_DIR" /opt/cni/bin

echo "[2/5] Installing missing CNI plugins (v1.5.1) without overwriting existing k3s binaries/symlinks..."
CNI_VERSION="v1.5.1"
TMP_TGZ="/tmp/cni-plugins-${CNI_VERSION}.tgz"
NEED_DOWNLOAD=0
for plugin in bridge static host-local loopback tuning portmap macvlan; do
    if [ ! -e "$BIN_DIR/$plugin" ]; then
        NEED_DOWNLOAD=1
        break
    fi
done

if [ "$NEED_DOWNLOAD" -eq 1 ]; then
    curl -sSL "https://github.com/containernetworking/plugins/releases/download/${CNI_VERSION}/cni-plugins-linux-amd64-${CNI_VERSION}.tgz" -o "$TMP_TGZ"
    tar -C /opt/cni/bin -xzf "$TMP_TGZ"
    for plugin in bridge static host-local loopback tuning portmap macvlan; do
        if [ ! -e "$BIN_DIR/$plugin" ] && [ -f "/opt/cni/bin/$plugin" ]; then
            cp --remove-destination "/opt/cni/bin/$plugin" "$BIN_DIR/$plugin"
        fi
    done
    rm -f "$TMP_TGZ"
fi

echo "[3/5] Applying Multus CNI DaemonSet tailored for k3s paths..."
TMP_MULTUS="/tmp/multus-k3s-rendered.yaml"
sed -e "s|__K3S_CNI_CONF_DIR__|${CONF_DIR}|g" \
    -e "s|__K3S_CNI_BIN_DIR__|${BIN_DIR}|g" \
    "$BASE_DIR/infra/multus/multus-k3s-daemonset.yaml" > "$TMP_MULTUS"

kubectl apply -f "$TMP_MULTUS"
rm -f "$TMP_MULTUS"

echo "[4/5] Waiting for Multus DaemonSet pod to be Ready..."
kubectl rollout status daemonset/kube-multus-ds -n kube-system --timeout=180s

echo "[5/5] Verifying Multus CNI configuration and binary..."
for i in $(seq 1 20); do
    if ( [ -f "$CONF_DIR/00-multus.conf" ] || [ -f "$CONF_DIR/00-multus.conflist" ] ) && [ -f "$BIN_DIR/multus" ]; then
        echo "OK: Multus CNI config and $BIN_DIR/multus exist."
        ls -la "$CONF_DIR"
        exit 0
    fi
    sleep 2
done

echo "ERROR: Multus config or binary missing in $CONF_DIR / $BIN_DIR"
exit 1
