# AGENTS.md — vnf-k8s-platform

Đồ án tốt nghiệp: Nền tảng ảo hóa và quản lý tài nguyên VNF trên Kubernetes (k3s) theo chuẩn ETSI NFV / CNF. Hệ thống chạy cục bộ trên WSL2 Ubuntu 24.04 (khoảng 3.8 GiB RAM), có kịch bản mở rộng cụm 3 node và tự kiểm chứng trên GitHub Actions.

## 1. Bản đồ thư mục dự án

| Thư mục | Vai trò |
| :--- | :--- |
| `infra/` | Cài k3s, Multus CNI, cô lập tài nguyên (ResourceQuota, LimitRange) và cụm đa node. |
| `vnfs/` | Mã nguồn và manifest chuỗi VNF: client, firewall, router, load balancer (TLS 1.3), backend. |
| `monitoring/` | Prometheus thu thập chỉ số và Grafana hiển thị dashboard dựng sẵn. |
| `resource-manager/` | Bộ điều khiển tự co giãn MAPE-K viết bằng Python nhẹ. |
| `benchmarks/` | Kịch bản đo `01`–`05`, sinh biểu đồ `06-generate-charts.py` và kết quả tại `benchmarks/results/`. |
| `scripts/` | Đồng bộ WSL2 (`sync-to-wsl.ps1`), triển khai (`deploy-all-wsl.sh`) và demo bảo vệ (`live-demo.sh`). |
| `docs/` | Tài liệu tiếng Việt giải thích kiến trúc, thành phần và câu hỏi phản biện. |

## 2. Quy định dự án (Definition of Done)

1. **Nguồn chính nằm trên Windows:** Thực hiện mọi chỉnh sửa tại `g:\My Drive\Thuctap\vnf-k8s-platform`, sau đó đồng bộ sang WSL2 bằng `scripts/sync-to-wsl.ps1` (hoặc đẩy lên GitHub để Cloud CI tự chạy).
2. **Đạt kiểm thử mới hoàn tất:** Khi sửa hạ tầng, VNF, giám sát hoặc bộ điều khiển, bắt buộc chạy lại bài đo liên quan trong `benchmarks/` (trên WSL2 hoặc Cloud CI) và lưu kết quả mới về `benchmarks/results/`.
3. **Đồng bộ tài liệu khi đổi hệ thống:** Nếu thay đổi kiến trúc, địa chỉ IP, ngưỡng scale hoặc lệnh chạy, phải cập nhật tương ứng trong `docs/`.

## 3. Lưu ý lỗi thực tế cấp dự án

- **Chạy lệnh WSL2:** Luôn kèm `wsl -d Ubuntu --cd ~ ...` vì WSL2 không truy cập trực tiếp ổ G.
- **Tránh WSL2 tự ngủ:** Giữ một cửa sổ WSL2 mở trong lúc chạy benchmark hoặc demo để k3s không tự khởi động lại.
- **Không ghi đè CNI gốc của k3s:** Chỉ chép plugin CNI còn thiếu trong `/var/lib/rancher/k3s/data/cni` bằng kiểm tra `[ ! -e ... ]` và `cp --remove-destination`.
- **Tiết kiệm RAM và mở bridge:** Cài k3s với `--disable traefik --disable servicelb`; luôn dừng Docker sau khi import image vào k3s và giữ rule `FORWARD ACCEPT` cho các bridge `br-+` và `cni0`.

## 4. Tài liệu con và kỹ năng (chỉ mở khi liên quan)

- Hướng dẫn con: `infra/AGENTS.md`, `vnfs/AGENTS.md`, `monitoring/AGENTS.md`, `resource-manager/AGENTS.md`, `benchmarks/AGENTS.md`, `scripts/AGENTS.md`, `docs/AGENTS.md`.
- Kỹ năng (`.agents/skills/`): `deploy-and-verify`, `error-to-rule`, `study-and-explain`.
