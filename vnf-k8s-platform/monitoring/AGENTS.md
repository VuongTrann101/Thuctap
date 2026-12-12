# monitoring/AGENTS.md — Hướng dẫn tầng giám sát

Chỉ đọc file này khi chỉnh sửa Prometheus hoặc Grafana trong `monitoring/`.

## Quy tắc bắt buộc
1. **Tiết kiệm RAM:** Giữ `scrape_interval: 5s`, `retention=24h` và chỉ lọc chỉ số cAdvisor trong namespace `vnf-system`.
2. **Tự động phát hiện Pod:** Mọi Pod VNF muốn Prometheus thu thập chỉ số phải gắn annotation `prometheus.io/scrape: "true"` và `prometheus.io/port`.
3. **Giữ cổng và tài khoản mặc định:** Không đổi NodePort `:30090` (Prometheus), `:30300` (Grafana) hay thông tin provisioning khi chưa cập nhật đồng bộ trong `docs/` và `README.md`.
4. **Kiểm chứng sau khi sửa:** Đảm bảo các Pod trong namespace `monitoring` đạt trạng thái `1/1 Running` và Prometheus lấy được dữ liệu từ job `vnf-pods`.
