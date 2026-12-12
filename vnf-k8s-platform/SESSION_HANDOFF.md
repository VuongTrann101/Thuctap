# Bàn Giao Phiên Làm Việc (`SESSION_HANDOFF.md`)

> Quy định: Mọi tóm tắt phiên làm việc trước phải viết bằng **tiếng Việt**, **đầy đủ – ngắn gọn – súc tích**.

## 1. Trạng thái tổng quan & Môi trường
- **Git & GitHub:** Đã kết nối `origin` → `https://github.com/VuongTrann101/Thuctap.git` (nhánh `master`, đồng bộ với `origin/master`).
- **Cloud CI (GitHub Actions):** Workflow `.github/workflows/vnf-cloud-benchmark.yml` đã **chạy XANH TOÀN BỘ (15/15 bước)** tại run **`48993400204`** (`https://github.com/VuongTrann101/Thuctap/actions/runs/48993400204`), tự động commit CSV mới, `SUMMARY.md` và 4 biểu đồ SVG vào nhánh `master` (commit `04cbaec`). Hoàn toàn sẵn sàng tự chạy trên cloud khi tắt máy.
- **WSL2 (`Ubuntu`):** Đang ở trạng thái `Stopped` (không cần bật khi chạy qua Cloud CI).

## 2. Việc đã hoàn thành
- **Hạ tầng & Chuỗi VNF (`infra/`, `vnfs/`):** `k3s` + `Multus CNI` (1-node WSL2 & 3-node), `ResourceQuota`/`LimitRange`, chuỗi SFC `traffic-client` → `vnf-firewall` (`iptables` + `tc tbf`) → `vnf-router` (VIP `10.10.3.20`) → `vnf-lb` (HTTP `:8080`, TLS 1.3 `:8443`) → `vnf-backend` & `vnf-iperf-server`.
- **Giám sát & Tự co giãn (`monitoring/`, `resource-manager/`):** Prometheus (`:30090`), Grafana (`:30300`), bộ điều khiển MAPE-K (`controller.py`, `:9105`) tự co giãn `vnf-lb` & `vnf-backend` (`1..4` replica).
- **Kết quả thực nghiệm Cloud `k3s` mới nhất (`benchmarks/results/SUMMARY.md` & `charts/*.svg`):**
  - **QoS `tc tbf`:** Baseline `13,153.22 Mbps` → `50mbit` đo `49.15 / 47.81 Mbps` → `10mbit` đo `9.83 / 9.52 Mbps`.
  - **Auto-scaling MAPE-K:** Đỉnh `2,174.97 RPS`, scale-out `1 → 3 → 4`, scale-in `4 → 3 → 2 → 1`.
  - **Self-healing MTTR:** `vnf-firewall` khôi phục `5.56s`, `vnf-lb` khôi phục `2.87s`.
  - **So sánh MAPE-K vs K8s HPA (`05-bench-mapek-vs-hpa.sh`) & Biểu đồ (`06-generate-charts.py`):** Đã xuất `mapek_vs_hpa.csv` và 4 biểu đồ SVG (`01`–`04`).
  - **Kịch bản demo bảo vệ (`scripts/live-demo.sh`):** Đã smoke-test thành công trên cloud (`--check`).
- **Quy định & Tài liệu:** Đã bổ sung quy định bàn giao phiên tiếng Việt bắt buộc vào `AGENTS.md` (gốc & `vnf-k8s-platform/`), cập nhật `docs/00-quy-trinh-lam-viec-voi-agent.md`, báo cáo `Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx`.

## 3. Sự cố đã xử lý triệt để trong phiên
1. **Run `48990708961` (exit `28`):** Docker trên `ubuntu-24.04` đặt `iptables -P FORWARD DROP` chặn bridge Multus → đã vá rule `FORWARD`/`DOCKER-USER` cho `br-+` và `cni0` trong `01-install-k3s.sh`, `build-images.sh`, `deploy-all-wsl.sh`.
2. **Run `48991633669` (exit `128`):** `chmod +x` trên Ubuntu làm bẩn `filemode` khiến `git pull --rebase` lỗi → đã thêm `git config core.filemode false` và `--autostash` trong workflow.
3. **Run `48992494866` (exit `1`):** `kubectl wait --for=condition=Ready pod -l app=vnf-lb` lỗi khi pod đang xóa biến mất → đã sửa `live-demo.sh` chờ xóa pod cũ rồi dùng `kubectl rollout status deployment/vnf-lb` + `curl --retry 3`.

## 4. Kế hoạch việc tiếp theo
1. Chèn 4 biểu đồ (`benchmarks/results/charts/01..04.svg`) và bảng số liệu từ `SUMMARY.md` vào `Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx`.
2. Chuẩn bị slide thuyết trình và chạy thử `scripts/live-demo.sh` trên WSL2 hoặc ôn câu hỏi phản biện theo `docs/03-cau-hoi-bao-ve-do-an.md`.
