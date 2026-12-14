#!/usr/bin/env bash
set -euo pipefail

echo "[vnf-router] Waiting for Multus interfaces net1 and net2..."
for i in $(seq 1 150); do
    if ip link show net1 >/dev/null 2>&1 && ip link show net2 >/dev/null 2>&1; then
        break
    fi
    sleep 0.2
done

ip link show net1 >/dev/null
ip link show net2 >/dev/null

echo "[vnf-router] Verifying L3 IP forwarding and rp_filter (configured via CNI tuning)..."
sysctl -w net.ipv4.ip_forward=1 >/dev/null 2>&1 || true
sysctl -w net.ipv4.conf.all.rp_filter=0 >/dev/null 2>&1 || true
sysctl -w net.ipv4.conf.default.rp_filter=0 >/dev/null 2>&1 || true
sysctl -w net.ipv4.conf.net1.rp_filter=0 >/dev/null 2>&1 || true
sysctl -w net.ipv4.conf.net2.rp_filter=0 >/dev/null 2>&1 || true
IP_FWD=$(cat /proc/sys/net/ipv4/ip_forward 2>/dev/null || echo "0")
echo "[vnf-router] Kernel ip_forward=${IP_FWD}"
[ "$IP_FWD" = "1" ]

echo "[vnf-router] Adding return route to Access subnet (10.10.1.0/24 via vnf-firewall 10.10.2.10)..."
ip route replace 10.10.1.0/24 via 10.10.2.10 dev net1

DNS_IP=$(awk '/^nameserver/{print $2; exit}' /etc/resolv.conf)
DNS_IP="${DNS_IP:-10.43.0.10}"
echo "[vnf-router] Using CoreDNS resolver fallback: ${DNS_IP}"

cat <<EOF >/etc/haproxy/haproxy.cfg
global
    maxconn 2048
    log stdout format raw local0 warning

defaults
    mode tcp
    log global
    timeout connect 3s
    timeout client  30s
    timeout server  30s

resolvers k8s
    nameserver dns1 ${DNS_IP}:53
    resolve_retries 3
    timeout resolve 1s
    timeout retry   1s
    hold valid      5s

frontend vip_http
    bind 10.10.3.20:8080
    default_backend vnf_lb_http

frontend vip_https
    bind 10.10.3.20:8443
    default_backend vnf_lb_https

backend vnf_lb_http
    balance roundrobin
    server lb_svc vnf-lb-svc.vnf-system.svc.cluster.local:8080 resolvers k8s resolve-prefer ipv4 init-addr last,libc,none

backend vnf_lb_https
    balance roundrobin
    server lb_svc_tls vnf-lb-svc.vnf-system.svc.cluster.local:8443 resolvers k8s resolve-prefer ipv4 init-addr last,libc,none
EOF

echo "[vnf-router] Starting L4 VIP forwarder (HAProxy) on 10.10.3.20:8080 & :8443..."
haproxy -f /etc/haproxy/haproxy.cfg -D -p /tmp/haproxy.pid

echo "[vnf-router] Starting Prometheus exporter & Multus LB endpoint sync on :9102..."
exec python3 /usr/local/bin/exporter.py
