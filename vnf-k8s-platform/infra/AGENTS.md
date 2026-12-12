# infra/AGENTS.md — Hướng dẫn tầng hạ tầng

Chỉ đọc file này khi sửa k3s, Multus CNI, NetworkAttachmentDefinition, ResourceQuota/LimitRange hoặc cụm đa node trong `infra/`.

## Quy tắc bắt buộc
1. **Đường dẫn CNI của k3s:** Đọc động từ `/var/lib/rancher/k3s/agent/etc/containerd/config.toml` (lưu ý khóa `bin_dirs` số nhiều).
2. **Không ghi đè symlink gốc:** Chỉ chép plugin CNI còn thiếu (`static`, `tuning`, `macvlan`) khi `[ ! -e "$BIN_DIR/$plugin" ]` bằng `cp --remove-destination`.
3. **Multus v4.1.0 distroless:** Image không có `cp`; không thêm `initContainers`, để `/thin_entrypoint` tự cài với `--additional-bin-dir` và `--cni-version=1.0.0`.
4. **Cô lập IPAM và CNI tuning:** Dùng `static` kèm plugin `tuning` (`ip_forward=1`, `rp_filter=0`) cho VNF đơn lẻ (`net-access`, `net-mid`, `net-core`), dùng `host-local` (`net-core-pool`, dải 10.10.3.30–90) cho `vnf-lb`.
5. **Giới hạn tài nguyên và NetworkPolicy:** Giữ `ResourceQuota` đủ cho tối đa 3 replica `vnf-lb` + 4 replica `vnf-backend`, và duy trì `network-policy.yaml` chặn đi tắt qua `eth0`.
