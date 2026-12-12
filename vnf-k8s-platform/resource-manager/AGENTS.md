# `resource-manager/AGENTS.md` — Hướng Dẫn Con Tầng Điều Phối MAPE-K & Giám Sát

Chỉ đọc file này khi sửa `controller.py`, RBAC, PromQL hoặc cấu hình `monitoring/` (`Prometheus`, `Grafana`).

## Quy tắc kỹ thuật
1. **Giữ gọn bộ nhớ:** `controller.py` chỉ dùng thư viện chuẩn Python 3.11 (không cài thêm pip package nặng). Prometheus giữ `retention=24h` và chỉ lọc `cAdvisor` trong namespace `vnf-system`.
2. **Đúng tên metric HAProxy:** Metric HAProxy 2.9 dùng nhãn `proxy` (không phải `frontend`), luôn lọc `haproxy_frontend_http_requests_total{proxy=~"http_in|https_in"}` để không đếm nhầm request scrape từ `proxy="stats"`.
3. **Chống dao động (Anti-flapping):** Mọi thay đổi thuật toán scale phải duy trì đồng thời 3 lớp bảo vệ: **2 ngưỡng tách biệt** (`SCALE_OUT_RPS` vs `SCALE_IN_RPS`), **đếm chuỗi liên tiếp** (`STREAK`), và **thời gian chờ** (`COOLDOWN_SEC`).
4. **Bảo mật tối thiểu quyền:** RBAC chỉ cấp quyền trên `deployments`, `deployments/scale`, `pods` trong namespace `vnf-system`.
5. **Kiểm chứng bắt buộc:** Sau khi sửa `controller.py`, build lại `vnf-resource-manager:1.0`, rollout restart deployment và chạy lại `benchmarks/03-bench-autoscale.sh`.
