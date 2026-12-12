# monitoring/AGENTS.md — Hướng dẫn tầng giám sát

Chỉ đọc file này khi chỉnh sửa Prometheus hoặc Grafana trong `monitoring/`.

## Quy tắc bắt buộc
1. **Lưu trữ bền vững và tiết kiệm RAM:** Giữ `scrape_interval: 5s`, `retention=24h`, lưu trên `prometheus-data-pvc` (`local-path`, có `initContainer` `chown 65534:65534`), và chỉ lọc cAdvisor trong namespace `vnf-system`.
2. **Tự động phát hiện Pod và cảnh báo:** Mọi Pod VNF muốn scrape phải gắn annotation `prometheus.io/scrape: "true"`; giữ đủ 4 rule cảnh báo trong `alerts.yml`.
3. **Giữ cổng và Viewer Grafana:** Không đổi NodePort `:30090` / `:30300`; giữ `GF_AUTH_ANONYMOUS_ENABLED=true` với quyền `Viewer` chỉ đọc để hỗ trợ chụp ảnh dashboard tự động.
4. **Kiểm chứng sau khi sửa:** Đảm bảo các Pod trong namespace `monitoring` đạt trạng thái `1/1 Running` và Prometheus lấy được dữ liệu từ job `vnf-pods`.
