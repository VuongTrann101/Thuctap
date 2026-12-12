#!/usr/bin/env python3
"""Prometheus metrics exporter for vnf-firewall (Data Plane + iptables + tc)."""

import http.server
import re
import subprocess
import threading
import time

PORT = 9101
STATE = {
    "rx_bytes": 0,
    "tx_bytes": 0,
    "rx_bps": 0.0,
    "tx_bps": 0.0,
    "pkts_accepted": 0,
    "pkts_dropped": 0,
    "tc_drops": 0,
}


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
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return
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
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    t = threading.Thread(target=collector_loop, daemon=True)
    t.start()
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), MetricsHandler).serve_forever()
