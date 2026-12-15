# AGENTS.md — vnf-k8s-platform

Đồ án tốt nghiệp: <span style="color:#3b82f6">Nền tảng ảo hóa và quản lý tài nguyên VNF trên Kubernetes (k3s)</span> theo chuẩn <span style="color:#3b82f6">ETSI NFV / CNF</span>. Hệ thống chạy cục bộ trên `WSL2 Ubuntu 24.04` (tối ưu tới 6 GiB RAM), có kịch bản cụm 3 node `k3d`, đóng gói <span style="color:#3b82f6">Helm Chart v2.0</span> và tự động kiểm chứng 3 job trên <span style="color:#3b82f6">GitHub Actions</span>.

## 1. Bản đồ thư mục dự án

| Thư mục | Vai trò chính |
| :--- | :--- |
| `infra/` | Cài `k3s`, `Multus CNI` (kèm `tuning` plugin), cô lập tài nguyên (`ResourceQuota`, `LimitRange`, `NetworkPolicy`) và cụm đa node. |
| `vnfs/` | Mã nguồn và manifest chuỗi VNF: `traffic-client`, `vnf-firewall` (`xdp_filter.c`, SOAR TTL + `ConfigMap`), `vnf-router`, `vnf-lb` (TLS 1.3 + L7 Stick-Tables), `vnf-backend` (mTLS `:8443`). |
| `monitoring/` | `Prometheus` (PVC + 5 luật `alerts.yml`), `Alertmanager` (`:30093`) và `Grafana` (`:30300`) kèm dashboard dựng sẵn. |
| `resource-manager/` | Bộ điều khiển vòng kín <span style="color:#3b82f6">HA MAPE-K</span> (`2 replicas` Lease Leader Election + `ConfigMap vnf-rm-state`, hỗ trợ `reactive`, `predictive` và `seasonal-hybrid` `Holt-Winters + CUSUM`). |
| `charts/` | Gói quản trị vòng đời chuẩn <span style="color:#3b82f6">Helm Chart</span> (`charts/vnf-k8s-platform/`) kiểm định bằng `helm lint` & `helm template`. |
| `benchmarks/` | Bộ kịch bản đo `01`–`05`, `07`–`10`, sinh 9 biểu đồ `06-generate-charts.py` và kết quả tại `benchmarks/results/`. |
| `scripts/` | Đồng bộ WSL2 (`sync-to-wsl.ps1`), triển khai kèm CA nội bộ mTLS (`deploy-all-wsl.sh`), cập nhật Word (`update-thesis-report.py`) và demo bảo vệ (`live-demo.sh`). |
| `docs/` | Tài liệu tiếng Việt giải thích quy trình Agent, kiến trúc, thành phần và câu hỏi phản biện. |

## 2. Quy định dự án (Definition of Done)

1. <span style="color:#3b82f6">Nguồn chính nằm trên Windows:</span> Thực hiện mọi chỉnh sửa tại `g:\My Drive\Thuctap\vnf-k8s-platform`, sau đó đồng bộ sang WSL2 bằng `scripts/sync-to-wsl.ps1` (hoặc đẩy lên GitHub để <span style="color:#3b82f6">Cloud CI</span> tự chạy).
2. <span style="color:#3b82f6">Đạt kiểm thử mới hoàn tất:</span> Khi sửa hạ tầng, VNF, giám sát hoặc bộ điều khiển, bắt buộc chạy lại bài đo liên quan trong `benchmarks/` (trên WSL2 hoặc Cloud CI) và lưu kết quả mới về `benchmarks/results/`.
3. <span style="color:#3b82f6">Đồng bộ tài liệu khi đổi hệ thống:</span> Nếu thay đổi kiến trúc, địa chỉ IP, ngưỡng scale hoặc lệnh chạy, phải cập nhật tương ứng trong `docs/` và `PROCESS.md`.

## 3. Lưu ý lỗi thực tế cấp dự án

- <span style="color:#3b82f6">Chạy lệnh WSL2:</span> Luôn kèm `wsl -d Ubuntu --cd ~ ...` vì WSL2 không truy cập trực tiếp ổ G.
- <span style="color:#3b82f6">Tránh WSL2 tự ngủ:</span> Giữ một cửa sổ WSL2 mở trong lúc chạy benchmark hoặc demo để `k3s` không tự khởi động lại.
- <span style="color:#3b82f6">Không ghi đè CNI gốc của k3s:</span> Chỉ chép plugin CNI còn thiếu trong `/var/lib/rancher/k3s/data/cni` bằng kiểm tra `[ ! -e ... ]` và `cp --remove-destination`.
- <span style="color:#3b82f6">Tiết kiệm RAM và mở bridge:</span> Cài `k3s` với `--disable traefik --disable servicelb`; luôn dừng Docker sau khi import image vào `k3s` và giữ rule `FORWARD ACCEPT` cho các bridge `br-+` và `cni0`.

## 4. Tài liệu con và kỹ năng (chỉ mở khi liên quan)

- <span style="color:#3b82f6">Hướng dẫn con:</span> `infra/AGENTS.md`, `vnfs/AGENTS.md`, `monitoring/AGENTS.md`, `resource-manager/AGENTS.md`, `benchmarks/AGENTS.md`, `scripts/AGENTS.md`, `docs/AGENTS.md`.
- <span style="color:#3b82f6">Kỹ năng (`.agents/skills/`):</span> `deploy-and-verify`, `error-to-rule`, `study-and-explain`.
