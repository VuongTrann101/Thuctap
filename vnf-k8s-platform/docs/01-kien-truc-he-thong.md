# 01. Kiến trúc hệ thống và lý thuyết nền tảng

Tài liệu này giúp bạn nắm rõ bản chất kỹ thuật của đồ án từ góc độ dễ hiểu nhất, đồng thời thấy được cách hệ thống gắn kết trực tiếp với 5 môn học chuyên ngành.

---

## 1. NFV, VNF và CNF là gì?

- **Mạng truyền thống:** Để chạy Firewall, Router hay Load Balancer, nhà mạng phải mua thiết bị phần cứng chuyên dụng đắt tiền (Cisco, Juniper, F5). Khi cần tăng băng thông, phải mua thêm thiết bị và đấu nối lại dây.
- **NFV (Ảo hóa chức năng mạng):** Tách phần mềm xử lý mạng ra khỏi phần cứng chuyên dụng để chạy trên máy chủ x86 phổ thông; mỗi chức năng phần mềm đó gọi là một VNF.
- **CNF (Chức năng mạng Cloud-Native):** Thế hệ hiện đại của VNF — đóng gói mỗi chức năng mạng thành container gọn nhẹ và điều phối vòng đời tự động bằng Kubernetes thay vì máy ảo OpenStack cồng kềnh.

**Vì sao chọn k3s thay vì OpenStack?**
OpenStack chạy dựa trên máy ảo (VM), khởi động mất hàng chục giây đến vài phút và tiêu tốn hàng chục GB RAM cho lớp điều khiển. Trong khi đó, k3s là Kubernetes đạt chuẩn CNCF nhưng rất gọn nhẹ (khoảng 500 MB RAM), khởi động container VNF chỉ mất vài giây, phù hợp cả với máy sinh viên lẫn mô hình Telco Cloud hiện đại.

---

## 2. Tại sao phải tách Management Plane và Data Plane?

Trong Kubernetes mặc định, mỗi Pod chỉ có một card mạng duy nhất (`eth0`). Nếu cho cả lưu lượng người dùng và lệnh quản trị cụm đi chung một card mạng:

1. Lưu lượng lớn hoặc tấn công trên Data Plane dễ làm nghẽn kênh điều khiển cụm Kubernetes.
2. Không thể định tuyến lưu lượng qua nhiều trạm kiểm soát tuần tự theo chuỗi dịch vụ mạng (Service Function Chaining).

**Giải pháp của đồ án:** Dùng Multus CNI gắn thêm các giao diện mạng ảo (`net1`, `net2`) cho từng VNF:

- **`eth0` (Flannel CNI — Management Plane):** Phục vụ giao tiếp Kubernetes API, DNS nội bộ (CoreDNS), Prometheus thu thập chỉ số, Grafana và Resource Manager.
- **`net1`, `net2` (Multus Bridge CNI — Data Plane):** Chia thành 3 phân đoạn mạng L2/L3 tách biệt hoàn toàn:
  1. `net-access` (10.10.1.0/24 qua bridge `br-access`): nối traffic-client (10.10.1.100) với vnf-firewall (10.10.1.10).
  2. `net-mid` (10.10.2.0/24 qua bridge `br-mid`): nối vnf-firewall (10.10.2.10) với vnf-router (10.10.2.20).
  3. `net-core` và `net-core-pool` (10.10.3.0/24 qua bridge `br-core`): nối vnf-router (10.10.3.20) với vnf-iperf-server (10.10.3.100) cùng các Pod vnf-lb khi co giãn động.

---

## 3. Ánh xạ kiến trúc chuẩn ETSI NFV vào đồ án

| Thành phần ETSI NFV | Thành phần tương ứng trong hệ thống |
| :--- | :--- |
| NFVI (Hạ tầng ảo hóa) | Linux (WSL2 / Ubuntu Server), các cơ chế nhân Linux (`Network Namespace`, `cgroups v2`, `veth`, `bridge`, `netfilter`, `tc`), k3s và Multus CNI. |
| VNF / CNF (Chức năng mạng) | vnf-firewall (iptables + tc), vnf-router (định tuyến L3 + VIP), vnf-lb (HAProxy HTTP + TLS 1.3), vnf-backend (NGINX). |
| VIM (Quản lý hạ tầng) | Kubernetes Control Plane (kube-apiserver, kube-scheduler, kubelet, ResourceQuota, LimitRange). |
| VNFM / NFVO (Điều phối VNF) | Bộ điều khiển tự động vnf-resource-manager chạy vòng lặp MAPE-K (Monitor – Analyze – Plan – Execute – Knowledge). |
| OSS / Monitoring | Prometheus (thu thập chỉ số mỗi 5 giây) và Grafana (hiển thị biểu đồ thời gian thực). |

---

## 4. Cơ chế hoạt động của vòng lặp tự co giãn MAPE-K

1. **Monitor (Giám sát):** Cứ mỗi 5 giây, vnf-resource-manager truy vấn Prometheus để lấy tốc độ request thực tế (`vnf_rm_observed_rps` từ HAProxy) và thông lượng Data Plane trên tường lửa (`vnf_firewall_rx_bps`).
2. **Analyze (Phân tích):** So sánh tốc độ request với hai ngưỡng:
   - Khi tốc độ từ 30 RPS trở lên trong 2 chu kỳ liên tiếp (10 giây), hệ thống quyết định Scale-Out cho cả vnf-lb và vnf-backend (tối đa 4 bản sao).
   - Khi tốc độ giảm xuống từ 10 RPS trở xuống trong 4 chu kỳ liên tiếp (20 giây), hệ thống quyết định Scale-In giảm từng bước về tối thiểu 1 bản sao.
   - Áp dụng thời gian nghỉ Cooldown 25 giây sau mỗi lần co giãn kết hợp bộ đếm chuỗi liên tiếp (hysteresis) để tránh bật/tắt Pod liên tục.
3. **Plan và Execute (Lập kế hoạch và thực thi):** Gửi yêu cầu `PATCH` có xác thực ServiceAccount Token và TLS CA tới Kubernetes Scale API để cập nhật số lượng replica.
4. **Knowledge (Lưu vết):** Ghi lại toàn bộ quyết định vào file `/tmp/rm-decisions.csv` và xuất chỉ số Prometheus tại cổng 9105 (`/metrics`).
