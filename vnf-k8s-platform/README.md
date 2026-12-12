# Nền Tảng Ảo Hóa & Quản Lý Tài Nguyên Chức Năng Mạng Ảo (VNF) Trên Kubernetes (`vnf-k8s-platform`)

Dự án đồ án tốt nghiệp: **"Xây dựng nền tảng ảo hóa và quản lý tài nguyên cho các chức năng mạng ảo (Virtual Network Function - VNF) dựa trên công nghệ Kubernetes"**.

Hệ thống tuân theo mô hình kiến trúc chuẩn **ETSI NFV** được hiện đại hóa sang **Cloud-Native Network Functions (CNF)** trên **Kubernetes (`k3s`)**, tách biệt hoàn toàn **Mặt phẳng Quản trị (Management Plane)** và **Mặt phẳng Dữ liệu (Data Plane)** bằng **Multus CNI**, tích hợp **Bảo mật TLS 1.3**, **Điều phối QoS bằng Linux `tc`**, và **Bộ quản lý tài nguyên tự động (MAPE-K Resource Manager)** dựa trên **Prometheus + Grafana**.

---

## 1. Kiến Trúc Tổng Quan & Chuỗi Dịch Vụ Mạng (Service Function Chaining)

```mermaid
flowchart LR
    subgraph MP["Management Plane (Flannel CNI - eth0)"]
        PROM["Prometheus (:30090)"]
        GRAF["Grafana (:30300)"]
        RM["VNF Resource Manager (:9105)"]
        PROM --> GRAF
        PROM --> RM
        RM -->|K8s Scale API| LB
        RM -->|K8s Scale API| BE
    end

    subgraph DP["Data Plane (Multus Bridge CNI - net1/net2)"]
        CLI["traffic-client<br/>net1: 10.10.1.100/24<br/>(net-access)"]
        FW["vnf-firewall<br/>net1: 10.10.1.10<br/>net2: 10.10.2.10<br/>iptables + tc QoS"]
        RT["vnf-router<br/>net1: 10.10.2.20<br/>net2: 10.10.3.20<br/>L3 Routing + VIP"]
        IPERF["vnf-iperf-server<br/>net1: 10.10.3.100<br/>(net-core)"]
        LB["vnf-lb (1..4 replicas)<br/>HAProxy HTTP :8080<br/>TLS 1.3 :8443"]
        BE["vnf-backend (1..4 replicas)<br/>NGINX :80"]

        CLI -->|net-access| FW
        FW -->|net-mid| RT
        RT -->|L3/L4 iperf3| IPERF
        RT -->|L7 VIP :8080/:8443| LB
        LB --> BE
    end
```

---

## 2. Gắn Kết 5 Môn Học Nền Tảng Vào Hệ Thống

| Môn học | Ứng dụng trực tiếp trong `vnf-k8s-platform` |
| :--- | :--- |
| **Mạng máy tính** | Định tuyến L3 tĩnh qua nhiều phân đoạn mạng (`10.10.1.0/24` → `10.10.2.0/24` → `10.10.3.0/24`), tường lửa `iptables` trạng thái (`ESTABLISHED,RELATED`), cân bằng tải L4/L7 với HAProxy, tách biệt VLAN/Bridge qua Multus CNI. |
| **Hệ điều hành** | Cơ chế ảo hóa cấp OS của Linux: `Network Namespace` (cô lập card mạng từng VNF), `cgroups v2` (giới hạn CPU/RAM qua Kubernetes `ResourceQuota` & `LimitRange`), `iptables/netfilter`, `tc` (Traffic Control TBF QoS) trong nhân Linux. |
| **Cơ sở truyền số liệu** | Điều khiển lưu lượng và định hình băng thông (Traffic Shaping bằng Token Bucket Filter `tc tbf`), đo đạc thông lượng (`iperf3`), kiểm soát nghẽn và mất gói trên Data Plane. |
| **Lí thuyết mật mã** | Mã hóa đường truyền **TLS 1.3** (cùng chứng chỉ số **X.509 RSA-2048**) tại `vnf-lb` để bảo vệ lưu lượng HTTP đi qua chuỗi dịch vụ mạng; xác thực bất đối xứng (SSH Key cho node, Kubernetes ServiceAccount Token + TLS CA cho Resource Manager gọi K8s API). |
| **Hệ thống viễn thông** | Áp dụng kiến trúc chuẩn **ETSI NFV** (NFVI = `k3s` + Multus, VNF/CNF = Firewall/Router/LoadBalancer, MANO/VNFM = Custom Resource Manager + Kubernetes Control Plane), thiết kế chuỗi dịch vụ **SFC (Service Function Chaining)** và khả năng **tự phục hồi (Self-healing / High Availability)**. |

---

## 3. Cấu Trúc Thư Mục Dự Án

- `scripts/`: Script đồng bộ mã nguồn sang WSL2 (`sync-to-wsl.ps1`) và triển khai toàn bộ hệ thống (`deploy-all-wsl.sh`).
- `infra/`:
  - `wsl-single-node/`: Cài đặt `k3s` siêu nhẹ và `Multus CNI` trên 1 máy WSL2 Ubuntu.
  - `multi-node-cluster/`: Kịch bản mở rộng ra cụm 3 node (1 Master + 2 Worker) trên server Lab hoặc Azure.
  - `multus/`: Định nghĩa `NetworkAttachmentDefinition` (`net-access`, `net-mid`, `net-core`, `net-core-pool`).
  - `governance/`: `Namespace`, `ResourceQuota`, `LimitRange` cô lập tài nguyên cụm VNF.
- `vnfs/`: Mã nguồn Dockerfile, entrypoint, Prometheus exporter và YAML triển khai cho `vnf-firewall`, `vnf-router`, `vnf-lb`, `vnf-backend`, `vnf-tools` (gồm `vnf-iperf-server` & `traffic-client`).
- `monitoring/`: Cấu hình `Prometheus` và `Grafana` kèm Dashboard dựng sẵn.
- `resource-manager/`: Bộ điều khiển tự động mở rộng/thu gọn tài nguyên (`MAPE-K` loop bằng Python nhẹ).
- `benchmarks/`: Bộ script kiểm thử SFC, QoS `tc`, Auto-scaling và Self-healing MTTR kèm xuất file CSV.
- `docs/`: Tài liệu giải thích chi tiết từ cơ bản bằng tiếng Việt phục vụ học tập và bảo vệ đồ án.

---

## 4. Hướng Dẫn Chạy Nhanh (Trên WSL2 Ubuntu)

Từ PowerShell trên Windows:
```powershell
powershell -ExecutionPolicy Bypass -File ".\vnf-k8s-platform\scripts\sync-to-wsl.ps1"
wsl -d Ubuntu -u root --cd ~ -- bash ~/vnf-k8s-platform/scripts/deploy-all-wsl.sh
```

Sau khi triển khai xong:
- **Grafana Dashboard**: `http://localhost:30300` (tài khoản: `admin` / `admin123`)
- **Prometheus UI**: `http://localhost:30090`
- **Chạy kiểm thử thực nghiệm**:
  ```bash
  bash ~/vnf-k8s-platform/benchmarks/01-verify-sfc.sh
  bash ~/vnf-k8s-platform/benchmarks/02-bench-qos-throughput.sh
  bash ~/vnf-k8s-platform/benchmarks/03-bench-autoscale.sh
  bash ~/vnf-k8s-platform/benchmarks/04-bench-self-healing.sh
  ```

---

## 5. Tự Động Hóa Triển Khai & Thực Nghiệm Trên Cloud (GitHub Actions)

Khi tắt máy tính cá nhân, toàn bộ cụm `k3s` + `Multus CNI` + chuỗi 5 VNF + `Prometheus` + `MAPE-K Resource Manager` vẫn có thể tự động dựng mới và chạy kiểm thử trên máy chủ Ubuntu 24.04 của GitHub thông qua workflow `.github/workflows/vnf-cloud-benchmark.yml`:

- **Tự động kích hoạt khi `git push`:** Mỗi khi có thay đổi mã nguồn trong `vnf-k8s-platform/` được đẩy lên nhánh `master`/`main`, GitHub Actions tự động dựng cụm, chạy trọn bộ `benchmarks/01`–`04` và tự commit file CSV mới nhất vào `benchmarks/results/`.
- **Kích hoạt thủ công từ điện thoại / trình duyệt:** Mở tab **Actions** trên GitHub → chọn **VNF-K8s Cloud Deploy & Benchmark** → bấm **Run workflow**. Kết quả bảng số liệu hiển thị trực tiếp ngay tại trang **Job Summary** và lưu thành gói Artifact tải về.
