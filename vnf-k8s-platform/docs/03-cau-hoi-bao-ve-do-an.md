# 03. Bộ Câu Hỏi Phản Biện & Bảo Vệ Đồ Án Trước Hội Đồng

Dưới đây là 10 câu hỏi phổ biến nhất mà giảng viên hướng dẫn hoặc hội đồng chấm đồ án tốt nghiệp thường hỏi về chủ đề **Ảo hóa & Quản lý tài nguyên VNF trên Kubernetes**, kèm câu trả lời bám sát chính hệ thống bạn đã triển khai.

---

### Câu 1: Tại sao em chọn Kubernetes (`k3s`) để triển khai VNF thay vì OpenStack như mô hình NFV truyền thống?
**Trả lời:**
OpenStack là nền tảng ảo hóa dựa trên **máy ảo (VM)** thông qua Hypervisor (KVM), mỗi VNF cần một hệ điều hành khách riêng nên rất nặng RAM/CPU và thời gian khởi động/khôi phục khi gặp sự cố thường tính bằng **chục giây đến vài phút**. Ngược lại, Kubernetes quản lý **Container (Cloud-Native Network Function - CNF)** dùng chung nhân Linux và cô lập qua `Network Namespace` + `cgroups`, giúp:
- Giảm chi phí tài nguyên trên cùng phần cứng (chạy mượt cả cụm trên vài GB RAM).
- Thời gian tự phục hồi (*Self-healing*) và mở rộng (*Auto-scaling*) chỉ mất **vài giây**, đáp ứng tốt hơn yêu cầu dịch vụ mạng linh hoạt (như mạng lõi 5G Cloud-Native hiện nay).

### Câu 2: Trong Kubernetes mặc định chỉ có 1 card mạng `eth0`, làm sao em tách riêng mạng quản trị và mạng dữ liệu cho VNF?
**Trả lời:**
Em tích hợp **Multus CNI** làm meta-plugin đứng trước Flannel. Khi một Pod VNF được tạo:
- `eth0` luôn nối vào mạng Flannel mặc định (**Management Plane** — phục vụ K8s API, DNS, Prometheus thu thập metric).
- Các card `net1`, `net2` được Multus gắn thêm thông qua các `NetworkAttachmentDefinition` (`net-access`, `net-mid`, `net-core`, `net-core-pool`) tạo thành **Data Plane** tách biệt hoàn toàn. Nhờ đó lưu lượng dữ liệu khách hàng đi tuần tự qua chuỗi `Client → Firewall → Router → Server` mà không làm ảnh hưởng đến đường điều khiển cụm.

### Câu 3: Khi định tuyến gói tin qua nhiều card mạng ảo trong Linux (`vnf-firewall`, `vnf-router`), tại sao phải cấu hình `rp_filter=0`?
**Trả lời:**
`rp_filter` (*Reverse Path Filtering*) là cơ chế của nhân Linux kiểm tra xem gói tin đi vào ở card mạng A có khớp đường trả về trên chính card A hay không. Trong mô hình VNF có nhiều card mạng và đường định tuyến phân tầng (`net-access` ↔ `net-mid` ↔ `net-core`), gói tin đi vào `net1` và đi ra `net2`; nếu bật `rp_filter=1` (chế độ strict), nhân Linux có thể đánh rớt nhầm gói tin hợp lệ. Vì vậy cần đặt `rp_filter=0` trên các giao diện Data Plane và bật `net.ipv4.ip_forward=1`.

### Câu 4: Đồ án có áp dụng kiến thức môn Cơ sở truyền số liệu không? Áp dụng ở đâu?
**Trả lời:**
Có, ở cơ chế **điều khiển lưu lượng & định hình băng thông (Traffic Shaping / QoS)** bằng **Token Bucket Filter (`tc tbf`)** của Linux Traffic Control trên giao diện xuất `net2` của `vnf-firewall`. Thuật toán thùng chứa token (*Token Bucket*) giới hạn tốc độ bit trung bình (ví dụ 50 Mbps hoặc 10 Mbps) và kích thước cụm gói tức thời (*burst*), giúp chống nghẽn đường truyền phía sau và đảm bảo SLA băng thông cho từng luồng dịch vụ. Kết quả đo `iperf3` cho thấy thông lượng thực tế bám sát ngưỡng cấu hình.

### Câu 5: Kiến thức môn Lí thuyết mật mã được thể hiện ở những chỗ nào trong hệ thống?
**Trả lời:**
Thể hiện ở 3 lớp bảo mật thực tế:
1. **Bảo vệ dữ liệu trên Data Plane:** `vnf-lb` sử dụng cặp khóa bất đối xứng **RSA 2048-bit** và chứng chỉ số **X.509** để thiết lập kênh mã hóa **TLS 1.3** (`ssl-min-ver TLSv1.3`) bảo vệ toàn bộ dữ liệu HTTP qua chuỗi dịch vụ trước nguy cơ nghe lén/sửa đổi trên mạng.
2. **Bảo vệ Control Plane:** Bộ điều khiển `vnf-resource-manager` xác thực với Kubernetes API Server bằng **JWT Bearer Token** (`ServiceAccount`) trên kênh mã hóa TLS xác minh bằng **CA Certificate** của cụm.
3. **Quản trị hạ tầng đa node:** Xác thực đăng nhập node Linux bằng khóa bất đối xứng **SSH Key**.

### Câu 6: Bộ quản lý tài nguyên em tự viết khác gì với HPA (Horizontal Pod Autoscaler) có sẵn của Kubernetes?
**Trả lời:**
HPA mặc định của Kubernetes chỉ scale tốt theo **CPU và RAM**. Tuy nhiên với VNF (như Load Balancer hay Firewall), khi lưu lượng gói tin/request (RPS hoặc bps) tăng đột biến, độ trễ và hàng đợi mạng có thể tăng rất nhanh *trước khi* CPU kịp chạm ngưỡng 80%. Bộ `vnf-resource-manager` tự viết theo kiến trúc **MAPE-K** đọc trực tiếp **chỉ số mạng (HTTP/HTTPS RPS & Firewall Data Plane bps)** từ Prometheus để phản ứng sớm và điều phối đồng bộ cả `vnf-lb` lẫn `vnf-backend`.

### Câu 7: Làm sao em tránh hiện tượng bật/tắt Pod liên tục (Flapping / Oscillation) khi lưu lượng mạng dao động nhanh?
**Trả lời:**
Em áp dụng đồng thời **3 kỹ thuật chống dao động** trong `controller.py`:
1. **Hysteresis (2 ngưỡng tách biệt):** Chỉ Scale-Out khi `RPS >= 30`, nhưng chỉ Scale-In khi `RPS <= 10` (có vùng đệm an toàn từ 10 đến 30).
2. **Consecutive Streaks (Đếm chuỗi liên tiếp):** Phải vượt ngưỡng 2 chu kỳ liên tiếp (10s) mới Scale-Out, và dưới ngưỡng 4 chu kỳ liên tiếp (20s) mới Scale-In để lọc nhiễu tức thời.
3. **Cooldown Window (25 giây):** Sau mỗi lần thay đổi số lượng bản sao, hệ thống tạm khóa quyết định scale mới để các Pod mới khởi động xong và ổn định tải.

### Câu 8: Khi `vnf-lb` scale từ 1 lên 4 Pod trên Data Plane, làm sao các Pod không bị trùng địa chỉ IP?
**Trả lời:**
Với các VNF đơn lẻ cố định đường đi (`vnf-firewall`, `vnf-router`), em dùng IPAM `static`. Còn với `vnf-lb` có khả năng co giãn số lượng bản sao động, em tách riêng một `NetworkAttachmentDefinition` là `net-core-pool` sử dụng IPAM **`host-local`**, cấp phát tự động địa chỉ IP duy nhất cho từng Pod trong dải `10.10.3.30 – 10.10.3.90`.

### Câu 9: Cơ chế cô lập tài nguyên cấp hệ điều hành trong Kubernetes hoạt động ra sao để 1 VNF bị tấn công không làm sập cả máy chủ?
**Trả lời:**
Kubernetes chuyển cấu hình `requests`/`limits` trên từng VNF và `ResourceQuota`/`LimitRange` trên namespace `vnf-system` thành các tham số giới hạn của **`cgroups v2`** trong nhân Linux (`cpu.max` giới hạn thời gian CPU, `memory.max` giới hạn RAM). Nếu một VNF tiêu thụ vượt mức `limits.memory`, nhân Linux (`OOM killer`) sẽ chỉ xử lý riêng container đó thay vì làm treo toàn bộ máy chủ hay ảnh hưởng các VNF khác.

### Câu 10: Hạn chế hiện tại của mô hình chạy trên 1 máy WSL2 là gì và hướng mở rộng sang cụm thật như thế nào?
**Trả lời:**
Trên 1 máy WSL2, các Linux bridge (`br-access`, `br-mid`, `br-core`) nằm trong cùng một nhân hệ điều hành nên giao tiếp L2 trực tiếp. Khi mở rộng lên **cụm đa node (Lab/Cloud)** đã chuẩn bị sẵn trong `infra/multi-node-cluster/`, các Pod nằm khác node vật lý sẽ cần plugin mạng đa node cho Data Plane (như **Macvlan/VLAN trên card mạng nội bộ chung `eth1`**, hoặc **VXLAN / OVN-Kubernetes**), đồng thời có thể bổ sung **eBPF/XDP** để tăng tốc xử lý gói tin và **SR-IOV** cho môi trường viễn thông hiệu năng cao.
