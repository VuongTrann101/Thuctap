# 03. Bộ câu hỏi phản biện và bảo vệ đồ án

Dưới đây là 10 câu hỏi trọng tâm mà hội đồng thường đặt ra với đề tài **Ảo hóa và quản lý tài nguyên VNF trên Kubernetes**, kèm gợi ý trả lời bám sát hệ thống thực tế của đồ án.

---

### Câu 1: Tại sao chọn Kubernetes (k3s) để triển khai VNF thay vì OpenStack như mô hình NFV truyền thống?

OpenStack ảo hóa dựa trên máy ảo (VM) qua Hypervisor, nên mỗi VNF phải mang theo một hệ điều hành khách riêng, tiêu tốn nhiều RAM/CPU và thời gian khởi động hoặc khôi phục sự cố thường mất hàng chục giây đến vài phút.

Ngược lại, Kubernetes quản lý container (CNF) dùng chung nhân Linux, cô lập qua `Network Namespace` và `cgroups`:
- Giảm đáng kể chi phí tài nguyên, chạy mượt cả cụm trên vài GB RAM.
- Thời gian tự phục hồi và mở rộng chỉ tính bằng vài giây, phù hợp với yêu cầu mạng viễn thông linh hoạt như mạng lõi 5G Cloud-Native.

---

### Câu 2: Trong Kubernetes mặc định chỉ có một card mạng eth0, làm sao tách riêng mạng quản trị và mạng dữ liệu?

Hệ thống tích hợp Multus CNI làm meta-plugin đứng trước Flannel. Khi một Pod VNF được khởi tạo:
- Card `eth0` nối vào mạng Flannel mặc định (**Management Plane**) để phục vụ Kubernetes API, CoreDNS và Prometheus thu thập chỉ số.
- Các card `net1`, `net2` được Multus gắn thêm thông qua `NetworkAttachmentDefinition` (`net-access`, `net-mid`, `net-core`, `net-core-pool`) để tạo **Data Plane** tách biệt hoàn toàn. Nhờ đó lưu lượng người dùng đi tuần tự từ Client qua Firewall, Router rồi đến Server mà không làm nghẽn kênh quản trị.

---

### Câu 3: Khi định tuyến gói tin qua nhiều card mạng ảo trong Linux, tại sao phải đặt rp_filter=0?

`rp_filter` (Reverse Path Filtering) là cơ chế nhân Linux kiểm tra xem gói tin đi vào ở card mạng A có khớp tuyến trả về trên chính card A hay không. Trong mô hình VNF nhiều card mạng phân tầng (`net-access`, `net-mid`, `net-core`), gói tin đi vào ở `net1` nhưng đi ra ở `net2`. Nếu giữ `rp_filter=1`, nhân Linux dễ đánh rớt nhầm gói tin hợp lệ. Do đó cần đặt `rp_filter=0` trên các giao diện Data Plane cùng với `net.ipv4.ip_forward=1`.

---

### Câu 4: Đồ án áp dụng kiến thức môn Cơ sở truyền số liệu ở đâu?

Áp dụng trực tiếp ở cơ chế điều khiển lưu lượng và định hình băng thông (Traffic Shaping / QoS) bằng thuật toán Token Bucket Filter (`tc tbf`) trên giao diện xuất `net2` của vnf-firewall. Thuật toán này giới hạn tốc độ bit trung bình (50 Mbps hoặc 10 Mbps) và kích thước cụm gói tức thời, giúp chống nghẽn phía sau và đảm bảo SLA đường truyền. Kết quả đo bằng `iperf3` cho thấy thông lượng bám sát mức cấu hình.

---

### Câu 5: Kiến thức môn Lí thuyết mật mã được thể hiện ở những lớp nào trong hệ thống?

Thể hiện ở 3 lớp bảo mật thực tế:
1. **Bảo vệ Data Plane:** vnf-lb dùng cặp khóa bất đối xứng RSA 2048-bit và chứng chỉ số X.509 để thiết lập kênh mã hóa TLS 1.3 (`ssl-min-ver TLSv1.3`), chống nghe lén hoặc sửa đổi dữ liệu HTTP.
2. **Bảo vệ Control Plane:** Bộ điều khiển vnf-resource-manager xác thực với Kubernetes API bằng JWT Bearer Token (ServiceAccount) qua kênh TLS có kiểm tra CA Certificate của cụm.
3. **Quản trị hạ tầng đa node:** Xác thực đăng nhập node Linux bằng cặp khóa bất đối xứng SSH Key.

---

### Câu 6: Bộ quản lý tài nguyên tự viết khác gì với HPA có sẵn của Kubernetes?

HPA mặc định của Kubernetes chủ yếu dựa vào mức sử dụng CPU và RAM. Với các VNF hướng vào/ra mạng như Load Balancer hoặc Firewall, khi số kết nối hoặc tốc độ request (RPS) tăng vọt, độ trễ và hàng đợi gói tin tăng rất nhanh trước khi CPU kịp chạm ngưỡng. Bộ điều khiển vnf-resource-manager tự viết theo vòng lặp MAPE-K đọc trực tiếp chỉ số mạng (HTTP/HTTPS RPS và lưu lượng bps trên Firewall) từ Prometheus để phản ứng sớm hơn và điều phối đồng bộ cả vnf-lb lẫn vnf-backend.

---

### Câu 7: Làm sao tránh hiện tượng bật/tắt Pod liên tục (Flapping) khi lưu lượng mạng biến động nhanh?

Bộ điều khiển `controller.py` kết hợp đồng thời 3 cơ chế chống dao động:
1. **Hysteresis (hai ngưỡng tách biệt):** Scale-Out khi tốc độ từ 30 RPS trở lên, nhưng chỉ Scale-In khi giảm xuống dưới hoặc bằng 10 RPS (tạo vùng đệm an toàn 10–30 RPS).
2. **Đếm chuỗi liên tiếp:** Phải vượt ngưỡng 2 chu kỳ liên tiếp (10 giây) mới mở rộng, và giữ mức thấp 4 chu kỳ liên tiếp (20 giây) mới thu gọn để lọc nhiễu tức thời.
3. **Cooldown 25 giây:** Sau mỗi lần thay đổi số lượng Pod, hệ thống tạm khóa quyết định scale mới để các Pod vừa khởi tạo kịp ổn định tải.

---

### Câu 8: Khi vnf-lb co giãn từ 1 lên 4 Pod trên Data Plane, làm sao tránh trùng địa chỉ IP?

Những VNF nằm cố định trên chuỗi đường đi (vnf-firewall, vnf-router) dùng IPAM `static`. Riêng vnf-lb có thay đổi số lượng bản sao động được gán vào `NetworkAttachmentDefinition` mang tên `net-core-pool` dùng IPAM `host-local`, tự động cấp phát IP duy nhất cho từng Pod trong dải 10.10.3.30 – 10.10.3.90.

---

### Câu 9: Cơ chế cô lập tài nguyên cấp hệ điều hành hoạt động ra sao để 1 VNF quá tải không làm sập cả máy chủ?

Kubernetes ánh xạ các thông số `requests` và `limits` trên từng VNF cùng `ResourceQuota` và `LimitRange` của namespace `vnf-system` xuống tham số giới hạn của `cgroups v2` trong nhân Linux (như `cpu.max` và `memory.max`). Nếu một container VNF vượt ngưỡng RAM cho phép, bộ quản lý bộ nhớ nhân Linux (OOM killer) chỉ dừng riêng container đó thay vì ảnh hưởng toàn máy chủ.

---

### Câu 10: Hạn chế của mô hình chạy trên 1 máy WSL2 là gì và hướng mở rộng sang cụm đa node ra sao?

Trên 1 máy WSL2, các Linux bridge (`br-access`, `br-mid`, `br-core`) nằm trong cùng một nhân hệ điều hành nên giao tiếp L2 trực tiếp. Khi mở rộng sang cụm nhiều máy vật lý như kịch bản trong `infra/multi-node-cluster/`, các Pod nằm khác node cần plugin mạng đa node cho Data Plane (chẳng hạn Macvlan/VLAN qua giao diện chung `eth1` hoặc VXLAN / OVN-Kubernetes), và trong môi trường viễn thông hiệu năng cao có thể kết hợp thêm eBPF/XDP hoặc SR-IOV.
