# benchmarks/AGENTS.md — Hướng dẫn tầng kiểm chứng và thực nghiệm

Chỉ đọc file này khi chạy, sửa hoặc bổ sung kịch bản đo đạc trong `benchmarks/`.

## Quy tắc kiểm chứng (Definition of Done)
1. <span style="color:#3b82f6">Chuẩn bị cụm:</span> Đảm bảo toàn bộ Deployment và Pod mục tiêu trong `vnf-system` và `monitoring` sẵn sàng trước khi đo.
2. <span style="color:#3b82f6">Tiêu chuẩn đạt cho các bài đo:</span>
   - `01-verify-sfc.sh`: `traceroute` qua đủ 3 chặng (`10.10.1.10`, `10.10.2.20`, `10.10.3.100`), cổng 23 bị chặn, HTTP 200 và TLS 1.3 thành công.
   - `02-bench-qos-throughput.sh`: Mức 50 Mbps đạt khoảng 45–50 Mbps, mức 10 Mbps khoảng 9–10 Mbps, và phải gỡ `tc qdisc` sau khi đo xong.
   - `03-bench-autoscale.sh`: Có scale-out (> 1 replica) khi bơm tải và tự scale-in về 1 khi ngắt tải.
   - `04-bench-self-healing.sh`: Cả `vnf-firewall` và `vnf-lb` đều ghi nhận `RECOVERED` với HTTP 200 khôi phục.
   - `05-bench-mapek-vs-hpa.sh`: Chờ xóa hết Pod `vnf-resource-manager` trước Pha HPA, xác minh `vnf-backend` giữ 1 replica ở Pha HPA, hoàn tất đủ 3 pha và khôi phục `vnf-resource-manager` về `2 replicas` (`seasonal-hybrid`) khi kết thúc.
   - `06-generate-charts.py`: Xuất đủ các biểu đồ PNG 220 DPI (`00`–`07`), SVG và bảng tiếng Việt sạch trong `benchmarks/results/SUMMARY.md`.
   - `07-bench-security-mitigation.sh`: Ghi nhận `MITIGATED` với IP tấn công bị chặn (`000`) trong khi khách hợp lệ đạt `HTTP 200`, và dọn sạch rule ban sau khi đo.
   - `08-bench-xdp-vs-iptables.sh`: Biên dịch `xdp_filter.c` không lỗi, cả `iptables` và `ebpf_xdp` đều chặn cổng 23 + IP đen và xuất `xdp_vs_iptables.csv`.
   - `09-bench-multinode-failover.sh`: Tạo cụm 3 node `k3d`, tắt cứng 1 worker và xác nhận Pod chuyển sang worker còn sống với HTTP 200 khôi phục.
   - `10-bench-resilience-l7-security.sh`: Xác nhận đủ 7 bài kiểm chứng (End-to-End mTLS, khôi phục `soar-state` sau xóa nóng, tự gỡ ban TTL, chuyển đổi HA Lease, dự báo Holt-Winters + CUSUM, phòng thủ L7 DDoS/Slowloris, và Alertmanager + `helm lint`).
3. <span style="color:#3b82f6">Đồng bộ kết quả:</span> Khi chạy trên WSL2, luôn chép `~/vnf-k8s-platform/benchmarks/results/*` về Windows.
4. <span style="color:#3b82f6">Kiểm thử ICMP flood (`01-verify-sfc.sh`):</span> Luôn nạp sẵn `xt_limit` trên host và phát đủ > 300 gói trong < 0.5s để vượt chắc chắn ngưỡng `burst 100 + 50/s`.
5. <span style="color:#3b82f6">Benchmark đa node `k3d` (`09-bench-multinode-failover.sh`):</span> Chờ đủ 3 node `Ready` cùng `deploy/coredns`, gắn nhãn `vnf-role=control`/`worker`, dùng `timeout 3 wget -qO-` và lặp thử baseline HTTP trước khi tắt worker.
6. <span style="color:#3b82f6">Không dùng `kubectl wait pod --all` ngay sau `kubectl scale`:</span> Khi thu giảm replica, lệnh `kubectl wait --for=condition=Ready pod --all` sẽ bắt trúng các Pod đang `Terminating` và treo đến hết timeout; phải chờ số lượng Pod về mức mục tiêu kết hợp `kubectl rollout status deployment/<tên>` và nghỉ 3–4s để `vnf-router` đồng bộ lại endpoint Multus.
