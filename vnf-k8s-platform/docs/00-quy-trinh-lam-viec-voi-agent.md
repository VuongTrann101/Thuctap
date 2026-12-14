# 00. Quy trình và quy tắc làm việc thống nhất với AI Agent

Tài liệu này mô tả cách tổ chức ngữ cảnh làm việc gọn nhẹ, quy trình triển khai, kiểm chứng và cách biến lỗi lặp lại thành quy tắc cho đồ án `vnf-k8s-platform`.

---

## 1. Cấu trúc phân tầng ngữ cảnh (<span style="color:#3b82f6">Progressive Disclosure</span>)

Thay vì nhồi mọi thông tin vào một file lớn gây loãng ngữ cảnh đầu phiên, dự án chia tri thức làm <span style="color:#3b82f6">3 tầng</span>:

```mermaid
flowchart TD
    ROOT["Tầng 1 (Đọc đầu phiên):<br/>Thuctap/AGENTS.md, vnf-k8s-platform/AGENTS.md, PROCESS.md"]
    SUB["Tầng 2 (Hướng dẫn con theo thư mục):<br/>infra/AGENTS.md | vnfs/AGENTS.md |<br/>resource-manager/AGENTS.md | benchmarks/AGENTS.md"]
    SKILLS["Tầng 3 (Skills mở khi cần):<br/>.agents/skills/deploy-and-verify<br/>.agents/skills/error-to-rule<br/>.agents/skills/study-and-explain"]

    ROOT --> SUB
    ROOT --> SKILLS
```

---

## 2. Bản đồ 2 giai đoạn pipeline

| Giai đoạn | Chuỗi thư mục theo luồng xử lý | Vai trò chính |
| :--- | :--- | :--- |
| <span style="color:#3b82f6">Giai đoạn 1: Hạ tầng và chuỗi VNF</span> | `infra/wsl-single-node` (hoặc `multi-node-cluster`), `infra/multus`, `infra/governance`, `vnfs/` | Dựng cụm `k3s`, tách <span style="color:#3b82f6">Management Plane</span> và <span style="color:#3b82f6">Data Plane</span>, cô lập tài nguyên và nối chuỗi dịch vụ mạng `SFC`. |
| <span style="color:#3b82f6">Giai đoạn 2: Giám sát, điều phối và kiểm chứng</span> | `monitoring/`, `resource-manager/`, `benchmarks/`, `docs/` | Thu thập chỉ số thời gian thực, tự động co giãn tài nguyên <span style="color:#3b82f6">MAPE-K</span>, đo đạc thực nghiệm và lưu tài liệu báo cáo. |

---

## 3. Quy trình làm việc chuẩn cho mọi thay đổi

1. <span style="color:#3b82f6">Sửa đúng nơi:</span> Thực hiện mọi chỉnh sửa trên thư mục Windows `g:\My Drive\Thuctap\vnf-k8s-platform\`.
2. <span style="color:#3b82f6">Đồng bộ và triển khai:</span> Chạy `scripts/sync-to-wsl.ps1`, sau đó build và apply trên WSL2 theo skill `deploy-and-verify`.
3. <span style="color:#3b82f6">Đạt kiểm thử mới hoàn tất:</span> Bắt buộc chạy lại các kịch bản kiểm thử liên quan trong `benchmarks/`, kiểm tra đạt hết và lưu kết quả về `benchmarks/results/`.
4. <span style="color:#3b82f6">Cập nhật tài liệu:</span> Nếu thay đổi kiến trúc, địa chỉ IP, ngưỡng co giãn hoặc lệnh chạy, cập nhật tương ứng trong `docs/`.
5. <span style="color:#3b82f6">Theo dõi tiến trình dự án (`PROCESS.md`):</span> Đầu phiên đọc `AGENTS.md` và `vnf-k8s-platform/PROCESS.md` để nắm tiến độ toàn đồ án; cuối phiên cập nhật lại `PROCESS.md` bằng tiếng Việt đầy đủ, ngắn gọn, súc tích rồi commit và push lên GitHub.

### Workflow làm việc theo kế hoạch và tự chạy khi tắt máy

```mermaid
flowchart LR
    A["Đầu phiên: Đọc AGENTS.md và PROCESS.md"] --> B["Lập kế hoạch và sửa mã nguồn trên Windows"]
    B --> C{"Kiểm chứng"}
    C -->|Tại máy| D["sync-to-wsl.ps1 -> k3s WSL2 -> benchmarks"]
    C -->|Tắt máy / Cloud| E["git push origin master -> GitHub Actions CI"]
    D --> F["Cập nhật PROCESS.md (Tiếng Việt) -> git push"]
    E --> F
```

---

## 4. Biến lỗi và kinh nghiệm thành quy tắc (<span style="color:#3b82f6">Error-to-Rule</span>)

- <span style="color:#3b82f6">Ghi nhận ngay sau khi xử lý:</span> Mỗi khi gặp lỗi thực tế hoặc rút ra kinh nghiệm mới, sau khi khắc phục xong cần ghi ngay thành 1 quy tắc ngắn (1–2 dòng hành động cụ thể) vào đúng tầng `AGENTS.md` (gốc, dự án hoặc thư mục con) để tích lũy kiến thức cho các phiên sau.
- <span style="color:#3b82f6">Mẫu lệnh nhanh khi muốn nhắc Agent ghi nhận (hoặc gõ `/learn`):</span>

> Hãy rút kinh nghiệm từ lỗi/vấn đề vừa xử lý, kiểm tra nguyên nhân gốc và ghi ngay 1 quy tắc ngắn (1–2 dòng) vào đúng tầng AGENTS.md để lần sau không lặp lại.

---

## 5. Gợi ý câu lệnh nhanh khi học hoặc mở rộng đồ án

- <span style="color:#3b82f6">Học hiểu từng phần:</span> Hãy giải thích cách `vnf-firewall` và `vnf-router` chuyển tiếp gói tin, liên hệ với môn Mạng máy tính và Hệ điều hành.
- <span style="color:#3b82f6">Thêm tính năng mới:</span> Mình muốn bổ sung thêm [tính năng X], hãy kiểm tra hướng dẫn con liên quan, triển khai và chạy kiểm chứng theo quy trình `deploy-and-verify`.
- <span style="color:#3b82f6">Chạy kiểm thử trên Cloud khi tắt máy:</span> Chạy `git push origin master` hoặc bấm `Run workflow` trong tab Actions trên GitHub; máy chủ Ubuntu 24.04 của GitHub sẽ tự dựng cụm, chạy đủ bộ kiểm thử 3 job và commit kết quả mới về repository.
