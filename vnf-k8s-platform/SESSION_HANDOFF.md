# Bàn Giao Phiên Làm Việc (`SESSION_HANDOFF.md`)

> Quy định: Mọi tóm tắt phiên làm việc trước phải viết bằng **tiếng Việt**, **đầy đủ – ngắn gọn – súc tích**.

## 1. Trạng thái tổng quan & Môi trường
- **Git & GitHub:** Đã kết nối `origin` → `https://github.com/VuongTrann101/Thuctap.git` (nhánh `master`, đồng bộ với `origin/master`).
- **Cloud CI (GitHub Actions):** Đã bật workflow `.github/workflows/vnf-cloud-benchmark.yml` (`push` và `workflow_dispatch`), tự động cài `k3s` + `Multus CNI`, chạy `benchmarks/01`–`04`, xuất Job Summary/Artifact và tự commit CSV mới về `benchmarks/results/` ngay cả khi tắt máy.
- **WSL2 (`Ubuntu`):** Hiện ở trạng thái `Stopped` (không cần bật khi chạy qua Cloud CI).

## 2. Việc đã hoàn thành
- **Hạ tầng & Chuỗi VNF (`infra/`, `vnfs/`):** Cụm `k3s` + `Multus CNI` (1-node WSL2 & hướng dẫn 3-node), `ResourceQuota`/`LimitRange`, chuỗi SFC `traffic-client` → `vnf-firewall` (`iptables` + `tc tbf`) → `vnf-router` (VIP `10.10.3.20`) → `vnf-lb` (HAProxy HTTP `:8080` + TLS 1.3 `:8443`) → `vnf-backend` & `vnf-iperf-server` (`10.10.3.100`).
- **Giám sát & Tự co giãn (`monitoring/`, `resource-manager/`):** Prometheus (`:30090`), Grafana (`:30300`), bộ điều khiển MAPE-K Python (`controller.py`, `:9105`) tự scale `vnf-lb` & `vnf-backend` trong dải `1..4` replica.
- **Thực nghiệm CSV (`benchmarks/results/`):**
  - `qos_throughput.csv`: không giới hạn `12,650.83 Mbps`; `50mbit` → `49.28 / 47.55 Mbps`; `10mbit` → `9.83 / 9.52 Mbps`.
  - `autoscale_timeseries.csv` & `rm_decisions.csv`: đỉnh `2,779.55 RPS`, scale-out `1 → 3 → 4`, scale-in `4 → 3 → 2 → 1`.
  - `self_healing_mttr.csv`: `vnf-firewall` khôi phục `5.54s`, `vnf-lb` khôi phục `5.78s`.
- **Tài liệu & Quy trình (`docs/`, `AGENTS.md`, `.agents/skills/`):** Đủ bộ `docs/00`–`03`, báo cáo `Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx`, và quy tắc bàn giao phiên tiếng Việt bắt buộc trong `AGENTS.md`.

## 3. Sự cố đã xử lý trong phiên
- **Lỗi Cloud CI lần chạy `48990708961`:** Bước triển khai `k3s` + `Multus` + VNF thành công, nhưng `01-verify-sfc.sh` timeout (exit code `28`) do Docker cài sẵn trên runner `ubuntu-24.04` đặt `iptables -P FORWARD DROP` kết hợp `br_netfilter` làm chặn gói tin qua các bridge Multus (`br-access`, `br-mid`, `br-core`).
- **Cách đã vá:** Bổ sung rule `iptables` / `iptables-legacy` cho phép `-i`/`-o` trên `br-access`, `br-mid`, `br-core` vào `infra/wsl-single-node/01-install-k3s.sh` và `scripts/deploy-all-wsl.sh` (chạy lại ngay sau khi `build-images.sh` bật/tắt Docker), đồng thời bổ sung log kiểm tra mạng vào `.github/workflows/vnf-cloud-benchmark.yml`.

## 4. Kế hoạch việc tiếp theo
1. Kiểm tra kết quả chạy GitHub Actions sau bản vá `iptables FORWARD` và `git pull --rebase` để đồng bộ CSV mới (nếu CI tự commit).
2. Rà soát nội dung và chèn biểu đồ số liệu CSV vào `Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx`.
3. Chuẩn bị slide và ôn tập câu hỏi bảo vệ theo `vnf-k8s-platform/docs/03-cau-hoi-bao-ve-do-an.md`.
