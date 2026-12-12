# benchmarks/AGENTS.md — Hướng dẫn tầng kiểm chứng và thực nghiệm

Chỉ đọc file này khi chạy, sửa hoặc bổ sung kịch bản đo đạc trong `benchmarks/`.

## Quy tắc kiểm chứng (Definition of Done)
1. **Chuẩn bị cụm:** Đảm bảo toàn bộ Pod trong `vnf-system` và `monitoring` ở trạng thái `1/1 Running` trước khi đo.
2. **Tiêu chuẩn đạt cho các bài đo:**
   - `01-verify-sfc.sh`: `traceroute` qua đủ 3 chặng (10.10.1.10, 10.10.2.20, 10.10.3.100), cổng 23 bị chặn, HTTP 200 và TLS 1.3 thành công.
   - `02-bench-qos-throughput.sh`: Mức 50 Mbps đạt khoảng 45–50 Mbps, mức 10 Mbps khoảng 9–10 Mbps, và phải gỡ `tc qdisc` sau khi đo xong.
   - `03-bench-autoscale.sh`: Có scale-out (> 1 replica) khi bơm tải và tự scale-in về 1 khi ngắt tải.
   - `04-bench-self-healing.sh`: Cả vnf-firewall và vnf-lb đều ghi nhận `RECOVERED` với HTTP 200 khôi phục.
   - `05-bench-mapek-vs-hpa.sh`: Phải chờ xóa hoàn toàn Pod `vnf-resource-manager` trước Pha HPA, xác minh `vnf-backend` giữ nguyên 1 replica ở Pha HPA, và hoàn tất cả 3 pha (`k8s_hpa_cpu`, `reactive_mapek`, `predictive_mapek`).
   - `06-generate-charts.py`: Xuất đủ 7 biểu đồ PNG 220 DPI (`00`–`05`), SVG và bảng tiếng Việt sạch trong `benchmarks/results/SUMMARY.md`.
   - `07-bench-security-mitigation.sh`: Phải ghi nhận `MITIGATED` với IP tấn công bị chặn (`HTTP != 200`, mã `000` không lặp chuỗi) trong khi khách hợp lệ vẫn đạt `HTTP 200`, và dọn sạch rule ban sau khi đo.
   - `08-bench-xdp-vs-iptables.sh`: Biên dịch `xdp_filter.c` không lỗi, cả `iptables` và `ebpf_xdp` đều chặn được cổng 23 + IP đen và xuất `xdp_vs_iptables.csv`.
   - `09-bench-multinode-failover.sh`: Tạo cụm 3 node `k3d`, tắt cứng 1 worker và xác nhận Pod chuyển sang worker còn sống với HTTP 200 khôi phục trong `multinode_failover.csv`.
3. **Đồng bộ kết quả:** Khi chạy trên WSL2, luôn chép `~/vnf-k8s-platform/benchmarks/results/*` về Windows.
4. **Kiểm thử ICMP flood (`01-verify-sfc.sh`):** Luôn nạp sẵn `xt_limit` trên host và phát đủ > 300 gói trong < 0.5s (`ping -f` hoặc nhiều luồng song song) để vượt chắc chắn ngưỡng `burst 100 + 50/s`.
5. **Benchmark đa node `k3d` (`09-bench-multinode-failover.sh`):** Luôn chờ đủ 3 node `Ready` cùng `deploy/coredns` sẵn sàng, gắn nhãn `vnf-role=control`/`worker` tường minh, dùng `timeout 3 wget -qO-` thay cho cờ `-T` của BusyBox và lặp thử baseline HTTP trước khi tắt worker node.
