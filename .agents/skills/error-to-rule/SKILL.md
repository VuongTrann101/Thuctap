---
name: error-to-rule
description: >-
  Use this skill when the user points out a repeated mistake or asks to turn a
  recurring error into a concise rule in AGENTS.md so future sessions do not
  repeat it.
---

# Quy Trình Biến Lỗi Lặp Lại Thành Quy Tắc (`error-to-rule`)

Tuân thủ nguyên tắc Context Engineering: **bắt đầu gọn, không viết quy tắc phòng xa — chỉ thêm quy tắc từ lỗi có thật lặp lại từ lần thứ 2 trở đi**.

## Quy trình 3 bước

1. **Bước 1 — Xác định chính xác lỗi lặp lại:**
   - Ghi nhận rõ triệu chứng, câu lệnh/file gây ra lỗi, và vì sao lỗi này đã xảy ra hơn 1 lần.
2. **Bước 2 — Chẩn đoán nguyên nhân gốc (Root Cause):**
   - Kiểm tra file cấu hình, log hoặc lịch sử thực thi để xác định nguyên nhân kỹ thuật thật sự (tránh đoán mò).
   - Phân loại phạm vi ảnh hưởng:
     - Ảnh hưởng toàn dự án → thêm vào `vnf-k8s-platform/AGENTS.md` (Mục 3).
     - Chỉ ảnh hưởng một công đoạn cụ thể → thêm vào hướng dẫn con tương ứng (`infra/AGENTS.md`, `vnfs/AGENTS.md`, `resource-manager/AGENTS.md`, hoặc `benchmarks/AGENTS.md`) để tránh làm phình file gốc.
3. **Bước 3 — Chưng cất 1 quy tắc ngắn (1–2 dòng) & kiểm tra độ gọn:**
   - Viết đúng **1 gạch đầu dòng hành động cụ thể** (cấm làm gì / bắt buộc làm gì thay thế).
   - Kiểm tra không trùng lặp với quy tắc đã có; nếu file gốc vượt quá ~350 chữ, chuyển chi tiết chuyên sâu xuống hướng dẫn con.
   - Đồng bộ lại sang WSL2 bằng `scripts/sync-to-wsl.ps1`.
