# Bàn giao phiên làm việc (SESSION_HANDOFF.md)

Quy định: Mọi tóm tắt phiên làm việc trước phải viết bằng tiếng Việt, đầy đủ, ngắn gọn và súc tích.

## 1. Trạng thái tổng quan và môi trường

- **Git và GitHub:** Đã kết nối `origin` tới `https://github.com/VuongTrann101/Thuctap.git` (nhánh `master`, đồng bộ với `origin/master`).
- **Cloud CI (GitHub Actions):** Workflow `.github/workflows/vnf-cloud-benchmark.yml` đã chạy xanh toàn bộ 15/15 bước ở lần chạy 48993400204, tự động commit CSV mới, `SUMMARY.md` và 4 biểu đồ SVG vào nhánh `master` (commit `04cbaec`). Hệ thống sẵn sàng tự chạy trên cloud ngay cả khi tắt máy.
- **WSL2 (Ubuntu):** Hiện đang dừng (Stopped), không cần mở khi chạy qua Cloud CI.

## 2. Việc đã hoàn thành

- **Hạ tầng và chuỗi VNF:** Cụm k3s kết hợp Multus CNI (bản 1 node WSL2 và bản 3 node), ResourceQuota/LimitRange, chuỗi dịch vụ mạng gồm traffic-client, vnf-firewall (iptables + tc tbf), vnf-router (VIP 10.10.3.20), vnf-lb (HTTP :8080, TLS 1.3 :8443), vnf-backend và vnf-iperf-server.
- **Giám sát và tự co giãn:** Prometheus (:30090), Grafana (:30300), bộ điều khiển MAPE-K (`resource-manager/controller.py`, :9105) tự co giãn vnf-lb và vnf-backend trong dải 1 đến 4 replica.
- **Kết quả thực nghiệm Cloud k3s mới nhất** (chi tiết tại `vnf-k8s-platform/benchmarks/results/SUMMARY.md`):
  - **QoS tc (TBF):** Không giới hạn đạt 13,153.22 Mbps; ngưỡng 50 Mbps đo được 49.15 / 47.81 Mbps; ngưỡng 10 Mbps đo được 9.83 / 9.52 Mbps.
  - **Co giãn MAPE-K:** Đỉnh tải 2,174.97 RPS, tự scale-out từ 1 lên 3 rồi 4 replica, và tự scale-in về 1 khi hết tải.
  - **Tự phục hồi MTTR:** vnf-firewall khôi phục sau 5.56 giây, vnf-lb sau 2.87 giây.
  - **Đối sánh và biểu đồ:** Đã có script `05-bench-mapek-vs-hpa.sh`, `06-generate-charts.py` xuất biểu đồ SVG/PNG, và kịch bản trình diễn `scripts/live-demo.sh`.
- **Quy định và tài liệu:** Đã bổ sung quy định bàn giao phiên tiếng Việt vào `AGENTS.md`, làm gọn ký hiệu toàn bộ `docs/00`–`03`, `README.md`, và cấu hình kiểu chữ dễ nhìn trong `.vscode/settings.json`.

## 3. Sự cố đã xử lý

1. **Lỗi firewall host (lần chạy 48990708961):** Docker trên Ubuntu 24.04 đặt `FORWARD DROP` làm chặn bridge Multus. Đã mở rule `FORWARD` và `DOCKER-USER` cho `br-+` và `cni0` trong `01-install-k3s.sh`, `build-images.sh`, `deploy-all-wsl.sh`.
2. **Lỗi filemode khi rebase (lần chạy 48991633669):** Lệnh `chmod +x` làm thay đổi filemode khiến `git pull --rebase` dừng ở mã lỗi 128. Đã thêm `git config core.filemode false` và `--autostash` vào workflow.
3. **Lỗi chờ xóa pod (lần chạy 48992494866):** `kubectl wait` lỗi khi pod vnf-lb cũ biến mất. Đã sửa `live-demo.sh` sang đợi xóa xong pod cũ rồi kiểm tra `kubectl rollout status`.
4. **Lỗi Benchmark 05 và xuất ảnh PNG:** Đang vá xử lý `SIGTERM` ở `controller.py`, chờ pod Resource Manager dừng hẳn trước Pha HPA, sửa PromQL CPU (`container="haproxy"`), và dùng `/usr/bin/python3` để xuất đủ cả PNG lẫn SVG.

## 4. Việc tiếp theo

1. Xác nhận Cloud CI chạy xanh với bản vá Benchmark 05 và ảnh PNG 220 DPI mới.
2. Chèn 4 biểu đồ PNG mới và bảng đối sánh MAPE-K vs HPA vào `Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx`.
3. Chuẩn bị slide và chạy thử `scripts/live-demo.sh` trên WSL2 trước khi bảo vệ.
