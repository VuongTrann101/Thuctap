#!/usr/bin/env python3
"""Prometheus metrics exporter and stateful Mini-SOAR auto-mitigation engine for vnf-firewall.

Features:
- Persistent SOAR blacklist & QoS state backed by Kubernetes ConfigMap (`soar-state`).
- Automatic state restoration on Pod restart (survives hot-delete / self-healing).
- Automatic TTL-based unban expiry so blocked IPs are safely released after timeout.
- Real-time port-23 scan burst detection and REST API (`/bans`, `/ban`, `/unban`, `/qos`).
"""

from collections import defaultdict, deque
import http.server
import ipaddress
import json
import os
import re
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

PORT = 9101
AUTO_BAN_THRESHOLD = 4
AUTO_BAN_WINDOW_SEC = 15.0
DEFAULT_BAN_TTL_SEC = int(os.environ.get("SOAR_BAN_TTL_SEC", "300"))
STATE_CONFIGMAP = os.environ.get("SOAR_STATE_CONFIGMAP", "soar-state")
NAMESPACE = os.environ.get("TARGET_NAMESPACE", "vnf-system")
PROTECTED_IPS = {"127.0.0.1", "10.10.1.10", "10.10.2.10", "10.10.2.20", "10.10.3.20", "10.10.3.100"}

SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"
SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
K8S_API = "https://kubernetes.default.svc"

LOCK = threading.Lock()
# ip -> {"reason": str, "banned_at": float, "expires_at": float}
BANNED_IPS: dict[str, dict] = {}
SCAN_EVENTS: dict[str, deque[float]] = defaultdict(deque)
CURRENT_QOS_MBIT = os.environ.get("QOS_RATE_MBIT", "0")

STATE = {
    "rx_bytes": 0,
    "tx_bytes": 0,
    "rx_bps": 0.0,
    "tx_bps": 0.0,
    "pkts_accepted": 0,
    "pkts_dropped": 0,
    "tc_drops": 0,
    "auto_bans_total": 0,
    "ttl_unbans_total": 0,
    "state_restored_total": 0,
}


def validate_ipv4(ip_str: str) -> str | None:
    try:
        return str(ipaddress.IPv4Address(ip_str.strip()))
    except Exception:
        return None


def k8s_request(method: str, path: str, body: dict | None = None) -> dict:
    with open(SA_TOKEN_PATH, "r", encoding="utf-8") as f:
        token = f.read().strip()
    ctx = ssl.create_default_context(cafile=SA_CA_PATH)
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    raw = None
    if body is not None:
        raw = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json" if method in ("POST", "PUT") else "application/merge-patch+json"
    req = urllib.request.Request(f"{K8S_API}{path}", data=raw, headers=headers, method=method)
    with urllib.request.urlopen(req, context=ctx, timeout=4) as resp:
        return json.loads(resp.read().decode("utf-8"))


def save_state_to_configmap() -> None:
    if not os.path.exists(SA_TOKEN_PATH):
        return
    with LOCK:
        payload = {
            "banned_ips": BANNED_IPS,
            "qos_rate_mbit": CURRENT_QOS_MBIT,
            "updated_at": time.time(),
        }
    cm_body = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {"name": STATE_CONFIGMAP, "namespace": NAMESPACE},
        "data": {"state.json": json.dumps(payload)},
    }
    cm_path = f"/api/v1/namespaces/{NAMESPACE}/configmaps/{STATE_CONFIGMAP}"
    try:
        k8s_request("PATCH", cm_path, {"data": {"state.json": json.dumps(payload)}})
    except urllib.error.HTTPError as err:
        if err.code == 404:
            try:
                k8s_request("POST", f"/api/v1/namespaces/{NAMESPACE}/configmaps", cm_body)
            except Exception as exc:
                print(f"[WARN] Failed to create ConfigMap {STATE_CONFIGMAP}: {exc}", flush=True)
        else:
            print(f"[WARN] Failed to patch ConfigMap {STATE_CONFIGMAP}: {err}", flush=True)
    except Exception as exc:
        print(f"[WARN] Failed to persist state to ConfigMap: {exc}", flush=True)


def apply_iptables_ban(ip: str) -> None:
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


def apply_qos(rate_mbit: str) -> None:
    global CURRENT_QOS_MBIT
    CURRENT_QOS_MBIT = str(rate_mbit)
    if CURRENT_QOS_MBIT != "0":
        subprocess.run(
            ["tc", "qdisc", "replace", "dev", "net2", "root", "tbf", "rate", f"{CURRENT_QOS_MBIT}mbit", "burst", "64kbit", "latency", "50ms"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        subprocess.run(
            ["tc", "qdisc", "del", "dev", "net2", "root"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def restore_state_from_configmap() -> None:
    if not os.path.exists(SA_TOKEN_PATH):
        return
    cm_path = f"/api/v1/namespaces/{NAMESPACE}/configmaps/{STATE_CONFIGMAP}"
    try:
        cm = k8s_request("GET", cm_path)
        raw_state = cm.get("data", {}).get("state.json", "{}")
        saved = json.loads(raw_state)
    except urllib.error.HTTPError as err:
        if err.code != 404:
            print(f"[WARN] Could not read ConfigMap {STATE_CONFIGMAP}: {err}", flush=True)
        return
    except Exception as exc:
        print(f"[WARN] Failed to restore state from ConfigMap: {exc}", flush=True)
        return

    now = time.time()
    restored_count = 0
    saved_bans = saved.get("banned_ips", {})
    with LOCK:
        for ip, meta in saved_bans.items():
            valid_ip = validate_ipv4(ip)
            if not valid_ip or valid_ip in PROTECTED_IPS:
                continue
            expires_at = float(meta.get("expires_at", now + DEFAULT_BAN_TTL_SEC))
            if expires_at <= now:
                continue
            apply_iptables_ban(valid_ip)
            BANNED_IPS[valid_ip] = {
                "reason": meta.get("reason", "restored"),
                "banned_at": float(meta.get("banned_at", now)),
                "expires_at": expires_at,
            }
            restored_count += 1
        STATE["state_restored_total"] += restored_count

    saved_qos = str(saved.get("qos_rate_mbit", "0"))
    if saved_qos != "0" and os.environ.get("QOS_RATE_MBIT", "0") == "0":
        apply_qos(saved_qos)
        print(f"[SOAR] Restored QoS tc rate={saved_qos}mbit from ConfigMap {STATE_CONFIGMAP}", flush=True)

    if restored_count > 0:
        print(f"[SOAR] Restored {restored_count} active banned IP(s) from ConfigMap {STATE_CONFIGMAP}", flush=True)


def ban_ip(ip_str: str, reason: str = "manual", ttl_sec: int | None = None) -> bool:
    ip = validate_ipv4(ip_str)
    if not ip or ip in PROTECTED_IPS:
        return False
    ttl = DEFAULT_BAN_TTL_SEC if ttl_sec is None or ttl_sec <= 0 else int(ttl_sec)
    now = time.time()
    with LOCK:
        already = ip in BANNED_IPS
        apply_iptables_ban(ip)
        BANNED_IPS[ip] = {
            "reason": reason,
            "banned_at": now,
            "expires_at": now + ttl,
        }
        if not already:
            STATE["auto_bans_total"] += 1
    save_state_to_configmap()
    print(f"[SOAR] Auto-banned {ip} (reason={reason}, ttl={ttl}s)", flush=True)
    return True


def unban_ip(ip_str: str, is_ttl_expiry: bool = False) -> bool:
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
        existed = BANNED_IPS.pop(ip, None) is not None
        SCAN_EVENTS.pop(ip, None)
        if is_ttl_expiry and existed:
            STATE["ttl_unbans_total"] += 1
    save_state_to_configmap()
    tag = "TTL expired -> unbanned" if is_ttl_expiry else "Unbanned"
    print(f"[SOAR] {tag} {ip}", flush=True)
    return True


def ttl_expiry_loop() -> None:
    """Periodically release expired IP bans based on their TTL."""
    while True:
        time.sleep(1.0)
        now = time.time()
        expired = []
        with LOCK:
            for ip, meta in BANNED_IPS.items():
                if meta.get("expires_at", 0) <= now:
                    expired.append(ip)
        for ip in expired:
            unban_ip(ip, is_ttl_expiry=True)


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
            now = time.time()
            with LOCK:
                details = {
                    ip: {
                        "reason": meta["reason"],
                        "ttl_remaining_sec": max(0, int(meta["expires_at"] - now)),
                    }
                    for ip, meta in BANNED_IPS.items()
                }
                data = {
                    "banned_ips": sorted(BANNED_IPS.keys()),
                    "details": details,
                    "auto_bans_total": STATE["auto_bans_total"],
                    "ttl_unbans_total": STATE["ttl_unbans_total"],
                    "state_restored_total": STATE["state_restored_total"],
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
            ttl_unbans = STATE["ttl_unbans_total"]
            restored = STATE["state_restored_total"]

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
            "# HELP vnf_firewall_ttl_unbans_total Total source IPs automatically unbanned on TTL expiry\n"
            "# TYPE vnf_firewall_ttl_unbans_total counter\n"
            f"vnf_firewall_ttl_unbans_total {ttl_unbans}\n"
            "# HELP vnf_firewall_state_restored_total Total banned IPs restored from ConfigMap after Pod restart\n"
            "# TYPE vnf_firewall_state_restored_total counter\n"
            f"vnf_firewall_state_restored_total {restored}\n"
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
            ttl_raw = qs.get("ttl", [""])[0]
            ttl_val = int(ttl_raw) if ttl_raw.isdigit() else None
            reason = qs.get("reason", ["api"])[0]
            ok = ban_ip(ip, reason=reason, ttl_sec=ttl_val)
            self._send_json(200 if ok else 400, {"banned": ok, "ip": ip, "ttl": ttl_val or DEFAULT_BAN_TTL_SEC})
            return
        if parsed.path == "/unban":
            ok = unban_ip(ip)
            self._send_json(200 if ok else 400, {"unbanned": ok, "ip": ip})
            return
        if parsed.path == "/qos":
            rate = qs.get("rate", ["0"])[0]
            if rate.isdigit():
                apply_qos(rate)
                save_state_to_configmap()
                self._send_json(200, {"qos_rate_mbit": rate})
            else:
                self._send_json(400, {"error": "invalid rate"})
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    restore_state_from_configmap()
    t_col = threading.Thread(target=collector_loop, daemon=True)
    t_col.start()
    t_soar = threading.Thread(target=scan_detector_loop, daemon=True)
    t_soar.start()
    t_ttl = threading.Thread(target=ttl_expiry_loop, daemon=True)
    t_ttl.start()
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), MetricsHandler).serve_forever()
