#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RES_DIR="$BASE_DIR/benchmarks/results"
mkdir -p "$RES_DIR"
OUT_CSV="$RES_DIR/self_healing_mttr.csv"

echo "target_vnf,fault_type,pod_deleted,recovery_seconds,status" > "$OUT_CSV"

measure_recovery() {
    local label="$1"
    local name="$2"
    echo "--- Injecting failure: deleting pod for $name ($label) ---"
    local old_pod
    old_pod=$(kubectl get pod -n vnf-system -l "$label" -o jsonpath='{.items[0].metadata.name}')
    local t0 t1 elapsed
    t0=$(date +%s.%N)
    kubectl delete pod -n vnf-system "$old_pod" --wait=false >/dev/null

    while true; do
        local ready_pod
        ready_pod=$(kubectl get pods -n vnf-system -l "$label" --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.conditions[?(@.type=="Ready")]}{.status}{end}{"\n"}{end}' | awk -v old="$old_pod" '$1 != old && $2 == "True" {print $1; exit}')
        if [ -n "$ready_pod" ]; then
            if kubectl exec -n vnf-system traffic-client -- curl -s -o /dev/null -w "%{http_code}" --max-time 2 http://10.10.3.20:8080/ | grep -q "200"; then
                t1=$(date +%s.%N)
                elapsed=$(python3 -c "print(f'{float(${t1}) - float(${t0}):.2f}')")
                echo "Recovered! New pod=$ready_pod, end-to-end HTTP 200 restored in ${elapsed}s"
                echo "${name},pod_kill,${old_pod},${elapsed},RECOVERED" >> "$OUT_CSV"
                break
            fi
        fi
        sleep 0.5
    done
}

measure_recovery "app=vnf-firewall" "vnf-firewall"
sleep 3
measure_recovery "app=vnf-lb" "vnf-lb"

echo ""
echo "Self-healing MTTR results saved to $OUT_CSV:"
cat "$OUT_CSV"
