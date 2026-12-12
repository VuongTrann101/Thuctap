# Tổng hợp kết quả thực nghiệm (vnf-k8s-platform)

Cập nhật tự động từ dữ liệu CSV thực nghiệm lúc 2026-12-12 17:46:10 UTC (bộ vẽ: matplotlib PNG+SVG).

## 1. Định hình băng thông QoS với Linux tc (TBF) trên vnf-firewall

![QoS Throughput](charts/01_qos_throughput.png)

| Chế độ | Ngưỡng (Mbps) | Đầu gửi (Mbps) | Đầu nhận (Mbps) | Gói gửi lại |
| --- | --- | --- | --- | --- |
| baseline_unlimited | unlimited | 9940.17 | 9935.94 | 1048 |
| tc_tbf_50mbit | 50 | 49.15 | 47.81 | 12 |
| tc_tbf_10mbit | 10 | 9.83 | 9.52 | 20 |


### Đo kiểm Jitter và tỷ lệ mất gói UDP (iperf3 UDP 20 Mbps)

| Chế độ | Ngưỡng (Mbps) | Tải UDP đặt (Mbps) | Đo thực tế (Mbps) | Jitter (ms) | Mất gói (%) |
| --- | --- | --- | --- | --- | --- |
| tc_tbf_50mbit | 50 | 20 | 20.00 | 0.495 | 0.00 |
| tc_tbf_10mbit | 10 | 20 | 20.00 | 0.804 | 50.81 |


## 2. Co giãn tài nguyên khép kín MAPE-K và chống dao động

![MAPE-K Autoscaling](charts/02_mapek_autoscale.png)

| Giây | Giai đoạn | Tốc độ (RPS) | LB mục tiêu | LB sẵn sàng | Backend mục tiêu | Backend sẵn sàng |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | load_high | 0.00 | 1 | 1 | 1 | 1 |
| 5 | load_high | 18.61 | 1 | 1 | 1 | 1 |
| 10 | load_high | 303.46 | 3 | 2 | 3 | 3 |
| 15 | load_high | 582.42 | 3 | 3 | 3 | 3 |
| 20 | load_high | 1141.12 | 3 | 3 | 3 | 3 |
| 25 | load_high | 1244.66 | 3 | 3 | 3 | 3 |
| 30 | load_high | 1471.67 | 4 | 3 | 4 | 4 |
| 35 | load_high | 1461.60 | 4 | 4 | 4 | 4 |
| 40 | load_high | 1369.00 | 4 | 4 | 4 | 4 |
| 45 | load_high | 1264.41 | 4 | 4 | 4 | 4 |
| 50 | cooldown_idle | 338.93 | 4 | 4 | 4 | 4 |
| 55 | cooldown_idle | 0.00 | 4 | 4 | 4 | 4 |
| 60 | cooldown_idle | 0.00 | 4 | 4 | 4 | 4 |
| 65 | cooldown_idle | 0.00 | 4 | 4 | 4 | 4 |
| 70 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 75 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 80 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 85 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 90 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 95 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 100 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 105 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 110 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 115 | cooldown_idle | 0.00 | 1 | 1 | 1 | 1 |
| 120 | cooldown_idle | 0.00 | 1 | 1 | 1 | 1 |


## 3. Tự phục hồi sự cố (Self-Healing MTTR) khi xóa nóng Pod VNF

![Self-Healing MTTR](charts/03_self_healing_mttr.png)

| VNF mục tiêu | Loại sự cố | Pod bị xóa | Thời gian khôi phục (s) | Trạng thái |
| --- | --- | --- | --- | --- |
| vnf-firewall | pod_kill | vnf-firewall-784b4f984c-tvs79 | 5.21 | RECOVERED |
| vnf-lb | pod_kill | vnf-lb-54fc8b98f8-8blsp | 3.02 | RECOVERED |


## 4. Đối sánh Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K

![MAPE-K vs HPA](charts/04_mapek_vs_hpa.png)

| Bộ điều khiển | Giây | Tốc độ (RPS) | CPU (mCPU) | CPU (%) | Độ trễ (ms) | Replica LB | Replica Backend |
| --- | --- | --- | --- | --- | --- | --- | --- |
| k8s_hpa_cpu | 0 | 0.00 | 1.78 | 3.6 | 60.86 | 1 | 1 |
| k8s_hpa_cpu | 5 | 96.49 | 1.78 | 3.6 | 3002.63 | 1 | 1 |
| k8s_hpa_cpu | 10 | 81.80 | 17.30 | 34.6 | 3002.80 | 1 | 1 |
| k8s_hpa_cpu | 15 | 0.00 | 25.59 | 51.2 | 3002.44 | 1 | 1 |
| k8s_hpa_cpu | 20 | 0.00 | 0.52 | 1.0 | 12.87 | 1 | 1 |
| k8s_hpa_cpu | 25 | 26.73 | 0.52 | 1.0 | 0.83 | 1 | 1 |
| k8s_hpa_cpu | 30 | 26.80 | 7.21 | 14.4 | 0.99 | 1 | 1 |
| k8s_hpa_cpu | 35 | 0.13 | 7.21 | 14.4 | 0.79 | 1 | 1 |
| reactive_mapek | 0 | 0.00 | 0.59 | 1.2 | 19.91 | 1 | 1 |
| reactive_mapek | 5 | 108.07 | 0.00 | 0.0 | 22.16 | 1 | 1 |
| reactive_mapek | 10 | 689.59 | 87.49 | 58.3 | 51.78 | 3 | 3 |
| reactive_mapek | 15 | 1135.25 | 0.00 | 0.0 | 1.67 | 3 | 3 |
| reactive_mapek | 20 | 1298.78 | 156.64 | 104.4 | 6.67 | 3 | 3 |
| reactive_mapek | 25 | 1471.80 | 229.62 | 153.1 | 13.41 | 3 | 3 |
| reactive_mapek | 30 | 1294.80 | 187.39 | 93.7 | 0.99 | 4 | 4 |
| reactive_mapek | 35 | 648.07 | 299.06 | 149.5 | 0.83 | 4 | 4 |
| predictive_mapek | 0 | 0.00 | 0.56 | 1.1 | 15.04 | 1 | 1 |
| predictive_mapek | 5 | 340.13 | 0.56 | 0.6 | 32.34 | 2 | 2 |
| predictive_mapek | 10 | 606.33 | 0.00 | 0.0 | 36.57 | 2 | 2 |
| predictive_mapek | 15 | 1250.13 | 131.29 | 131.3 | 12.56 | 2 | 2 |
| predictive_mapek | 20 | 1448.41 | 100.47 | 100.5 | 26.57 | 2 | 2 |
| predictive_mapek | 25 | 1477.53 | 300.26 | 150.1 | 45.38 | 4 | 4 |
| predictive_mapek | 30 | 1458.66 | 321.76 | 160.9 | 0.88 | 4 | 4 |
| predictive_mapek | 35 | 944.47 | 149.33 | 74.7 | 0.91 | 4 | 4 |


## 5. Tự phòng thủ vòng kín chống quét cổng (Mini-SOAR)

| IP tấn công | Kiểu tấn công | HTTP trước chặn | Thời gian chặn (s) | HTTP sau chặn | HTTP khách hợp lệ | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| 10.10.1.200 | port23_scan_burst | 200 | 1.36 | 000000 | 200 | MITIGATED |

