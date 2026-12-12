#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "[1/4] Ensuring docker.io is installed for image building..."
if ! command -v docker >/dev/null 2>&1; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get -o DPkg::Lock::Timeout=120 update -qq
    apt-get -o DPkg::Lock::Timeout=120 install -y -qq docker.io
fi

echo "[2/4] Starting dockerd temporarily to build images..."
systemctl start docker

build_and_import() {
    local image_tag="$1"
    local context_dir="$2"
    echo "--- Building $image_tag from $context_dir ---"
    docker build -t "$image_tag" "$context_dir"
    echo "--- Importing $image_tag into k3s containerd ---"
    docker save "$image_tag" | k3s ctr images import -
}

build_and_import "vnf-tools:1.0" "$BASE_DIR/vnfs/vnf-tools"
build_and_import "vnf-firewall:1.0" "$BASE_DIR/vnfs/vnf-firewall"
build_and_import "vnf-router:1.0" "$BASE_DIR/vnfs/vnf-router"
build_and_import "vnf-lb:1.0" "$BASE_DIR/vnfs/vnf-lb"
build_and_import "vnf-resource-manager:1.0" "$BASE_DIR/resource-manager"

echo "[3/4] Stopping docker.service & docker.socket to conserve RAM and restoring bridge FORWARD rules..."
systemctl stop docker.service docker.socket || true
iptables -P FORWARD ACCEPT || true
for iface in "br-+" "cni0"; do
    iptables -C FORWARD -i "$iface" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i "$iface" -j ACCEPT
    iptables -C FORWARD -o "$iface" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -o "$iface" -j ACCEPT
    if iptables -L DOCKER-USER -n >/dev/null 2>&1; then
        iptables -C DOCKER-USER -i "$iface" -j ACCEPT 2>/dev/null || iptables -I DOCKER-USER 1 -i "$iface" -j ACCEPT
        iptables -C DOCKER-USER -o "$iface" -j ACCEPT 2>/dev/null || iptables -I DOCKER-USER 1 -o "$iface" -j ACCEPT
    fi
done

echo "[4/4] Verifying imported images in k3s containerd..."
k3s ctr images ls | grep -E "vnf-(tools|firewall|router|lb|resource-manager)"
