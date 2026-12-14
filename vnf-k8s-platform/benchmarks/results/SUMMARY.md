# Tổng hợp kết quả thực nghiệm (vnf-k8s-platform)

Cập nhật tự động từ dữ liệu CSV thực nghiệm lúc 2026-12-14 16:50:07 UTC (bộ vẽ: matplotlib PNG+SVG).

## 1. Định hình băng thông QoS với Linux tc (TBF) trên vnf-firewall

![QoS Throughput](charts/01_qos_throughput.png)

| Chế độ | Ngưỡng (Mbps) | Đầu gửi (Mbps) | Đầu nhận (Mbps) | Gói gửi lại |
| --- | --- | --- | --- | --- |
| baseline_unlimited | unlimited | 6985.25 | 6985.30 | 495 |
| tc_tbf_50mbit | 50 | 49.15 | 47.81 | 12 |
| tc_tbf_10mbit | 10 | 9.83 | 9.52 | 21 |


### Đo kiểm Jitter và tỷ lệ mất gói UDP (iperf3 UDP 20 Mbps)

| Chế độ | Ngưỡng (Mbps) | Tải UDP đặt (Mbps) | Thông lượng (Mbps) | Jitter (ms) | Mất gói (%) |
| --- | --- | --- | --- | --- | --- |
| tc_tbf_50mbit | 50 | 20 | 20.00 | 0.014 | 0.00 |
| tc_tbf_10mbit | 10 | 20 | 20.00 | 1.431 | 50.81 |


## 2. Co giãn tài nguyên khép kín MAPE-K và chống dao động

![MAPE-K Autoscaling](charts/02_mapek_autoscale.png)

| Giây | Giai đoạn | Tốc độ (RPS) | LB mục tiêu | LB sẵn sàng | Backend mục tiêu | Backend sẵn sàng |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | load_high | 0.00 | 1 | 1 | 1 | 1 |
| 5 | load_high | 19.75 | 1 | 1 | 1 | 1 |
| 10 | load_high | 75.65 | 2 | 2 | 2 | 2 |
| 15 | load_high | 112.32 | 2 | 2 | 2 | 2 |
| 20 | load_high | 208.52 | 2 | 2 | 2 | 2 |
| 25 | load_high | 215.02 | 2 | 2 | 2 | 2 |
| 30 | load_high | 231.67 | 3 | 3 | 3 | 3 |
| 35 | load_high | 232.07 | 3 | 3 | 3 | 3 |
| 40 | load_high | 268.84 | 3 | 3 | 3 | 3 |
| 45 | load_high | 205.41 | 3 | 3 | 3 | 3 |
| 50 | cooldown_idle | 91.60 | 3 | 3 | 3 | 3 |
| 55 | cooldown_idle | 58.00 | 3 | 3 | 4 | 4 |
| 60 | cooldown_idle | 0.00 | 3 | 3 | 4 | 4 |
| 65 | cooldown_idle | 0.00 | 3 | 3 | 4 | 4 |
| 70 | cooldown_idle | 0.00 | 3 | 3 | 4 | 4 |
| 75 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 80 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 85 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 90 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 95 | cooldown_idle | 0.00 | 2 | 2 | 3 | 3 |
| 100 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 105 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 110 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 115 | cooldown_idle | 0.00 | 1 | 1 | 2 | 2 |
| 120 | cooldown_idle | 0.00 | 1 | 1 | 1 | 1 |


## 3. Tự phục hồi sự cố (Self-Healing MTTR) khi xóa nóng Pod VNF

![Self-Healing MTTR](charts/03_self_healing_mttr.png)

| VNF mục tiêu | Loại sự cố | Pod bị xóa | Thời gian khôi phục (s) | Trạng thái |
| --- | --- | --- | --- | --- |
| vnf-firewall | pod_kill | vnf-firewall-859d577cd5-52zjz | 1.31 | RECOVERED |
| vnf-lb | pod_kill | vnf-lb-7fbfd88778-ttpw9 | 5.52 | RECOVERED |


## 4. Đối sánh Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K

![MAPE-K vs HPA](charts/04_mapek_vs_hpa.png)

| Bộ điều khiển | Giây | Tốc độ (RPS) | CPU (mCPU) | CPU (%) | Độ trễ (ms) | Replica LB | Replica Backend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| k8s_hpa_cpu | 0 | 0.00 | 2.15 | 4.3 | 34.56 | 1 | 1 |
| k8s_hpa_cpu | 5 | 27.73 | 2.15 | 4.3 | 74.85 | 1 | 1 |
| k8s_hpa_cpu | 10 | 84.11 | 0.00 | 0.0 | 51.04 | 1 | 1 |
| k8s_hpa_cpu | 15 | 152.74 | 0.00 | 0.0 | 8.35 | 1 | 1 |
| k8s_hpa_cpu | 20 | 167.13 | 147.51 | 295.0 | 51.61 | 1 | 1 |
| k8s_hpa_cpu | 25 | 167.47 | 134.65 | 67.3 | 17.95 | 4 | 1 |
| k8s_hpa_cpu | 30 | 159.73 | 186.85 | 93.4 | 2.25 | 4 | 1 |
| k8s_hpa_cpu | 35 | 118.24 | 139.95 | 70.0 | 2.23 | 4 | 1 |
| reactive_mapek | 0 | 0.00 | 0.64 | 1.3 | 87.88 | 1 | 1 |
| reactive_mapek | 5 | 67.73 | 0.65 | 1.3 | 82.48 | 1 | 1 |
| reactive_mapek | 10 | 124.47 | 45.35 | 90.7 | 76.38 | 1 | 1 |
| reactive_mapek | 15 | 169.07 | 137.09 | 91.4 | 12.65 | 3 | 3 |
| reactive_mapek | 20 | 149.93 | 187.27 | 124.8 | 85.31 | 3 | 3 |
| reactive_mapek | 25 | 248.22 | 128.46 | 85.6 | 24.31 | 3 | 3 |
| reactive_mapek | 30 | 284.78 | 266.57 | 177.7 | 3.26 | 3 | 3 |
| reactive_mapek | 35 | 224.93 | 430.82 | 287.2 | 3.09 | 3 | 4 |
| predictive_mapek | 0 | 0.00 | 0.84 | 1.7 | 31.79 | 1 | 1 |
| predictive_mapek | 5 | 42.20 | 0.84 | 1.7 | 84.48 | 1 | 1 |
| predictive_mapek | 10 | 97.60 | 0.00 | 0.0 | 25.82 | 1 | 2 |
| predictive_mapek | 15 | 151.87 | 131.71 | 131.7 | 2.32 | 2 | 2 |
| predictive_mapek | 20 | 171.71 | 131.71 | 131.7 | 23.09 | 2 | 2 |
| predictive_mapek | 25 | 192.24 | 177.75 | 177.8 | 6.30 | 2 | 2 |
| predictive_mapek | 30 | 215.88 | 280.58 | 280.6 | 3.21 | 2 | 2 |
| predictive_mapek | 35 | 153.87 | 128.48 | 85.7 | 3.14 | 3 | 3 |


## 5. Tự phòng thủ vòng kín chống quét cổng (Mini-SOAR)

| IP tấn công | Kiểu tấn công | HTTP trước chặn | Thời gian chặn (s) | HTTP sau chặn | HTTP khách hợp lệ | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| 10.10.1.200 | port23_scan_burst | 200 | 1.36 | 000 | 200 | MITIGATED |


## 6. So sánh hiệu năng lọc gói eBPF/XDP và iptables

![eBPF/XDP vs iptables](charts/05_xdp_vs_iptables.png)

| Bộ lọc gói | Chặn cổng 23 | Chặn IP đen | Thông lượng (Mbps) | Gói gửi lại | CPU host (%) | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| iptables | BLOCKED | BLOCKED | 33057.60 | 0 | 99.88 | VERIFIED |
| ebpf_xdp | BLOCKED | BLOCKED | 21721.47 | 6923 | 99.03 | VERIFIED |


## 7. Thử nghiệm cụm 3 node và tự phục hồi khi mất Worker Node

| Số node cụm | Worker bị tắt | Worker dự phòng | Ngưỡng phát hiện (s) | Thời gian chuyển đổi (s) | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| 3 (1 server + 2 workers) | k3d-vnf-3node-agent-0 | k3d-vnf-3node-agent-1 | 8 | 25.79 | RECOVERED |


## 8. Ảnh chụp giao diện Grafana Dashboard thực tế

![Grafana Dashboard](charts/06_grafana_dashboard.png)

## 9. Dự báo tải chu kỳ và đột biến phi tuyến (Holt-Winters + CUSUM vs EWMA)

![Holt-Winters Forecast](charts/07_forecast_holt_winters.png)

## 10. Kiểm chứng HA Leader Election, Lưu trạng thái, Phòng thủ L7 DDoS, mTLS & Helm/Alertmanager

| Hạng mục kiểm chứng | Thành phần | Chỉ số kiểm tra | Kết quả đo | Tiêu chí đạt | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| e2e_mtls_enforcement | vnf-lb_to_vnf-backend | unauth_http_vs_mtls_header | HTTP_400_vs_TLSv1.3-mTLS | Reject_NoCert_Allow_TLSv1.3_mTLS | PASSED |
| soar_state_persistence | vnf-firewall | fast_mttr_and_restored_ban | 49.21s_HTTP_000 | Restored_From_ConfigMap | PASSED |
| soar_ttl_auto_unban | vnf-firewall | http_during_vs_after_ttl | HTTP_000_to_200 | Blocked_Then_Auto_Released | PASSED |
| ha_leader_election_failover | vnf-resource-manager | standby_takeover_seconds | 2.32s | Lease_Takeover_Under_15s | PASSED |
| holt_winters_cusum_forecast | vnf-resource-manager | mae_ewma_vs_hw_cusum | EWMA_70.77_vs_HW_56.99_(+19.47%) | HW_Lower_MAE_And_Fast_Spike | PASSED |
| l7_ddos_botnet_slowloris | vnf-lb_haproxy | ua403_flood429_slowloris | 403_ok_429x35_slow_4.01s | Block_Attacks_Keep_Legit_200 | PASSED |
| alertmanager_and_helm_lcm | monitoring_and_helm | am_active_and_helm_lint | AM_1_helm_lint_ok_9_objs | Alertmanager_Active_Helm_Valid | PASSED |

