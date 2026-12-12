# Nền tảng ảo hóa và quản lý tài nguyên VNF trên Kubernetes (vnf-k8s-platform)

Dự án đồ án tốt nghiệp: **Xây dựng nền tảng ảo hóa và quản lý tài nguyên cho các chức năng mạng ảo (VNF) dựa trên công nghệ Kubernetes**.

Hệ thống thiết kế theo kiến trúc chuẩn ETSI NFV và hiện đại hóa sang mô hình Cloud-Native Network Functions (CNF) trên k3s. Toàn bộ hạ tầng tách biệt rõ Mặt phẳng Quản trị (Management Plane) và Mặt phẳng Dữ liệu (Data Plane) bằng Multus CNI, tích hợp mã hóa TLS 1.3, điều phối QoS bằng Linux tc, và bộ quản lý tài nguyên tự động theo vòng lặp MAPE-K kết hợp Prometheus và Grafana.

---

## 1. Kiến trúc tổng quan và chuỗi dịch vụ mạng (SFC)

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

## 2. Gắn kết 5 môn học nền tảng vào hệ thống

| Môn học | Ứng dụng trực tiếp trong dự án |
| :--- | :--- |
| Mạng máy tính | Định tuyến L3 tĩnh qua 3 phân đoạn mạng (10.10.1.0/24, 10.10.2.0/24, 10.10.3.0/24), tường lửa iptables trạng thái, cân bằng tải L4/L7 với HAProxy và tách mạng qua Multus CNI. |
| Hệ điều hành | Ảo hóa cấp nhân Linux gồm Network Namespace cô lập card mạng từng VNF, cgroups v2 giới hạn CPU/RAM qua ResourceQuota và LimitRange, netfilter và tc trong kernel. |
| Cơ sở truyền số liệu | Điều khiển lưu lượng và định hình băng thông bằng bộ lọc Token Bucket (tc tbf), đo thông lượng thực tế bằng iperf3, kiểm soát nghẽn trên Data Plane. |
| Lí thuyết mật mã | Mã hóa kênh truyền TLS 1.3 cùng chứng chỉ X.509 RSA-2048 tại vnf-lb; xác thực bất đối xứng bằng SSH Key cho node và ServiceAccount Token kèm TLS CA cho Resource Manager. |
| Hệ thống viễn thông | Áp dụng mô hình ETSI NFV (NFVI là k3s + Multus, VNF là Firewall/Router/LB, MANO là Resource Manager), nối chuỗi dịch vụ SFC và tự phục hồi sự cố. |

---

## 3. Cấu trúc thư mục dự án

- `scripts/`: Script đồng bộ mã nguồn sang WSL2 (`sync-to-wsl.ps1`), triển khai toàn hệ thống (`deploy-all-wsl.sh`) và trình diễn bảo vệ (`live-demo.sh`).
- `infra/`: Kịch bản cài k3s và Multus CNI trên WSL2 (`wsl-single-node/`), mở rộng cụm 3 node (`multi-node-cluster/`), định nghĩa mạng Multus (`multus/`) và cô lập tài nguyên (`governance/`).
- `vnfs/`: Mã nguồn Dockerfile, entrypoint, exporter và YAML cho vnf-firewall, vnf-router, vnf-lb, vnf-backend và vnf-tools.
- `monitoring/`: Cấu hình Prometheus tự động phát hiện Pod và Grafana kèm Dashboard dựng sẵn.
- `resource-manager/`: Bộ điều khiển co giãn tự động theo vòng lặp MAPE-K bằng Python nhẹ.
- `benchmarks/`: Bộ script kiểm thử `01`–`05`, script vẽ biểu đồ `06-generate-charts.py` và kết quả lưu tại `benchmarks/results/`.
- `docs/`: Tài liệu tiếng Việt giải thích chi tiết từ cơ bản phục vụ học tập và bảo vệ đồ án.

---

## 4. Hướng dẫn chạy nhanh trên WSL2 Ubuntu

Từ PowerShell trên Windows:

```powershell
powershell -ExecutionPolicy Bypass -File ".\vnf-k8s-platform\scripts\sync-to-wsl.ps1"
wsl -d Ubuntu -u root --cd ~ -- bash ~/vnf-k8s-platform/scripts/deploy-all-wsl.sh
```

Sau khi triển khai xong:

- Grafana Dashboard: `http://localhost:30300` (tài khoản `admin` / `admin123`)
- Prometheus UI: `http://localhost:30090`
- Chạy bộ kiểm thử thực nghiệm trong WSL2:

```bash
bash ~/vnf-k8s-platform/benchmarks/01-verify-sfc.sh
bash ~/vnf-k8s-platform/benchmarks/02-bench-qos-throughput.sh
bash ~/vnf-k8s-platform/benchmarks/03-bench-autoscale.sh
bash ~/vnf-k8s-platform/benchmarks/04-bench-self-healing.sh
bash ~/vnf-k8s-platform/benchmarks/05-bench-mapek-vs-hpa.sh
```

---

## 5. Tự động hóa triển khai và thực nghiệm trên Cloud (GitHub Actions)

Khi tắt máy tính cá nhân, toàn bộ cụm k3s, Multus CNI, chuỗi 5 VNF, Prometheus và MAPE-K Resource Manager vẫn tự động dựng mới và chạy kiểm thử trên máy chủ Ubuntu 24.04 của GitHub qua workflow `.github/workflows/vnf-cloud-benchmark.yml`.

- **Tự động khi push:** Mỗi khi đẩy thay đổi mã nguồn trong `vnf-k8s-platform/` lên nhánh `master` hoặc `main`, GitHub Actions tự dựng cụm, chạy trọn bộ kiểm thử, vẽ biểu đồ và tự commit kết quả vào `benchmarks/results/`.
- **Kích hoạt thủ công:** Mở tab Actions trên GitHub, chọn **VNF-K8s Cloud Deploy & Benchmark**, rồi bấm **Run workflow**. Kết quả hiển thị trực tiếp tại Job Summary và lưu thành gói Artifact tải về.
