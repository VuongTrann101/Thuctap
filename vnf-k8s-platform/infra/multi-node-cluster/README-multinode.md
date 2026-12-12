# Hướng Dẫn Triển Khai Trên Cụm 3 Node (Lab Trường / Azure / VPS)

Khi bạn có **3 máy ảo Ubuntu Server** (ví dụ: `master` `10.0.0.10`, `worker-1` `10.0.0.11`, `worker-2` `10.0.0.12`), toàn bộ mã nguồn của đồ án này chạy lại y nguyên theo các bước sau:

## 1. Mở Cổng Tường Lửa Nội Bộ Giữa 3 Node
Đảm bảo 3 VM thông mạng với nhau (`ping` được IP nội bộ) và mở các cổng:
- `6443/tcp`: Kubernetes API Server (trên Master)
- `10250/tcp`: Kubelet metrics (tất cả node)
- `8472/udp`: Flannel VXLAN overlay (tất cả node)
- `30090/tcp`, `30300/tcp`: NodePort cho Prometheus & Grafana

## 2. Cài Đặt Cụm `k3s` 3 Node
1. Trên **Master**:
   ```bash
   sudo bash infra/multi-node-cluster/01-install-master.sh 10.0.0.10
   ```
   Lệnh sẽ in ra chuỗi `K3S_URL` và `NODE_TOKEN`.
2. Trên **Worker-1** và **Worker-2**:
   ```bash
   sudo bash infra/multi-node-cluster/02-install-worker.sh https://10.0.0.10:6443 <NODE_TOKEN>
   ```
3. Kiểm tra lại trên Master:
   ```bash
   kubectl get nodes -o wide
   ```

## 3. Lưu Ý Quan Trọng Về Data Plane Khi Chạy Đa Node (Multi-Node Multus)
- Trên **1 node WSL2**, plugin `bridge` của Multus tạo các Linux bridge (`br-access`, `br-mid`, `br-core`) trong cùng 1 nhân Linux nên mọi VNF đều nối L2 được với nhau.
- Khi chuyển sang **3 node vật lý/VM khác nhau**, nếu Pod ở `worker-1` cần nối Data Plane sang Pod ở `worker-2`:
  - Cách 1 (đơn giản cho Lab): Gắn nhãn `nodeSelector` để chuỗi Data Plane (`traffic-client`, `vnf-firewall`, `vnf-router`, `vnf-iperf-server`) chạy trên cùng 1 worker hoặc dùng card mạng L2 chung (VLAN/macvlan trên giao diện `eth1` nội bộ giữa 2 worker).
  - Cách 2 (chuẩn sản xuất đa node): Đổi `"type": "bridge"` trong `infra/multus/net-*.yaml` sang `"type": "macvlan"` với `"master": "eth1"` (card mạng Data Plane chung của các VM) hoặc dùng VXLAN tunnel / OVN-Kubernetes.

## 4. Build & Phân Phối Image Docker Cho Các Worker
Trên cả Master và Worker, chạy `bash vnfs/build-images.sh` (hoặc đẩy image lên Docker Hub / GitHub Container Registry và sửa `imagePullPolicy: IfNotPresent`), sau đó chạy `kubectl apply` các thư mục `infra/governance/`, `infra/multus/`, `vnfs/`, `monitoring/`, `resource-manager/`.
