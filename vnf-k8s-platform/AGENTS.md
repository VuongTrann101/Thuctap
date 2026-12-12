# AGENTS.md — `vnf-k8s-platform`

## 1. Tổng quan & Bản đồ Pipeline (Mỗi thư mục = 1 công đoạn)
Dự án đồ án tốt nghiệp **Nền tảng ảo hóa & quản lý tài nguyên VNF trên Kubernetes (`k3s`)** theo chuẩn ETSI NFV / CNF, chạy trên **WSL2 Ubuntu 24.04 (~3.8 GiB RAM)** và có kịch bản mở rộng cụm 3 node.

- **Giai đoạn 1 — Hạ tầng & Chuỗi VNF:** `infra/` (`wsl-single-node` → `multus` → `governance`) → `vnfs/` (`traffic-client` → `vnf-firewall` → `vnf-router` → `vnf-lb` → `vnf-backend`, `vnf-iperf-server`).
- **Giai đoạn 2 — Giám sát, Điều phối & Kiểm chứng:** `monitoring/` (Prometheus + Grafana) → `resource-manager/` (MAPE-K autoscaler) → `benchmarks/` (`01`–`04`, xuất CSV) → `docs/` (tài liệu tiếng Việt).

## 2. Quy định nội bộ (Definition of Done)
1. **Nguồn chân lý là Windows (`G:\My Drive\...\vnf-k8s-platform`):** Mọi chỉnh sửa thực hiện trên Windows, sau đó chạy `scripts/sync-to-wsl.ps1` để đồng bộ sang `/home/tranvuong101/vnf-k8s-platform` (tự chuyển LF và `chmod +x`).
2. **Pass kiểm thử mới là xong:** Sau khi sửa `infra/`, `vnfs/`, `monitoring/` hoặc `resource-manager/`, bắt buộc chạy lại kịch bản liên quan trong `benchmarks/01`–`04`, pass toàn bộ và chép CSV mới nhất về `benchmarks/results/`.
3. **Đồng bộ tài liệu học:** Nếu thay đổi kiến trúc, IP, ngưỡng scale hoặc lệnh chạy, phải cập nhật tương ứng trong `docs/`.
4. **Bàn giao phiên làm việc (`SESSION_HANDOFF.md`):** Cuối mỗi phiên (hoặc sau mỗi mốc công việc), bắt buộc cập nhật `vnf-k8s-platform/SESSION_HANDOFF.md` bằng **tiếng Việt**, **đầy đủ – ngắn gọn – súc tích** (việc đã xong + commit/kết quả, lỗi/tồn đọng, bước tiếp theo, trạng thái Git/CI/WSL2). Đầu phiên mới phải đọc ngay file này.

## 3. Quy tắc rút từ lỗi thực tế (Chỉ thêm khi lỗi thật sự lặp lại)
- **Đường dẫn WSL2:** WSL2 không truy cập trực tiếp ổ `G:`, luôn chạy lệnh với `wsl -d Ubuntu --cd ~ ...`.
- **WSL2 tự ngủ:** Giữ một phiên `wsl -d Ubuntu` mở khi chạy benchmark/demo để tránh `k3s` khởi động lại giữa chừng.
- **Bảo vệ CNI gốc của `k3s`:** Tuyệt đối không dùng `cp -f` ghi đè các symlink CNI có sẵn trong `/var/lib/rancher/k3s/data/cni` (dùng `[ ! -e ... ]` + `cp --remove-destination`).
- **Giới hạn RAM 3.8 GiB:** Cài `k3s` với `--disable traefik --disable servicelb`; luôn dừng `docker.service` sau khi build và import image vào `k3s ctr`.

## 4. Hướng dẫn con & Skills (Chỉ đọc khi đụng tới đúng phần)
- Hướng dẫn con: `infra/AGENTS.md`, `vnfs/AGENTS.md`, `resource-manager/AGENTS.md`, `benchmarks/AGENTS.md`.
- Skills (`.agents/skills/`): `deploy-and-verify`, `error-to-rule`, `study-and-explain`.
