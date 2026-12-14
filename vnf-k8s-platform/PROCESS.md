# Tiến trình toàn bộ dự án (PROCESS.md)

> File này lưu trữ <span style="color:#3b82f6">tiến trình tổng thể của đồ án</span> từ đầu đến hiện tại. Đầu mỗi phiên đọc file này để biết đồ án đã làm tới đâu; cuối mỗi phiên cập nhật ngắn gọn, đầy đủ bằng tiếng Việt.

---

## 1. Trạng thái hiện tại

- <span style="color:#3b82f6">Git và GitHub:</span> Đồng bộ nhánh `master` với `https://github.com/VuongTrann101/Thuctap.git`.
- <span style="color:#3b82f6">Cloud CI (GitHub Actions):</span> Pipeline 3 job trong `.github/workflows/vnf-cloud-benchmark.yml` đạt xanh 100% ở lần chạy <span style="color:#3b82f6">Run 49009336314</span> (commit kết quả `ab2bd93`), tự chạy đủ bộ benchmark `01`–`09`, chụp ảnh Grafana thật, vẽ 8 ảnh PNG + SVG và đồng bộ trực tiếp vào [Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx](file:///g:/My%20Drive/Thuctap/Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx).
- <span style="color:#3b82f6">Báo cáo Word tốt nghiệp:</span> Đã kiểm định tự động đạt 0 lỗi `[Đang chờ]`, 0 đại từ `em`, đủ mục `3.6.5`–`3.6.8`, `4.2`–`4.3` và toàn bộ `Hình 3.1`–`Hình 3.8`.

---

## 2. Lộ trình và tiến trình toàn bộ đồ án

### Giai đoạn 1 — Hạ tầng k3s, Multus CNI và chuỗi dịch vụ mạng SFC
- [x] Dựng cụm <span style="color:#3b82f6">Kubernetes k3s</span> và tách biệt <span style="color:#3b82f6">Management Plane</span> (`Flannel`) với <span style="color:#3b82f6">Data Plane</span> (`Multus CNI`: `10.10.1.0/24`, `10.10.2.0/24`, `10.10.3.0/24`).
- [x] Triển khai chuỗi 5 VNF: `traffic-client` -> `vnf-firewall` (`10.10.1.10`) -> `vnf-router` (`10.10.2.20`) -> `vnf-lb` (`10.10.3.100`, TLS 1.3) -> `vnf-backend`.
- [x] Áp dụng `ResourceQuota`, `LimitRange`, `NetworkPolicy` cô lập Management Plane, chặn `TCP/23`, chặn IP đen `10.10.1.250` và giới hạn ICMP flood.

### Giai đoạn 2 — Giám sát, QoS và quản lý tài nguyên vòng kín MAPE-K
- [x] Triển khai <span style="color:#3b82f6">Prometheus</span> (`:30090`) và <span style="color:#3b82f6">Grafana</span> (`:30300`) thu thập chỉ số VNF theo thời gian thực.
- [x] Xây dựng bộ điều phối <span style="color:#3b82f6">VNF Resource Manager</span> (`resource-manager/controller.py`) chạy vòng lặp <span style="color:#3b82f6">MAPE-K</span> hỗ trợ cả hai chế độ Reactive và Predictive (EWMA + Trend) kèm chống dao động cooldown.
- [x] Tích hợp định hình băng thông <span style="color:#3b82f6">QoS Linux tc (TBF)</span> trên `vnf-firewall` và cơ chế tự phòng thủ vòng kín <span style="color:#3b82f6">Mini-SOAR</span> tự động chặn IP quét cổng.

### Giai đoạn 3 — Quy tắc Agent, Cloud CI và đồng bộ báo cáo Word
- [x] Thiết lập hệ thống quy tắc 3 tầng `AGENTS.md` (gốc, dự án và 7 thư mục con) cùng các skill `.agents/skills/`.
- [x] Tự động hóa triển khai, đo đạc, vẽ biểu đồ PNG/SVG (`06-generate-charts.py`) và cập nhật báo cáo Word (`update-thesis-report.py`) trên <span style="color:#3b82f6">GitHub Actions</span> khi tắt máy.

### Giai đoạn 4 — Nâng cấp 8 hạng mục kiến trúc và thực nghiệm mở rộng
- [x] <span style="color:#3b82f6">Gỡ toàn bộ Pod đặc quyền (`0 privileged pods`):</span> Chuyển `ip_forward` và `rp_filter` vào CNI `tuning` plugin trong `infra/multus/net-*.yaml`.
- [x] <span style="color:#3b82f6">100% L7 Multus Data Plane:</span> `vnf-router` dùng RBAC `vnf-router-sa` đồng bộ động IP `net-core-pool` (`10.10.3.x`) của `vnf-lb` vào HAProxy không rớt kết nối (`-sf`).
- [x] <span style="color:#3b82f6">Co giãn độc lập 2 tầng:</span> Tách riêng ngưỡng và trần cho `vnf-lb` (`400 RPS/Pod`, tối đa 3) và `vnf-backend` (`200 RPS/Pod`, tối đa 4).
- [x] <span style="color:#3b82f6">Prometheus PVC và 4 luật cảnh báo:</span> Gắn `prometheus-data-pvc` (`512Mi`) kèm `alerts.yml`; bật Viewer ẩn danh trên Grafana để chụp ảnh thực tế `06_grafana_dashboard.png`.
- [x] <span style="color:#3b82f6">Lọc gói eBPF/XDP và Cụm 3 node:</span> Viết chương trình C `xdp_filter.c` + Benchmark `08` (`eBPF/XDP` vs `iptables`), Benchmark `09` (tắt cứng Worker trên cụm 3 node `k3d`) và sửa lỗi `000000` ở Benchmark `07`.

### Giai đoạn 5 — Hoàn thiện nộp bài và bảo vệ đồ án (Đang thực hiện)
- [ ] Mở [Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx](file:///g:/My%20Drive/Thuctap/Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx) bằng Word, bấm `Ctrl+A` rồi `F9` cập nhật số trang Mục lục, điền tên Giảng viên hướng dẫn và tháng/năm trang bìa.
- [ ] Soạn <span style="color:#3b82f6">slide bảo vệ đồ án</span> từ bảng số liệu và 8 ảnh PNG trong `vnf-k8s-platform/benchmarks/results/charts/`.
- [ ] Ôn tập trả lời câu hỏi phản biện theo [03-cau-hoi-bao-ve-do-an.md](file:///g:/My%20Drive/Thuctap/vnf-k8s-platform/docs/03-cau-hoi-bao-ve-do-an.md) và diễn tập `scripts/live-demo.sh`.

---

## 3. Kết quả thực nghiệm chuẩn mới nhất (Run 49009336314)

| Kịch bản đo | Kết quả chính đạt được |
| :--- | :--- |
| <span style="color:#3b82f6">01. SFC & Bảo mật</span> | Đạt 7/7 kiểm tra: traceroute 3 chặng, chặn Telnet 23, HTTP 200, TLS 1.3, chặn IP đen `10.10.1.250`, giới hạn ICMP flood, `NetworkPolicy`. |
| <span style="color:#3b82f6">02. QoS tc (TBF)</span> | TCP không giới hạn `6,182.24 Mbps`; ngưỡng 50 Mbps đạt `49.54 / 47.81 Mbps`; ngưỡng 10 Mbps đạt `9.83 / 9.52 Mbps`. UDP 20 Mbps qua 50 Mbps mất gói `0.00%` (jitter `0.273 ms`), qua 10 Mbps mất gói `50.80%`. |
| <span style="color:#3b82f6">03. Co giãn MAPE-K</span> | Đỉnh `877.20 RPS`; `vnf-lb` co giãn `1 -> 2 -> 3` độc lập với `vnf-backend` `1 -> 2 -> 4`, hết tải tự thu về `1/1`. |
| <span style="color:#3b82f6">04. Tự phục hồi MTTR</span> | Xóa nóng `vnf-firewall` hồi phục sau `2.52s`, `vnf-lb` hồi phục sau `7.92s`. |
| <span style="color:#3b82f6">05. Đối sánh 3 chiều</span> | HPA CPU trễ khởi phát `3,002.15 ms`; Reactive MAPE-K mở rộng từ giây 10 (đỉnh `753.87 RPS`, trễ `0.83–2.44 ms`); Predictive MAPE-K mở rộng sớm ngay giây 5 (đỉnh `859.97 RPS`). |
| <span style="color:#3b82f6">07. Mini-SOAR</span> | Tự động phát hiện burst `TCP/23` từ `10.10.1.200` và chặn hoàn toàn sau `1.44s` (mã HTTP `000`), khách hợp lệ giữ nguyên HTTP `200`. |
| <span style="color:#3b82f6">08. eBPF/XDP vs iptables</span> | Biên dịch `xdp_filter.c` sạch, cả 2 đều chặn được cổng 23 và IP đen; `xdpgeneric` trên `veth` đạt `20,728.32 Mbps` so với `iptables` `32,640.47 Mbps`. |
| <span style="color:#3b82f6">09. Cụm 3 node k3d</span> | Tắt cứng `k3d-vnf-3node-agent-0`, Pod `vnf-backend-ha` tự chuyển sang `k3d-vnf-3node-agent-1` và khôi phục HTTP `200` sau `24.51s`. |

---

## 4. Hạn chế khách quan còn tồn tại (Chương 4.2)

- <span style="color:#3b82f6">Phần cứng mạng chuyên dụng:</span> Chưa có NIC vật lý hỗ trợ `SR-IOV`, `DPDK` hoặc `XDP Native Driver` (hiện đang dùng `bridge CNI` và `xdpgeneric`).
- <span style="color:#3b82f6">Đa node liên máy chủ vật lý:</span> Cụm 3 node đã kiểm chứng chịu lỗi Worker trên `k3d`, chưa triển khai chuỗi `Multus VNF` phân tán qua nhiều máy chủ vật lý kèm `BGP/EVPN`.
