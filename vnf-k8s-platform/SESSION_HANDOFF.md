# Bàn giao phiên làm việc (SESSION_HANDOFF.md)

Quy định: Mọi tóm tắt phiên làm việc trước phải viết bằng tiếng Việt, đầy đủ, ngắn gọn và súc tích.

## 1. Trạng thái tổng quan và môi trường

- **Git và GitHub:** Đã kết nối `origin` tới `https://github.com/VuongTrann101/Thuctap.git` (nhánh `master`, đồng bộ sạch với `origin/master`).
- **Cloud CI (GitHub Actions):** Pipeline 3 job trong `.github/workflows/vnf-cloud-benchmark.yml` đã chạy xanh 100% ở lần chạy **49009336314** (commit kết quả `ab2bd93`): tự động chạy Benchmark `01`–`05`, `07`, `08` (single-node `k3s` + `Multus`), chạy song song Benchmark `09` trên cụm 3 node `k3d`, chụp ảnh Grafana Dashboard (`06_grafana_dashboard.png`), sinh 8 ảnh PNG + SVG, cập nhật `SUMMARY.md` và đồng bộ trực tiếp vào [Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx](file:///g:/My%20Drive/Thuctap/Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx).
- **Các nâng cấp kiến trúc đã hoàn thành và kiểm chứng trên CI:**
  - Gỡ hoàn toàn `privileged: true` khỏi mọi Pod VNF (`vnf-firewall`, `vnf-router`) bằng CNI `tuning` plugin trong `infra/multus/net-*.yaml` (còn 0 Pod đặc quyền).
  - Đồng bộ L7 `vnf-router -> vnf-lb` qua 100% mặt phẳng dữ liệu Multus (`net-core-pool`, `10.10.3.x`) dùng RBAC `vnf-router-sa` và nạp lại HAProxy không rớt kết nối (`-sf`).
  - Tách độc lập ngưỡng và trần co giãn trong `resource-manager/controller.py` (`LB_TARGET_RPS_PER_POD=400`, `MAX_LB_REPLICAS=3`; `BACKEND_TARGET_RPS_PER_POD=200`, `MAX_BACKEND_REPLICAS=4`).
  - Nâng cấp Prometheus sang `PersistentVolumeClaim` (`prometheus-data-pvc`, `512Mi`) kèm 4 luật cảnh báo (`alerts.yml`), và bật chế độ Viewer ẩn danh trên Grafana để tự động chụp ảnh thực tế.
  - Sửa lỗi chuỗi `000000` trong `07-bench-security-mitigation.sh`, bổ sung chương trình C `xdp_filter.c` + Benchmark `08` (`eBPF/XDP` vs `iptables`) và Benchmark `09` (cụm 3 node `k3d`).

## 2. Kết quả thực nghiệm mới nhất (Run 49009336314)

- **Kiểm chứng SFC và bảo mật (`01-verify-sfc.sh`):** Đạt đủ kiểm tra chuỗi SFC 3 chặng, chặn Telnet 23, HTTP 200, TLS 1.3, chặn IP đen `10.10.1.250`, giới hạn ICMP flood và cô lập Management Plane bằng `NetworkPolicy`.
- **QoS `tc (TBF)` (`02-bench-qos-throughput.sh`):**
  - TCP: Không giới hạn đạt 6,182.24 Mbps; ngưỡng 50 Mbps đo 49.54 / 47.81 Mbps; ngưỡng 10 Mbps đo 9.83 / 9.52 Mbps.
  - UDP (luồng 20 Mbps): Ngưỡng 50 Mbps đạt 20.00 Mbps (jitter 0.273 ms, mất gói 0.00%); ngưỡng 10 Mbps đạt jitter 0.744 ms và mất gói 50.80%.
- **Co giãn độc lập MAPE-K (`03-bench-autoscale.sh`):** Đỉnh tải 877.20 RPS; `vnf-lb` co giãn `1 -> 2 -> 3` replica (đúng trần 3) trong khi `vnf-backend` co giãn `1 -> 2 -> 4` (đúng trần 4), sau đó tự thu gọn về `1/1` khi hết tải.
- **Tự phục hồi MTTR (`04-bench-self-healing.sh`):** `vnf-firewall` khôi phục sau **2.52 giây**, `vnf-lb` khôi phục sau **7.92 giây**.
- **Đối sánh 3 chiều (`05-bench-mapek-vs-hpa.sh`):**
  - Kubernetes HPA (CPU): Phản ứng chậm ở giai đoạn đầu (độ trễ khởi phát đạt 3,002.15 ms) trước khi tăng replica LB.
  - Reactive MAPE-K: Mở rộng `LB=3, Backend=3 -> 4` từ giây thứ 10, đỉnh 753.87 RPS, độ trễ ổn định 0.83–2.44 ms (sau mức 15.14 ms lúc bắt đầu).
  - Predictive MAPE-K (EWMA + Trend): Mở rộng chủ động ngay từ giây thứ 5 (`LB=2 -> 3, Backend=2 -> 4`), đỉnh 859.97 RPS, độ trễ duy trì thấp 0.88–52.16 ms.
- **Tự phòng thủ vòng kín Mini-SOAR (`07-bench-security-mitigation.sh`):** Phát hiện burst quét cổng TCP/23 từ `10.10.1.200` và tự động chặn hoàn toàn sau **1.44 giây** (mã HTTP `000`), khách hợp lệ vẫn nhận HTTP 200.
- **So sánh eBPF/XDP và iptables (`08-bench-xdp-vs-iptables.sh`):** Biên dịch `xdp_filter.c` sạch, cả `iptables` và `ebpf_xdp` đều chặn được cổng 23 và IP đen; trên cặp `veth` ảo chế độ `xdpgeneric` đạt 20,728.32 Mbps (CPU 100.04%) so với `iptables` 32,640.47 Mbps (CPU 100.24%) do `xdpgeneric` vẫn qua `sk_buff` ảo khi không có NIC phần cứng.
- **Cụm 3 node và Worker Failover (`09-bench-multinode-failover.sh`):** Tắt cứng node `k3d-vnf-3node-agent-0`, Deployment `vnf-backend-ha` tự động chuyển sang node dự phòng `k3d-vnf-3node-agent-1` và khôi phục HTTP 200 sau **24.51 giây** (`RECOVERED`).

## 3. Hạn chế còn tồn tại khách quan (chương 4.2)

- Multus + SR-IOV/DPDK hoặc XDP Native Driver trên phần cứng NIC thật (chưa có môi trường card mạng vật lý; phần mềm đang dùng bridge CNI và `xdpgeneric`).
- Phân tán đa node full-stack với BGP/EVPN (cụm 3 node hiện kiểm chứng Node Failover trên `k3d`, chưa chạy chuỗi Multus VNF liên máy chủ vật lý).

## 4. Việc tiếp theo

1. Mở [Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx](file:///g:/My%20Drive/Thuctap/Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx) bằng Word, bấm `Ctrl+A` rồi `F9` để cập nhật số trang Mục lục, và điền tên Giảng viên hướng dẫn cùng tháng/năm trên trang bìa.
2. Chuẩn bị slide bảo vệ đồ án sử dụng 8 ảnh PNG trong `vnf-k8s-platform/benchmarks/results/charts/` (đã có sẵn ảnh chụp thực tế Grafana `06_grafana_dashboard.png` và biểu đồ `05_xdp_vs_iptables.png`).
