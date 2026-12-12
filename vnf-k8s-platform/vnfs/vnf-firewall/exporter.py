#!/usr/bin/env python3
"""Prometheus metrics exporter and Mini-SOAR auto-mitigation engine for vnf-firewall."""

from collections import defaultdict, deque
import http.server
import ipaddress
import json
import re
import subprocess
import threading
import time
import urllib.parse

PORT = 9101
AUTO_BAN_THRESHOLD = 4
AUTO_BAN_WINDOW_SEC = 15.0
PROTECTED_IPS = {"127.0.0.1", "10.10.1.10", "10.10.2.10", "10.10.2.20", "10.10.3.20", "10.10.3.100"}

LOCK = threading.Lock()
BANNED_IPS: set[str] = set()
SCAN_EVENTS: dict[str, deque[float]] = defaultdict(deque)

STATE = {
    "rx_bytes": 0,
    "tx_bytes": 0,
    "rx_bps": 0.0,
    "tx_bps": 0.0,
    "pkts_accepted": 0,
    "pkts_dropped": 0,
    "tc_drops": 0,
    "auto_bans_total": 0,
}


def validate_ipv4(ip_str: str) -> str | None:
    try:
        return str(ipaddress.IPv4Address(ip_str.strip()))
    except Exception:
        return None


def ban_ip(ip_str: str, reason: str = "manual") -> bool:
    ip = validate_ipv4(ip_str)
    if not ip or ip in PROTECTED_IPS:
        return False
    with LOCK:
        if ip in BANNED_IPS:
            return True
        check = subprocess.run(
            ["iptables", "-C", "FORWARD", "-s", ip, "-j", "VNF_DROP"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if check.returncode != 0:
            subprocess.run(
                ["iptables", "-I", "FORWARD", "1", "-s", ip, "-j", "VNF_DROP"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        BANNED_IPS.add(ip)
        STATE["auto_bans_total"] += 1
    print(f"[SOAR] Auto-banned {ip} (reason={reason})", flush=True)
    return True


def unban_ip(ip_str: str) -> bool:
    ip = validate_ipv4(ip_str)
    if not ip:
        return False
    with LOCK:
        while True:
            res = subprocess.run(
                ["iptables", "-D", "FORWARD", "-s", ip, "-j", "VNF_DROP"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if res.returncode != 0:
                break
        BANNED_IPS.discard(ip)
        SCAN_EVENTS.pop(ip, None)
    print(f"[SOAR] Unbanned {ip}", flush=True)
    return True


def read_int(path: str) -> int:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except OSError:
        return 0


def read_chain_packets(chain: str) -> int:
    try:
        out = subprocess.check_output(
            ["iptables", "-L", chain, "-v", "-n", "-x"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        total = 0
        for line in out.splitlines()[2:]:
            parts = line.split()
            if parts and parts[0].isdigit():
                total += int(parts[0])
        return total
    except Exception:
        return 0


def read_tc_drops(iface: str = "net2") -> int:
    try:
        out = subprocess.check_output(
            ["tc", "-s", "qdisc", "show", "dev", iface],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        m = re.search(r"dropped\s+(\d+)", out)
        return int(m.group(1)) if m else 0
    except Exception:
        return 0


def scan_detector_loop() -> None:
    """Detect repeated TCP SYN probes on blocked port 23 and auto-ban source IP."""
    src_re = re.compile(r"IP\s+(\d+\.\d+\.\d+\.\d+)\.\d+\s+>")
    while True:
        try:
            proc = subprocess.Popen(
                ["tcpdump", "-l", "-n", "-i", "net1", "tcp[tcpflags] & tcp-syn != 0 and dst port 23"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            if proc.stdout is not None:
                for line in proc.stdout:
                    m = src_re.search(line)
                    if not m:
                        continue
                    src_ip = m.group(1)
                    now = time.monotonic()
                    should_ban = False
                    with LOCK:
                        if src_ip not in BANNED_IPS and src_ip not in PROTECTED_IPS:
                            q = SCAN_EVENTS[src_ip]
                            q.append(now)
                            while q and (now - q[0]) > AUTO_BAN_WINDOW_SEC:
                                q.popleft()
                            if len(q) >= AUTO_BAN_THRESHOLD:
                                should_ban = True
                    if should_ban:
                        ban_ip(src_ip, reason="port23_scan_burst")
            proc.wait()
        except Exception as exc:
            print(f"[WARN] scan_detector_loop error: {exc}", flush=True)
        time.sleep(2.0)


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
        STATE["pkts_accepted"] = read_chain_packets("VNF_ACCEPT")
        STATE["pkts_dropped"] = read_chain_packets("VNF_DROP")
        STATE["tc_drops"] = read_tc_drops("net2")

        prev_rx, prev_tx, prev_t = cur_rx, cur_tx, now


class MetricsHandler(http.server.BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/bans":
            with LOCK:
                data = {
                    "banned_ips": sorted(BANNED_IPS),
                    "auto_bans_total": STATE["auto_bans_total"],
                }
            self._send_json(200, data)
            return

        if parsed.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return

        with LOCK:
            active_bans = len(BANNED_IPS)
            auto_bans = STATE["auto_bans_total"]

        body = (
            "# HELP vnf_firewall_rx_bytes_total Total received bytes on Data Plane net1\n"
            "# TYPE vnf_firewall_rx_bytes_total counter\n"
            f"vnf_firewall_rx_bytes_total {STATE['rx_bytes']}\n"
            "# HELP vnf_firewall_tx_bytes_total Total transmitted bytes on Data Plane net2\n"
            "# TYPE vnf_firewall_tx_bytes_total counter\n"
            f"vnf_firewall_tx_bytes_total {STATE['tx_bytes']}\n"
            "# HELP vnf_firewall_rx_bps Current Data Plane ingress throughput in bps\n"
            "# TYPE vnf_firewall_rx_bps gauge\n"
            f"vnf_firewall_rx_bps {STATE['rx_bps']:.2f}\n"
            "# HELP vnf_firewall_tx_bps Current Data Plane egress throughput in bps\n"
            "# TYPE vnf_firewall_tx_bps gauge\n"
            f"vnf_firewall_tx_bps {STATE['tx_bps']:.2f}\n"
            "# HELP vnf_firewall_packets_accepted_total Packets accepted by firewall policy\n"
            "# TYPE vnf_firewall_packets_accepted_total counter\n"
            f"vnf_firewall_packets_accepted_total {STATE['pkts_accepted']}\n"
            "# HELP vnf_firewall_packets_dropped_total Packets dropped by firewall policy\n"
            "# TYPE vnf_firewall_packets_dropped_total counter\n"
            f"vnf_firewall_packets_dropped_total {STATE['pkts_dropped']}\n"
            "# HELP vnf_firewall_tc_drops_total Packets dropped by Linux tc QoS qdisc\n"
            "# TYPE vnf_firewall_tc_drops_total counter\n"
            f"vnf_firewall_tc_drops_total {STATE['tc_drops']}\n"
            "# HELP vnf_firewall_auto_bans_total Total source IPs dynamically banned by SOAR engine\n"
            "# TYPE vnf_firewall_auto_bans_total counter\n"
            f"vnf_firewall_auto_bans_total {auto_bans}\n"
            "# HELP vnf_firewall_active_bans Number of currently banned source IPs\n"
            "# TYPE vnf_firewall_active_bans gauge\n"
            f"vnf_firewall_active_bans {active_bans}\n"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        ip = qs.get("ip", [""])[0]
        if parsed.path == "/ban":
            ok = ban_ip(ip, reason="api")
            self._send_json(200 if ok else 400, {"banned": ok, "ip": ip})
            return
        if parsed.path == "/unban":
            ok = unban_ip(ip)
            self._send_json(200 if ok else 400, {"unbanned": ok, "ip": ip})
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    t_col = threading.Thread(target=collector_loop, daemon=True)
    t_col.start()
    t_soar = threading.Thread(target=scan_detector_loop, daemon=True)
    t_soar.start()
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), MetricsHandler).serve_forever()
