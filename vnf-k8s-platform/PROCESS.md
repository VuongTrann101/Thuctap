# Tiến trình toàn bộ dự án (PROCESS.md)

> File này lưu trữ <span style="color:#3b82f6">tiến trình tổng thể của đồ án</span> từ đầu đến hiện tại. Đầu mỗi phiên đọc file này để biết đồ án đã làm tới đâu; cuối mỗi phiên cập nhật ngắn gọn, đầy đủ bằng tiếng Việt.

---

## 1. Trạng thái hiện tại

- <span style="color:#3b82f6">Git và GitHub:</span> Đồng bộ nhánh `master` với `https://github.com/VuongTrann101/Thuctap.git`.
- <span style="color:#3b82f6">Cloud CI (GitHub Actions):</span> Pipeline 3 job trong `.github/workflows/vnf-cloud-benchmark.yml` đạt xanh 100% ở lần chạy <span style="color:#3b82f6">Run 49337063135</span> (commit kết quả `5a035e9`), tự chạy đủ bộ benchmark `01`–`10`, kiểm định `helm lint`, chụp ảnh Grafana thật, vẽ 9 ảnh PNG + SVG và đồng bộ trực tiếp vào [Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx](file:///g:/My%20Drive/Thuctap/Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx).
- <span style="color:#3b82f6">Báo cáo Word tốt nghiệp:</span> Kiểm định tự động đạt 0 lỗi `[Đang chờ]`, 0 đại từ `em`, đủ các mục `3.6.5`–`3.6.9`, `4.2`–`4.3` và toàn bộ `Hình 3.1`–`Hình 3.9`.

---

## 2. Lộ trình và tiến trình toàn bộ đồ án

### Giai đoạn 1 — Hạ tầng k3s, Multus CNI và chuỗi dịch vụ mạng SFC
- [x] Dựng cụm <span style="color:#3b82f6">Kubernetes k3s</span> và tách biệt <span style="color:#3b82f6">Management Plane</span> (`Flannel`) với <span style="color:#3b82f6">Data Plane</span> (`Multus CNI`: `10.10.1.0/24`, `10.10.2.0/24`, `10.10.3.0/24`).
- [x] Triển khai chuỗi 5 VNF: `traffic-client` -> `vnf-firewall` (`10.10.1.10`) -> `vnf-router` (`10.10.2.20`) -> `vnf-lb` (`10.10.3.30–90`, TLS 1.3) -> `vnf-backend` (mTLS `:8443`).
- [x] Áp dụng `ResourceQuota` (mở rộng trần `2Gi/4Gi` RAM, `30` Pod), `LimitRange`, `NetworkPolicy` cô lập Management Plane, chặn `TCP/23`, chặn IP đen `10.10.1.250` và giới hạn ICMP/SYN flood.

### Giai đoạn 2 — Giám sát, QoS và quản lý tài nguyên vòng kín MAPE-K
- [x] Triển khai <span style="color:#3b82f6">Prometheus</span> (`:30090`), <span style="color:#3b82f6">Alertmanager</span> (`:30093`) và <span style="color:#3b82f6">Grafana</span> (`:30300`) thu thập chỉ số VNF theo thời gian thực.
- [x] Xây dựng bộ điều phối <span style="color:#3b82f6">VNF Resource Manager</span> (`resource-manager/controller.py`) chạy vòng lặp <span style="color:#3b82f6">MAPE-K</span> hỗ trợ 3 chế độ: `reactive`, `predictive` (EWMA + Trend) và `seasonal-hybrid` (`Holt-Winters` + `CUSUM`).
- [x] Tích hợp định hình băng thông <span style="color:#3b82f6">QoS Linux tc (TBF)</span> trên `vnf-firewall` và cơ chế tự phòng thủ vòng kín <span style="color:#3b82f6">Mini-SOAR</span>.

### Giai đoạn 3 — Quy tắc Agent, Cloud CI và đồng bộ báo cáo Word
- [x] Thiết lập hệ thống quy tắc 3 tầng `AGENTS.md` (gốc, dự án và 7 thư mục con) cùng các skill `.agents/skills/`.
- [x] Tự động hóa triển khai, đo đạc, vẽ biểu đồ PNG/SVG (`06-generate-charts.py`) và cập nhật báo cáo Word (`update-thesis-report.py`) trên <span style="color:#3b82f6">GitHub Actions</span> khi tắt máy.

### Giai đoạn 4 — Nâng cấp kiến trúc Cloud-Native NFV, eBPF/XDP và cụm đa node
- [x] <span style="color:#3b82f6">Gỡ toàn bộ Pod đặc quyền (`0 privileged pods`):</span> Chuyển `ip_forward` và `rp_filter` vào CNI `tuning` plugin trong `infra/multus/net-*.yaml`.
- [x] <span style="color:#3b82f6">100% L7 Multus Data Plane & Co giãn 2 tầng:</span> `vnf-router` đồng bộ động IP `net-core-pool` của `vnf-lb` vào HAProxy (`-sf`); tách ngưỡng `vnf-lb` (`400 RPS/Pod`, tối đa 3) và `vnf-backend` (`200 RPS/Pod`, tối đa 4).
- [x] <span style="color:#3b82f6">Lọc gói eBPF/XDP và Cụm 3 node:</span> Viết `xdp_filter.c` + Benchmark `08` (`eBPF/XDP` vs `iptables`) và Benchmark `09` (tắt cứng Worker trên cụm 3 node `k3d`).

### Giai đoạn 5 — Chống SPOF, lưu trạng thái, Holt-Winters, phòng thủ L7 DDoS, mTLS & Helm
- [x] <span style="color:#3b82f6">HA Active-Standby & Lưu trạng thái bền vững:</span> Nâng `vnf-resource-manager` lên `2 replicas` dùng Kubernetes `Lease` (`2.32s` failover) + `ConfigMap vnf-rm-state`; lưu bền vững danh sách chặn SOAR + QoS của `vnf-firewall` vào `ConfigMap soar-state` kèm tự gỡ chặn theo <span style="color:#3b82f6">TTL</span>.
- [x] <span style="color:#3b82f6">Giảm sâu thời gian phục hồi MTTR:</span> Tối ưu vòng chờ Multus (`0.2s`), `readinessProbe` (`1s`) và `terminationGracePeriodSeconds: 1` giúp MTTR `vnf-firewall` giảm còn `1.31s` (giảm 48%) và `vnf-lb` còn `5.52s` (giảm 30%).
- [x] <span style="color:#3b82f6">Dự báo tải chu kỳ & phi tuyến:</span> Tích hợp thuật toán <span style="color:#3b82f6">Holt-Winters + CUSUM</span> (`seasonal-hybrid`), giảm `19.47%` sai số MAE so với EWMA trên tải chu kỳ kèm đột biến phi tuyến.
- [x] <span style="color:#3b82f6">Phòng thủ L7 phân tán & Bảo mật đầu-cuối mTLS:</span> Chặn botnet User-Agent/exploit URI (`403`), chống DDoS phân tán nhiều IP giả mạo `X-Forwarded-For` (`429`) và cắt sớm `Slowloris` (`4.01s`) bằng HAProxy Stick-Tables; bật xác thực 2 chiều <span style="color:#3b82f6">mTLS TLS 1.3</span> giữa `vnf-lb` và `vnf-backend:8443` qua CA nội bộ `vnf-ca`.
- [x] <span style="color:#3b82f6">Alertmanager & Helm Chart v2.0:</span> Kết nối 5 luật cảnh báo Prometheus sang `Alertmanager` (`:30093`) và đóng gói quản trị vòng đời chuẩn tại `charts/vnf-k8s-platform/`.

### Giai đoạn 6 — Hoàn thiện nộp bài và bảo vệ đồ án (Đang thực hiện)
- [ ] Mở [Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx](file:///g:/My%20Drive/Thuctap/Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx) bằng Word, bấm `Ctrl+A` rồi `F9` cập nhật số trang Mục lục, điền tên Giảng viên hướng dẫn và tháng/năm trang bìa.
- [ ] Soạn <span style="color:#3b82f6">slide bảo vệ đồ án</span> từ bảng số liệu và 9 ảnh PNG trong `vnf-k8s-platform/benchmarks/results/charts/`.
- [ ] Ôn tập trả lời câu hỏi phản biện theo [03-cau-hoi-bao-ve-do-an.md](file:///g:/My%20Drive/Thuctap/vnf-k8s-platform/docs/03-cau-hoi-bao-ve-do-an.md) và diễn tập `scripts/live-demo.sh`.

---

## 3. Kết quả thực nghiệm chuẩn mới nhất (Run 49337063135)

| Kịch bản đo | Kết quả chính đạt được |
| :--- | :--- |
| <span style="color:#3b82f6">01. SFC & Bảo mật</span> | Đạt 7/7 kiểm tra: traceroute 3 chặng, chặn Telnet 23, HTTP 200, TLS 1.3 -> mTLS Backend, chặn IP đen `10.10.1.250`, giới hạn ICMP/SYN flood, `NetworkPolicy`. |
| <span style="color:#3b82f6">02. QoS tc (TBF)</span> | TCP không giới hạn `6,985.30 Mbps`; ngưỡng 50 Mbps đạt `49.15 / 47.81 Mbps`; ngưỡng 10 Mbps đạt `9.83 / 9.52 Mbps`. UDP 20 Mbps qua 50 Mbps mất gói `0.00%` (jitter `0.014 ms`), qua 10 Mbps mất gói `50.81%`. |
| <span style="color:#3b82f6">03. Co giãn MAPE-K</span> | Bộ điều khiển HA `seasonal-hybrid` tự mở rộng `vnf-lb` `1 -> 2 -> 3` và `vnf-backend` `1 -> 2 -> 4`, hết tải tự thu gọn về `1/1`. |
| <span style="color:#3b82f6">04. Tự phục hồi MTTR</span> | Xóa nóng `vnf-firewall` hồi phục chỉ sau `1.31s` (trước nâng cấp `2.52s`), `vnf-lb` hồi phục sau `5.52s` (trước nâng cấp `7.92s`). |
| <span style="color:#3b82f6">05. Đối sánh 3 chiều</span> | So sánh đầy đủ `k8s_hpa_cpu`, `reactive_mapek` (`LB=3`, `Backend=4`) và `predictive_mapek` trên cùng điều kiện tải. |
| <span style="color:#3b82f6">07. Mini-SOAR</span> | Tự động phát hiện burst `TCP/23` từ `10.10.1.200` và chặn hoàn toàn sau `1.36s` (mã HTTP `000`), khách hợp lệ giữ nguyên HTTP `200`. |
| <span style="color:#3b82f6">08. eBPF/XDP vs iptables</span> | Biên dịch `xdp_filter.c` sạch, cả 2 chặn chính xác cổng 23 và IP đen; `xdpgeneric` đạt `21,721.47 Mbps` so với `iptables` `33,057.60 Mbps`. |
| <span style="color:#3b82f6">09. Cụm 3 node k3d</span> | Tắt cứng `k3d-vnf-3node-agent-0`, Pod `vnf-backend-ha` tự chuyển sang `k3d-vnf-3node-agent-1` và khôi phục HTTP `200` sau `25.79s`. |
| <span style="color:#3b82f6">10. HA, Holt-Winters, L7 & mTLS</span> | Đạt 7/7: mTLS từ chối không cert (`HTTP 400`) & cấp header `TLSv1.3-mTLS`; khôi phục `soar-state` sau xóa nóng + tự gỡ ban TTL (`000 -> 200`); HA Lease tiếp quản sau `2.32s`; `Holt-Winters + CUSUM` giảm `19.47%` MAE (`56.99` vs `70.77`); chặn L7 botnet (`403`), DDoS đa IP (`429x35`) & cắt `Slowloris` sau `4.01s`; `Alertmanager` active + `helm lint` đạt 9 tài nguyên. |

---

## 4. Hạn chế khách quan còn tồn tại (Chương 4.2)

- <span style="color:#3b82f6">Phần cứng mạng tăng tốc Data Plane:</span> Môi trường máy ảo đám mây và WSL2 chưa có NIC vật lý hỗ trợ `SR-IOV`, `DPDK` hoặc `XDP Native/Offload` (hiện đang dùng `bridge CNI` và `xdpgeneric`).
- <span style="color:#3b82f6">Đa máy chủ vật lý & Active-Active L3:</span> Cụm 3 node đã kiểm chứng chịu lỗi Worker trên `k3d`, chưa nối chuỗi `Multus L2/L3` xuyên nhiều máy chủ vật lý kèm `BGP/EVPN` hoặc cặp tường lửa song song `Keepalived VRRP + conntrackd`.
