#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RES_DIR="$BASE_DIR/benchmarks/results"
mkdir -p "$RES_DIR"
OUT_CSV="$RES_DIR/multinode_failover.csv"

CLUSTER_NAME="vnf-3node"
TMP_KCFG="/tmp/k3d-${CLUSTER_NAME}.kubeconfig"

on_exit() {
    local rc=$?
    if [ "$rc" -ne 0 ]; then
        echo "--- FAILOVER DIAGNOSTICS (exit=$rc) ---"
        k3d node list || true
        kubectl get nodes,pods,svc,endpoints -A -o wide || true
        kubectl get events -A --sort-by=.lastTimestamp | tail -n 30 || true
    fi
    k3d cluster delete "$CLUSTER_NAME" >/dev/null 2>&1 || true
    rm -f "$TMP_KCFG"
}
trap on_exit EXIT

echo "============================================================"
echo " 9. BENCHMARKING 3-NODE CLUSTER & WORKER NODE FAILOVER"
echo "============================================================"

k3d cluster delete "$CLUSTER_NAME" >/dev/null 2>&1 || true
rm -f "$TMP_KCFG"

echo "[1/5] Creating 3-node k3s cluster via k3d (1 server + 2 worker agents)..."
k3d cluster create "$CLUSTER_NAME" \
    --servers 1 \
    --agents 2 \
    --k3s-arg "--disable=traefik@server:*" \
    --k3s-arg "--kube-controller-manager-arg=node-monitor-grace-period=15s@server:*" \
    --k3s-arg "--kube-controller-manager-arg=node-monitor-period=2s@server:*" \
    --wait
k3d kubeconfig get "$CLUSTER_NAME" > "$TMP_KCFG"
export KUBECONFIG="$TMP_KCFG"

echo "Waiting for all 3 nodes to register and become Ready..."
READY_OK=0
for _ in $(seq 1 60); do
    READY_CNT=$(kubectl get nodes --no-headers 2>/dev/null | awk '$2 ~ /^Ready/' | wc -l || echo 0)
    if [ "${READY_CNT:-0}" -ge 3 ]; then
        READY_OK=1
        break
    fi
    sleep 2
done
if [ "$READY_OK" -ne 1 ]; then
    echo "ERROR: Timed out waiting for 3 Ready nodes in k3d cluster."
    kubectl get nodes -o wide || true
    exit 1
fi

echo "Waiting for CoreDNS rollout..."
kubectl -n kube-system rollout status deploy/coredns --timeout=120s

SERVER_NODE=$(kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' | grep -E 'server' | head -n 1 || true)
AGENT_NODES=$(kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' | grep -E 'agent' || true)
if [ -z "$SERVER_NODE" ] || [ -z "$AGENT_NODES" ]; then
    echo "ERROR: Could not discover server/agent nodes."
    kubectl get nodes -o wide || true
    exit 1
fi

kubectl label node "$SERVER_NODE" vnf-role=control --overwrite
for w in $AGENT_NODES; do
    kubectl label node "$w" vnf-role=worker --overwrite
done
kubectl get nodes -o wide

echo "[2/5] Deploying probe client (control-plane) and vnf-backend-ha (worker-only)..."
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata:
  name: failover-probe
  namespace: default
spec:
  nodeSelector:
    vnf-role: control
  tolerations:
    - operator: Exists
  containers:
    - name: probe
      image: nginx:1.27-alpine
      command: ["sh", "-c", "sleep infinity"]
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vnf-backend-ha
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      app: vnf-backend-ha
  template:
    metadata:
      labels:
        app: vnf-backend-ha
    spec:
      nodeSelector:
        vnf-role: worker
      tolerations:
        - key: node.kubernetes.io/not-ready
          operator: Exists
          effect: NoExecute
          tolerationSeconds: 8
        - key: node.kubernetes.io/unreachable
          operator: Exists
          effect: NoExecute
          tolerationSeconds: 8
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 1
            periodSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: vnf-backend-ha-svc
  namespace: default
spec:
  selector:
    app: vnf-backend-ha
  ports:
    - port: 80
      targetPort: 80
EOF

kubectl wait --for=condition=Ready pod/failover-probe --timeout=120s
kubectl wait --for=condition=Available deployment/vnf-backend-ha --timeout=120s

OLD_POD=$(kubectl get pod -l app=vnf-backend-ha -o jsonpath='{.items[0].metadata.name}')
FAILED_WORKER=$(kubectl get pod "$OLD_POD" -o jsonpath='{.spec.nodeName}')
if [ -z "$FAILED_WORKER" ]; then
    echo "ERROR: FAILED_WORKER is empty (pod=$OLD_POD)."
    exit 1
fi
echo "Initial pod $OLD_POD running on worker: $FAILED_WORKER"

echo "[3/5] Verifying baseline HTTP 200 across cluster..."
BASE_OK=0
for _ in $(seq 1 30); do
    if kubectl exec failover-probe -- timeout 3 wget -qO- http://vnf-backend-ha-svc.default.svc.cluster.local/ >/dev/null 2>&1; then
        BASE_OK=1
        break
    fi
    sleep 1
done
if [ "$BASE_OK" -ne 1 ]; then
    echo "ERROR: Baseline HTTP probe failed after 30s."
    kubectl get pods,svc,endpoints -o wide || true
    exit 1
fi
echo "Baseline HTTP OK."

echo "[4/5] Stopping worker node $FAILED_WORKER to simulate hardware failure..."
T0=$(date +%s.%N)
k3d node stop "$FAILED_WORKER"

echo "[5/5] Waiting for pod reschedule to surviving worker and HTTP 200 recovery..."
FAILOVER_WORKER=""
ELAPSED="0.00"
for _ in $(seq 1 180); do
    NEW_POD=$(kubectl get pods -l app=vnf-backend-ha --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.nodeName}{" "}{range .status.conditions[?(@.type=="Ready")]}{.status}{end}{"\n"}{end}' 2>/dev/null | awk -v fail="$FAILED_WORKER" '$2 != fail && $3 == "True" {print $1; exit}')
    if [ -n "$NEW_POD" ]; then
        if kubectl exec failover-probe -- timeout 3 wget -qO- http://vnf-backend-ha-svc.default.svc.cluster.local/ >/dev/null 2>&1; then
            T1=$(date +%s.%N)
            FAILOVER_WORKER=$(kubectl get pod "$NEW_POD" -o jsonpath='{.spec.nodeName}')
            ELAPSED=$(python3 -c "print(f'{float(${T1}) - float(${T0}):.2f}')")
            echo "Node failover complete! New pod=$NEW_POD on $FAILOVER_WORKER, HTTP 200 restored in ${ELAPSED}s"
            break
        fi
    fi
    sleep 1
done

if [ -z "$FAILOVER_WORKER" ]; then
    echo "ERROR: vnf-backend-ha failed to reschedule to surviving worker node in time!"
    kubectl get nodes,pods -o wide || true
    exit 1
fi

echo "cluster_nodes,failed_worker,failover_worker,eviction_toleration_sec,failover_seconds,status" > "$OUT_CSV"
echo "3 (1 server + 2 workers),${FAILED_WORKER},${FAILOVER_WORKER},8,${ELAPSED},RECOVERED" >> "$OUT_CSV"

echo ""
echo "3-node failover benchmark saved to $OUT_CSV:"
cat "$OUT_CSV"
