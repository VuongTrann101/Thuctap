#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
AUTO_MODE=0
if [ "${1:-}" = "--auto" ] || [ "${1:-}" = "--check" ]; then
    AUTO_MODE=1
fi

pause_step() {
    if [ "$AUTO_MODE" -eq 0 ]; then
        echo ""
        read -r -p ">>> Nhấn [Enter] để chuyển sang bước trình diễn tiếp theo..." _
    fi
}

banner() {
    echo ""
    echo "======================================================================"
    echo " $1"
    echo "======================================================================"
}

banner "BƯỚC 1/5: TRẠNG THÁI CỤM NFVI (k3s + Multus CNI + Governance)"
kubectl get nodes -o wide
echo ""
kubectl get pods -n vnf-system -o wide
echo ""
kubectl get resourcequota,limitrange,net-attach-def -n vnf-system
pause_step

banner "BƯỚC 2/5: KIỂM CHỨNG SERVICE FUNCTION CHAINING (L3 -> Firewall -> Router -> TLS 1.3)"
kubectl exec -n vnf-system traffic-client -- traceroute -n -m 5 -w 1 10.10.3.100
echo ""
echo "--- Kiểm tra chặn cổng Telnet TCP/23 tại vnf-firewall ---"
FW_POD=$(kubectl get pod -n vnf-system -l app=vnf-firewall -o jsonpath='{.items[0].metadata.name}')
BEFORE=$(kubectl exec -n vnf-system "$FW_POD" -- wget -qO- http://127.0.0.1:9101/metrics | awk '/^vnf_firewall_packets_dropped_total/{print $2}')
kubectl exec -n vnf-system traffic-client -- nc -zv -w 2 10.10.3.100 23 || true
sleep 1.5
AFTER=$(kubectl exec -n vnf-system "$FW_POD" -- wget -qO- http://127.0.0.1:9101/metrics | awk '/^vnf_firewall_packets_dropped_total/{print $2}')
echo "Gói tin bị vnf-firewall chặn (dropped_total): $BEFORE -> $AFTER"
echo ""
echo "--- Kiểm tra truy cập dịch vụ qua mã hóa TLS 1.3 (:8443) ---"
kubectl exec -n vnf-system traffic-client -- curl -skv --tlsv1.3 -m 5 https://10.10.3.20:8443/ 2>&1 | grep -E "SSL connection|Hello from VNF Backend"
pause_step

banner "BƯỚC 3/5: TRÌNH DIỄN ĐIỀU PHỐI BĂNG THÔNG QoS BẰNG LINUX tc (TBF 20 Mbps)"
kubectl exec -n vnf-system "$FW_POD" -- tc qdisc replace dev net2 root tbf rate 20mbit burst 64kbit latency 50ms
kubectl exec -n vnf-system traffic-client -- iperf3 -c 10.10.3.100 -t 4
kubectl exec -n vnf-system "$FW_POD" -- tc qdisc del dev net2 root 2>/dev/null || true
echo "Đã gỡ giới hạn tc qdisc, trả lại băng thông tối đa."
pause_step

banner "BƯỚC 4/5: KÍCH HOẠT VÒNG LẶP TỰ ĐỘNG CO GIÃN MAPE-K (BƠM TẢI HTTP L7)"
echo "Bơm tải HTTP trong 20 giây để hội đồng quan sát Grafana (:30300) và replica..."
kubectl exec -n vnf-system traffic-client -- bash -c 'end=$((SECONDS+20)); while [ $SECONDS -lt $end ]; do ab -n 300 -c 8 http://10.10.3.20:8080/ >/dev/null 2>&1; done'
kubectl get deploy vnf-lb vnf-backend -n vnf-system
pause_step

banner "BƯỚC 5/5: TỰ PHỤC HỒI SỰ CỐ (SELF-HEALING KHI XÓA NÓNG POD vnf-lb)"
OLD_LB=$(kubectl get pod -n vnf-system -l app=vnf-lb -o jsonpath='{.items[0].metadata.name}')
echo "Đang xóa nóng Pod: $OLD_LB ..."
kubectl delete pod -n vnf-system "$OLD_LB" --wait=false
kubectl wait --for=delete "pod/${OLD_LB}" -n vnf-system --timeout=60s >/dev/null 2>&1 || true
kubectl rollout status deployment/vnf-lb -n vnf-system --timeout=60s
kubectl exec -n vnf-system traffic-client -- curl -sS --retry 3 --retry-delay 2 -m 5 http://10.10.3.20:8080/
echo ""
echo "DEMO HOÀN TẤT THÀNH CÔNG! Grafana: http://localhost:30300 | Prometheus: http://localhost:30090"
