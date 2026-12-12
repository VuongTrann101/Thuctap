# Bàn giao phiên làm việc (SESSION_HANDOFF.md)

Quy định: Mọi tóm tắt phiên làm việc trước phải viết bằng tiếng Việt, đầy đủ, ngắn gọn và súc tích.

## 1. Trạng thái tổng quan và môi trường

- **Git và GitHub:** Đã kết nối `origin` tới `https://github.com/VuongTrann101/Thuctap.git` (nhánh `master`, đồng bộ với `origin/master`).
- **Cloud CI (GitHub Actions):** Workflow `.github/workflows/vnf-cloud-benchmark.yml` đã nâng cấp chạy trọn bộ Benchmarks 01–07 (gồm đối sánh 3 chiều HPA vs Reactive vs Predictive MAPE-K và tự phòng thủ Mini-SOAR), vẽ 6 ảnh PNG 220 DPI + SVG, chạy `scripts/update-thesis-report.py` cập nhật báo cáo Word, và tự commit kết quả về `master` ngay cả khi tắt máy.
- **WSL2 (Ubuntu):** Hiện đang dừng (Stopped), không cần bật khi chạy qua Cloud CI.

## 2. Việc đã hoàn thành trong phiên

- **Mảng A (Bảo mật và cô lập):** Bỏ `privileged: true` khỏi `traffic-client` và `vnf-iperf-server` (chỉ giữ `NET_ADMIN`, `NET_RAW`), tạo `infra/governance/network-policy.yaml`, chuyển chứng chỉ TLS 1.3 sang Kubernetes Secret `vnf-lb-tls` trong `deploy-all-wsl.sh` và `vnf-lb/deployment.yaml`.
- **Mảng B (MAPE-K đa chỉ số):** Bổ sung `SCALE_OUT_BPS=80000000` và `SCALE_IN_BPS=5000000` vào logic `Analyze` của `resource-manager/controller.py` và `deployment.yaml`.
- **Mảng C (Mở rộng kiểm chứng và sơ đồ):** Thêm kiểm thử IP đen `10.10.1.250`, ICMP flood và `NetworkPolicy` vào `01-verify-sfc.sh`; thêm đo UDP Jitter/Loss vào `02-bench-qos-throughput.sh`; thêm đo `latency_ms` vào `05-bench-mapek-vs-hpa.sh`; bổ sung 2 sơ đồ kiến trúc/MAPE-K PNG 220 DPI (`00_architecture_sfc.png`, `00_mapek_loop.png`) trong `06-generate-charts.py`.
- **Mảng D (Báo cáo Word tự động):** Tạo `scripts/update-thesis-report.py` chuẩn hóa văn phong xưng "tôi" (loại bỏ từ ngữ AI và dấu `→`), điền sạch 24 ô chờ, thêm Mục 3.6.5 (MAPE-K vs HPA), chèn đủ 6 hình PNG (Hình 3.1–3.6) và bổ sung Mục 4.2 (Đánh giá các hạn chế và phương án tối ưu) vào `Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx`.
- **Mảng E (Workflow GitHub Actions):** Nối bước cập nhật `.docx` và đóng gói artifact trong `.github/workflows/vnf-cloud-benchmark.yml`, push kích hoạt chạy tự động trên Cloud.

## 3. Việc tiếp theo sau khi Cloud CI chạy xong

1. Chạy `git pull --rebase origin master` để kéo về số liệu CSV mới (`qos_udp_jitter.csv`, `mapek_vs_hpa.csv` có `latency_ms`), 6 ảnh PNG và báo cáo `Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx` bản Cloud CI mới nhất.
2. Mở Word cập nhật lại Mục lục (F9), điền tên Giảng viên hướng dẫn + tháng/năm trang bìa, rồi chuẩn bị slide bảo vệ.
3. Chụp thêm ảnh Grafana Dashboard (`:30300`) khi chạy thử `scripts/live-demo.sh` trên WSL2 nếu muốn bổ sung ảnh giao diện thật vào báo cáo.
