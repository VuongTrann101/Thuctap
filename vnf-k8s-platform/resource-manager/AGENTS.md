# resource-manager/AGENTS.md — Hướng dẫn bộ điều phối MAPE-K

Chỉ đọc file này khi sửa `controller.py`, RBAC hoặc manifest trong `resource-manager/`.

## Quy tắc kỹ thuật
1. **Giữ gọn bộ nhớ:** `controller.py` chỉ dùng thư viện chuẩn Python 3 (không cài thêm gói ngoài nặng).
2. **Đúng tên metric HAProxy:** Metric HAProxy 2.9 dùng nhãn `proxy` (không phải `frontend`), luôn lọc `haproxy_frontend_http_requests_total{proxy=~"http_in|https_in"}` để tránh đếm nhầm request từ `proxy="stats"`.
3. **Chống dao động (Anti-flapping):** Duy trì đồng thời 3 lớp bảo vệ gồm 2 ngưỡng tách biệt (`SCALE_OUT_RPS`, `SCALE_IN_RPS`), đếm chuỗi liên tiếp (`STREAK`) và thời gian chờ (`COOLDOWN_SEC`).
4. **Dừng Pod gọn dưới 1 giây:** Luôn xử lý `SIGTERM`/`SIGINT` trong `controller.py` và giữ `terminationGracePeriodSeconds: 5` để không can thiệp nhầm khi đối sánh với Kubernetes HPA.
5. **Bảo mật và kiểm chứng:** RBAC chỉ cấp quyền tối thiểu trong namespace `vnf-system`; sau khi sửa `controller.py`, build lại image, rollout restart và chạy lại `03-bench-autoscale.sh` cùng `05-bench-mapek-vs-hpa.sh`.
