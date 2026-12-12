---
name: deploy-and-verify
description: >-
  Use this skill whenever any file in vnf-k8s-platform (infra, vnfs, monitoring,
  resource-manager, or benchmarks) is modified and needs to be synced to WSL2,
  deployed to k3s, verified against the benchmark suite, and synced back to Windows.
---

# Quy Trình Triển Khai & Kiểm Chứng (`deploy-and-verify`)

Áp dụng nguyên tắc **Definition of Done**: thay đổi chỉ được coi là hoàn tất khi đã đồng bộ sang WSL2, triển khai sạch trên `k3s`, pass kiểm thử liên quan và lưu kết quả CSV về Windows.

## Các bước thực hiện

1. **Chỉnh sửa trên nguồn chân lý (Windows):**
   Chỉ sửa file trong `g:\My Drive\Thực tập\Thuctap\vnf-k8s-platform\`.
2. **Đồng bộ sang WSL2 (tự chuyển LF và `+x`):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File "g:\My Drive\Thực tập\Thuctap\vnf-k8s-platform\scripts\sync-to-wsl.ps1"
   ```
3. **Giữ WSL2 thức & áp dụng thay đổi (luôn kèm `--cd ~`):**
   - Nếu sửa `Dockerfile` hoặc code Python/entrypoint: chạy `vnfs/build-images.sh` (đảm bảo `docker.service` dừng sau khi import).
   - Áp dụng manifest đã sửa bằng `kubectl apply -f ...` và `kubectl rollout restart` nếu image tag không đổi.
   - Đợi toàn bộ Pod liên quan đạt `1/1 Running` và `Ready`.
4. **Chạy kịch bản kiểm chứng tương ứng:**
   - Sửa `infra/` hoặc `vnfs/`: chạy `benchmarks/01-verify-sfc.sh` và `benchmarks/02-bench-qos-throughput.sh`.
   - Sửa `resource-manager/` hoặc `monitoring/`: chạy `benchmarks/03-bench-autoscale.sh`.
   - Sửa cơ chế phục hồi/Deployment: chạy `benchmarks/04-bench-self-healing.sh`.
5. **Chép kết quả CSV mới nhất về Windows:**
   Chép `\\wsl.localhost\Ubuntu\home\tranvuong101\vnf-k8s-platform\benchmarks\results\*.csv` về `g:\My Drive\Thực tập\Thuctap\vnf-k8s-platform\benchmarks\results\`.
6. **Cập nhật tài liệu:** Nếu thay đổi ảnh hưởng kiến trúc, IP, ngưỡng hoặc lệnh chạy, cập nhật `vnf-k8s-platform/docs/`.
