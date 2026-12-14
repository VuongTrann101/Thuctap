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

if ! kubectl get secret vnf-backend-tls -n vnf-system >/dev/null 2>&1 || ! kubectl get secret vnf-lb-tls -n vnf-system >/dev/null 2>&1; then
    echo "Generating Internal PKI Root CA (vnf-ca) and End-to-End TLS 1.3 / mTLS Secrets..."
    TLS_TMP_DIR=$(mktemp -d)

    # 1. Internal Root CA
    openssl req -x509 -newkey rsa:2048 -nodes \
        -keyout "$TLS_TMP_DIR/ca.key" -out "$TLS_TMP_DIR/ca.crt" -days 3650 \
        -subj "/CN=VNF-Internal-Root-CA/O=VNF-K8S-Platform" >/dev/null 2>&1

    # 2. vnf-lb Server Certificate (Edge TLS 1.3 :8443)
    openssl req -newkey rsa:2048 -nodes \
        -keyout "$TLS_TMP_DIR/lb.key" -out "$TLS_TMP_DIR/lb.csr" \
        -subj "/CN=vnf-lb.vnf-system.local/O=VNF-K8S-Platform" >/dev/null 2>&1
    cat > "$TLS_TMP_DIR/lb_ext.cnf" <<EOF
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:vnf-lb.vnf-system.local,DNS:vnf-lb-svc.vnf-system.svc.cluster.local,IP:10.10.3.20
EOF
    openssl x509 -req -in "$TLS_TMP_DIR/lb.csr" \
        -CA "$TLS_TMP_DIR/ca.crt" -CAkey "$TLS_TMP_DIR/ca.key" -CAcreateserial \
        -out "$TLS_TMP_DIR/lb.crt" -days 365 -extfile "$TLS_TMP_DIR/lb_ext.cnf" >/dev/null 2>&1
    cat "$TLS_TMP_DIR/lb.crt" "$TLS_TMP_DIR/lb.key" > "$TLS_TMP_DIR/vnf-lb.pem"

    # 3. vnf-lb Client Certificate (mTLS client -> vnf-backend)
    openssl req -newkey rsa:2048 -nodes \
        -keyout "$TLS_TMP_DIR/lb-client.key" -out "$TLS_TMP_DIR/lb-client.csr" \
        -subj "/CN=vnf-lb-mtls-client/O=VNF-K8S-Platform" >/dev/null 2>&1
    cat > "$TLS_TMP_DIR/client_ext.cnf" <<EOF
basicConstraints=CA:FALSE
keyUsage=digitalSignature
extendedKeyUsage=clientAuth
EOF
    openssl x509 -req -in "$TLS_TMP_DIR/lb-client.csr" \
        -CA "$TLS_TMP_DIR/ca.crt" -CAkey "$TLS_TMP_DIR/ca.key" -CAcreateserial \
        -out "$TLS_TMP_DIR/lb-client.crt" -days 365 -extfile "$TLS_TMP_DIR/client_ext.cnf" >/dev/null 2>&1
    cat "$TLS_TMP_DIR/lb-client.crt" "$TLS_TMP_DIR/lb-client.key" > "$TLS_TMP_DIR/lb-client.pem"

    # 4. vnf-backend Server Certificate (mTLS server :8443)
    openssl req -newkey rsa:2048 -nodes \
        -keyout "$TLS_TMP_DIR/backend.key" -out "$TLS_TMP_DIR/backend.csr" \
        -subj "/CN=vnf-backend-svc.vnf-system.svc.cluster.local/O=VNF-K8S-Platform" >/dev/null 2>&1
    cat > "$TLS_TMP_DIR/be_ext.cnf" <<EOF
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:vnf-backend-svc.vnf-system.svc.cluster.local,DNS:vnf-backend-svc
EOF
    openssl x509 -req -in "$TLS_TMP_DIR/backend.csr" \
        -CA "$TLS_TMP_DIR/ca.crt" -CAkey "$TLS_TMP_DIR/ca.key" -CAcreateserial \
        -out "$TLS_TMP_DIR/backend.crt" -days 365 -extfile "$TLS_TMP_DIR/be_ext.cnf" >/dev/null 2>&1

    kubectl delete secret vnf-lb-tls vnf-backend-tls -n vnf-system --ignore-not-found >/dev/null 2>&1
    kubectl create secret generic vnf-lb-tls -n vnf-system \
        --from-file=vnf-lb.pem="$TLS_TMP_DIR/vnf-lb.pem" \
        --from-file=lb-client.pem="$TLS_TMP_DIR/lb-client.pem" \
        --from-file=ca.crt="$TLS_TMP_DIR/ca.crt"
    kubectl create secret generic vnf-backend-tls -n vnf-system \
        --from-file=backend.crt="$TLS_TMP_DIR/backend.crt" \
        --from-file=backend.key="$TLS_TMP_DIR/backend.key" \
        --from-file=ca.crt="$TLS_TMP_DIR/ca.crt"
    rm -rf "$TLS_TMP_DIR"
fi

echo "[Step 5/7] Deploying VNF Chain (Backend, LB, Router, Firewall, Client)..."
kubectl apply -f "$BASE_DIR/vnfs/vnf-backend/deployment.yaml"
kubectl apply -f "$BASE_DIR/vnfs/vnf-lb/deployment.yaml"
kubectl apply -f "$BASE_DIR/vnfs/vnf-router/deployment.yaml"
kubectl apply -f "$BASE_DIR/vnfs/vnf-firewall/deployment.yaml"
kubectl apply -f "$BASE_DIR/vnfs/traffic-client/pod.yaml"

echo "[Step 6/7] Deploying Prometheus, Alertmanager & Grafana monitoring stack..."
kubectl apply -f "$BASE_DIR/monitoring/prometheus-rbac.yaml"
kubectl apply -f "$BASE_DIR/monitoring/prometheus-config.yaml"
kubectl apply -f "$BASE_DIR/monitoring/alertmanager.yaml"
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
echo "Prometheus UI   : http://localhost:30090"
echo "Alertmanager UI : http://localhost:30093"
echo "Grafana UI      : http://localhost:30300 (admin / admin123)"
