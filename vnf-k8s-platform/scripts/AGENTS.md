# scripts/AGENTS.md — Hướng dẫn tầng triển khai và trình diễn

Chỉ đọc file này khi sửa các script trong `scripts/`.

## Quy tắc bắt buộc
1. **Định dạng và quyền chạy:** Mọi script `.sh` phải giữ xuống dòng LF và tự cấp quyền thực thi qua `sync-to-wsl.ps1`.
2. **Mở bridge sau khi bật Docker:** Trong `deploy-all-wsl.sh`, luôn giữ bước khôi phục `iptables FORWARD ACCEPT` cho `br-+` và `cni0` sau khi `build-images.sh` bật rồi tắt Docker.
3. **Chế độ chạy tự động cho CI:** `live-demo.sh` phải hỗ trợ cờ `--auto` và `--check` để Cloud CI smoke-test không bị dừng chờ nhập bàn phím.
4. **Chờ tự phục hồi đúng cách:** Khi kiểm tra xóa nóng Pod trong `live-demo.sh`, phải đợi xóa xong Pod cũ rồi dùng `kubectl rollout status` (không dùng `kubectl wait pod -l` khi Pod cũ đang bị xóa).
