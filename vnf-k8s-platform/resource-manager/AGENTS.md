# resource-manager/AGENTS.md — Hướng dẫn bộ điều phối MAPE-K

Chỉ đọc file này khi sửa `controller.py`, RBAC hoặc manifest trong `resource-manager/`.

## Quy tắc kỹ thuật
1. <span style="color:#3b82f6">Giữ gọn bộ nhớ:</span> `controller.py` chỉ dùng thư viện chuẩn Python 3 (không cài thêm gói ngoài nặng), kể cả cho Leader Election (`Lease`) và dự báo `Holt-Winters + CUSUM`.
2. <span style="color:#3b82f6">Đúng tên metric HAProxy:</span> Metric HAProxy 2.9 dùng nhãn `proxy` (không phải `frontend`), luôn lọc `haproxy_frontend_http_requests_total{proxy=~"http_in|https_in"}` để tránh đếm nhầm request từ `proxy="stats"`.
3. <span style="color:#3b82f6">Chống dao động, tách tỷ lệ và tắt dự báo ảo khi nghỉ:</span> Duy trì anti-flapping (`STREAK`, `COOLDOWN_SEC`), tách riêng `LB_TARGET_RPS_PER_POD=400` (`MAX_LB_REPLICAS=3`) với `BACKEND_TARGET_RPS_PER_POD=200` (`MAX_BACKEND_REPLICAS=4`), và đưa dự báo `seasonal-hybrid` về `0` khi tải thực tế đang nghỉ (`rps < 1.0`) để thành phần chu kỳ cũ trong `ConfigMap` không gây scale-out nhầm giữa các bài đo.
4. <span style="color:#3b82f6">HA Active-Standby và dừng Pod gọn:</span> Chạy 2 bản sao với Lease `vnf-resource-manager-leader` và đồng bộ `ConfigMap vnf-rm-state`; cả Standby lẫn Leader đều cập nhật metric quan sát trên `:9105/metrics`, và xử lý `SIGTERM` nhả Lease ngay để chuyển đổi dự phòng nhanh.
5. <span style="color:#3b82f6">Bảo mật và kiểm chứng:</span> RBAC chỉ cấp quyền tối thiểu trong `vnf-system`; sau khi sửa `controller.py`, kiểm tra `--self-test-forecast` và chạy lại `03`, `05`, `10`.
