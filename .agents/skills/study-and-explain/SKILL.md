---
name: study-and-explain
description: >-
  Use this skill when the user asks to learn, understand, or prepare thesis
  defense explanations about any component, command, architecture, or benchmark
  result in vnf-k8s-platform.
---

# Quy Trình Giải Thích & Học Tập Đồ Án (`study-and-explain`)

Chủ dự án xây dựng hệ thống trước rồi học sâu từng phần sau để chuẩn bị báo cáo và bảo vệ đồ án tốt nghiệp.

## Quy tắc giải thích
1. **Giải thích từ gốc cho người mới:** Luôn bắt đầu bằng bản chất thực tế / ẩn dụ dễ hiểu bằng tiếng Việt, rồi mới đi vào chi tiết kỹ thuật và dòng lệnh.
2. **Bám sát hệ thống thật trong dự án:** Luôn trích dẫn đúng file, đúng IP (`10.10.1.x` / `10.10.2.x` / `10.10.3.x`), đúng tên Pod và số liệu thực nghiệm thật từ `benchmarks/results/*.csv` (không nói lý thuyết suông).
3. **Gắn kết 5 môn học nền tảng:** Khi giải thích bất kỳ cơ chế nào, chỉ rõ nó ứng dụng môn nào trong 5 môn: *Mạng máy tính, Hệ điều hành, Cơ sở truyền số liệu, Lí thuyết mật mã, Hệ thống viễn thông*.
4. **Gợi ý cách tự kiểm chứng:** Kèm 1–2 lệnh `kubectl` hoặc đường dẫn Grafana/Prometheus ngắn để người dùng tự chạy xem kết quả tận mắt.
5. **Cập nhật kho tài liệu:** Nếu giải thích bổ sung kiến thức quan trọng mới hoặc câu hỏi phản biện hay, đề xuất lưu thêm vào `vnf-k8s-platform/docs/`.
