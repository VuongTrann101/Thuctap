# `infra/AGENTS.md` — Hướng Dẫn Con Tầng Hạ Tầng (k3s, Multus, Governance)

Chỉ đọc file này khi thay đổi `k3s`, `Multus CNI`, `NetworkAttachmentDefinition`, `ResourceQuota`/`LimitRange` hoặc script cụm đa node.

## Quy tắc bắt buộc
1. **Đường dẫn CNI của `k3s`:** Đọc động từ `/var/lib/rancher/k3s/agent/etc/containerd/config.toml` (`conf_dir=/var/lib/rancher/k3s/agent/etc/cni/net.d`, `bin_dirs=["/var/lib/rancher/k3s/data/cni"]`, lưu ý `bin_dirs` số nhiều).
2. **Không đè symlink `k3s`:** Chỉ chép plugin CNI còn thiếu (`static`, `tuning`, `macvlan`) khi `[ ! -e "$BIN_DIR/$plugin" ]` bằng `cp --remove-destination`.
3. **Multus `v4.1.0`:** Image distroless không có `cp` — không thêm `initContainers`; để `/thin_entrypoint` tự chép `multus` và sinh `00-multus.conflist` với `--additional-bin-dir` + `--cni-version=1.0.0`.
4. **Cô lập IPAM:** Dùng `static` cho VNF đơn lẻ (`net-access`, `net-mid`, `net-core`), dùng `host-local` (`net-core-pool`, `10.10.3.30–90`) cho VNF co giãn nhiều bản sao (`vnf-lb`).
5. **Tài nguyên:** Mọi sửa đổi `ResourceQuota` phải đảm bảo đủ chỗ cho tối đa 4 replica `vnf-lb` + 4 replica `vnf-backend` trong giới hạn 3.8 GiB RAM của WSL2.
