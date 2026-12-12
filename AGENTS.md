# AGENTS.md — Workspace Root

Dự án chính trong workspace này nằm tại `vnf-k8s-platform/` (Nền tảng ảo hóa và quản lý tài nguyên VNF trên Kubernetes k3s).

- **Đầu và cuối phiên:** Luôn đọc `vnf-k8s-platform/AGENTS.md` và `vnf-k8s-platform/SESSION_HANDOFF.md` trước khi làm; cuối phiên cập nhật `SESSION_HANDOFF.md` bằng tiếng Việt đầy đủ, ngắn gọn, súc tích.
- **Quy tắc trình bày:** Viết tiếng Việt tự nhiên, hạn chế ký hiệu rườm rà trong nội dung tài liệu.
- **Quy tắc Git commit:** Tách commit theo từng file (hoặc nhóm nhỏ độc lập); thông điệp commit ngắn gọn, dễ hiểu.
- **Chọn đúng chỗ ghi quy tắc mới (mỗi quy tắc 1–2 dòng hành động cụ thể):**
  - Quy tắc chung cả workspace `Thuctap/` → ghi vào `AGENTS.md` gốc này.
  - Quy tắc chung riêng dự án → ghi vào `vnf-k8s-platform/AGENTS.md`.
  - Quy tắc riêng từng phần → ghi vào `<thư_mục>/AGENTS.md` tương ứng.
- **Lỗi và kinh nghiệm:** Mỗi khi gặp lỗi hoặc rút ra kinh nghiệm mới, sau khi khắc phục phải ghi ngay thành 1 quy tắc ngắn (1–2 dòng) vào đúng tầng `AGENTS.md` tương ứng để tích lũy kiến thức và tránh lặp lại.
- **Progressive Disclosure:** Chỉ đọc hướng dẫn con và skill trong `.agents/skills/` khi tác vụ liên quan trực tiếp; bỏ qua file nháp `test.txt` ở thư mục gốc.
