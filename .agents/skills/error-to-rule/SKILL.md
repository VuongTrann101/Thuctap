---
name: error-to-rule
description: >-
  Use this skill whenever an error is resolved or a practical lesson is learned
  to immediately record a concise rule in the appropriate AGENTS.md tier so
  future sessions retain the knowledge and do not repeat the mistake.
---

# Quy trình biến lỗi và kinh nghiệm thành quy tắc (error-to-rule)

Mỗi khi gặp lỗi thực tế hoặc rút ra kinh nghiệm làm việc mới, sau khi khắc phục xong phải ghi ngay thành 1 quy tắc ngắn (1–2 dòng hành động cụ thể) vào đúng tầng `AGENTS.md` tương ứng để tích lũy kiến thức lâu dài.

## Quy trình 3 bước

1. **Xác định lỗi hoặc kinh nghiệm:** Ghi nhận rõ triệu chứng, câu lệnh hoặc file liên quan và bài học rút ra.
2. **Chẩn đoán nguyên nhân gốc và chọn đúng tầng:**
   - Ảnh hưởng toàn bộ workspace `Thuctap/` → ghi vào `AGENTS.md` gốc.
   - Ảnh hưởng chung riêng dự án → ghi vào `vnf-k8s-platform/AGENTS.md`.
   - Ảnh hưởng riêng từng phần → ghi vào `<thư_mục>/AGENTS.md` tương ứng (`infra/`, `vnfs/`, `monitoring/`, `resource-manager/`, `benchmarks/`, `scripts/`, `docs/`).
3. **Chưng cất 1 quy tắc ngắn (1–2 dòng):**
   - Viết đúng 1 gạch đầu dòng hành động cụ thể (cần làm gì hoặc tránh làm gì), không trùng với quy tắc đã có.
   - Đồng bộ sang WSL2 bằng `scripts/sync-to-wsl.ps1` nếu liên quan kịch bản chạy tại máy, rồi commit gọn file đã cập nhật.
