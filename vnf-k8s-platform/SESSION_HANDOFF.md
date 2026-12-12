# Bàn giao phiên làm việc (SESSION_HANDOFF.md)

Quy định: Mọi tóm tắt phiên làm việc trước phải viết bằng tiếng Việt, đầy đủ, ngắn gọn và súc tích.

## 1. Trạng thái tổng quan và môi trường

- **Git và GitHub:** Đã kết nối `origin` tới `https://github.com/VuongTrann101/Thuctap.git` (nhánh `master`, đồng bộ với `origin/master`).
- **Cloud CI (GitHub Actions):** Workflow `.github/workflows/vnf-cloud-benchmark.yml` đã chạy xanh toàn bộ **17/17 bước** ở lần chạy **49004726655** (commit kết quả `a24ed57`), tự sinh CSV mới, 6 biểu đồ PNG 220 DPI, SVG, `SUMMARY.md` và cập nhật trực tiếp báo cáo Word.
- **WSL2 (Ubuntu):** Hiện đang dừng (Stopped).

## 2. Kết quả thực nghiệm mới nhất (Run 49004726655)

- **Kiểm chứng SFC và bảo mật (`01-verify-sfc.sh`):** Đạt đủ 7/7 kiểm tra gồm traceroute 3 chặng, chặn Telnet 23, HTTP 200, TLS 1.3 (Secret `vnf-lb-tls`), chặn IP đen `10.10.1.250`, giới hạn tốc độ ICMP flood `50/sec` và cô lập Management Plane bằng `NetworkPolicy`.
- **QoS `tc (TBF)` (`02-bench-qos-throughput.sh`):**
  - TCP: Không giới hạn đạt 9,940.17 Mbps; ngưỡng 50 Mbps đo 49.15 / 47.81 Mbps; ngưỡng 10 Mbps đo 9.83 / 9.52 Mbps.
  - UDP (luồng 20 Mbps): Ngưỡng 50 Mbps đạt 20.00 Mbps (jitter 0.495 ms, mất gói 0.00%); ngưỡng 10 Mbps jitter 0.804 ms và mất gói 50.81% đúng lý thuyết Token Bucket.
- **Co giãn MAPE-K (`03-bench-autoscale.sh`):** Đỉnh tải 1,471.67 RPS, tự scale-out 1 → 3 → 4 và scale-in về 1 khi hết tải.
- **Tự phục hồi MTTR (`04-bench-self-healing.sh`):** `vnf-firewall` khôi phục sau 5.21 giây, `vnf-lb` sau 3.02 giây.
- **Đối sánh 3 chiều (`05-bench-mapek-vs-hpa.sh`):**
  - Kubernetes HPA (CPU >= 60%): CPU đạt tối đa 51.2% nên giữ nguyên 1 replica, độ trễ vọt lên 3,002.80 ms.
  - Reactive MAPE-K: Mở rộng lên 3 → 4 replica từ giây thứ 10, đỉnh 1,471.80 RPS, độ trễ cao nhất 51.78 ms.
  - Predictive MAPE-K (EWMA + Trend): Mở rộng ngay từ giây thứ 5 (`1 → 2 → 4` replica), đỉnh 1,477.53 RPS, độ trễ cao nhất chỉ 45.38 ms.
- **Tự phòng thủ vòng kín Mini-SOAR (`07-bench-security-mitigation.sh`):** Phát hiện burst quét cổng TCP/23 từ `10.10.1.200` và tự động chặn hoàn toàn sau **1.36 giây**, trong khi khách hợp lệ `10.10.1.100` vẫn nhận HTTP 200.

## 3. Việc tiếp theo

1. Mở [Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx](file:///g:/My%20Drive/Thuctap/Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx) bằng Word, bấm Ctrl+A rồi F9 để cập nhật số trang Mục lục, và điền tên Giảng viên hướng dẫn + tháng/năm trên trang bìa.
2. Chạy thử `scripts/live-demo.sh` trên WSL2 và chụp ảnh Grafana Dashboard (`:30300`) nếu muốn bổ sung ảnh giao diện thực tế vào Chương 3.
3. Chuẩn bị bộ slide bảo vệ dựa trên các bảng số liệu và 6 biểu đồ PNG mới nhất.
