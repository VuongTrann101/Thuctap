# Bàn giao phiên làm việc (SESSION_HANDOFF.md)

Quy định: Mọi tóm tắt phiên làm việc trước phải viết bằng tiếng Việt, đầy đủ, ngắn gọn và súc tích.

## 1. Trạng thái tổng quan và môi trường

- **Git và GitHub:** Đã kết nối `origin` tới `https://github.com/VuongTrann101/Thuctap.git` (nhánh `master`, đồng bộ với `origin/master`).
- **Cloud CI (GitHub Actions):** Workflow `.github/workflows/vnf-cloud-benchmark.yml` đã chạy xanh toàn bộ 15/15 bước ở lần chạy 48994936932 (commit `2ea1d70`), tự động chạy Benchmarks 01–05, smoke-test kịch bản trình diễn và commit kết quả về nhánh `master`.
- **WSL2 (Ubuntu):** Hiện đang dừng (Stopped), không cần mở khi chạy qua Cloud CI.

## 2. Việc đã hoàn thành

- **Hạ tầng và chuỗi VNF:** Cụm k3s kết hợp Multus CNI (bản 1 node WSL2 và bản 3 node), ResourceQuota/LimitRange, chuỗi dịch vụ mạng gồm traffic-client, vnf-firewall (iptables + tc tbf), vnf-router (VIP 10.10.3.20), vnf-lb (HTTP :8080, TLS 1.3 :8443), vnf-backend và vnf-iperf-server.
- **Giám sát và tự co giãn:** Prometheus (:30090), Grafana (:30300), bộ điều khiển MAPE-K (`resource-manager/controller.py`, :9105) tự co giãn vnf-lb và vnf-backend trong dải 1 đến 4 replica (đã bổ sung `SIGTERM` và `terminationGracePeriodSeconds: 5`).
- **Kết quả thực nghiệm Cloud k3s mới nhất** (chi tiết tại `vnf-k8s-platform/benchmarks/results/SUMMARY.md`):
  - **QoS tc (TBF):** Không giới hạn đạt 12,974.90 Mbps; ngưỡng 50 Mbps đo được 49.28 / 47.81 Mbps; ngưỡng 10 Mbps đo được 9.83 / 9.52 Mbps.
  - **Co giãn MAPE-K:** Đỉnh tải 2,140.87 RPS, tự scale-out từ 1 lên 3 rồi 4 replica, và tự scale-in khi hết tải.
  - **Tự phục hồi MTTR:** vnf-firewall khôi phục sau 5.01 giây, vnf-lb sau 2.88 giây.
  - **Đối sánh MAPE-K vs Kubernetes HPA (`05-bench-mapek-vs-hpa.sh`):** Trong pha đo HPA mặc định, CPU đạt tối đa 48.8% (dưới ngưỡng 60%) ở 177.24 RPS nên HPA giữ nguyên 1 replica và `vnf-backend` giữ nguyên 1 (đã cô lập hoàn toàn MAPE-K). Trong pha MAPE-K, hệ thống scale 1 → 3 → 4 replica và đạt đỉnh 1,978.79 RPS.
  - **Biểu đồ báo cáo:** Đã tái sinh đủ 4 ảnh PNG 220 DPI và 4 file SVG từ dữ liệu mới nhất tại `vnf-k8s-platform/benchmarks/results/charts/`.
- **Kiểu chữ và tài liệu:** Đã cấu hình `.vscode/settings.json`, làm sạch ký hiệu toàn bộ `README.md`, `SESSION_HANDOFF.md`, `SUMMARY.md`, `docs/00`–`03`, hoàn thiện hệ thống `AGENTS.md` 3 tầng và quy tắc ghi ngay mọi lỗi/kinh nghiệm sau khi khắc phục.

## 3. Sự cố đã xử lý

1. **Lỗi firewall host (lần chạy 48990708961):** Docker trên Ubuntu 24.04 đặt `FORWARD DROP` chặn bridge Multus → đã mở rule `FORWARD`/`DOCKER-USER` cho `br-+` và `cni0`.
2. **Lỗi filemode khi rebase (lần chạy 48991633669):** `chmod +x` làm lệch filemode → đã thêm `git config core.filemode false` và `--autostash`.
3. **Lỗi chờ xóa pod (lần chạy 48992494866):** Đã sửa `live-demo.sh` sang đợi xóa xong pod cũ rồi kiểm tra `kubectl rollout status`.
4. **Lỗi Benchmark 05 và cài `python3-matplotlib` trên CI (lần chạy 48994936932):** Đã sửa `SIGTERM`, chờ xóa pod controller, sửa PromQL CPU (`container="haproxy"`), xác nhận Pha HPA sạch tuyệt đối, và tách riêng lệnh cài `python3-matplotlib` khỏi `linux-modules-extra` trong workflow.

## 4. Việc tiếp theo

1. Đóng file Word nếu đang mở, sau đó chèn 4 biểu đồ PNG 220 DPI mới và bảng đối sánh MAPE-K vs HPA vào `Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx`.
2. Chuẩn bị slide và chạy thử `scripts/live-demo.sh` trên WSL2 trước buổi bảo vệ.
