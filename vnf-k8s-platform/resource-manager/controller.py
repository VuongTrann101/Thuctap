#!/usr/bin/env python3
"""
VNF Resource Manager (HA MAPE-K Closed-Loop Controller)
- Active-Standby High Availability via Kubernetes Lease Leader Election.
- Persistent forecaster & scaling state backed by Kubernetes ConfigMap (`vnf-rm-state`).
- Supports 3 scaling modes:
  1. `reactive`: threshold + streak scaling on observed RPS / Firewall bps.
  2. `predictive`: EWMA + linear trend short-term prediction.
  3. `seasonal-hybrid`: Holt-Winters Triple Exponential Smoothing (periodic patterns)
     combined with CUSUM + 2nd-order acceleration (non-linear spike detection).
"""

from collections import deque
import csv
import datetime
import http.server
import json
import math
import os
import signal
import socket
import ssl
import sys
import threading
import time
import urllib.error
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
SCALING_MODE = os.environ.get("SCALING_MODE", "seasonal-hybrid").strip().lower()
SEASON_PERIOD = max(4, int(os.environ.get("SEASON_PERIOD", "12")))
PREDICT_HORIZON_SEC = float(os.environ.get("PREDICT_HORIZON_SEC", "10.0"))
LB_TARGET_RPS_PER_POD = float(os.environ.get("LB_TARGET_RPS_PER_POD", "400.0"))
BACKEND_TARGET_RPS_PER_POD = float(
    os.environ.get("BACKEND_TARGET_RPS_PER_POD", os.environ.get("TARGET_RPS_PER_POD", "200.0"))
)
CSV_LOG = os.environ.get("CSV_LOG_PATH", "/tmp/rm-decisions.csv")
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9105"))

POD_NAME = os.environ.get("POD_NAME", socket.gethostname())
LEASE_NAME = os.environ.get("LEASE_NAME", "vnf-resource-manager-leader")
LEASE_DURATION_SEC = int(os.environ.get("LEASE_DURATION_SEC", "10"))
STATE_CONFIGMAP = os.environ.get("STATE_CONFIGMAP", "vnf-rm-state")

SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"
SA_CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
K8S_API = "https://kubernetes.default.svc"

STATE = {
    "observed_rps": 0.0,
    "predicted_rps": 0.0,
    "hw_predicted_rps": 0.0,
    "cusum_score": 0.0,
    "spike_detected": 0,
    "firewall_bps": 0.0,
    "target_replicas": MIN_REPLICAS,
    "lb_replicas": MIN_REPLICAS,
    "backend_replicas": MIN_REPLICAS,
    "scale_out_total": 0,
    "scale_in_total": 0,
    "is_leader": 0,
    "state_restored": 0,
}


class HoltWintersCusumForecaster:
    """Lightweight Holt-Winters (Additive Seasonality) + CUSUM & 2nd-order spike detector."""

    def __init__(
        self,
        period: int = 12,
        alpha: float = 0.25,
        beta: float = 0.05,
        gamma: float = 0.60,
        cusum_slack: float = 15.0,
        cusum_threshold: float = 25.0,
    ):
        self.period = max(4, int(period))
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
        self.cusum_slack = cusum_slack
        self.cusum_threshold = cusum_threshold
        self.level = 0.0
        self.trend = 0.0
        self.seasonals = [0.0] * self.period
        self.warmup_buf: list[float] = []
        self.step = 0
        self.ewma = 0.0
        self.prev_rps = 0.0
        self.prev_slope = 0.0
        self.cusum_pos = 0.0

    def to_dict(self) -> dict:
        return {
            "period": self.period,
            "level": self.level,
            "trend": self.trend,
            "seasonals": self.seasonals,
            "warmup_buf": self.warmup_buf,
            "step": self.step,
            "ewma": self.ewma,
            "prev_rps": self.prev_rps,
            "prev_slope": self.prev_slope,
            "cusum_pos": self.cusum_pos,
        }

    def load_dict(self, data: dict) -> None:
        if not isinstance(data, dict):
            return
        self.level = float(data.get("level", self.level))
        self.trend = float(data.get("trend", self.trend))
        s = data.get("seasonals")
        if isinstance(s, list) and len(s) == self.period:
            self.seasonals = [float(x) for x in s]
        wb = data.get("warmup_buf")
        if isinstance(wb, list):
            self.warmup_buf = [float(x) for x in wb[: self.period]]
        self.step = int(data.get("step", self.step))
        self.ewma = float(data.get("ewma", self.ewma))
        self.prev_rps = float(data.get("prev_rps", self.prev_rps))
        self.prev_slope = float(data.get("prev_slope", self.prev_slope))
        self.cusum_pos = float(data.get("cusum_pos", self.cusum_pos))

    def update(self, y: float, dt: float = 5.0, horizon_steps: int = 2) -> dict:
        dt = max(dt, 1.0)
        idx = self.step % self.period

        if self.step == 0:
            self.ewma = y
            self.level = y
            self.trend = 0.0
            slope = 0.0
            accel = 0.0
            one_step_expected = y
            self.warmup_buf = [y]
        else:
            self.ewma = 0.5 * y + 0.5 * self.ewma
            slope = (y - self.prev_rps) / dt
            accel = (slope - self.prev_slope) / dt

            if self.step < self.period:
                self.warmup_buf.append(y)
                one_step_expected = self.ewma
                self.level = sum(self.warmup_buf) / len(self.warmup_buf)
                if len(self.warmup_buf) == self.period:
                    mean_c = sum(self.warmup_buf) / self.period
                    self.level = mean_c
                    self.trend = 0.0
                    self.seasonals = [v - mean_c for v in self.warmup_buf]
            else:
                one_step_expected = max(0.0, self.level + self.trend + self.seasonals[idx])
                prev_level = self.level
                prev_season = self.seasonals[idx]
                self.level = self.alpha * (y - prev_season) + (1.0 - self.alpha) * (prev_level + self.trend)
                self.trend = self.beta * (self.level - prev_level) + (1.0 - self.beta) * self.trend
                self.seasonals[idx] = self.gamma * (y - self.level) + (1.0 - self.gamma) * prev_season

        # CUSUM upper one-sided residual detector for sudden non-linear spikes
        residual = y - one_step_expected
        if slope >= 0:
            self.cusum_pos = max(0.0, self.cusum_pos + (residual - self.cusum_slack))
        else:
            self.cusum_pos = max(0.0, self.cusum_pos * 0.25)

        h = max(1, int(horizon_steps))
        future_idx = (self.step + h) % self.period
        if self.step + 1 >= self.period:
            hw_pred = max(0.0, self.level + h * self.trend + self.seasonals[future_idx])
        else:
            hw_pred = max(0.0, self.ewma + max(0.0, slope) * (h * dt))

        # Non-linear spike detection (only on rising edge)
        spike_detected = int(
            slope > 0
            and (
                (self.cusum_pos >= self.cusum_threshold)
                or (accel > 4.0 and slope > 5.0 and y >= 20.0)
            )
        )
        non_linear_boost = 0.0
        if spike_detected:
            non_linear_boost = max(0.0, slope * (h * dt) + 0.5 * max(0.0, accel) * ((h * dt) ** 2) * 0.20)

        ewma_pred = max(0.0, self.ewma + max(0.0, slope) * (h * dt))
        if y > 0:
            ewma_pred = min(max(y * 2.5, SCALE_OUT_RPS), ewma_pred)
            hw_hybrid = max(hw_pred, y + non_linear_boost) if spike_detected else hw_pred
            hw_hybrid = min(max(y * 3.0, SCALE_OUT_RPS * 2.0), hw_hybrid)
        else:
            ewma_pred = 0.0
            hw_hybrid = max(0.0, hw_pred)

        self.prev_rps = y
        self.prev_slope = slope
        self.step += 1

        return {
            "ewma_pred": ewma_pred,
            "hw_pred": hw_hybrid,
            "cusum_score": self.cusum_pos,
            "spike_detected": spike_detected,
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
        print(f"[WARN] Prometheus query failed ({promql}): {exc}", flush=True)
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
        headers["Content-Type"] = "application/json" if method in ("POST", "PUT") else "application/merge-patch+json"
    req = urllib.request.Request(f"{K8S_API}{path}", data=raw, headers=headers, method=method)
    with urllib.request.urlopen(req, context=ctx, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


class LeaseLeaderElector:
    """Kubernetes coordination.k8s.io/v1 Lease-based Leader Election (pure stdlib)."""

    def __init__(self, namespace: str, lease_name: str, identity: str, duration_sec: int = 10):
        self.namespace = namespace
        self.lease_name = lease_name
        self.identity = identity
        self.duration_sec = max(5, duration_sec)
        self.is_leader = False
        self.base_path = f"/apis/coordination.k8s.io/v1/namespaces/{namespace}/leases"
        self.item_path = f"{self.base_path}/{lease_name}"

    @staticmethod
    def _now_iso() -> str:
        return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    @staticmethod
    def _parse_iso(ts: str | None) -> float:
        if not ts:
            return 0.0
        try:
            ts_clean = ts.replace("Z", "+00:00")
            return datetime.datetime.fromisoformat(ts_clean).timestamp()
        except Exception:
            return 0.0

    def try_acquire_or_renew(self) -> bool:
        if not os.path.exists(SA_TOKEN_PATH):
            self.is_leader = True
            return True

        now_ts = time.time()
        now_iso = self._now_iso()
        try:
            lease = k8s_request("GET", self.item_path)
            spec = lease.get("spec", {})
            holder = spec.get("holderIdentity", "")
            renew_ts = self._parse_iso(spec.get("renewTime"))
            dur = int(spec.get("leaseDurationSeconds", self.duration_sec))
            expired = (now_ts - renew_ts) > dur

            if holder == self.identity or expired or not holder:
                lease["spec"] = {
                    "holderIdentity": self.identity,
                    "leaseDurationSeconds": self.duration_sec,
                    "acquireTime": spec.get("acquireTime", now_iso) if holder == self.identity else now_iso,
                    "renewTime": now_iso,
                    "leaseTransitions": int(spec.get("leaseTransitions", 0)) + (0 if holder == self.identity else 1),
                }
                # Optimistic concurrency via PUT with resourceVersion
                k8s_request("PUT", self.item_path, lease)
                if not self.is_leader:
                    print(f"[HA] Acquired leadership Lease '{self.lease_name}' as {self.identity}", flush=True)
                self.is_leader = True
            else:
                if self.is_leader:
                    print(f"[HA] Lost leadership to {holder}", flush=True)
                self.is_leader = False
        except urllib.error.HTTPError as err:
            if err.code == 404:
                new_lease = {
                    "apiVersion": "coordination.k8s.io/v1",
                    "kind": "Lease",
                    "metadata": {"name": self.lease_name, "namespace": self.namespace},
                    "spec": {
                        "holderIdentity": self.identity,
                        "leaseDurationSeconds": self.duration_sec,
                        "acquireTime": now_iso,
                        "renewTime": now_iso,
                        "leaseTransitions": 0,
                    },
                }
                try:
                    k8s_request("POST", self.base_path, new_lease)
                    self.is_leader = True
                    print(f"[HA] Created and acquired Lease '{self.lease_name}' as {self.identity}", flush=True)
                except Exception as exc:
                    self.is_leader = False
                    print(f"[HA] Lease creation race lost: {exc}", flush=True)
            elif err.code == 409:
                self.is_leader = False
            else:
                print(f"[HA] Lease check error: {err}", flush=True)
        except Exception as exc:
            print(f"[HA] Lease unexpected error: {exc}", flush=True)

        STATE["is_leader"] = 1 if self.is_leader else 0
        return self.is_leader

    def release(self) -> None:
        if not self.is_leader or not os.path.exists(SA_TOKEN_PATH):
            return
        try:
            k8s_request("PATCH", self.item_path, {"spec": {"holderIdentity": "", "renewTime": "1970-01-01T00:00:00.000000Z"}})
            print(f"[HA] Released leadership Lease '{self.lease_name}' cleanly", flush=True)
        except Exception:
            pass
        self.is_leader = False
        STATE["is_leader"] = 0


def save_rm_state(forecaster: HoltWintersCusumForecaster, last_scale_ts: float) -> None:
    if not os.path.exists(SA_TOKEN_PATH):
        return
    payload = {
        "forecaster": forecaster.to_dict(),
        "last_scale_ts": last_scale_ts,
        "scale_out_total": STATE["scale_out_total"],
        "scale_in_total": STATE["scale_in_total"],
        "updated_by": POD_NAME,
        "updated_at": time.time(),
    }
    cm_path = f"/api/v1/namespaces/{NAMESPACE}/configmaps/{STATE_CONFIGMAP}"
    cm_body = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {"name": STATE_CONFIGMAP, "namespace": NAMESPACE},
        "data": {"rm_state.json": json.dumps(payload)},
    }
    try:
        k8s_request("PATCH", cm_path, {"data": {"rm_state.json": json.dumps(payload)}})
    except urllib.error.HTTPError as err:
        if err.code == 404:
            try:
                k8s_request("POST", f"/api/v1/namespaces/{NAMESPACE}/configmaps", cm_body)
            except Exception as exc:
                print(f"[WARN] Could not create {STATE_CONFIGMAP}: {exc}", flush=True)
    except Exception as exc:
        print(f"[WARN] Could not persist RM state: {exc}", flush=True)


def load_rm_state(forecaster: HoltWintersCusumForecaster) -> float:
    if not os.path.exists(SA_TOKEN_PATH):
        return 0.0
    cm_path = f"/api/v1/namespaces/{NAMESPACE}/configmaps/{STATE_CONFIGMAP}"
    try:
        cm = k8s_request("GET", cm_path)
        saved = json.loads(cm.get("data", {}).get("rm_state.json", "{}"))
        if saved:
            forecaster.load_dict(saved.get("forecaster", {}))
            STATE["scale_out_total"] = int(saved.get("scale_out_total", 0))
            STATE["scale_in_total"] = int(saved.get("scale_in_total", 0))
            STATE["state_restored"] = 1
            print(
                f"[STATE] Restored MAPE-K model & counters from ConfigMap '{STATE_CONFIGMAP}' "
                f"(step={forecaster.step}, scale_out={STATE['scale_out_total']})",
                flush=True,
            )
            return float(saved.get("last_scale_ts", 0.0))
    except urllib.error.HTTPError as err:
        if err.code != 404:
            print(f"[WARN] Failed reading {STATE_CONFIGMAP}: {err}", flush=True)
    except Exception as exc:
        print(f"[WARN] Failed restoring RM state: {exc}", flush=True)
    return 0.0


def get_replicas(deployment: str) -> int:
    try:
        obj = k8s_request("GET", f"/apis/apps/v1/namespaces/{NAMESPACE}/deployments/{deployment}/scale")
        return int(obj.get("spec", {}).get("replicas", MIN_REPLICAS))
    except Exception as exc:
        print(f"[WARN] Failed to read replicas for {deployment}: {exc}", flush=True)
        return MIN_REPLICAS


def set_replicas(deployment: str, replicas: int) -> None:
    k8s_request(
        "PATCH",
        f"/apis/apps/v1/namespaces/{NAMESPACE}/deployments/{deployment}/scale",
        {"spec": {"replicas": replicas}},
    )


class MetricsHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            body = json.dumps({"pod": POD_NAME, "is_leader": STATE["is_leader"], "mode": SCALING_MODE}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return
        body = (
            "# HELP vnf_rm_observed_rps Observed HTTP/HTTPS request rate from Prometheus\n"
            "# TYPE vnf_rm_observed_rps gauge\n"
            f"vnf_rm_observed_rps {STATE['observed_rps']:.2f}\n"
            "# HELP vnf_rm_predicted_rps Predicted short-term HTTP/HTTPS request rate\n"
            "# TYPE vnf_rm_predicted_rps gauge\n"
            f"vnf_rm_predicted_rps {STATE['predicted_rps']:.2f}\n"
            "# HELP vnf_rm_hw_predicted_rps Holt-Winters seasonal + CUSUM hybrid predicted RPS\n"
            "# TYPE vnf_rm_hw_predicted_rps gauge\n"
            f"vnf_rm_hw_predicted_rps {STATE['hw_predicted_rps']:.2f}\n"
            "# HELP vnf_rm_cusum_score Current CUSUM upper residual score for non-linear spike detection\n"
            "# TYPE vnf_rm_cusum_score gauge\n"
            f"vnf_rm_cusum_score {STATE['cusum_score']:.2f}\n"
            "# HELP vnf_rm_spike_detected 1 if non-linear traffic spike is detected, else 0\n"
            "# TYPE vnf_rm_spike_detected gauge\n"
            f"vnf_rm_spike_detected {STATE['spike_detected']}\n"
            "# HELP vnf_rm_is_leader 1 if this controller replica holds the Kubernetes HA Lease\n"
            "# TYPE vnf_rm_is_leader gauge\n"
            f"vnf_rm_is_leader {STATE['is_leader']}\n"
            "# HELP vnf_rm_state_restored 1 if controller restored state from ConfigMap after start/failover\n"
            "# TYPE vnf_rm_state_restored gauge\n"
            f"vnf_rm_state_restored {STATE['state_restored']}\n"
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


def run_forecast_self_test(out_csv: str) -> None:
    """Evaluate EWMA vs Holt-Winters+CUSUM on synthetic multi-cycle periodic + non-linear spike workload."""
    period = 12
    fc = HoltWintersCusumForecaster(period=period)
    rows = []
    # 3 diurnal-like cycles (36 steps) + sudden exponential/non-linear spike at step 38-41
    series = []
    for t in range(48):
        phase = t % period
        # Bimodal periodic curve (morning & evening peaks)
        base = 40.0 + 35.0 * math.sin(2.0 * math.pi * phase / period) + 18.0 * math.sin(4.0 * math.pi * phase / period)
        val = max(5.0, base)
        if 38 <= t <= 41:
            val += 140.0 * ((t - 37) ** 1.45)
        series.append(round(val, 2))

    ewma_errs = []
    hw_errs = []
    ewma_spike_step = -1
    hw_spike_step = -1

    prev_ewma_pred = series[0]
    prev_hw_pred = series[0]
    for t, actual in enumerate(series):
        if t >= period:
            ewma_errs.append(abs(actual - prev_ewma_pred))
            hw_errs.append(abs(actual - prev_hw_pred))
        res = fc.update(actual, dt=5.0, horizon_steps=1)
        if t >= 38 and ewma_spike_step < 0 and res["ewma_pred"] >= 180.0:
            ewma_spike_step = t
        if t >= 38 and hw_spike_step < 0 and (res["spike_detected"] == 1 or res["hw_pred"] >= 180.0):
            hw_spike_step = t
        rows.append([
            t,
            f"{actual:.2f}",
            f"{prev_ewma_pred:.2f}",
            f"{prev_hw_pred:.2f}",
            f"{res['cusum_score']:.2f}",
            res["spike_detected"],
        ])
        prev_ewma_pred = res["ewma_pred"]
        prev_hw_pred = res["hw_pred"]

    ewma_mae = sum(ewma_errs) / max(1, len(ewma_errs))
    hw_mae = sum(hw_errs) / max(1, len(hw_errs))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["step", "actual_rps", "ewma_pred_rps", "hw_cusum_pred_rps", "cusum_score", "spike_detected"])
        w.writerows(rows)

    print(
        json.dumps(
            {
                "ewma_mae": round(ewma_mae, 2),
                "hw_cusum_mae": round(hw_mae, 2),
                "mae_improvement_pct": round((ewma_mae - hw_mae) / max(ewma_mae, 1e-6) * 100.0, 2),
                "ewma_spike_step": ewma_spike_step,
                "hw_spike_step": hw_spike_step,
                "out_csv": out_csv,
            }
        ),
        flush=True,
    )


ELECTOR = LeaseLeaderElector(NAMESPACE, LEASE_NAME, POD_NAME, LEASE_DURATION_SEC)
FORECASTER = HoltWintersCusumForecaster(period=SEASON_PERIOD)
LAST_SCALE_TS = 0.0


def mapek_loop() -> None:
    global LAST_SCALE_TS
    high_streak = 0
    low_streak = 0
    was_leader = False
    history: deque[tuple[float, float]] = deque(maxlen=4)

    with open(CSV_LOG, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(
            [
                "timestamp",
                "observed_rps",
                "predicted_rps",
                "hw_predicted_rps",
                "cusum_score",
                "spike_detected",
                "firewall_bps",
                "lb_replicas",
                "backend_replicas",
                "action",
            ]
        )

    print(
        f"[START] VNF Resource Manager pod={POD_NAME} mode={SCALING_MODE} period={SEASON_PERIOD} "
        f"lease={LEASE_NAME} state_cm={STATE_CONFIGMAP}",
        flush=True,
    )

    while True:
        is_leader = ELECTOR.try_acquire_or_renew()

        # 1. Monitor (runs on both Leader and Standby so metrics on all pods stay fresh)
        rps = query_prometheus('sum(rate(haproxy_frontend_http_requests_total{proxy=~"http_in|https_in"}[20s]))')
        fw_bps = query_prometheus("sum(vnf_firewall_rx_bps)")
        cur_lb = get_replicas("vnf-lb")
        cur_be = get_replicas("vnf-backend")

        if not is_leader:
            was_leader = False
            STATE["observed_rps"] = rps
            STATE["firewall_bps"] = fw_bps
            STATE["lb_replicas"] = cur_lb
            STATE["backend_replicas"] = cur_be
            STATE["target_replicas"] = cur_be
            time.sleep(min(3, POLL_INTERVAL))
            continue

        if not was_leader:
            LAST_SCALE_TS = load_rm_state(FORECASTER)
            was_leader = True

        now = time.time()
        dt = max(now - history[-1][0], 1.0) if history else float(POLL_INTERVAL)
        history.append((now, rps))

        horizon_steps = max(1, int(round(PREDICT_HORIZON_SEC / max(POLL_INTERVAL, 1))))
        fc_res = FORECASTER.update(rps, dt=dt, horizon_steps=horizon_steps)
        ewma_pred = fc_res["ewma_pred"]
        hw_pred = fc_res["hw_pred"]
        cusum_score = fc_res["cusum_score"]
        spike_detected = fc_res["spike_detected"]

        predicted_rps = hw_pred if SCALING_MODE == "seasonal-hybrid" else ewma_pred

        STATE["observed_rps"] = rps
        STATE["predicted_rps"] = predicted_rps
        STATE["hw_predicted_rps"] = hw_pred
        STATE["cusum_score"] = cusum_score
        STATE["spike_detected"] = spike_detected
        STATE["firewall_bps"] = fw_bps
        STATE["lb_replicas"] = cur_lb
        STATE["backend_replicas"] = cur_be
        STATE["target_replicas"] = cur_be

        # 2. Analyze
        in_cooldown = (now - LAST_SCALE_TS) < COOLDOWN_SEC
        des_lb, des_be = cur_lb, cur_be
        action = "HOLD"
        if SCALING_MODE in ("predictive", "seasonal-hybrid"):
            effective_rps = max(rps, predicted_rps)
        else:
            effective_rps = rps

        if effective_rps >= SCALE_OUT_RPS or fw_bps >= SCALE_OUT_BPS or (SCALING_MODE == "seasonal-hybrid" and spike_detected):
            high_streak += 1
            low_streak = 0
        elif rps <= SCALE_IN_RPS and fw_bps <= SCALE_IN_BPS:
            low_streak += 1
            high_streak = 0
        else:
            high_streak = 0
            low_streak = 0

        if not in_cooldown:
            fast_trigger = (
                SCALING_MODE in ("predictive", "seasonal-hybrid")
                and (predicted_rps >= (SCALE_OUT_RPS * 2.0) or spike_detected == 1)
                and high_streak >= 1
            )
            if (high_streak >= SCALE_OUT_STREAK or fast_trigger) and (cur_lb < MAX_LB_REPLICAS or cur_be < MAX_BACKEND_REPLICAS):
                if SCALING_MODE in ("predictive", "seasonal-hybrid"):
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

        # 3. Plan & Execute
        if des_lb != cur_lb or des_be != cur_be:
            for dep, target_cnt in (("vnf-lb", des_lb), ("vnf-backend", des_be)):
                try:
                    set_replicas(dep, target_cnt)
                except Exception as exc:
                    print(f"[ERROR] Failed to scale {dep} to {target_cnt}: {exc}", flush=True)
            LAST_SCALE_TS = now
            high_streak = 0
            low_streak = 0
            STATE["lb_replicas"] = des_lb
            STATE["backend_replicas"] = des_be
            STATE["target_replicas"] = des_be
            if action == "SCALE_OUT":
                STATE["scale_out_total"] += 1
            elif action == "SCALE_IN":
                STATE["scale_in_total"] += 1

        # Persist state every scaling action or every 3 cycles for warm standby failover
        if action != "HOLD" or (FORECASTER.step % 3 == 0):
            save_rm_state(FORECASTER, LAST_SCALE_TS)

        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        print(
            f"[{ts}] leader={POD_NAME} mode={SCALING_MODE} rps={rps:.2f} pred={predicted_rps:.2f} "
            f"hw={hw_pred:.2f} cusum={cusum_score:.1f} spike={spike_detected} fw_bps={fw_bps:.0f} "
            f"lb={cur_lb}->{des_lb} be={cur_be}->{des_be} action={action} "
            f"(hi={high_streak}, lo={low_streak}, cooldown={in_cooldown})",
            flush=True,
        )
        with open(CSV_LOG, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(
                [
                    ts,
                    f"{rps:.2f}",
                    f"{predicted_rps:.2f}",
                    f"{hw_pred:.2f}",
                    f"{cusum_score:.2f}",
                    spike_detected,
                    f"{fw_bps:.0f}",
                    des_lb,
                    des_be,
                    action,
                ]
            )

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--self-test-forecast":
        run_forecast_self_test(sys.argv[2])
        sys.exit(0)

    def handle_signal(signum, _frame):
        print(f"[STOP] Received signal {signum}, saving state and releasing Lease...", flush=True)
        save_rm_state(FORECASTER, LAST_SCALE_TS)
        ELECTOR.release()
        os._exit(0)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    t = threading.Thread(target=mapek_loop, daemon=True)
    t.start()
    http.server.ThreadingHTTPServer(("0.0.0.0", METRICS_PORT), MetricsHandler).serve_forever()
