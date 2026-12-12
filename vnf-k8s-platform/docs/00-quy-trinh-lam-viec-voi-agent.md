# 00. Quy Trình & Quy Tắc Làm Việc Thống Nhất Với AI Agent

Tài liệu này áp dụng trọn vẹn các nguyên tắc **Quản trị Context & `AGENTS.md`** (bắt đầu gọn, tách hướng dẫn con theo công đoạn, quy định nội bộ rõ ràng, và biến lỗi lặp lại thành quy tắc) vào dự án đồ án tốt nghiệp `vnf-k8s-platform`.

---

## 1. Cấu Trúc Phân Tầng Context (Progressive Disclosure)

Thay vì nhồi nhét tất cả vào một file khổng lồ (gây loãng context đầu phiên), dự án chia tri thức làm **3 tầng**:

```mermaid
flowchart TD
    ROOT["Tầng 1 (Luôn nạp đầu phiên):<br/>Thuctap/AGENTS.md → vnf-k8s-platform/AGENTS.md<br/>(~250-300 chữ: bản đồ pipeline, Definition of Done, lỗi thật)"]
    SUB["Tầng 2 (Hướng dẫn con — chỉ đọc khi sửa đúng thư mục):<br/>infra/AGENTS.md | vnfs/AGENTS.md |<br/>resource-manager/AGENTS.md | benchmarks/AGENTS.md"]
    SKILLS["Tầng 3 (Skills — chỉ nạp mô tả ngắn, mở khi cần):<br/>.agents/skills/deploy-and-verify<br/>.agents/skills/error-to-rule<br/>.agents/skills/study-and-explain"]

    ROOT --> SUB
    ROOT --> SKILLS
```

---

## 2. Bản Đồ 2 Giai Đoạn Pipeline (Mỗi Thư Mục = 1 Công Đoạn)

| Giai đoạn | Chuỗi thư mục theo luồng xử lý | Vai trò |
| :--- | :--- | :--- |
| **Giai đoạn 1: Hạ tầng & Chuỗi VNF** | `infra/wsl-single-node` (hoặc `multi-node-cluster`) → `infra/multus` → `infra/governance` → `vnfs/` (`traffic-client` → `vnf-firewall` → `vnf-router` → `vnf-lb` → `vnf-backend`, `vnf-iperf-server`) | Dựng cụm `k3s`, tách Management/Data Plane, cô lập tài nguyên và nối chuỗi dịch vụ mạng SFC. |
| **Giai đoạn 2: Giám sát, Điều phối & Kiểm chứng** | `monitoring/` (`Prometheus` + `Grafana`) → `resource-manager/` (`MAPE-K`) → `benchmarks/` (`01`–`04`, xuất CSV) → `docs/` | Thu thập chỉ số thời gian thực, tự động co giãn tài nguyên, đo đạc thực nghiệm và lưu tài liệu báo cáo. |

---

## 3. Quy Trình Làm Việc Chuẩn Cho Mọi Thay Đổi Sau Này

1. **Sửa đổi đúng nơi:** Mọi thay đổi thực hiện trên thư mục Windows `G:\My Drive\Thuctap\vnf-k8s-platform\`.
2. **Đồng bộ & triển khai:** Chạy `scripts/sync-to-wsl.ps1` → build/apply trên WSL2 (theo skill `deploy-and-verify`).
3. **Pass kiểm thử mới là xong (Definition of Done):** Bắt buộc chạy lại kịch bản `benchmarks/01`–`04` liên quan, kiểm tra pass hết, chép CSV mới về `benchmarks/results/`.
4. **Cập nhật kiến thức:** Nếu có thay đổi về kiến trúc/IP/ngưỡng/lệnh chạy, cập nhật `docs/` để luôn khớp 100% với hệ thống thật.
5. **Bàn giao phiên làm việc (`SESSION_HANDOFF.md`):** Đầu phiên đọc `AGENTS.md` + `vnf-k8s-platform/SESSION_HANDOFF.md` → Lập kế hoạch → Sửa trên Windows → Triển khai/Kiểm chứng (WSL2 hoặc GitHub Actions Cloud CI) → Cuối phiên cập nhật lại `SESSION_HANDOFF.md` bằng **tiếng Việt**, **đầy đủ – ngắn gọn – súc tích** rồi `git commit` & `git push`.

### Workflow Làm Việc Theo Kế Hoạch & Tự Chạy Khi Tắt Máy

```mermaid
flowchart LR
    A["Đầu phiên: Đọc AGENTS.md + SESSION_HANDOFF.md"] --> B["Lập kế hoạch & Sửa mã nguồn (Windows)"]
    B --> C{"Kiểm chứng"}
    C -->|Tại máy| D["sync-to-wsl.ps1 → k3s WSL2 → benchmarks/01-04"]
    C -->|Tắt máy / Cloud| E["git push origin master → GitHub Actions CI"]
    D --> F["Cập nhật SESSION_HANDOFF.md (Tiếng Việt) → git push"]
    E --> F
```

---

## 4. Quy Trình Biến Lỗi Lặp Lại Thành Quy Tắc (Error-to-Rule)

- **Lỗi xảy ra lần 1:** Sửa bình thường, **chưa cần** thêm ngay quy tắc phòng xa vào `AGENTS.md`.
- **Lỗi lặp lại lần 2 (ở phiên khác):** Dán ngay prompt mẫu bên dưới để Agent tự chẩn đoán và cập nhật 1 dòng quy tắc ngắn (kích hoạt skill `error-to-rule`):

> *"Bạn vừa lặp lại lỗi [mô tả lỗi] giống lần trước. Hãy nhìn lại xem vì sao lại sai, rồi đề xuất một quy tắc ngắn (1–2 dòng) để thêm vào đúng file `AGENTS.md` (gốc hoặc hướng dẫn con) sao cho lần sau không tái diễn lỗi này nữa."*

---

## 5. Prompt Mẫu Nhanh Khi Bạn Muốn Học Hoặc Mở Rộng Đồ Án

- **Học hiểu từng phần:** *"Giải thích cho mình cách `vnf-firewall` và `vnf-router` chuyển tiếp gói tin, liên hệ với môn Mạng máy tính và Hệ điều hành."* (tự kích hoạt skill `study-and-explain`).
- **Thêm tính năng mới:** *"Mình muốn bổ sung thêm [tính năng X], hãy kiểm tra hướng dẫn con liên quan, triển khai và chạy kiểm chứng theo quy trình `deploy-and-verify`."*
- **Lưu quy tắc mới từ lỗi lặp lại:** Dùng prompt mẫu ở Mục 4 (tự kích hoạt skill `error-to-rule`, hoặc dùng lệnh `/learn`).
- **Chạy kiểm thử trên Cloud khi đã tắt máy:** Chỉ cần `git push origin master` (hoặc bấm **Run workflow** trong tab **Actions → VNF-K8s Cloud Deploy & Benchmark** trên GitHub web/điện thoại). Máy chủ Ubuntu 24.04 của GitHub sẽ tự cài `k3s` + `Multus`, chạy đủ 4 bài benchmark và tự commit CSV mới về `benchmarks/results/`.
