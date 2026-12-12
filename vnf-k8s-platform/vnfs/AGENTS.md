# vnfs/AGENTS.md — Hướng dẫn tầng VNF và SFC

Chỉ đọc file này khi sửa Dockerfile, entrypoint, luật iptables/tc, HAProxy/NGINX hoặc manifest trong `vnfs/`.

## Bản đồ IP Data Plane cố định
- `traffic-client`: `net1` = 10.10.1.100/24 (`net-access`), route 10.10.2.0/24 và 10.10.3.0/24 qua 10.10.1.10.
- `vnf-firewall`: `net1` = 10.10.1.10/24, `net2` = 10.10.2.10/24, route 10.10.3.0/24 qua 10.10.2.20.
- `vnf-router`: `net1` = 10.10.2.20/24, `net2` = 10.10.3.20/24, route 10.10.1.0/24 qua 10.10.2.10; mở VIP :8080 và :8443 tới `vnf-lb-svc`.
- `vnf-iperf-server`: `net1` = 10.10.3.100/24 (`net-core`), route về 10.10.1.0/24 và 10.10.2.0/24 qua 10.10.3.20.

## Quy tắc kỹ thuật
1. **Định tuyến đa card mạng:** vnf-firewall và vnf-router bắt buộc bật `net.ipv4.ip_forward=1`, đặt `rp_filter=0` trên `all/default/net1/net2`, và dùng `strategy: Recreate`.
2. **HAProxy DNS:** Đọc CoreDNS IP động từ `/etc/resolv.conf` lúc khởi động và giữ `init-addr last,libc,none`.
3. **Bảo mật TLS 1.3:** Luôn giữ `ssl-min-ver TLSv1.3` trên cổng 8443 của vnf-lb.
4. **Build và RAM:** Sau khi sửa code hoặc Dockerfile, chạy `vnfs/build-images.sh` để build và nạp vào k3s, sau đó đảm bảo dừng Docker.
5. **Thứ tự luật iptables trong vnf-firewall:** Luôn đặt luật chặn IP đen và giới hạn `icmp --icmp-type echo-request` TRƯỚC luật `conntrack ESTABLISHED,RELATED` để tránh lách rate-limit bằng cùng một ICMP ID.
