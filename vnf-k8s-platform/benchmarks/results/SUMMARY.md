# Tổng Hợp Kết Quả Thực Nghiệm Tự Động (`vnf-k8s-platform`)

> Cập nhật tự động từ dữ liệu CSV thực nghiệm lúc **2026-12-12 15:53:24 UTC** (Backend đồ họa: `pure-Python SVG`).

## 1. Định Hình Băng Thông QoS Với Linux `tc (TBF)` Trên `vnf-firewall`

![QoS Throughput](charts/01_qos_throughput.svg)

| mode | configured_limit_mbps | measured_sender_mbps | measured_receiver_mbps | retransmits |
| --- | --- | --- | --- | --- |
| baseline_unlimited | unlimited | 13153.22 | 13153.08 | 3017 |
| tc_tbf_50mbit | 50 | 49.15 | 47.81 | 16 |
| tc_tbf_10mbit | 10 | 9.83 | 9.52 | 21 |


## 2. Co Giãn Tài Nguyên Khép Kín `MAPE-K` & Chống Dao Động (Anti-Flapping)

![MAPE-K Autoscaling](charts/02_mapek_autoscale.svg)

| elapsed_sec | phase | observed_rps | vnf_lb_desired | vnf_lb_ready | vnf_backend_desired | vnf_backend_ready |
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


## 3. Tự Phục Hồi Sự Cố (Self-Healing MTTR) Khi Xóa Nóng Pod VNF

![Self-Healing MTTR](charts/03_self_healing_mttr.svg)

| target_vnf | fault_type | pod_deleted | recovery_seconds | status |
| --- | --- | --- | --- | --- |
| vnf-firewall | pod_kill | vnf-firewall-784b4f984c-9dkms | 5.56 | RECOVERED |
| vnf-lb | pod_kill | vnf-lb-654d6c857f-5l4wm | 2.87 | RECOVERED |


## 4. Đối Sánh `Custom MAPE-K (Network RPS)` vs `Kubernetes HPA (CPU%)`

![MAPE-K vs HPA](charts/04_mapek_vs_hpa.svg)

| controller | elapsed_sec | observed_rps | cpu_millicores | cpu_utilization_pct | vnf_lb_replicas | vnf_backend_replicas |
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

