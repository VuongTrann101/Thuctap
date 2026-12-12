# AGENTS.md — Workspace Root

Dự án chính trong workspace này nằm tại thư mục `vnf-k8s-platform/` (**Nền tảng ảo hóa & quản lý tài nguyên VNF trên Kubernetes `k3s`**).

- Luôn đọc `vnf-k8s-platform/AGENTS.md` và `vnf-k8s-platform/SESSION_HANDOFF.md` trước khi thực hiện bất kỳ thay đổi nào.
- Cuối mỗi phiên làm việc, bắt buộc cập nhật `vnf-k8s-platform/SESSION_HANDOFF.md` bằng **tiếng Việt**, đảm bảo thông tin phiên trước **đầy đủ, ngắn gọn, súc tích**.
- **Quy tắc Git commit:** Tách commit theo từng file (hoặc nhóm thay đổi nhỏ độc lập), tránh gom nhiều file vào một commit lớn; nội dung commit phải ngắn gọn, súc tích, dễ hiểu.
- **Cập nhật kinh nghiệm chung:** Khi rút ra kinh nghiệm làm việc hoặc nhận góp ý áp dụng chung cho cả thư mục, chủ động cập nhật ngắn gọn (1–2 dòng) vào file `AGENTS.md` gốc này.
- Chỉ đọc thêm hướng dẫn con (`<thư_mục>/AGENTS.md`) và skill trong `.agents/skills/` khi tác vụ liên quan trực tiếp (Progressive Disclosure — giữ context gọn).
- Bỏ qua file nháp `test.txt` ở thư mục gốc.
