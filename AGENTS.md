# AGENTS.md — Workspace Root

Dự án chính trong workspace này nằm tại `vnf-k8s-platform/` (<span style="color:#3b82f6">Nền tảng ảo hóa và quản lý tài nguyên VNF trên Kubernetes k3s</span>).

- <span style="color:#3b82f6">Đầu và cuối phiên:</span> Luôn đọc `vnf-k8s-platform/AGENTS.md` và `vnf-k8s-platform/PROCESS.md` trước khi làm; cuối phiên cập nhật `PROCESS.md` (tiến trình tổng thể và trạng thái mới nhất của dự án) bằng tiếng Việt đầy đủ, ngắn gọn, súc tích.
- <span style="color:#3b82f6">Quy tắc trình bày & Highlight:</span> Mọi file ghi chú về quy tắc, tiến trình và thông tin đồ án viết bằng <span style="color:#3b82f6">Markdown chuẩn</span>, tiếng Việt tự nhiên, bỏ kiểu in đậm bằng dấu sao và highlight các <span style="color:#3b82f6">từ khóa quan trọng, ý lớn, ý chính</span> bằng màu xanh dương (`<span style="color:#3b82f6">...</span>`), dùng `` `code` `` cho lệnh/đường dẫn/IP/tên thành phần.
- <span style="color:#3b82f6">Quy tắc Git commit:</span> Tách commit theo từng file (hoặc nhóm nhỏ độc lập); thông điệp commit ngắn gọn, dễ hiểu.
- <span style="color:#3b82f6">Chọn đúng chỗ ghi quy tắc mới (mỗi quy tắc 1–2 dòng hành động cụ thể):</span>
  - Quy tắc chung cả workspace `Thuctap/` -> ghi vào `AGENTS.md` gốc này.
  - Quy tắc chung riêng dự án -> ghi vào `vnf-k8s-platform/AGENTS.md`.
  - Quy tắc riêng từng phần -> ghi vào `<thư_mục>/AGENTS.md` tương ứng.
- <span style="color:#3b82f6">Lỗi và kinh nghiệm:</span> Mỗi khi gặp lỗi hoặc rút ra kinh nghiệm mới, sau khi khắc phục phải ghi ngay thành 1 quy tắc ngắn (1–2 dòng) vào đúng tầng `AGENTS.md` tương ứng để tích lũy kiến thức và tránh lặp lại.
- <span style="color:#3b82f6">Progressive Disclosure:</span> Chỉ đọc hướng dẫn con và skill trong `.agents/skills/` khi tác vụ liên quan trực tiếp; bỏ qua file nháp `test.txt` ở thư mục gốc.
