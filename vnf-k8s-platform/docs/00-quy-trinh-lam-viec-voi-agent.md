# 00. Quy trình và quy tắc làm việc thống nhất với AI Agent

Tài liệu này mô tả cách tổ chức ngữ cảnh làm việc gọn nhẹ, quy trình triển khai, kiểm chứng và cách biến lỗi lặp lại thành quy tắc cho đồ án `vnf-k8s-platform`.

---

## 1. Cấu trúc phân tầng ngữ cảnh (Progressive Disclosure)

Thay vì nhồi mọi thông tin vào một file lớn gây loãng ngữ cảnh đầu phiên, dự án chia tri thức làm 3 tầng:

```mermaid
flowchart TD
    ROOT["Tầng 1 (Đọc đầu phiên):<br/>Thuctap/AGENTS.md, vnf-k8s-platform/AGENTS.md, SESSION_HANDOFF.md"]
    SUB["Tầng 2 (Hướng dẫn con theo thư mục):<br/>infra/AGENTS.md | vnfs/AGENTS.md |<br/>resource-manager/AGENTS.md | benchmarks/AGENTS.md"]
    SKILLS["Tầng 3 (Skills mở khi cần):<br/>.agents/skills/deploy-and-verify<br/>.agents/skills/error-to-rule<br/>.agents/skills/study-and-explain"]

    ROOT --> SUB
    ROOT --> SKILLS
```

---

## 2. Bản đồ 2 giai đoạn pipeline

| Giai đoạn | Chuỗi thư mục theo luồng xử lý | Vai trò chính |
| :--- | :--- | :--- |
| Giai đoạn 1: Hạ tầng và chuỗi VNF | `infra/wsl-single-node` (hoặc `multi-node-cluster`), `infra/multus`, `infra/governance`, `vnfs/` | Dựng cụm k3s, tách Management Plane và Data Plane, cô lập tài nguyên và nối chuỗi dịch vụ mạng SFC. |
| Giai đoạn 2: Giám sát, điều phối và kiểm chứng | `monitoring/`, `resource-manager/`, `benchmarks/`, `docs/` | Thu thập chỉ số thời gian thực, tự động co giãn tài nguyên, đo đạc thực nghiệm và lưu tài liệu báo cáo. |

---

## 3. Quy trình làm việc chuẩn cho mọi thay đổi

1. **Sửa đúng nơi:** Thực hiện mọi chỉnh sửa trên thư mục Windows `g:\My Drive\Thuctap\vnf-k8s-platform\`.
2. **Đồng bộ và triển khai:** Chạy `scripts/sync-to-wsl.ps1`, sau đó build và apply trên WSL2 theo skill `deploy-and-verify`.
3. **Pass kiểm thử mới hoàn tất:** Bắt buộc chạy lại các kịch bản kiểm thử liên quan trong `benchmarks/`, kiểm tra đạt hết và lưu kết quả về `benchmarks/results/`.
4. **Cập nhật tài liệu:** Nếu thay đổi kiến trúc, địa chỉ IP, ngưỡng co giãn hoặc lệnh chạy, cập nhật tương ứng trong `docs/`.
5. **Bàn giao phiên làm việc:** Đầu phiên đọc `AGENTS.md` và `vnf-k8s-platform/SESSION_HANDOFF.md`; cuối phiên cập nhật lại `SESSION_HANDOFF.md` bằng tiếng Việt đầy đủ, ngắn gọn, súc tích rồi commit và push lên GitHub.

### Workflow làm việc theo kế hoạch và tự chạy khi tắt máy

```mermaid
flowchart LR
    A["Đầu phiên: Đọc AGENTS.md và SESSION_HANDOFF.md"] --> B["Lập kế hoạch và sửa mã nguồn trên Windows"]
    B --> C{"Kiểm chứng"}
    C -->|Tại máy| D["sync-to-wsl.ps1 -> k3s WSL2 -> benchmarks"]
    C -->|Tắt máy / Cloud| E["git push origin master -> GitHub Actions CI"]
    D --> F["Cập nhật SESSION_HANDOFF.md (Tiếng Việt) -> git push"]
    E --> F
```

---

## 4. Biến lỗi và kinh nghiệm thành quy tắc (Error-to-Rule)

- **Ghi nhận ngay sau khi xử lý:** Mỗi khi gặp lỗi thực tế hoặc rút ra kinh nghiệm mới, sau khi khắc phục xong cần ghi ngay thành 1 quy tắc ngắn (1–2 dòng hành động cụ thể) vào đúng tầng `AGENTS.md` (gốc, dự án hoặc thư mục con) để tích lũy kiến thức cho các phiên sau.
- **Mẫu lệnh nhanh khi muốn nhắc Agent ghi nhận (hoặc gõ `/learn`):**

> Hãy rút kinh nghiệm từ lỗi/vấn đề vừa xử lý, kiểm tra nguyên nhân gốc và ghi ngay 1 quy tắc ngắn (1–2 dòng) vào đúng tầng AGENTS.md để lần sau không lặp lại.

---

## 5. Gợi ý câu lệnh nhanh khi học hoặc mở rộng đồ án

- **Học hiểu từng phần:** Hãy giải thích cách vnf-firewall và vnf-router chuyển tiếp gói tin, liên hệ với môn Mạng máy tính và Hệ điều hành.
- **Thêm tính năng mới:** Mình muốn bổ sung thêm [tính năng X], hãy kiểm tra hướng dẫn con liên quan, triển khai và chạy kiểm chứng theo quy trình `deploy-and-verify`.
- **Chạy kiểm thử trên Cloud khi tắt máy:** Chạy `git push origin master` hoặc bấm **Run workflow** trong tab Actions trên GitHub; máy chủ Ubuntu 24.04 của GitHub sẽ tự dựng cụm, chạy đủ bộ kiểm thử và commit kết quả mới về repository.
