# `benchmarks/AGENTS.md` — Hướng Dẫn Con Tầng Kiểm Chứng & Thực Nghiệm

Chỉ đọc file này khi chạy, sửa hoặc bổ sung kịch bản đo đạc trong `benchmarks/`.

## Quy tắc kiểm chứng (Definition of Done)
1. **Chuẩn bị phiên WSL2:** Trước khi chạy benchmark, đảm bảo toàn bộ Pod trong `vnf-system` và `monitoring` ở trạng thái `1/1 Running` (không còn Pod `Unknown`/`Completed` từ lần WSL2 ngủ trước đó).
2. **Tiêu chuẩn Pass cho 4 bài đo:**
   - `01-verify-sfc.sh`: `traceroute` đúng 3 chặng `10.10.1.10 → 10.10.2.20 → 10.10.3.100`, cổng 23 bị chặn (`dropped_total` tăng), HTTP 200 và TLS 1.3 thành công.
   - `02-bench-qos-throughput.sh`: `50 Mbps` đo thực tế ~45–50 Mbps, `10 Mbps` ~9–10 Mbps, và **phải gỡ `tc qdisc`** trả lại không giới hạn sau khi đo xong.
   - `03-bench-autoscale.sh`: Có scale-out (`>1` replica) khi bắn tải và tự động scale-in về `1` khi ngắt tải.
   - `04-bench-self-healing.sh`: Cả `vnf-firewall` và `vnf-lb` đều ghi nhận `RECOVERED` với HTTP 200 khôi phục.
3. **Lưu số liệu về Windows:** Sau khi chạy xong trên WSL2, luôn chép `~/vnf-k8s-platform/benchmarks/results/*.csv` về `G:\My Drive\Thực tập\Thuctap\vnf-k8s-platform\benchmarks\results\`.
