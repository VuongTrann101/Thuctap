#!/usr/bin/env bash
set -euo pipefail

echo "[vnf-firewall] Waiting for Multus interfaces net1 and net2..."
for i in $(seq 1 150); do
    if ip link show net1 >/dev/null 2>&1 && ip link show net2 >/dev/null 2>&1; then
        break
    fi
    sleep 0.2
done

ip link show net1 >/dev/null
ip link show net2 >/dev/null

echo "[vnf-firewall] Verifying L3 IP forwarding and rp_filter (configured via CNI tuning)..."
sysctl -w net.ipv4.ip_forward=1 >/dev/null 2>&1 || true
sysctl -w net.ipv4.conf.all.rp_filter=0 >/dev/null 2>&1 || true
sysctl -w net.ipv4.conf.default.rp_filter=0 >/dev/null 2>&1 || true
sysctl -w net.ipv4.conf.net1.rp_filter=0 >/dev/null 2>&1 || true
sysctl -w net.ipv4.conf.net2.rp_filter=0 >/dev/null 2>&1 || true
IP_FWD=$(cat /proc/sys/net/ipv4/ip_forward 2>/dev/null || echo "0")
echo "[vnf-firewall] Kernel ip_forward=${IP_FWD}"
[ "$IP_FWD" = "1" ]

echo "[vnf-firewall] Adding route to Core subnet (10.10.3.0/24 via vnf-router 10.10.2.20)..."
ip route replace 10.10.3.0/24 via 10.10.2.20 dev net2

echo "[vnf-firewall] Configuring stateful iptables FORWARD policies..."
iptables -F FORWARD
iptables -X VNF_ACCEPT 2>/dev/null || true
iptables -X VNF_DROP 2>/dev/null || true
iptables -N VNF_ACCEPT
iptables -A VNF_ACCEPT -j ACCEPT
iptables -N VNF_DROP
iptables -A VNF_DROP -j DROP

# Security policy: block Telnet (port 23) and blacklisted IP 10.10.1.250
iptables -A FORWARD -p tcp --dport 23 -j VNF_DROP
iptables -A FORWARD -s 10.10.1.250 -j VNF_DROP

# Anti-flood: rate-limit ICMP Echo Requests BEFORE conntrack so repeated pings with same ICMP ID cannot bypass
if iptables -A FORWARD -p icmp --icmp-type echo-request -m limit --limit 50/sec --limit-burst 100 -j VNF_ACCEPT 2>/dev/null; then
    iptables -A FORWARD -p icmp --icmp-type echo-request -j VNF_DROP
else
    iptables -A FORWARD -p icmp --icmp-type echo-request -j VNF_ACCEPT
fi

# Allow return traffic safely
if iptables -C FORWARD -m conntrack --ctstate ESTABLISHED,RELATED -j VNF_ACCEPT 2>/dev/null || \
   iptables -A FORWARD -m conntrack --ctstate ESTABLISHED,RELATED -j VNF_ACCEPT 2>/dev/null; then
    echo "[vnf-firewall] Stateful conntrack rule enabled."
elif iptables -A FORWARD -m state --state ESTABLISHED,RELATED -j VNF_ACCEPT 2>/dev/null; then
    echo "[vnf-firewall] Legacy state rule enabled."
else
    echo "[vnf-firewall] Fallback: allowing return traffic on net2 -> net1."
    iptables -A FORWARD -i net2 -o net1 -j VNF_ACCEPT
fi

# Allow remaining ICMP replies/control after rate-limit
iptables -A FORWARD -p icmp -j VNF_ACCEPT

# Anti-flood: rate-limit extreme TCP SYN floods while allowing normal high-RPS HTTP benchmarks
iptables -X VNF_SYN_GUARD 2>/dev/null || true
iptables -N VNF_SYN_GUARD
if iptables -A VNF_SYN_GUARD -m limit --limit 2000/sec --limit-burst 3000 -j RETURN 2>/dev/null; then
    iptables -A VNF_SYN_GUARD -j VNF_DROP
    iptables -A FORWARD -p tcp --syn -j VNF_SYN_GUARD
fi

# Allowed SFC Data Plane services (HTTP 8080, HTTPS/TLS1.3 8443, iperf3 5201, UDP traceroute)
iptables -A FORWARD -p tcp --dport 8080 -j VNF_ACCEPT
iptables -A FORWARD -p tcp --dport 8443 -j VNF_ACCEPT
iptables -A FORWARD -p tcp --dport 5201 -j VNF_ACCEPT
iptables -A FORWARD -p udp --dport 5201 -j VNF_ACCEPT
iptables -A FORWARD -p udp --dport 33434:33534 -j VNF_ACCEPT

# Default drop for any other forwarded traffic
iptables -A FORWARD -j VNF_DROP
iptables -P FORWARD DROP

QOS_RATE_MBIT="${QOS_RATE_MBIT:-0}"
if [ "$QOS_RATE_MBIT" != "0" ]; then
    echo "[vnf-firewall] Applying tc TBF QoS shaping: ${QOS_RATE_MBIT}mbit on net2..."
    tc qdisc replace dev net2 root tbf rate "${QOS_RATE_MBIT}mbit" burst 64kbit latency 50ms
else
    tc qdisc del dev net2 root 2>/dev/null || true
    echo "[vnf-firewall] QoS shaping unlimited (default)."
fi

echo "[vnf-firewall] Starting Prometheus metrics exporter on :9101..."
exec python3 /usr/local/bin/exporter.py
