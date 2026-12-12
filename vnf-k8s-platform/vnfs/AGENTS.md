# `vnfs/AGENTS.md` — Hướng Dẫn Con Tầng VNF & Service Function Chaining

Chỉ đọc file này khi sửa Dockerfile, entrypoint, luật `iptables`/`tc`, cấu hình HAProxy/NGINX hoặc manifest VNF.

## Bản đồ IP Data Plane (Cố định — Không tự ý đổi nếu chưa cập nhật toàn chuỗi)
- `traffic-client`: `net1 = 10.10.1.100/24` (`net-access`) → route `10.10.2.0/24`, `10.10.3.0/24` qua `10.10.1.10`.
- `vnf-firewall`: `net1 = 10.10.1.10/24`, `net2 = 10.10.2.10/24` → route `10.10.3.0/24` qua `10.10.2.20`.
- `vnf-router`: `net1 = 10.10.2.20/24`, `net2 = 10.10.3.20/24` → route `10.10.1.0/24` qua `10.10.2.10`; mở VIP `:8080` & `:8443` đẩy sang `vnf-lb-svc`.
- `vnf-iperf-server`: `net1 = 10.10.3.100/24` (`net-core`) → route về `10.10.1.0/24`, `10.10.2.0/24` qua `10.10.3.20`.

## Quy tắc kỹ thuật
1. **Định tuyến đa card mạng:** `vnf-firewall` và `vnf-router` bắt buộc bật `net.ipv4.ip_forward=1`, tắt `rp_filter=0` trên `all/default/net1/net2`, và dùng `strategy: Recreate` để tránh trùng IP tĩnh khi self-healing.
2. **HAProxy DNS:** Luôn đọc CoreDNS IP động từ `/etc/resolv.conf` lúc khởi động và giữ `init-addr last,libc,none`.
3. **Mật mã TLS 1.3:** Giữ `ssl-min-ver TLSv1.3` trên cổng `8443` của `vnf-lb`.
4. **Build & RAM:** Sau khi sửa code/Dockerfile VNF, chạy `vnfs/build-images.sh` để build + `k3s ctr images import`, và đảm bảo `docker.service` được dừng lại sau đó.
