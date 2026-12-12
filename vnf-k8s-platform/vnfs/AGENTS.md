# vnfs/AGENTS.md — Hướng dẫn tầng VNF và SFC

Chỉ đọc file này khi sửa Dockerfile, entrypoint, luật iptables/tc, HAProxy/NGINX hoặc manifest trong `vnfs/`.

## Bản đồ IP Data Plane cố định
- `traffic-client`: `net1` = 10.10.1.100/24 (`net-access`), route 10.10.2.0/24 và 10.10.3.0/24 qua 10.10.1.10.
- `vnf-firewall`: `net1` = 10.10.1.10/24, `net2` = 10.10.2.10/24, route 10.10.3.0/24 qua 10.10.2.20.
- `vnf-router`: `net1` = 10.10.2.20/24, `net2` = 10.10.3.20/24, route 10.10.1.0/24 qua 10.10.2.10; mở VIP :8080 và :8443 tới `vnf-lb-svc`.
- `vnf-iperf-server`: `net1` = 10.10.3.100/24 (`net-core`), route về 10.10.1.0/24 và 10.10.2.0/24 qua 10.10.3.20.

## Quy tắc kỹ thuật
1. **Không dùng privileged:** Toàn bộ Pod VNF chỉ cấp quyền tối thiểu `NET_ADMIN` và `NET_RAW`; tham số `ip_forward=1` và `rp_filter=0` được thiết lập qua CNI `tuning` plugin trong Multus.
2. **Định tuyến L7 100% Multus:** `vnf-router` dùng `vnf-router-sa` đọc động IP `net-core-pool` của `vnf-lb` và reload mượt HAProxy (chỉ dùng `vnf-lb-svc` làm fallback khi chưa có endpoint).
3. **Bảo mật TLS 1.3:** Luôn giữ `ssl-min-ver TLSv1.3` trên cổng 8443 của vnf-lb và đọc chứng chỉ từ Kubernetes Secret `vnf-lb-tls`.
4. **Build và RAM:** Sau khi sửa code hoặc Dockerfile, chạy `vnfs/build-images.sh` để build và nạp vào k3s, sau đó đảm bảo dừng Docker.
5. **Thứ tự luật iptables trong vnf-firewall:** Luôn đặt luật chặn IP đen và giới hạn `icmp --icmp-type echo-request` TRƯỚC luật `conntrack ESTABLISHED,RELATED` để tránh lách rate-limit bằng cùng một ICMP ID.
