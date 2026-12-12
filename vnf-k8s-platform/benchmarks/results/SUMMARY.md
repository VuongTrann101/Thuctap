# Tổng hợp kết quả thực nghiệm (vnf-k8s-platform)

Cập nhật tự động từ dữ liệu CSV thực nghiệm lúc 2026-12-12 18:32:09 UTC (bộ vẽ: matplotlib PNG+SVG).

## 1. Định hình băng thông QoS với Linux tc (TBF) trên vnf-firewall

![QoS Throughput](charts/01_qos_throughput.png)

| Chế độ | Ngưỡng (Mbps) | Đầu gửi (Mbps) | Đầu nhận (Mbps) | Gói gửi lại |
| --- | --- | --- | --- | --- |
| baseline_unlimited | unlimited | 6182.24 | 6182.24 | 2924 |
| tc_tbf_50mbit | 50 | 49.54 | 47.81 | 12 |
| tc_tbf_10mbit | 10 | 9.83 | 9.52 | 22 |


### Đo kiểm Jitter và tỷ lệ mất gói UDP (iperf3 UDP 20 Mbps)

| Chế độ | Ngưỡng (Mbps) | Tải UDP đặt (Mbps) | Thông lượng (Mbps) | Jitter (ms) | Mất gói (%) |
| --- | --- | --- | --- | --- | --- |
| tc_tbf_50mbit | 50 | 20 | 20.00 | 0.273 | 0.00 |
| tc_tbf_10mbit | 10 | 20 | 20.00 | 0.744 | 50.80 |


## 2. Co giãn tài nguyên khép kín MAPE-K và chống dao động

![MAPE-K Autoscaling](charts/02_mapek_autoscale.png)

| Giây | Giai đoạn | Tốc độ (RPS) | LB mục tiêu | LB sẵn sàng | Backend mục tiêu | Backend sẵn sàng |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | load_high | 0.00 | 1 | 1 | 1 | 1 |
| 5 | load_high | 48.86 | 2 | 1 | 2 | 1 |
| 10 | load_high | 206.98 | 2 | 2 | 2 | 2 |
| 15 | load_high | 356.08 | 2 | 2 | 2 | 2 |
| 20 | load_high | 666.08 | 2 | 2 | 2 | 2 |
| 25 | load_high | 848.26 | 3 | 2 | 4 | 2 |
| 30 | load_high | 877.20 | 3 | 3 | 4 | 4 |
| 35 | load_high | 873.93 | 3 | 3 | 4 | 4 |
| 40 | load_high | 855.08 | 3 | 3 | 4 | 4 |
| 45 | load_high | 710.23 | 3 | 3 | 4 | 4 |
| 50 | cooldown_idle | 159.87 | 3 | 3 | 4 | 4 |
| 55 | cooldown_idle | 0.00 | 3 | 3 | 4 | 4 |
| 60 | cooldown_idle | 0.00 | 3 | 3 | 4 | 4 |
| 65 | cooldown_idle | 0.00 | 3 | 3 | 4 | 4 |
| 70 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 75 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 80 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 85 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 90 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 95 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 100 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 105 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 110 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 115 | cooldown_idle | 0.00 | 1 | 1 | 1 | 1 |
| 120 | cooldown_idle | 0.00 | 1 | 1 | 1 | 1 |


## 3. Tự phục hồi sự cố (Self-Healing MTTR) khi xóa nóng Pod VNF

![Self-Healing MTTR](charts/03_self_healing_mttr.png)

| VNF mục tiêu | Loại sự cố | Pod bị xóa | Thời gian khôi phục (s) | Trạng thái |
| --- | --- | --- | --- | --- |
| vnf-firewall | pod_kill | vnf-firewall-566f6f7b4f-dlm6g | 2.52 | RECOVERED |
| vnf-lb | pod_kill | vnf-lb-54fc8b98f8-58tj5 | 7.92 | RECOVERED |


## 4. Đối sánh Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K

![MAPE-K vs HPA](charts/04_mapek_vs_hpa.png)

| Bộ điều khiển | Giây | Tốc độ (RPS) | CPU (mCPU) | CPU (%) | Độ trễ (ms) | Replica LB | Replica Backend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| k8s_hpa_cpu | 0 | 0.00 | 4.14 | 8.3 | 3002.15 | 1 | 1 |
| k8s_hpa_cpu | 5 | 0.00 | 0.62 | 1.2 | 1.04 | 1 | 1 |
| k8s_hpa_cpu | 10 | 69.25 | 0.62 | 1.2 | 31.48 | 1 | 1 |
| k8s_hpa_cpu | 15 | 239.35 | 0.00 | 0.0 | 3.28 | 1 | 1 |
| k8s_hpa_cpu | 20 | 431.53 | 107.14 | 214.3 | 5.83 | 1 | 1 |
| k8s_hpa_cpu | 25 | 533.00 | 135.78 | 67.9 | 0.93 | 4 | 1 |
| k8s_hpa_cpu | 30 | 394.87 | 0.00 | 0.0 | 1.00 | 4 | 1 |
| k8s_hpa_cpu | 35 | 217.20 | 121.13 | 60.6 | 0.97 | 4 | 1 |
| reactive_mapek | 0 | 0.00 | 0.61 | 1.2 | 1.04 | 1 | 1 |
| reactive_mapek | 5 | 165.80 | 0.00 | 0.0 | 15.14 | 1 | 1 |
| reactive_mapek | 10 | 345.13 | 122.75 | 81.8 | 1.54 | 3 | 3 |
| reactive_mapek | 15 | 539.53 | 122.75 | 81.8 | 2.44 | 3 | 3 |
| reactive_mapek | 20 | 527.30 | 0.00 | 0.0 | 2.04 | 3 | 3 |
| reactive_mapek | 25 | 723.13 | 217.29 | 144.9 | 1.05 | 3 | 3 |
| reactive_mapek | 30 | 753.87 | 121.85 | 81.2 | 0.96 | 3 | 4 |
| reactive_mapek | 35 | 383.60 | 137.73 | 91.8 | 0.83 | 3 | 4 |
| predictive_mapek | 0 | 0.00 | 0.64 | 1.3 | 29.71 | 1 | 1 |
| predictive_mapek | 5 | 82.87 | 20.20 | 20.2 | 28.88 | 2 | 2 |
| predictive_mapek | 10 | 421.87 | 26.36 | 26.4 | 9.21 | 2 | 2 |
| predictive_mapek | 15 | 636.23 | 15.30 | 15.3 | 52.16 | 2 | 2 |
| predictive_mapek | 20 | 743.63 | 253.05 | 253.1 | 10.20 | 2 | 2 |
| predictive_mapek | 25 | 859.97 | 65.09 | 43.4 | 3.31 | 3 | 4 |
| predictive_mapek | 30 | 717.53 | 321.80 | 214.5 | 0.88 | 3 | 4 |
| predictive_mapek | 35 | 430.93 | 336.56 | 224.4 | 1.09 | 3 | 4 |


## 5. Tự phòng thủ vòng kín chống quét cổng (Mini-SOAR)

| IP tấn công | Kiểu tấn công | HTTP trước chặn | Thời gian chặn (s) | HTTP sau chặn | HTTP khách hợp lệ | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| 10.10.1.200 | port23_scan_burst | 200 | 1.44 | 000 | 200 | MITIGATED |


## 6. So sánh hiệu năng lọc gói eBPF/XDP và iptables

![eBPF/XDP vs iptables](charts/05_xdp_vs_iptables.png)

| Bộ lọc gói | Chặn cổng 23 | Chặn IP đen | Thông lượng (Mbps) | Gói gửi lại | CPU host (%) | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| iptables | BLOCKED | BLOCKED | 32640.47 | 0 | 100.24 | VERIFIED |
| ebpf_xdp | BLOCKED | BLOCKED | 20728.32 | 0 | 100.04 | VERIFIED |


## 7. Thử nghiệm cụm 3 node và tự phục hồi khi mất Worker Node

| Số node cụm | Worker bị tắt | Worker dự phòng | Ngưỡng phát hiện (s) | Thời gian chuyển đổi (s) | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| 3 (1 server + 2 workers) | k3d-vnf-3node-agent-0 | k3d-vnf-3node-agent-1 | 8 | 24.51 | RECOVERED |


## 8. Ảnh chụp giao diện Grafana Dashboard thực tế

![Grafana Dashboard](charts/06_grafana_dashboard.png)
