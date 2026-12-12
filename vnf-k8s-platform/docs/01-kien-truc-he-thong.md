# 01. Kiến Trúc Hệ Thống & Lý Thuyết Nền Tảng (Giải Thích Cho Người Mới)

Tài liệu này giúp bạn hiểu rõ **bản chất kỹ thuật** của toàn bộ đồ án từ góc độ người mới bắt đầu, đồng thời thấy được cách hệ thống kết nối trực tiếp với **5 môn học chuyên ngành** của bạn.

---

## 1. NFV, VNF và CNF là gì?

- **Trước đây (mạng truyền thống):** Để làm Tường lửa (Firewall), Định tuyến (Router), hay Cân bằng tải (Load Balancer), nhà mạng phải mua các **thiết bị phần cứng chuyên dụng đắt tiền** (Cisco, Juniper, F5...). Muốn nâng cấp băng thông phải mua thêm phần cứng và kéo dây lại.
- **NFV (Network Functions Virtualization - Ảo hóa chức năng mạng):** Thay vì gắn chặt phần mềm vào phần cứng chuyên dụng, ta tách chức năng mạng thành phần mềm chạy trên máy chủ x86 phổ thông — gọi là **VNF (Virtual Network Function)**.
- **CNF (Cloud-Native Network Function):** Là thế hệ hiện đại của VNF — đóng gói mỗi chức năng mạng thành **Container** gọn nhẹ và quản lý vòng đời tự động bằng **Kubernetes** (thay vì chạy máy ảo OpenStack cồng kềnh tốn RAM).

> **Tại sao dùng `k3s` thay vì OpenStack?**
> OpenStack ảo hóa bằng máy ảo (VM), khởi động mất hàng chục giây đến hàng phút và cần hàng chục GB RAM chỉ để chạy lớp điều khiển. `k3s` là Kubernetes chuẩn đạt chứng nhận CNCF nhưng tối giản bộ nhớ (~500MB RAM), khởi động VNF container chỉ mất vài giây, cực kỳ phù hợp cho cả laptop sinh viên lẫn mô hình Telco Cloud hiện đại (như Rakuten Mobile tại Nhật Bản).

---

## 2. Tại Sao Phải Tách Management Plane và Data Plane (Multus CNI)?

Trong Kubernetes mặc định, mỗi Pod chỉ có **duy nhất 1 card mạng (`eth0`)**. Nếu bạn cho cả lưu lượng khách hàng lẫn lệnh quản trị của Kubernetes đi chung 1 card mạng thì:
1. Lưu lượng tấn công hoặc quá tải trên Data Plane có thể làm nghẽn kết nối điều khiển cụm Kubernetes.
2. Không thể tạo cấu trúc **nối chuỗi dịch vụ mạng (Service Function Chaining - SFC)** đi qua nhiều trạm kiểm soát tuần tự (`Client → Firewall → Router → Server`).

**Giải pháp của đồ án:** Dùng **Multus CNI** gắn thêm card mạng ảo (`net1`, `net2`) cho các VNF:
- **`eth0` (Flannel CNI — Management Plane):** Dùng cho Kubernetes API, DNS nội bộ (`CoreDNS`), `Prometheus` thu thập thông số, `Grafana`, và `Resource Manager`.
- **`net1`, `net2` (Multus Bridge CNI — Data Plane):** Tạo 3 phân đoạn mạng L2/L3 tách biệt hoàn toàn:
  1. `net-access` (`10.10.1.0/24` trên bridge `br-access`): nối `traffic-client` (`10.10.1.100`) ↔ `vnf-firewall` (`10.10.1.10`).
  2. `net-mid` (`10.10.2.0/24` trên bridge `br-mid`): nối `vnf-firewall` (`10.10.2.10`) ↔ `vnf-router` (`10.10.2.20`).
  3. `net-core` / `net-core-pool` (`10.10.3.0/24` trên bridge `br-core`): nối `vnf-router` (`10.10.3.20`) ↔ `vnf-iperf-server` (`10.10.3.100`) và các Pod `vnf-lb` được mở rộng động.

---

## 3. Ánh Xạ Kiến Trúc Chuẩn ETSI NFV Vào Đồ Án

| Thành phần chuẩn ETSI NFV | Thành phần tương ứng trong `vnf-k8s-platform` |
| :--- | :--- |
| **NFVI** (Hạ tầng ảo hóa) | Hệ điều hành Linux (WSL2/Ubuntu Server) + Nhân Linux (`Network Namespace`, `cgroups v2`, `veth`, `bridge`, `netfilter`, `tc`) + `k3s` + `Multus CNI` |
| **VNF / CNF** (Chức năng mạng ảo) | `vnf-firewall` (iptables + tc), `vnf-router` (L3 routing + VIP), `vnf-lb` (HAProxy HTTP + TLS 1.3), `vnf-backend` (NGINX) |
| **VIM** (Quản lý hạ tầng ảo hóa) | Kubernetes Control Plane (`kube-apiserver`, `kube-scheduler`, `kubelet`, `ResourceQuota`, `LimitRange`) |
| **VNFM / NFVO** (Quản lý & Điều phối VNF) | **Custom `vnf-resource-manager`** chạy vòng lặp **MAPE-K** (Monitor – Analyze – Plan – Execute – Knowledge) |
| **OSS / Monitoring** | `Prometheus` (thu thập chỉ số mỗi 5s) + `Grafana` (trực quan hóa thời gian thực) |

---

## 4. Cách Vòng Lặp Quản Lý Tài Nguyên Tự Động (MAPE-K) Hoạt Động

1. **Monitor (Giám sát):** Mỗi 5 giây, `vnf-resource-manager` gọi HTTP API của Prometheus lấy tốc độ request thực tế (`vnf_rm_observed_rps` từ HAProxy `http_in`/`https_in`) và băng thông Data Plane (`vnf_firewall_rx_bps`).
2. **Analyze (Phân tích):** So sánh với ngưỡng:
   - Nếu `RPS >= 30` liên tiếp **2 chu kỳ** (10 giây) → quyết định **Scale-Out** (tăng thêm Pod `vnf-lb` và `vnf-backend`, tối đa 4 bản sao).
   - Nếu `RPS <= 10` liên tiếp **4 chu kỳ** (20 giây) → quyết định **Scale-In** (giảm dần 1 bản sao, tối thiểu 1).
   - Áp dụng **Cooldown 25 giây** sau mỗi lần scale và cơ chế đếm chuỗi liên tiếp (*hysteresis*) để chống dao động bật/tắt liên tục (*flapping*).
3. **Plan & Execute (Lập kế hoạch & Thực thi):** Gửi HTTP `PATCH` có xác thực ServiceAccount Token + TLS CA tới Kubernetes Scale API để thay đổi số `replicas`.
4. **Knowledge (Lưu vết):** Ghi lại toàn bộ quyết định vào file CSV (`/tmp/rm-decisions.csv`) và xuất metric Prometheus tại `:9105/metrics`.
