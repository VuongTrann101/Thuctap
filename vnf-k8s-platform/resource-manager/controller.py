#!/usr/bin/env python3
"""
VNF Resource Manager (MAPE-K Closed-Loop Controller)
Monitors Prometheus network telemetry (HTTP/HTTPS RPS + Firewall Data Plane bps)
and scales vnf-lb & vnf-backend via the Kubernetes Scale API while preventing flapping.
"""

from collections import deque
import csv
import datetime
import http.server
import json
import math
import os
import signal
import ssl
import threading
import time
import urllib.parse
import urllib.request

PROM_URL = os.environ.get(
    "PROMETHEUS_URL", "http://prometheus-svc.monitoring.svc.cluster.local:9090"
)
NAMESPACE = os.environ.get("TARGET_NAMESPACE", "vnf-system")
TARGETS = os.environ.get("SCALE_TARGETS", "vnf-lb,vnf-backend").split(",")
POLL_INTERVAL = int(os.environ.get("POLL_INTERVAL_SEC", "5"))
SCALE_OUT_RPS = float(os.environ.get("SCALE_OUT_RPS", "30.0"))
SCALE_IN_RPS = float(os.environ.get("SCALE_IN_RPS", "10.0"))
SCALE_OUT_BPS = float(os.environ.get("SCALE_OUT_BPS", "80000000"))
SCALE_IN_BPS = float(os.environ.get("SCALE_IN_BPS", "5000000"))
MIN_REPLICAS = int(os.environ.get("MIN_REPLICAS", "1"))
MAX_REPLICAS = int(os.environ.get("MAX_REPLICAS", "4"))
MAX_LB_REPLICAS = int(os.environ.get("MAX_LB_REPLICAS", "3"))
MAX_BACKEND_REPLICAS = int(os.environ.get("MAX_BACKEND_REPLICAS", str(MAX_REPLICAS)))
SCALE_OUT_STREAK = int(os.environ.get("SCALE_OUT_STREAK", "2"))
SCALE_IN_STREAK = int(os.environ.get("SCALE_IN_STREAK", "4"))
COOLDOWN_SEC = int(os.environ.get("COOLDOWN_SEC", "25"))
SCALING_MODE = os.environ.get("SCALING_MODE", "predictive").strip().lower()
PREDICT_HORIZON_SEC = float(os.environ.get("PREDICT_HORIZON_SEC", "10.0"))
LB_TARGET_RPS_PER_POD = float(os.environ.get("LB_TARGET_RPS_PER_POD", "400.0"))
BACKEND_TARGET_RPS_PER_POD = float(os.environ.get("BACKEND_TARGET_RPS_PER_POD", os.environ.get("TARGET_RPS_PER_POD", "200.0")))
CSV_LOG = os.environ.get("CSV_LOG_PATH", "/tmp/rm-decisions.csv")
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9105"))

SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"
SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
K8S_API = "https://kubernetes.default.svc"

STATE = {
    "observed_rps": 0.0,
    "predicted_rps": 0.0,
    "firewall_bps": 0.0,
    "target_replicas": MIN_REPLICAS,
    "lb_replicas": MIN_REPLICAS,
    "backend_replicas": MIN_REPLICAS,
    "scale_out_total": 0,
    "scale_in_total": 0,
}


def query_prometheus(promql: str) -> float:
    url = f"{PROM_URL}/api/v1/query?query={urllib.parse.quote(promql)}"
    try:
        with urllib.request.urlopen(url, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("status") != "success":
            return 0.0
        result = data.get("data", {}).get("result", [])
        if not result:
            return 0.0
        return float(result[0]["value"][1])
    except Exception as exc:
        print(f"[WARN] Prometheus query failed ({promql}): {exc}")
        return 0.0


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
        headers["Content-Type"] = "application/merge-patch+json"
    req = urllib.request.Request(f"{K8S_API}{path}", data=raw, headers=headers, method=method)
    with urllib.request.urlopen(req, context=ctx, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_replicas(deployment: str) -> int:
    try:
        obj = k8s_request("GET", f"/apis/apps/v1/namespaces/{NAMESPACE}/deployments/{deployment}/scale")
        return int(obj.get("spec", {}).get("replicas", MIN_REPLICAS))
    except Exception as exc:
        print(f"[WARN] Failed to read replicas for {deployment}: {exc}")
        return MIN_REPLICAS


def set_replicas(deployment: str, replicas: int) -> None:
    k8s_request(
        "PATCH",
        f"/apis/apps/v1/namespaces/{NAMESPACE}/deployments/{deployment}/scale",
        {"spec": {"replicas": replicas}},
    )


class MetricsHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return
        body = (
            "# HELP vnf_rm_observed_rps Observed HTTP/HTTPS request rate from Prometheus\n"
            "# TYPE vnf_rm_observed_rps gauge\n"
            f"vnf_rm_observed_rps {STATE['observed_rps']:.2f}\n"
            "# HELP vnf_rm_predicted_rps Predicted short-term HTTP/HTTPS request rate (EWMA + trend)\n"
            "# TYPE vnf_rm_predicted_rps gauge\n"
            f"vnf_rm_predicted_rps {STATE['predicted_rps']:.2f}\n"
            "# HELP vnf_rm_firewall_bps Observed Firewall Data Plane throughput in bps\n"
            "# TYPE vnf_rm_firewall_bps gauge\n"
            f"vnf_rm_firewall_bps {STATE['firewall_bps']:.2f}\n"
            "# HELP vnf_rm_target_replicas Current target replica count managed by Resource Manager\n"
            "# TYPE vnf_rm_target_replicas gauge\n"
            f"vnf_rm_target_replicas {STATE['target_replicas']}\n"
            "# HELP vnf_rm_lb_replicas Current desired replicas for vnf-lb\n"
            "# TYPE vnf_rm_lb_replicas gauge\n"
            f"vnf_rm_lb_replicas {STATE['lb_replicas']}\n"
            "# HELP vnf_rm_backend_replicas Current desired replicas for vnf-backend\n"
            "# TYPE vnf_rm_backend_replicas gauge\n"
            f"vnf_rm_backend_replicas {STATE['backend_replicas']}\n"
            "# HELP vnf_rm_scale_out_total Total scale-out operations executed\n"
            "# TYPE vnf_rm_scale_out_total counter\n"
            f"vnf_rm_scale_out_total {STATE['scale_out_total']}\n"
            "# HELP vnf_rm_scale_in_total Total scale-in operations executed\n"
            "# TYPE vnf_rm_scale_in_total counter\n"
            f"vnf_rm_scale_in_total {STATE['scale_in_total']}\n"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def mapek_loop() -> None:
    high_streak = 0
    low_streak = 0
    last_scale_ts = 0.0
    ewma_rps = 0.0
    history: deque[tuple[float, float]] = deque(maxlen=4)

    with open(CSV_LOG, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(
            ["timestamp", "observed_rps", "predicted_rps", "firewall_bps", "lb_replicas", "backend_replicas", "action"]
        )

    print(
        f"[START] VNF Resource Manager ({SCALING_MODE}) watching {TARGETS} | "
        f"scale_out>={SCALE_OUT_RPS} rps or fw_bps>={SCALE_OUT_BPS:.0f} (streak {SCALE_OUT_STREAK}), "
        f"scale_in<={SCALE_IN_RPS} rps and fw_bps<={SCALE_IN_BPS:.0f} (streak {SCALE_IN_STREAK}), "
        f"cooldown={COOLDOWN_SEC}s, lb_rps_per_pod={LB_TARGET_RPS_PER_POD}, be_rps_per_pod={BACKEND_TARGET_RPS_PER_POD}"
    )

    while True:
        # 1. Monitor
        rps = query_prometheus('sum(rate(haproxy_frontend_http_requests_total{proxy=~"http_in|https_in"}[20s]))')
        fw_bps = query_prometheus("sum(vnf_firewall_rx_bps)")
        cur_lb = get_replicas("vnf-lb")
        cur_be = get_replicas("vnf-backend")

        now = time.time()
        ewma_rps = rps if not history else (0.5 * rps + 0.5 * ewma_rps)
        slope = 0.0
        if history:
            prev_t, prev_rps = history[-1]
            dt = max(now - prev_t, 1.0)
            slope = max(0.0, (rps - prev_rps) / dt)
        history.append((now, rps))
        predicted_rps = min(max(rps * 2.5, SCALE_OUT_RPS), ewma_rps + slope * PREDICT_HORIZON_SEC) if rps > 0 else 0.0

        STATE["observed_rps"] = rps
        STATE["predicted_rps"] = predicted_rps
        STATE["firewall_bps"] = fw_bps
        STATE["lb_replicas"] = cur_lb
        STATE["backend_replicas"] = cur_be
        STATE["target_replicas"] = cur_be

        # 2. Analyze
        in_cooldown = (now - last_scale_ts) < COOLDOWN_SEC
        des_lb, des_be = cur_lb, cur_be
        action = "HOLD"
        effective_rps = max(rps, predicted_rps) if SCALING_MODE == "predictive" else rps

        if effective_rps >= SCALE_OUT_RPS or fw_bps >= SCALE_OUT_BPS:
            high_streak += 1
            low_streak = 0
        elif rps <= SCALE_IN_RPS and fw_bps <= SCALE_IN_BPS:
            low_streak += 1
            high_streak = 0
        else:
            high_streak = 0
            low_streak = 0

        if not in_cooldown:
            fast_trigger = SCALING_MODE == "predictive" and predicted_rps >= (SCALE_OUT_RPS * 2.0) and high_streak >= 1
            if (high_streak >= SCALE_OUT_STREAK or fast_trigger) and (cur_lb < MAX_LB_REPLICAS or cur_be < MAX_BACKEND_REPLICAS):
                if SCALING_MODE == "predictive":
                    des_be = min(MAX_BACKEND_REPLICAS, max(cur_be + 1, math.ceil(effective_rps / max(1.0, BACKEND_TARGET_RPS_PER_POD))))
                    des_lb = min(MAX_LB_REPLICAS, max(cur_lb, math.ceil(effective_rps / max(1.0, LB_TARGET_RPS_PER_POD))))
                    if des_lb == cur_lb and cur_lb < MAX_LB_REPLICAS and effective_rps >= SCALE_OUT_RPS * 2.0:
                        des_lb = cur_lb + 1
                else:
                    step_be = 2 if rps >= (SCALE_OUT_RPS * 3) and (cur_be + 2) <= MAX_BACKEND_REPLICAS else 1
                    des_be = min(MAX_BACKEND_REPLICAS, cur_be + step_be)
                    des_lb = min(MAX_LB_REPLICAS, max(cur_lb + 1, math.ceil(des_be * 0.75)))
                des_be = min(MAX_BACKEND_REPLICAS, max(des_be, des_lb))
                action = "SCALE_OUT"
            elif low_streak >= SCALE_IN_STREAK and (cur_lb > MIN_REPLICAS or cur_be > MIN_REPLICAS):
                des_be = max(MIN_REPLICAS, cur_be - 1)
                des_lb = max(MIN_REPLICAS, min(des_be, cur_lb - 1))
                action = "SCALE_IN"

        # 3. Plan & Execute (independent LB & Backend replica ratios)
        if des_lb != cur_lb or des_be != cur_be:
            for dep, target_cnt in (("vnf-lb", des_lb), ("vnf-backend", des_be)):
                try:
                    set_replicas(dep, target_cnt)
                except Exception as exc:
                    print(f"[ERROR] Failed to scale {dep} to {target_cnt}: {exc}")
            last_scale_ts = now
            high_streak = 0
            low_streak = 0
            STATE["lb_replicas"] = des_lb
            STATE["backend_replicas"] = des_be
            STATE["target_replicas"] = des_be
            if action == "SCALE_OUT":
                STATE["scale_out_total"] += 1
            elif action == "SCALE_IN":
                STATE["scale_in_total"] += 1

        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        print(
            f"[{ts}] mode={SCALING_MODE} rps={rps:.2f} pred={predicted_rps:.2f} fw_bps={fw_bps:.0f} "
            f"lb={cur_lb}->{des_lb} be={cur_be}->{des_be} action={action} "
            f"(hi={high_streak}, lo={low_streak}, cooldown={in_cooldown})"
        )
        with open(CSV_LOG, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([ts, f"{rps:.2f}", f"{predicted_rps:.2f}", f"{fw_bps:.0f}", des_lb, des_be, action])

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    stop_event = threading.Event()

    def handle_signal(signum, _frame):
        print(f"[STOP] Received signal {signum}, shutting down cleanly...", flush=True)
        stop_event.set()
        os._exit(0)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    t = threading.Thread(target=mapek_loop, daemon=True)
    t.start()
    http.server.ThreadingHTTPServer(("0.0.0.0", METRICS_PORT), MetricsHandler).serve_forever()
