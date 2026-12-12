#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RES_DIR="$BASE_DIR/benchmarks/results"
mkdir -p "$RES_DIR"
OUT_CSV="$RES_DIR/autoscale_timeseries.csv"

echo "============================================================"
echo " 3. BENCHMARKING AUTO-SCALING (RESOURCE MANAGER MAPE-K)"
echo "============================================================"

echo "[1/4] Ensuring baseline replicas = 1 before test..."
kubectl scale deployment vnf-lb vnf-backend -n vnf-system --replicas=1
kubectl wait --for=condition=Available deployment/vnf-lb deployment/vnf-backend -n vnf-system --timeout=120s
sleep 10

echo "elapsed_sec,phase,observed_rps,vnf_lb_desired,vnf_lb_ready,vnf_backend_desired,vnf_backend_ready" > "$OUT_CSV"

sample_state() {
    local elapsed="$1"
    local phase="$2"
    local rm_pod
    rm_pod=$(kubectl get pod -n vnf-system -l app=vnf-resource-manager -o jsonpath='{.items[0].metadata.name}')
    local rps
    rps=$(kubectl exec -n vnf-system "$rm_pod" -- python3 -c "import urllib.request; print([l.split()[1] for l in urllib.request.urlopen('http://127.0.0.1:9105/metrics').read().decode().splitlines() if l.startswith('vnf_rm_observed_rps')][0])" 2>/dev/null || echo "0")
    local lb_des lb_rdy be_des be_rdy
    lb_des=$(kubectl get deploy vnf-lb -n vnf-system -o jsonpath='{.spec.replicas}')
    lb_rdy=$(kubectl get deploy vnf-lb -n vnf-system -o jsonpath='{.status.readyReplicas}')
    be_des=$(kubectl get deploy vnf-backend -n vnf-system -o jsonpath='{.spec.replicas}')
    be_rdy=$(kubectl get deploy vnf-backend -n vnf-system -o jsonpath='{.status.readyReplicas}')
    lb_rdy="${lb_rdy:-0}"
    be_rdy="${be_rdy:-0}"
    local row="${elapsed},${phase},${rps},${lb_des},${lb_rdy},${be_des},${be_rdy}"
    echo "$row"
    echo "$row" >> "$OUT_CSV"
}

echo "[2/4] Starting sustained HTTP flood from traffic-client (45 seconds)..."
kubectl exec -n vnf-system traffic-client -- bash -c 'nohup bash -c "end=\$((SECONDS+45)); while [ \$SECONDS -lt \$end ]; do ab -n 400 -c 8 http://10.10.3.20:8080/ >/dev/null 2>&1; done" >/tmp/load.log 2>&1 &'

START_TS=$(date +%s)
for step in $(seq 0 5 45); do
    sample_state "$step" "load_high"
    sleep 5
done

echo "[3/4] Load stopped. Observing automatic scale-in phase (75 seconds)..."
for step in $(seq 50 5 120); do
    sample_state "$step" "cooldown_idle"
    sleep 5
done

echo "[4/4] Exporting Resource Manager internal CSV log..."
RM_POD=$(kubectl get pod -n vnf-system -l app=vnf-resource-manager -o jsonpath='{.items[0].metadata.name}')
kubectl cp "vnf-system/${RM_POD}:/tmp/rm-decisions.csv" "$RES_DIR/rm_decisions.csv" 2>/dev/null || true

echo ""
echo "Autoscale timeseries saved to $OUT_CSV:"
cat "$OUT_CSV"
