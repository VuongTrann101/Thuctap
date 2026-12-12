# Tổng hợp kết quả thực nghiệm (vnf-k8s-platform)

Cập nhật tự động từ dữ liệu CSV thực nghiệm lúc 2026-12-12 16:12:13 UTC (bộ vẽ: matplotlib PNG+SVG).

## 1. Định hình băng thông QoS với Linux tc (TBF) trên vnf-firewall

![QoS Throughput](charts/01_qos_throughput.png)

| Chế độ | Ngưỡng (Mbps) | Đầu gửi (Mbps) | Đầu nhận (Mbps) | Gói gửi lại |
| --- | --- | --- | --- | --- |
| baseline_unlimited | unlimited | 12974.90 | 12974.89 | 9244 |
| tc_tbf_50mbit | 50 | 49.28 | 47.81 | 16 |
| tc_tbf_10mbit | 10 | 9.83 | 9.52 | 18 |


## 2. Co giãn tài nguyên khép kín MAPE-K và chống dao động

![MAPE-K Autoscaling](charts/02_mapek_autoscale.png)

| Giây | Giai đoạn | Tốc độ (RPS) | LB mục tiêu | LB sẵn sàng | Backend mục tiêu | Backend sẵn sàng |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | load_high | 0.00 | 1 | 1 | 1 | 1 |
| 5 | load_high | 0.00 | 1 | 1 | 1 | 1 |
| 10 | load_high | 279.63 | 1 | 1 | 1 | 1 |
| 15 | load_high | 744.89 | 3 | 3 | 3 | 3 |
| 20 | load_high | 1210.21 | 3 | 3 | 3 | 3 |
| 25 | load_high | 1693.14 | 3 | 3 | 3 | 3 |
| 30 | load_high | 1839.95 | 3 | 3 | 3 | 3 |
| 35 | load_high | 2140.40 | 4 | 3 | 4 | 3 |
| 40 | load_high | 2140.87 | 4 | 4 | 4 | 4 |
| 45 | load_high | 2007.54 | 4 | 4 | 4 | 4 |
| 50 | cooldown_idle | 1334.37 | 4 | 4 | 4 | 4 |
| 55 | cooldown_idle | 622.54 | 4 | 4 | 4 | 4 |
| 60 | cooldown_idle | 54.87 | 4 | 4 | 4 | 4 |
| 65 | cooldown_idle | 0.00 | 4 | 4 | 4 | 4 |
| 70 | cooldown_idle | 0.00 | 4 | 4 | 4 | 4 |
| 75 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 80 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 85 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 90 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 95 | cooldown_idle | 0.00 | 3 | 3 | 3 | 3 |
| 100 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 105 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 110 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 115 | cooldown_idle | 0.00 | 2 | 2 | 2 | 2 |
| 120 | cooldown_idle | 0.00 | 2 | 2 | 1 | 1 |


## 3. Tự phục hồi sự cố (Self-Healing MTTR) khi xóa nóng Pod VNF

![Self-Healing MTTR](charts/03_self_healing_mttr.png)

| VNF mục tiêu | Loại sự cố | Pod bị xóa | Thời gian khôi phục (s) | Trạng thái |
| --- | --- | --- | --- | --- |
| vnf-firewall | pod_kill | vnf-firewall-784b4f984c-6kcrs | 5.01 | RECOVERED |
| vnf-lb | pod_kill | vnf-lb-654d6c857f-lstdf | 2.88 | RECOVERED |


## 4. Đối sánh Custom MAPE-K (Network RPS) và Kubernetes HPA (CPU%)

![MAPE-K vs HPA](charts/04_mapek_vs_hpa.png)

| Bộ điều khiển | Giây | Tốc độ (RPS) | CPU (mCPU) | CPU (%) | Replica LB | Replica Backend |
| --- | --- | --- | --- | --- | --- | --- |
| k8s_hpa_cpu | 0 | 0.00 | 0.69 | 1.4 | 1 | 1 |
| k8s_hpa_cpu | 5 | 163.62 | 0.69 | 1.4 | 1 | 1 |
| k8s_hpa_cpu | 10 | 169.79 | 24.38 | 48.8 | 1 | 1 |
| k8s_hpa_cpu | 15 | 177.24 | 22.39 | 44.8 | 1 | 1 |
| k8s_hpa_cpu | 20 | 0.00 | 22.39 | 44.8 | 1 | 1 |
| k8s_hpa_cpu | 25 | 0.00 | 0.48 | 1.0 | 1 | 1 |
| k8s_hpa_cpu | 30 | 0.00 | 0.48 | 1.0 | 1 | 1 |
| k8s_hpa_cpu | 35 | 0.00 | 0.39 | 0.8 | 1 | 1 |
| custom_mapek_rps | 0 | 0.00 | 0.53 | 1.1 | 1 | 1 |
| custom_mapek_rps | 5 | 213.93 | 0.00 | 0.0 | 1 | 1 |
| custom_mapek_rps | 10 | 682.93 | 62.77 | 41.8 | 3 | 3 |
| custom_mapek_rps | 15 | 1380.83 | 52.06 | 34.7 | 3 | 3 |
| custom_mapek_rps | 20 | 1156.60 | 0.00 | 0.0 | 3 | 3 |
| custom_mapek_rps | 25 | 1778.48 | 270.85 | 180.6 | 3 | 3 |
| custom_mapek_rps | 30 | 1978.79 | 201.18 | 134.1 | 3 | 3 |
| custom_mapek_rps | 35 | 1688.73 | 244.78 | 122.4 | 4 | 4 |

