# Nền tảng ảo hóa và quản lý tài nguyên VNF trên Kubernetes (vnf-k8s-platform)

Dự án đồ án tốt nghiệp: <span style="color:#3b82f6">Xây dựng nền tảng ảo hóa và quản lý tài nguyên cho các chức năng mạng ảo (VNF) dựa trên công nghệ Kubernetes</span>.

> Theo dõi tiến trình toàn bộ đồ án và số liệu thực nghiệm mới nhất tại [PROCESS.md](PROCESS.md).

Hệ thống thiết kế theo kiến trúc chuẩn <span style="color:#3b82f6">ETSI NFV</span> và hiện đại hóa sang mô hình <span style="color:#3b82f6">Cloud-Native Network Functions (CNF)</span> trên `k3s`. Toàn bộ hạ tầng tách biệt rõ <span style="color:#3b82f6">Mặt phẳng Quản trị (Management Plane)</span> và <span style="color:#3b82f6">Mặt phẳng Dữ liệu (Data Plane)</span> bằng `Multus CNI` (với `0` Pod đặc quyền nhờ CNI `tuning`), tích hợp mã hóa <span style="color:#3b82f6">TLS 1.3</span>, định hình <span style="color:#3b82f6">QoS Linux tc</span>, lọc gói <span style="color:#3b82f6">eBPF/XDP</span>, và bộ quản lý tài nguyên tự động theo vòng lặp <span style="color:#3b82f6">MAPE-K</span> kết hợp `Prometheus` (PVC + 4 luật cảnh báo) và `Grafana`.

---

## 1. Kiến trúc tổng quan và chuỗi dịch vụ mạng (<span style="color:#3b82f6">SFC</span>)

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
        FW["vnf-firewall<br/>net1: 10.10.1.10<br/>net2: 10.10.2.10<br/>iptables + tc QoS + XDP"]
        RT["vnf-router<br/>net1: 10.10.2.20<br/>net2: 10.10.3.20<br/>L3 Routing + L7 Multus Sync"]
        IPERF["vnf-iperf-server<br/>net1: 10.10.3.100<br/>(net-core)"]
        LB["vnf-lb (1..3 replicas)<br/>HAProxy HTTP :8080<br/>TLS 1.3 :8443"]
        BE["vnf-backend (1..4 replicas)<br/>NGINX :80"]

        CLI -->|net-access| FW
        FW -->|net-mid| RT
        RT -->|L3/L4 iperf3| IPERF
        RT -->|L7 Multus Pool| LB
        LB --> BE
    end
```

---

## 2. Gắn kết <span style="color:#3b82f6">5 môn học nền tảng</span> vào hệ thống

| Môn học | Ứng dụng trực tiếp trong dự án |
| :--- | :--- |
| <span style="color:#3b82f6">Mạng máy tính</span> | Định tuyến L3 tĩnh qua 3 phân đoạn mạng (`10.10.1.0/24`, `10.10.2.0/24`, `10.10.3.0/24`), tường lửa `iptables` trạng thái, cân bằng tải L4/L7 với `HAProxy` và tách mạng qua `Multus CNI`. |
| <span style="color:#3b82f6">Hệ điều hành</span> | Ảo hóa cấp nhân Linux gồm `Network Namespace` cô lập card mạng từng VNF, `cgroups v2` giới hạn CPU/RAM qua `ResourceQuota` và `LimitRange`, `netfilter`, `tc` và `eBPF/XDP` trong kernel. |
| <span style="color:#3b82f6">Cơ sở truyền số liệu</span> | Điều khiển lưu lượng và định hình băng thông bằng bộ lọc <span style="color:#3b82f6">Token Bucket (`tc tbf`)</span>, đo thông lượng TCP và jitter/mất gói UDP thực tế bằng `iperf3`. |
| <span style="color:#3b82f6">Lí thuyết mật mã</span> | Mã hóa kênh truyền <span style="color:#3b82f6">TLS 1.3</span> cùng chứng chỉ `X.509 RSA-2048` tại `vnf-lb`; xác thực bất đối xứng bằng `SSH Key` và `ServiceAccount Token` kèm `TLS CA` cho Resource Manager và `vnf-router`. |
| <span style="color:#3b82f6">Hệ thống viễn thông</span> | Áp dụng mô hình <span style="color:#3b82f6">ETSI NFV</span> (NFVI là `k3s` + `Multus`, VNF là Firewall/Router/LB, MANO là Resource Manager), nối chuỗi dịch vụ `SFC`, tự phục hồi MTTR và chịu lỗi cụm 3 node. |

---

## 3. Cấu trúc thư mục dự án

- `PROCESS.md`: <span style="color:#3b82f6">Nhật ký tiến trình toàn bộ đồ án</span> theo 5 giai đoạn và bảng số liệu mới nhất.
- `scripts/`: Script đồng bộ WSL2 (`sync-to-wsl.ps1`), triển khai toàn hệ thống (`deploy-all-wsl.sh`), cập nhật báo cáo Word (`update-thesis-report.py`) và trình diễn bảo vệ (`live-demo.sh`).
- `infra/`: Kịch bản cài `k3s` và `Multus CNI` trên WSL2 (`wsl-single-node/`), mở rộng cụm 3 node (`multi-node-cluster/`), định nghĩa mạng Multus kèm CNI `tuning` (`multus/`) và cô lập tài nguyên (`governance/`).
- `vnfs/`: Mã nguồn Dockerfile, entrypoint, exporter, `xdp_filter.c` và YAML cho `vnf-firewall`, `vnf-router`, `vnf-lb`, `vnf-backend` và `vnf-tools`.
- `monitoring/`: Cấu hình `Prometheus` (PVC + 4 luật cảnh báo `alerts.yml`) và `Grafana` kèm Dashboard dựng sẵn.
- `resource-manager/`: Bộ điều khiển co giãn độc lập 2 tầng theo vòng lặp <span style="color:#3b82f6">MAPE-K</span> (Reactive/Predictive) và tự phòng thủ <span style="color:#3b82f6">Mini-SOAR</span>.
- `benchmarks/`: Bộ script kiểm thử `01`–`05`, `07` (Mini-SOAR), `08` (eBPF/XDP), `09` (cụm 3 node `k3d`), vẽ biểu đồ `06-generate-charts.py` và kết quả lưu tại `benchmarks/results/`.
- `docs/`: Tài liệu tiếng Việt giải thích chi tiết từ cơ bản phục vụ học tập và bảo vệ đồ án.

---

## 4. Hướng dẫn chạy nhanh trên WSL2 Ubuntu

Từ PowerShell trên Windows:

```powershell
powershell -ExecutionPolicy Bypass -File ".\vnf-k8s-platform\scripts\sync-to-wsl.ps1"
wsl -d Ubuntu -u root --cd ~ -- bash ~/vnf-k8s-platform/scripts/deploy-all-wsl.sh
```

Sau khi triển khai xong:

- <span style="color:#3b82f6">Grafana Dashboard:</span> `http://localhost:30300` (tài khoản `admin` / `admin123`, hỗ trợ xem trực tiếp không cần đăng nhập)
- <span style="color:#3b82f6">Prometheus UI:</span> `http://localhost:30090`
- Chạy bộ kiểm thử thực nghiệm trong WSL2:

```bash
bash ~/vnf-k8s-platform/benchmarks/01-verify-sfc.sh
bash ~/vnf-k8s-platform/benchmarks/02-bench-qos-throughput.sh
bash ~/vnf-k8s-platform/benchmarks/03-bench-autoscale.sh
bash ~/vnf-k8s-platform/benchmarks/04-bench-self-healing.sh
bash ~/vnf-k8s-platform/benchmarks/05-bench-mapek-vs-hpa.sh
bash ~/vnf-k8s-platform/benchmarks/07-bench-security-mitigation.sh
bash ~/vnf-k8s-platform/benchmarks/08-bench-xdp-vs-iptables.sh
```

---

## 5. Tự động hóa triển khai và thực nghiệm trên Cloud (<span style="color:#3b82f6">GitHub Actions</span>)

Khi tắt máy tính cá nhân, toàn bộ pipeline <span style="color:#3b82f6">3 job song song</span> trong `.github/workflows/vnf-cloud-benchmark.yml` vẫn tự động dựng cụm `k3s` + `Multus`, chạy kiểm thử `01`–`08`, chạy cụm 3 node `k3d` (`09`), chụp ảnh Grafana thực tế, vẽ biểu đồ PNG/SVG và đồng bộ vào báo cáo Word:

- <span style="color:#3b82f6">Tự động khi push:</span> Mỗi khi đẩy thay đổi mã nguồn trong `vnf-k8s-platform/` lên nhánh `master` hoặc `main`, GitHub Actions tự chạy trọn bộ kiểm thử và commit kết quả mới về `benchmarks/results/`.
- <span style="color:#3b82f6">Kích hoạt thủ công:</span> Mở tab Actions trên GitHub, chọn `VNF-K8s Cloud Deploy & Benchmark`, rồi bấm `Run workflow`. Kết quả hiển thị trực tiếp tại Job Summary và lưu thành gói Artifact tải về.
