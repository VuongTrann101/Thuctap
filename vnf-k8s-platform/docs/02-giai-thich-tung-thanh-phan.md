# 02. Giải thích chi tiết từng thành phần và mã nguồn

Tài liệu này tóm tắt vai trò và cơ chế vận hành của từng thư mục trong dự án để bạn dễ dàng đọc hiểu và kiểm tra mã nguồn.

---

## 1. Thư mục `infra/` (Hạ tầng và cô lập tài nguyên)

- **`infra/wsl-single-node/01-install-k3s.sh`:**
  - Nạp các module nhân Linux cần cho mạng ảo hóa và QoS gồm `overlay`, `br_netfilter`, `ip_tables`, `sch_htb`, `sch_tbf`, `sch_netem`.
  - Bật `net.ipv4.ip_forward = 1` để nhân Linux chuyển tiếp gói tin giữa các card mạng.
  - Cài k3s kèm cờ `--disable traefik --disable servicelb` nhằm tiết kiệm RAM.
- **`infra/wsl-single-node/02-install-multus.sh` và `infra/multus/multus-k3s-daemonset.yaml`:**
  - Cài bộ plugin CNI chuẩn (`bridge`, `static`, `host-local`, `macvlan`, `tuning`) vào thư mục bin của k3s mà không ghi đè Flannel có sẵn.
  - Triển khai Multus DaemonSet trỏ đúng vào thư mục cấu hình CNI của k3s (`/var/lib/rancher/k3s/agent/etc/cni/net.d`).
- **`infra/multus/net-*.yaml`:**
  - Các mạng `net-access`, `net-mid`, `net-core` dùng IPAM `static` để gán địa chỉ IP cố định cho những VNF đứng cố định trên chuỗi SFC (10.10.1.10, 10.10.2.10, 10.10.2.20, 10.10.3.20).
  - Mạng `net-core-pool` dùng IPAM `host-local` tự cấp IP động trong dải 10.10.3.30 đến 10.10.3.90 cho các Pod vnf-lb khi co giãn từ 1 đến 4 bản sao.
- **`infra/governance/resource-quota.yaml` và `limit-range.yaml`:**
  - Đặt giới hạn tài nguyên cho namespace `vnf-system` (tối đa 4 vCPU, 2 GiB RAM, 20 Pods) nhằm ngăn một VNF tiêu thụ quá mức làm treo máy chủ.

---

## 2. Thư mục `vnfs/` (Các chức năng mạng ảo)

- **`vnfs/build-images.sh`:**
  - Dùng Docker dựng 5 image cục bộ (`vnf-tools:1.0`, `vnf-firewall:1.0`, `vnf-router:1.0`, `vnf-lb:1.0`, `vnf-resource-manager:1.0`), nạp trực tiếp vào containerd của k3s bằng `docker save | k3s ctr images import -`, sau đó tắt dịch vụ Docker để giải phóng RAM và khôi phục rule `FORWARD` cho các bridge.
- **`vnfs/vnf-firewall/`:**
  - `entrypoint.sh`: Tắt `rp_filter` trên `net1` và `net2` để không rớt gói tin định tuyến qua nhiều card mạng, thêm route tới 10.10.3.0/24 qua 10.10.2.20, thiết lập luật iptables (`VNF_ACCEPT` / `VNF_DROP`) chặn cổng Telnet 23, chặn IP đen 10.10.1.250, giới hạn tốc độ ICMP và cho phép lưu lượng HTTP, HTTPS, iperf3.
  - Hỗ trợ điều phối băng thông động bằng lệnh `tc qdisc replace dev net2 root tbf ...`.
  - `exporter.py`: Đọc thống kê byte từ `/sys/class/net/` và bộ đếm iptables/tc, mở cổng 9101 (`/metrics`) cho Prometheus.
- **`vnfs/vnf-router/`:**
  - Định tuyến L3 giữa `net-mid` (10.10.2.20) và `net-core` (10.10.3.20).
  - Chạy HAProxy chế độ TCP tại VIP 10.10.3.20 (cổng 8080 và 8443) để chuyển lưu lượng web vào cụm `vnf-lb-svc` với cơ chế tự cập nhật DNS qua CoreDNS.
- **`vnfs/vnf-lb/`:**
  - `Dockerfile`: Sinh cặp khóa bất đối xứng RSA 2048-bit và chứng chỉ số X.509 (`/etc/haproxy/certs/vnf-lb.pem`).
  - `haproxy.cfg`: Mở cổng 8080 (HTTP), cổng 8443 với cấu hình bắt buộc `ssl-min-ver TLSv1.3`, và cổng 8404 (`/metrics`) xuất chỉ số Prometheus tích hợp sẵn.
- **`vnfs/vnf-backend/` và `vnfs/traffic-client/`:**
  - vnf-backend chạy NGINX trả về tên Pod để kiểm chứng phân tải giữa các bản sao.
  - vnf-iperf-server và traffic-client dùng image `vnf-tools:1.0` tích hợp sẵn `iperf3`, `ab`, `curl`, `traceroute`, `tcpdump`, `nc`.

---

## 3. Thư mục `monitoring/` và `resource-manager/`

- **`monitoring/prometheus-config.yaml`:** Cấu hình `kubernetes_sd_configs` tự động thu thập metric từ mọi Pod gắn annotation `prometheus.io/scrape: "true"` và lấy thông số CPU/RAM từ cAdvisor riêng cho namespace `vnf-system`.
- **`monitoring/grafana-provisioning.yaml`:** Tự động nạp nguồn dữ liệu Prometheus và Dashboard 8 biểu đồ (tốc độ RPS, số lượng replica, băng thông Firewall/Router, gói tin bị chặn, CPU và RAM).
- **`resource-manager/controller.py`:** Viết hoàn toàn bằng thư viện chuẩn Python 3 (tốn khoảng 30 MB RAM), chạy vòng lặp MAPE-K và xuất metric tại cổng 9105 (`/metrics`).

---

## 4. Thư mục `benchmarks/`

- `01-verify-sfc.sh`: Kiểm tra đường đi từng chặng qua `traceroute`, kiểm tra chặn cổng 23 trên tường lửa, kiểm tra HTTP và TLS 1.3.
- `02-bench-qos-throughput.sh`: Đo thông lượng `iperf3` ở 3 mức (không giới hạn, 50 Mbps, 10 Mbps).
- `03-bench-autoscale.sh`: Bơm tải HTTP bằng `ab` để kích hoạt Scale-Out rồi ngắt tải để quan sát Scale-In tự động.
- `04-bench-self-healing.sh`: Xóa nóng Pod vnf-firewall và vnf-lb để đo thời gian phục hồi dịch vụ (MTTR).
- `05-bench-mapek-vs-hpa.sh`: Đối sánh trực tiếp bộ điều khiển MAPE-K (theo lưu lượng mạng RPS) với HPA mặc định của Kubernetes (theo CPU%).
- `06-generate-charts.py`: Tự động tổng hợp CSV thành 4 biểu đồ PNG/SVG và báo cáo `benchmarks/results/SUMMARY.md`.
