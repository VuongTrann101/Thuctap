# Tổng hợp kết quả thực nghiệm (vnf-k8s-platform)

Cập nhật tự động từ dữ liệu CSV thực nghiệm lúc 2026-12-12 16:01:05 UTC (bộ vẽ: matplotlib PNG+SVG).

## 1. Định hình băng thông QoS với Linux tc (TBF) trên vnf-firewall

![QoS Throughput](charts/01_qos_throughput.png)

| Chế độ | Ngưỡng (Mbps) | Đầu gửi (Mbps) | Đầu nhận (Mbps) | Gói gửi lại |
| --- | --- | --- | --- | --- |
| baseline_unlimited | unlimited | 13153.22 | 13153.08 | 3017 |
| tc_tbf_50mbit | 50 | 49.15 | 47.81 | 16 |
| tc_tbf_10mbit | 10 | 9.83 | 9.52 | 21 |


## 2. Co giãn tài nguyên khép kín MAPE-K và chống dao động

![MAPE-K Autoscaling](charts/02_mapek_autoscale.png)

| Giây | Giai đoạn | Tốc độ (RPS) | LB mục tiêu | LB sẵn sàng | Backend mục tiêu | Backend sẵn sàng |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | load_high | 0.00 | 1 | 1 | 1 | 1 |
| 5 | load_high | 42.79 | 1 | 1 | 1 | 1 |
| 10 | load_high | 461.81 | 3 | 3 | 3 | 3 |
| 15 | load_high | 873.18 | 3 | 3 | 3 | 3 |
| 20 | load_high | 1616.60 | 3 | 3 | 3 | 3 |
| 25 | load_high | 1843.72 | 3 | 3 | 3 | 3 |
| 30 | load_high | 2147.20 | 4 | 3 | 4 | 3 |
| 35 | load_high | 2138.80 | 4 | 4 | 4 | 4 |
| 40 | load_high | 2174.97 | 4 | 4 | 4 | 4 |
| 45 | load_high | 1977.40 | 4 | 4 | 4 | 4 |
| 50 | cooldown_idle | 1254.40 | 4 | 4 | 4 | 4 |
| 55 | cooldown_idle | 548.53 | 4 | 4 | 4 | 4 |
| 60 | cooldown_idle | 0.00 | 4 | 4 | 4 | 4 |
| 65 | cooldown_idle | 0.00 | 4 | 4 | 4 | 4 |
| 70 | cooldown_idle | 0.00 | 4 | 4 | 4 | 3 |
| 75 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 80 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 85 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 90 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 95 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 100 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 105 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 110 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 115 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 120 | cooldown_idle | 0.00 | 1 | 1 | 1 | 1 |


## 3. Tự phục hồi sự cố (Self-Healing MTTR) khi xóa nóng Pod VNF

![Self-Healing MTTR](charts/03_self_healing_mttr.png)

| VNF mục tiêu | Loại sự cố | Pod bị xóa | Thời gian khôi phục (s) | Trạng thái |
| --- | --- | --- | --- | --- |
| vnf-firewall | pod_kill | vnf-firewall-784b4f984c-9dkms | 5.56 | RECOVERED |
| vnf-lb | pod_kill | vnf-lb-654d6c857f-5l4wm | 2.87 | RECOVERED |


## 4. Đối sánh Custom MAPE-K (Network RPS) và Kubernetes HPA (CPU%)

![MAPE-K vs HPA](charts/04_mapek_vs_hpa.png)

| Bộ điều khiển | Giây | Tốc độ (RPS) | CPU (mCPU) | CPU (%) | Replica LB | Replica Backend |
| --- | --- | --- | --- | --- | --- | --- |
| k8s_hpa_cpu | 0 | 0.06 | 0.00 | 0.0 | 1 | 1 |
| k8s_hpa_cpu | 5 | 174.36 | 0.00 | 0.0 | 1 | 1 |
| k8s_hpa_cpu | 10 | 180.98 | 0.00 | 0.0 | 3 | 3 |
| k8s_hpa_cpu | 15 | 187.47 | 29.15 | 19.4 | 3 | 3 |
| k8s_hpa_cpu | 20 | 0.00 | 0.00 | 0.0 | 3 | 3 |
| k8s_hpa_cpu | 25 | 0.00 | 2.04 | 1.4 | 3 | 3 |
| k8s_hpa_cpu | 30 | 0.00 | 0.00 | 0.0 | 3 | 3 |
| k8s_hpa_cpu | 35 | 0.00 | 0.00 | 0.0 | 3 | 3 |
| custom_mapek_rps | 0 | 0.00 | 0.00 | 0.0 | 1 | 1 |
| custom_mapek_rps | 5 | 0.00 | 0.00 | 0.0 | 1 | 1 |
| custom_mapek_rps | 10 | 349.40 | 0.00 | 0.0 | 1 | 1 |
| custom_mapek_rps | 15 | 805.28 | 0.00 | 0.0 | 1 | 1 |
| custom_mapek_rps | 20 | 1231.70 | 155.87 | 103.9 | 3 | 3 |
| custom_mapek_rps | 25 | 1367.73 | 0.00 | 0.0 | 3 | 3 |
| custom_mapek_rps | 30 | 1808.99 | 0.00 | 0.0 | 3 | 3 |
| custom_mapek_rps | 35 | 1598.75 | 303.57 | 202.4 | 3 | 3 |

