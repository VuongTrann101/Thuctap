#!/usr/bin/env python3
"""Prometheus metrics exporter and Multus net-core-pool endpoint sync for vnf-router."""

import http.server
import json
import os
import ssl
import subprocess
import threading
import time
import urllib.request

PORT = 9102
NAMESPACE = "vnf-system"
HAPROXY_CFG = "/etc/haproxy/haproxy.cfg"
HAPROXY_PID = "/tmp/haproxy.pid"
SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"
SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
K8S_API = "https://kubernetes.default.svc"

STATE = {
    "rx_bytes": 0,
    "tx_bytes": 0,
    "rx_bps": 0.0,
    "tx_bps": 0.0,
    "lb_multus_endpoints": 0,
}


def read_int(path: str) -> int:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except OSError:
        return 0


def read_dns_ip() -> str:
    try:
        with open("/etc/resolv.conf", "r", encoding="utf-8") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2 and parts[0] == "nameserver":
                    return parts[1]
    except OSError:
        pass
    return "10.43.0.10"


def fetch_ready_lb_multus_ips() -> list[str]:
    if not os.path.exists(SA_TOKEN_PATH) or not os.path.exists(SA_CA_PATH):
        return []
    with open(SA_TOKEN_PATH, "r", encoding="utf-8") as f:
        token = f.read().strip()
    ctx = ssl.create_default_context(cafile=SA_CA_PATH)
    url = f"{K8S_API}/api/v1/namespaces/{NAMESPACE}/pods?labelSelector=app%3Dvnf-lb"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(req, context=ctx, timeout=4) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    ips: list[str] = []
    for pod in data.get("items", []):
        status = pod.get("status", {})
        if status.get("phase") != "Running":
            continue
        conds = status.get("conditions", [])
        if not any(c.get("type") == "Ready" and c.get("status") == "True" for c in conds):
            continue
        net_status_raw = pod.get("metadata", {}).get("annotations", {}).get("k8s.v1.cni.cncf.io/network-status", "")
        if not net_status_raw:
            continue
        try:
            nets = json.loads(net_status_raw)
        except json.JSONDecodeError:
            continue
        for net in nets:
            iface = net.get("interface", "")
            name = net.get("name", "")
            if iface == "net1" or "net-core-pool" in name:
                for ip in net.get("ips", []):
                    if ip.startswith("10.10.3."):
                        ips.append(ip)
                        break
    return sorted(set(ips))


def render_haproxy_cfg(lb_ips: list[str], dns_ip: str) -> str:
    if lb_ips:
        http_servers = "\n".join(f"    server lb_{i} {ip}:8080 check inter 3s fall 2 rise 1" for i, ip in enumerate(lb_ips, 1))
        https_servers = "\n".join(f"    server lb_tls_{i} {ip}:8443 check inter 3s fall 2 rise 1" for i, ip in enumerate(lb_ips, 1))
    else:
        http_servers = "    server lb_svc vnf-lb-svc.vnf-system.svc.cluster.local:8080 resolvers k8s resolve-prefer ipv4 init-addr last,libc,none"
        https_servers = "    server lb_svc_tls vnf-lb-svc.vnf-system.svc.cluster.local:8443 resolvers k8s resolve-prefer ipv4 init-addr last,libc,none"

    return f"""global
    maxconn 2048
    log stdout format raw local0 warning

defaults
    mode tcp
    log global
    timeout connect 3s
    timeout client  30s
    timeout server  30s

resolvers k8s
    nameserver dns1 {dns_ip}:53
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
{http_servers}

backend vnf_lb_https
    balance roundrobin
{https_servers}
"""


def reload_haproxy(cfg_text: str) -> None:
    tmp_cfg = f"{HAPROXY_CFG}.new"
    with open(tmp_cfg, "w", encoding="utf-8") as f:
        f.write(cfg_text)
    os.replace(tmp_cfg, HAPROXY_CFG)

    old_pids: list[str] = []
    if os.path.exists(HAPROXY_PID):
        try:
            with open(HAPROXY_PID, "r", encoding="utf-8") as f:
                old_pids = [p.strip() for p in f.read().split() if p.strip().isdigit()]
        except OSError:
            old_pids = []

    cmd = ["haproxy", "-f", HAPROXY_CFG, "-D", "-p", HAPROXY_PID]
    if old_pids:
        cmd.extend(["-sf", *old_pids])
    subprocess.run(cmd, check=True)


def sync_lb_multus_endpoints_loop() -> None:
    last_ips: list[str] | None = None
    dns_ip = read_dns_ip()
    while True:
        try:
            ips = fetch_ready_lb_multus_ips()
            STATE["lb_multus_endpoints"] = len(ips)
            if ips and ips != last_ips:
                cfg = render_haproxy_cfg(ips, dns_ip)
                reload_haproxy(cfg)
                last_ips = ips
                print(f"[vnf-router] Synced L7 Data Plane endpoints (net-core-pool): {ips}", flush=True)
        except Exception as exc:
            print(f"[WARN] Multus LB endpoint sync failed: {exc}", flush=True)
        time.sleep(3.0)


def collector_loop() -> None:
    prev_rx = read_int("/sys/class/net/net1/statistics/rx_bytes")
    prev_tx = read_int("/sys/class/net/net2/statistics/tx_bytes")
    prev_t = time.monotonic()

    while True:
        time.sleep(1.0)
        now = time.monotonic()
        dt = max(now - prev_t, 0.1)
        cur_rx = read_int("/sys/class/net/net1/statistics/rx_bytes")
        cur_tx = read_int("/sys/class/net/net2/statistics/tx_bytes")

        STATE["rx_bytes"] = cur_rx
        STATE["tx_bytes"] = cur_tx
        STATE["rx_bps"] = max(0.0, (cur_rx - prev_rx) * 8.0 / dt)
        STATE["tx_bps"] = max(0.0, (cur_tx - prev_tx) * 8.0 / dt)

        prev_rx, prev_tx, prev_t = cur_rx, cur_tx, now


class MetricsHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return
        body = (
            "# HELP vnf_router_rx_bytes_total Total received bytes on net1 (net-mid)\n"
            "# TYPE vnf_router_rx_bytes_total counter\n"
            f"vnf_router_rx_bytes_total {STATE['rx_bytes']}\n"
            "# HELP vnf_router_tx_bytes_total Total transmitted bytes on net2 (net-core)\n"
            "# TYPE vnf_router_tx_bytes_total counter\n"
            f"vnf_router_tx_bytes_total {STATE['tx_bytes']}\n"
            "# HELP vnf_router_rx_bps Current router ingress throughput in bps\n"
            "# TYPE vnf_router_rx_bps gauge\n"
            f"vnf_router_rx_bps {STATE['rx_bps']:.2f}\n"
            "# HELP vnf_router_tx_bps Current router egress throughput in bps\n"
            "# TYPE vnf_router_tx_bps gauge\n"
            f"vnf_router_tx_bps {STATE['tx_bps']:.2f}\n"
            "# HELP vnf_router_lb_multus_endpoints Active vnf-lb Multus Data Plane endpoints\n"
            "# TYPE vnf_router_lb_multus_endpoints gauge\n"
            f"vnf_router_lb_multus_endpoints {STATE['lb_multus_endpoints']}\n"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    t_col = threading.Thread(target=collector_loop, daemon=True)
    t_col.start()
    t_sync = threading.Thread(target=sync_lb_multus_endpoints_loop, daemon=True)
    t_sync.start()
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), MetricsHandler).serve_forever()
