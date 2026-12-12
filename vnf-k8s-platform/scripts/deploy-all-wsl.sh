#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml

echo "============================================================"
echo " DEPLOYING VNF-K8S-PLATFORM ON WSL2 (SINGLE-NODE K3S)"
echo "============================================================"

echo "[Step 1/7] Installing & verifying k3s..."
bash "$BASE_DIR/infra/wsl-single-node/01-install-k3s.sh"

echo "[Step 2/7] Installing & verifying Multus CNI..."
bash "$BASE_DIR/infra/wsl-single-node/02-install-multus.sh"

echo "[Step 3/7] Building and importing VNF & Resource Manager images..."
bash "$BASE_DIR/vnfs/build-images.sh"

echo "[Step 4/7] Applying namespaces, ResourceQuota, LimitRange, NetworkPolicy & Multus NADs..."
kubectl apply -f "$BASE_DIR/infra/governance/namespace.yaml"
kubectl apply -f "$BASE_DIR/infra/governance/resource-quota.yaml"
kubectl apply -f "$BASE_DIR/infra/governance/limit-range.yaml"
kubectl apply -f "$BASE_DIR/infra/governance/network-policy.yaml"
kubectl apply -f "$BASE_DIR/infra/multus/net-access.yaml"
kubectl apply -f "$BASE_DIR/infra/multus/net-mid.yaml"
kubectl apply -f "$BASE_DIR/infra/multus/net-core.yaml"
kubectl apply -f "$BASE_DIR/infra/multus/net-core-pool.yaml"

if ! kubectl get secret vnf-lb-tls -n vnf-system >/dev/null 2>&1; then
    echo "Generating TLS 1.3 X.509 certificate Secret (vnf-lb-tls)..."
    TLS_TMP_DIR=$(mktemp -d)
    openssl req -x509 -newkey rsa:2048 -nodes \
        -keyout "$TLS_TMP_DIR/key.pem" -out "$TLS_TMP_DIR/cert.pem" -days 365 \
        -subj "/CN=vnf-lb.vnf-system.local/O=VNF-K8S-Platform" >/dev/null 2>&1
    cat "$TLS_TMP_DIR/cert.pem" "$TLS_TMP_DIR/key.pem" > "$TLS_TMP_DIR/vnf-lb.pem"
    kubectl create secret generic vnf-lb-tls -n vnf-system --from-file=vnf-lb.pem="$TLS_TMP_DIR/vnf-lb.pem"
    rm -rf "$TLS_TMP_DIR"
fi

echo "[Step 5/7] Deploying VNF Chain (Backend, LB, Router, Firewall, Client)..."
kubectl apply -f "$BASE_DIR/vnfs/vnf-backend/deployment.yaml"
kubectl apply -f "$BASE_DIR/vnfs/vnf-lb/deployment.yaml"
kubectl apply -f "$BASE_DIR/vnfs/vnf-router/deployment.yaml"
kubectl apply -f "$BASE_DIR/vnfs/vnf-firewall/deployment.yaml"
kubectl apply -f "$BASE_DIR/vnfs/traffic-client/pod.yaml"

echo "[Step 6/7] Deploying Prometheus & Grafana monitoring stack..."
kubectl apply -f "$BASE_DIR/monitoring/prometheus-rbac.yaml"
kubectl apply -f "$BASE_DIR/monitoring/prometheus-config.yaml"
kubectl apply -f "$BASE_DIR/monitoring/prometheus-deployment.yaml"
kubectl apply -f "$BASE_DIR/monitoring/grafana-provisioning.yaml"
kubectl apply -f "$BASE_DIR/monitoring/grafana-deployment.yaml"

echo "[Step 7/7] Deploying VNF Resource Manager (MAPE-K Controller)..."
kubectl apply -f "$BASE_DIR/resource-manager/rbac.yaml"
kubectl apply -f "$BASE_DIR/resource-manager/deployment.yaml"

echo "Waiting for all pods in vnf-system and monitoring to become Ready..."
kubectl wait --for=condition=Ready pod --all -n vnf-system --timeout=240s
kubectl wait --for=condition=Ready pod --all -n monitoring --timeout=240s

# Ensure host FORWARD chain permits Multus Data Plane bridges (br-*) and Flannel (cni0)
iptables -P FORWARD ACCEPT || true
for iface in "br-+" "cni0"; do
    iptables -C FORWARD -i "$iface" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i "$iface" -j ACCEPT
    iptables -C FORWARD -o "$iface" -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -o "$iface" -j ACCEPT
done

echo "============================================================"
echo " DEPLOYMENT COMPLETE!"
echo "============================================================"
kubectl get pods -A -o wide
echo ""
echo "Prometheus UI : http://localhost:30090"
echo "Grafana UI    : http://localhost:30300 (admin / admin123)"
