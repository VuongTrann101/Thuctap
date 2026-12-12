# infra/AGENTS.md — Hướng dẫn tầng hạ tầng

Chỉ đọc file này khi sửa k3s, Multus CNI, NetworkAttachmentDefinition, ResourceQuota/LimitRange hoặc cụm đa node trong `infra/`.

## Quy tắc bắt buộc
1. **Đường dẫn CNI của k3s:** Đọc động từ `/var/lib/rancher/k3s/agent/etc/containerd/config.toml` (lưu ý khóa `bin_dirs` số nhiều).
2. **Không ghi đè symlink gốc:** Chỉ chép plugin CNI còn thiếu (`static`, `tuning`, `macvlan`) khi `[ ! -e "$BIN_DIR/$plugin" ]` bằng `cp --remove-destination`.
3. **Multus v4.1.0 distroless:** Image không có `cp`; không thêm `initContainers`, để `/thin_entrypoint` tự cài với `--additional-bin-dir` và `--cni-version=1.0.0`.
4. **Cô lập IPAM:** Dùng `static` cho VNF đơn lẻ (`net-access`, `net-mid`, `net-core`), dùng `host-local` (`net-core-pool`, dải 10.10.3.30–90) cho VNF co giãn nhiều bản sao (`vnf-lb`).
5. **Giới hạn tài nguyên:** Mọi thay đổi `ResourceQuota` phải đủ cho tối đa 4 replica vnf-lb và 4 replica vnf-backend trong 3.8 GiB RAM.
