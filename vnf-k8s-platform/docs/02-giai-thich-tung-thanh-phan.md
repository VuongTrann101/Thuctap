# 02. Giải Thích Chi Tiết Từng Thành Phần & Mã Nguồn

Tài liệu này giải thích từng thư mục, file cấu hình và cơ chế chạy bên trong dự án để bạn có thể đọc hiểu từng dòng lệnh.

---

## 1. Thư mục `infra/` (Hạ tầng & Cô lập tài nguyên)

- **`infra/wsl-single-node/01-install-k3s.sh`:**
  - Nạp các module nhân Linux bắt buộc cho mạng ảo hóa: `overlay`, `br_netfilter`, `ip_tables`, `sch_htb`, `sch_tbf` (dùng cho `tc` QoS).
  - Bật `net.ipv4.ip_forward = 1` để Linux kernel cho phép chuyển tiếp gói tin giữa các card mạng.
  - Cài `k3s` với cờ `--disable traefik --disable servicelb` để tiết kiệm hàng trăm MB RAM trên máy 8GB.
- **`infra/wsl-single-node/02-install-multus.sh` & `infra/multus/multus-k3s-daemonset.yaml`:**
  - Tải bộ plugin CNI chuẩn (`bridge`, `static`, `host-local`, `macvlan`, `tuning`) vào thư mục bin của `k3s` **mà không ghi đè** plugin `flannel` có sẵn.
  - Triển khai Multus DaemonSet gắn vào đường dẫn CNI thật của `k3s` (`/var/lib/rancher/k3s/agent/etc/cni/net.d`).
- **`infra/multus/net-*.yaml`:**
  - `net-access`, `net-mid`, `net-core`: dùng IPAM `static` để gán IP cố định cho các VNF nằm cố định trên chuỗi SFC (`10.10.1.10`, `10.10.2.10`, `10.10.2.20`, `10.10.3.20`...).
  - `net-core-pool`: dùng IPAM `host-local` cấp phát IP động trong dải `10.10.3.30 – 10.10.3.90` cho các Pod `vnf-lb` khi tự động scale từ 1 lên 4 bản sao mà không bị trùng IP.
- **`infra/governance/resource-quota.yaml` & `limit-range.yaml`:**
  - Áp trần tài nguyên cho toàn bộ namespace `vnf-system` (tối đa 4 vCPU, 2GiB RAM, 20 Pods) để đảm bảo các VNF không bao giờ chiếm hết tài nguyên làm treo máy chủ (cơ chế bảo vệ cấp Hệ điều hành dựa trên `cgroups`).

---

## 2. Thư mục `vnfs/` (Các Chức Năng Mạng Ảo)

- **`vnfs/build-images.sh`:**
  - Dùng Docker build cục bộ 5 image (`vnf-tools:1.0`, `vnf-firewall:1.0`, `vnf-router:1.0`, `vnf-lb:1.0`, `vnf-resource-manager:1.0`), nạp trực tiếp vào `containerd` của `k3s` qua lệnh `docker save | k3s ctr images import -`, rồi **tắt `docker.service`** để giải phóng RAM.
- **`vnfs/vnf-firewall/`:**
  - `entrypoint.sh`: Tắt `rp_filter` trên `net1`, `net2` (nếu không tắt, nhân Linux sẽ chặn gói tin bất đối xứng qua nhiều card mạng), thêm route sang mạng Core `10.10.3.0/24` qua `10.10.2.20`, và thiết lập chuỗi luật `iptables` (`VNF_ACCEPT` / `VNF_DROP`) chặn cổng Telnet 23, chặn IP đen `10.10.1.250`, giới hạn tốc độ ICMP chống ping flood, và cho phép HTTP/HTTPS/iperf3.
  - Hỗ trợ điều phối băng thông động bằng `tc qdisc replace dev net2 root tbf ...` (Token Bucket Filter).
  - `exporter.py`: Đọc bộ đếm byte của card mạng trong `/sys/class/net/` và thống kê `iptables`/`tc`, mở cổng `:9101/metrics` cho Prometheus.
- **`vnfs/vnf-router/`:**
  - Định tuyến L3 giữa `net-mid` (`10.10.2.20`) và `net-core` (`10.10.3.20`).
  - Dùng HAProxy chạy chế độ TCP tại VIP `10.10.3.20:8080` và `10.10.3.20:8443` để đẩy lưu lượng web đã đi qua Tường lửa vào cụm `vnf-lb-svc` (có khả năng tự phân giải lại DNS qua `CoreDNS` khi `vnf-lb` thay đổi số lượng Pod).
- **`vnfs/vnf-lb/`:**
  - `Dockerfile`: Tự sinh cặp khóa bất đối xứng RSA 2048-bit và chứng chỉ số X.509 (`/etc/haproxy/certs/vnf-lb.pem`).
  - `haproxy.cfg`: Mở cổng `8080` (HTTP), cổng `8443` bắt buộc **`ssl-min-ver TLSv1.3`** (mã hóa kết nối đầu cuối), và cổng `8404/metrics` dùng Prometheus exporter tích hợp sẵn của HAProxy 2.9.
- **`vnfs/vnf-backend/` & `vnfs/traffic-client/`:**
  - `vnf-backend`: NGINX trả về tên Pod (`Hello from VNF Backend: <pod-name>`) để dễ kiểm chứng cân bằng tải quay vòng giữa nhiều bản sao.
  - `vnf-iperf-server` & `traffic-client`: Dùng image `vnf-tools:1.0` có sẵn `iperf3`, `ab`, `curl`, `traceroute`, `tcpdump`, `nc`.

---

## 3. Thư mục `monitoring/` & `resource-manager/`

- **`monitoring/prometheus-config.yaml`:** Cấu hình `kubernetes_sd_configs` tự động phát hiện mọi Pod có annotation `prometheus.io/scrape: "true"` trong cụm, đồng thời lấy thêm chỉ số CPU/RAM container từ `cAdvisor` (đã lọc riêng namespace `vnf-system` để nhẹ bộ nhớ).
- **`monitoring/grafana-provisioning.yaml`:** Tự động nạp Datasource Prometheus và Dashboard 8 biểu đồ (RPS, số lượng replica, băng thông Firewall/Router, gói tin bị chặn, CPU/RAM từng VNF).
- **`resource-manager/controller.py`:** Chạy bằng thư viện chuẩn Python 3.11 (không cần cài thêm thư viện ngoài, chỉ tốn ~30MB RAM), thực hiện vòng lặp MAPE-K và tự xuất metric tại `:9105/metrics`.

---

## 4. Thư mục `benchmarks/`

- `01-verify-sfc.sh`: Kiểm tra đường đi từng bước (`traceroute`), kiểm tra chặn cổng 23 trên tường lửa, kiểm tra HTTP và TLS 1.3.
- `02-bench-qos-throughput.sh`: Đo thông lượng `iperf3` với 3 mức QoS (Không giới hạn, 50 Mbps, 10 Mbps).
- `03-bench-autoscale.sh`: Bắn tải HTTP bằng `ab` để kích hoạt Scale-Out rồi ngắt tải để quan sát Scale-In tự động.
- `04-bench-self-healing.sh`: Xóa nóng Pod `vnf-firewall` và `vnf-lb` để đo thời gian tự phục hồi dịch vụ (MTTR).
