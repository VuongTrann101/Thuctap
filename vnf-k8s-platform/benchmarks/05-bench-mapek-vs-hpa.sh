#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RES_DIR="$BASE_DIR/benchmarks/results"
mkdir -p "$RES_DIR"
OUT_CSV="$RES_DIR/mapek_vs_hpa.csv"

echo "============================================================"
echo " 5. COMPARING CUSTOM MAPE-K (NETWORK RPS) VS KUBERNETES HPA"
echo "============================================================"

cleanup() {
    kubectl delete hpa vnf-lb-cpu-hpa -n vnf-system --ignore-not-found >/dev/null 2>&1 || true
    kubectl set env deployment/vnf-resource-manager -n vnf-system SCALING_MODE=seasonal-hybrid >/dev/null 2>&1 || true
    kubectl scale deployment vnf-resource-manager -n vnf-system --replicas=2 >/dev/null 2>&1 || true
    kubectl wait --for=condition=Available deployment/vnf-resource-manager -n vnf-system --timeout=120s >/dev/null 2>&1 || true
}
trap cleanup EXIT

kubectl wait --for=condition=Ready pod --all -n vnf-system --timeout=120s >/dev/null
kubectl wait --for=condition=Ready pod --all -n monitoring --timeout=120s >/dev/null

echo "controller,elapsed_sec,observed_rps,cpu_millicores,cpu_utilization_pct,latency_ms,vnf_lb_replicas,vnf_backend_replicas" > "$OUT_CSV"

query_prom() {
    local promql="$1"
    local fw_pod
    fw_pod=$(kubectl get pod -n vnf-system -l app=vnf-firewall -o jsonpath='{.items[0].metadata.name}')
    kubectl exec -n vnf-system "$fw_pod" -- python3 -c "
import json, urllib.parse, urllib.request
q = urllib.parse.quote('''${promql}''')
url = f'http://prometheus-svc.monitoring.svc.cluster.local:9090/api/v1/query?query={q}'
with urllib.request.urlopen(url, timeout=4) as r:
    d = json.loads(r.read().decode())
res = d.get('data', {}).get('result', [])
print(f'{float(res[0][\"value\"][1]):.2f}' if res else '0.00')
" 2>/dev/null || echo "0.00"
}

sample_comparison() {
    local controller="$1"
    local elapsed="$2"
    local rps cpu_m lb_rep be_rep cpu_pct lat_sec lat_ms
    rps=$(query_prom 'sum(rate(haproxy_frontend_http_requests_total{proxy=~"http_in|https_in"}[20s]))')
    cpu_m=$(query_prom 'sum(rate(container_cpu_usage_seconds_total{namespace="vnf-system",pod=~"vnf-lb-.*",container="haproxy"}[30s]))*1000')
    lb_rep=$(kubectl get deploy vnf-lb -n vnf-system -o jsonpath='{.spec.replicas}')
    be_rep=$(kubectl get deploy vnf-backend -n vnf-system -o jsonpath='{.spec.replicas}')
    cpu_pct=$(python3 -c "reps=max(1, int('${lb_rep}')); print(f'{(float(\"${cpu_m}\") / (50.0 * reps)) * 100.0:.1f}')")
    lat_sec=$(kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{time_total}" --max-time 3 http://10.10.3.20:8080/ 2>/dev/null || echo "0")
    lat_ms=$(python3 -c "print(f'{float(\"${lat_sec:-0}\") * 1000.0:.2f}')" 2>/dev/null || echo "0.00")
    local row="${controller},${elapsed},${rps},${cpu_m},${cpu_pct},${lat_ms},${lb_rep},${be_rep}"
    echo "$row"
    echo "$row" >> "$OUT_CSV"
}

echo "[Phase A] Benchmarking Default Kubernetes HPA (CPU threshold = 60% of 50m request)..."
kubectl scale deployment vnf-resource-manager -n vnf-system --replicas=0
kubectl wait --for=delete pod -l app=vnf-resource-manager -n vnf-system --timeout=60s >/dev/null 2>&1 || true
kubectl scale deployment vnf-lb vnf-backend -n vnf-system --replicas=1
kubectl wait --for=condition=Available deployment/vnf-lb deployment/vnf-backend -n vnf-system --timeout=120s >/dev/null

cat <<'EOF' | kubectl apply -f - >/dev/null
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: vnf-lb-cpu-hpa
  namespace: vnf-system
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: vnf-lb
  minReplicas: 1
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
EOF

sleep 15
kubectl exec -n vnf-system traffic-client -- bash -c 'nohup bash -c "end=\$((SECONDS+35)); while [ \$SECONDS -lt \$end ]; do ab -n 400 -c 8 http://10.10.3.20:8080/ >/dev/null 2>&1; done" >/tmp/load_hpa.log 2>&1 &'

MAX_HPA_BE=1
for step in $(seq 0 5 35); do
    sample_comparison "k8s_hpa_cpu" "$step"
    CUR_BE=$(kubectl get deploy vnf-backend -n vnf-system -o jsonpath='{.spec.replicas}')
    if [ "${CUR_BE:-1}" -gt "$MAX_HPA_BE" ]; then
        MAX_HPA_BE="$CUR_BE"
    fi
    sleep 5
done

if [ "$MAX_HPA_BE" -gt 1 ]; then
    echo "ERROR: vnf-backend scaled to ${MAX_HPA_BE} during Kubernetes HPA phase (MAPE-K interference)!"
    exit 1
fi

kubectl delete hpa vnf-lb-cpu-hpa -n vnf-system --ignore-not-found >/dev/null
echo "Cooling down 25s so Prometheus 20s rate window resets to baseline..."
sleep 25

echo "[Phase B] Benchmarking Reactive MAPE-K Resource Manager (Network RPS >= 30)..."
kubectl set env deployment/vnf-resource-manager -n vnf-system SCALING_MODE=reactive >/dev/null
kubectl scale deployment vnf-lb vnf-backend -n vnf-system --replicas=1
kubectl wait --for=condition=Available deployment/vnf-lb deployment/vnf-backend -n vnf-system --timeout=120s >/dev/null
kubectl scale deployment vnf-resource-manager -n vnf-system --replicas=1
kubectl rollout status deployment/vnf-resource-manager -n vnf-system --timeout=120s >/dev/null
sleep 10

kubectl exec -n vnf-system traffic-client -- bash -c 'nohup bash -c "end=\$((SECONDS+35)); while [ \$SECONDS -lt \$end ]; do ab -n 400 -c 8 http://10.10.3.20:8080/ >/dev/null 2>&1; done" >/tmp/load_reactive.log 2>&1 &'

MAX_REACTIVE_LB=1
for step in $(seq 0 5 35); do
    sample_comparison "reactive_mapek" "$step"
    CUR_LB=$(kubectl get deploy vnf-lb -n vnf-system -o jsonpath='{.spec.replicas}')
    if [ "${CUR_LB:-1}" -gt "$MAX_REACTIVE_LB" ]; then
        MAX_REACTIVE_LB="$CUR_LB"
    fi
    sleep 5
done

if [ "$MAX_REACTIVE_LB" -le 1 ]; then
    echo "ERROR: Reactive MAPE-K controller did not scale out vnf-lb under load!"
    exit 1
fi

echo "Cooling down 25s before Phase C (Predictive MAPE-K)..."
sleep 25

echo "[Phase C] Benchmarking Predictive MAPE-K Resource Manager (EWMA + Trend)..."
kubectl set env deployment/vnf-resource-manager -n vnf-system SCALING_MODE=predictive >/dev/null
kubectl scale deployment vnf-lb vnf-backend -n vnf-system --replicas=1
kubectl wait --for=condition=Available deployment/vnf-lb deployment/vnf-backend -n vnf-system --timeout=120s >/dev/null
kubectl rollout status deployment/vnf-resource-manager -n vnf-system --timeout=120s >/dev/null
sleep 10

kubectl exec -n vnf-system traffic-client -- bash -c 'nohup bash -c "end=\$((SECONDS+35)); while [ \$SECONDS -lt \$end ]; do ab -n 400 -c 8 http://10.10.3.20:8080/ >/dev/null 2>&1; done" >/tmp/load_predictive.log 2>&1 &'

MAX_PRED_LB=1
for step in $(seq 0 5 35); do
    sample_comparison "predictive_mapek" "$step"
    CUR_LB=$(kubectl get deploy vnf-lb -n vnf-system -o jsonpath='{.spec.replicas}')
    if [ "${CUR_LB:-1}" -gt "$MAX_PRED_LB" ]; then
        MAX_PRED_LB="$CUR_LB"
    fi
    sleep 5
done

if [ "$MAX_PRED_LB" -le 1 ]; then
    echo "ERROR: Predictive MAPE-K controller did not scale out vnf-lb under load!"
    exit 1
fi

echo ""
echo "3-way Comparative Benchmark saved to $OUT_CSV:"
cat "$OUT_CSV"
