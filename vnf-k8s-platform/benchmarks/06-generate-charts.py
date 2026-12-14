#!/usr/bin/env python3
"""
Generate publication-ready academic charts (PNG + SVG) and SUMMARY.md
from VNF-K8s-Platform experimental CSV results.
Uses matplotlib when available, with a zero-dependency SVG fallback.
"""

from __future__ import annotations

import csv
import datetime
import html
import pathlib
from typing import Any

BASE_DIR = pathlib.Path(__file__).resolve().parent
RES_DIR = BASE_DIR / "results"
CHARTS_DIR = RES_DIR / "charts"

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Segoe UI", "Inter", "Liberation Sans", "DejaVu Sans", "Arial"],
            "font.size": 10.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#cbd5e1",
            "axes.labelcolor": "#334155",
            "xtick.color": "#475569",
            "ytick.color": "#475569",
        }
    )
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

SVG_FONT = "Segoe UI, Inter, Liberation Sans, DejaVu Sans, sans-serif"

COLUMN_LABELS = {
    "mode": "Chế độ",
    "configured_limit_mbps": "Ngưỡng (Mbps)",
    "measured_sender_mbps": "Đầu gửi (Mbps)",
    "measured_receiver_mbps": "Đầu nhận (Mbps)",
    "retransmits": "Gói gửi lại",
    "elapsed_sec": "Giây",
    "phase": "Giai đoạn",
    "observed_rps": "Tốc độ (RPS)",
    "vnf_lb_desired": "LB mục tiêu",
    "vnf_lb_ready": "LB sẵn sàng",
    "vnf_backend_desired": "Backend mục tiêu",
    "vnf_backend_ready": "Backend sẵn sàng",
    "target_vnf": "VNF mục tiêu",
    "fault_type": "Loại sự cố",
    "pod_deleted": "Pod bị xóa",
    "recovery_seconds": "Thời gian khôi phục (s)",
    "status": "Trạng thái",
    "controller": "Bộ điều khiển",
    "cpu_millicores": "CPU (mCPU)",
    "cpu_utilization_pct": "CPU (%)",
    "latency_ms": "Độ trễ (ms)",
    "vnf_lb_replicas": "Replica LB",
    "vnf_backend_replicas": "Replica Backend",
    "target_udp_mbps": "Tải UDP đặt (Mbps)",
    "measured_mbps": "Đo thực tế (Mbps)",
    "jitter_ms": "Jitter (ms)",
    "lost_percent": "Mất gói (%)",
    "attacker_ip": "IP tấn công",
    "attack_type": "Kiểu tấn công",
    "http_before_attack": "HTTP trước chặn",
    "mitigation_seconds": "Thời gian chặn (s)",
    "http_after_ban": "HTTP sau chặn",
    "legit_client_http": "HTTP khách hợp lệ",
    "engine": "Bộ lọc gói",
    "blocked_port23": "Chặn cổng 23",
    "blocked_blacklist": "Chặn IP đen",
    "measured_mbps": "Thông lượng (Mbps)",
    "host_cpu_pct": "CPU host (%)",
    "cluster_nodes": "Số node cụm",
    "failed_worker": "Worker bị tắt",
    "failover_worker": "Worker dự phòng",
    "eviction_toleration_sec": "Ngưỡng phát hiện (s)",
    "failover_seconds": "Thời gian chuyển đổi (s)",
    "test_case": "Hạng mục kiểm chứng",
    "target_component": "Thành phần",
    "metric_or_detail": "Chỉ số kiểm tra",
    "measured_value": "Kết quả đo",
    "expected_criterion": "Tiêu chí đạt",
    "step": "Bước (t)",
    "actual_rps": "Tải thực tế (RPS)",
    "ewma_pred_rps": "Dự báo EWMA (RPS)",
    "hw_cusum_pred_rps": "Holt-Winters + CUSUM (RPS)",
    "cusum_score": "Điểm CUSUM",
    "spike_detected": "Cờ đột biến",
}


def read_csv_dicts(path: pathlib.Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def svg_bar_chart(
    out_svg: pathlib.Path,
    title: str,
    ylabel: str,
    labels: list[str],
    series: list[tuple[str, list[float], str]],
) -> None:
    w, h = 760, 420
    ml, mr, mt, mb = 75, 30, 60, 75
    pw, ph = w - ml - mr, h - mt - mb
    max_val = max([v for _, vals, _ in series for v in vals] + [1.0]) * 1.15

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{w/2:.0f}" y="32" text-anchor="middle" font-family="{SVG_FONT}" font-size="16" font-weight="bold" fill="#1e293b">{html.escape(title)}</text>',
        f'<text x="20" y="{mt + ph/2:.0f}" text-anchor="middle" font-family="{SVG_FONT}" font-size="12" fill="#475569" transform="rotate(-90 20 {mt + ph/2:.0f})">{html.escape(ylabel)}</text>',
    ]
    for i in range(6):
        val = max_val * i / 5.0
        y = mt + ph - (ph * i / 5.0)
        lines.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        lines.append(f'<text x="{ml-8}" y="{y+4:.1f}" text-anchor="end" font-family="{SVG_FONT}" font-size="11" fill="#64748b">{val:.1f}</text>')

    n_groups = max(1, len(labels))
    n_ser = max(1, len(series))
    gw = pw / n_groups
    bw = min(48.0, (gw * 0.7) / n_ser)

    for gi, lbl in enumerate(labels):
        gx = ml + gi * gw + (gw - bw * n_ser) / 2.0
        for si, (_, vals, color) in enumerate(series):
            v = vals[gi] if gi < len(vals) else 0.0
            bh = (v / max_val) * ph
            bx = gx + si * bw
            by = mt + ph - bh
            lines.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw-4:.1f}" height="{bh:.1f}" fill="{color}" rx="3"/>')
            lines.append(f'<text x="{bx + (bw-4)/2:.1f}" y="{by-6:.1f}" text-anchor="middle" font-family="{SVG_FONT}" font-size="11" font-weight="bold" fill="#1e293b">{v:.2f}</text>')
        lines.append(f'<text x="{ml + gi*gw + gw/2:.1f}" y="{mt+ph+24}" text-anchor="middle" font-family="{SVG_FONT}" font-size="12" fill="#334155">{html.escape(lbl)}</text>')

    for si, (sname, _, color) in enumerate(series):
        lx = ml + si * 190
        ly = h - 22
        lines.append(f'<rect x="{lx}" y="{ly-10}" width="12" height="12" fill="{color}" rx="2"/>')
        lines.append(f'<text x="{lx+18}" y="{ly}" font-family="{SVG_FONT}" font-size="12" fill="#334155">{html.escape(sname)}</text>')

    lines.append(f'<line x1="{ml}" y1="{mt}" x2="{ml}" y2="{mt+ph}" stroke="#94a3b8" stroke-width="1.5"/>')
    lines.append(f'<line x1="{ml}" y1="{mt+ph}" x2="{ml+pw}" y2="{mt+ph}" stroke="#94a3b8" stroke-width="1.5"/>')
    lines.append("</svg>")
    out_svg.write_text("\n".join(lines), encoding="utf-8")


def svg_line_chart(
    out_svg: pathlib.Path,
    title: str,
    xlabel: str,
    ylabel: str,
    xs: list[float],
    series: list[tuple[str, list[float], str]],
) -> None:
    w, h = 780, 420
    ml, mr, mt, mb = 75, 35, 60, 75
    pw, ph = w - ml - mr, h - mt - mb
    max_x = max(xs + [1.0])
    min_x = min(xs + [0.0])
    span_x = max(1.0, max_x - min_x)
    max_y = max([v for _, vals, _ in series for v in vals] + [1.0]) * 1.15

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{w/2:.0f}" y="32" text-anchor="middle" font-family="{SVG_FONT}" font-size="16" font-weight="bold" fill="#1e293b">{html.escape(title)}</text>',
        f'<text x="{ml + pw/2:.0f}" y="{h-36}" text-anchor="middle" font-family="{SVG_FONT}" font-size="12" fill="#475569">{html.escape(xlabel)}</text>',
        f'<text x="20" y="{mt + ph/2:.0f}" text-anchor="middle" font-family="{SVG_FONT}" font-size="12" fill="#475569" transform="rotate(-90 20 {mt + ph/2:.0f})">{html.escape(ylabel)}</text>',
    ]
    for i in range(6):
        val = max_y * i / 5.0
        y = mt + ph - (ph * i / 5.0)
        lines.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        lines.append(f'<text x="{ml-8}" y="{y+4:.1f}" text-anchor="end" font-family="{SVG_FONT}" font-size="11" fill="#64748b">{val:.1f}</text>')

    for xv in xs[:: max(1, len(xs) // 8)]:
        px = ml + ((xv - min_x) / span_x) * pw
        lines.append(f'<text x="{px:.1f}" y="{mt+ph+18}" text-anchor="middle" font-family="{SVG_FONT}" font-size="11" fill="#64748b">{xv:.0f}</text>')

    for sname, vals, color in series:
        pts = []
        for xv, yv in zip(xs, vals):
            px = ml + ((xv - min_x) / span_x) * pw
            py = mt + ph - (yv / max_y) * ph
            pts.append(f"{px:.1f},{py:.1f}")
        if pts:
            lines.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{" ".join(pts)}"/>')
            for pt in pts:
                cx, cy = pt.split(",")
                lines.append(f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{color}"/>')

    for si, (sname, _, color) in enumerate(series):
        lx = ml + si * 220
        ly = h - 14
        lines.append(f'<rect x="{lx}" y="{ly-10}" width="14" height="4" fill="{color}"/>')
        lines.append(f'<text x="{lx+20}" y="{ly-4}" font-family="{SVG_FONT}" font-size="12" fill="#334155">{html.escape(sname)}</text>')

    lines.append(f'<line x1="{ml}" y1="{mt}" x2="{ml}" y2="{mt+ph}" stroke="#94a3b8" stroke-width="1.5"/>')
    lines.append(f'<line x1="{ml}" y1="{mt+ph}" x2="{ml+pw}" y2="{mt+ph}" stroke="#94a3b8" stroke-width="1.5"/>')
    lines.append("</svg>")
    out_svg.write_text("\n".join(lines), encoding="utf-8")


def generate_qos_chart(rows: list[dict[str, str]]) -> str | None:
    if not rows:
        return None
    label_map = {
        "baseline_unlimited": "Baseline (Unlimited)",
        "tc_tbf_50mbit": "tc TBF 50 Mbps",
        "tc_tbf_10mbit": "tc TBF 10 Mbps",
    }
    labels = [label_map.get(r["mode"], r["mode"]) for r in rows]
    sender = [float(r["measured_sender_mbps"]) for r in rows]
    receiver = [float(r["measured_receiver_mbps"]) for r in rows]

    svg_path = CHARTS_DIR / "01_qos_throughput.svg"
    png_path = CHARTS_DIR / "01_qos_throughput.png"

    if HAS_MPL:
        fig, ax = plt.subplots(figsize=(8.2, 4.6), dpi=200)
        x = list(range(len(labels)))
        width = 0.34
        b1 = ax.bar([i - width / 2 for i in x], sender, width, label="Sender Throughput (Mbps)", color="#2563eb")
        b2 = ax.bar([i + width / 2 for i in x], receiver, width, label="Receiver Throughput (Mbps)", color="#10b981")
        ax.set_title("Linux tc (TBF) QoS Traffic Shaping on VNF-Firewall Data Plane", fontsize=12, fontweight="bold")
        ax.set_ylabel("Throughput (Mbps)")
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        ax.legend()
        for bars in (b1, b2):
            for bar in bars:
                val = bar.get_height()
                ax.annotate(
                    f"{val:.1f}",
                    xy=(bar.get_x() + bar.get_width() / 2, val),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    fontsize=8.5,
                )
        fig.tight_layout()
        fig.savefig(png_path, dpi=220)
        fig.savefig(svg_path)
        plt.close(fig)
        return "charts/01_qos_throughput.png"

    svg_bar_chart(
        svg_path,
        "Linux tc (TBF) QoS Traffic Shaping on VNF-Firewall Data Plane",
        "Throughput (Mbps)",
        labels,
        [("Sender (Mbps)", sender, "#2563eb"), ("Receiver (Mbps)", receiver, "#10b981")],
    )
    return "charts/01_qos_throughput.svg"


def generate_autoscale_chart(rows: list[dict[str, str]]) -> str | None:
    if not rows:
        return None
    xs = [float(r["elapsed_sec"]) for r in rows]
    rps = [float(r["observed_rps"]) for r in rows]
    lb_rep = [float(r["vnf_lb_ready"]) for r in rows]
    be_rep = [float(r["vnf_backend_ready"]) for r in rows]

    svg_path = CHARTS_DIR / "02_mapek_autoscale.svg"
    png_path = CHARTS_DIR / "02_mapek_autoscale.png"

    if HAS_MPL:
        fig, ax1 = plt.subplots(figsize=(8.6, 4.6), dpi=200)
        ax2 = ax1.twinx()
        l1 = ax1.plot(xs, rps, color="#2563eb", marker="o", linewidth=2.2, label="Observed L7 Traffic (RPS)")
        ax1.axhline(30.0, color="#ef4444", linestyle="--", linewidth=1.1, label="Scale-Out Threshold (30 RPS)")
        ax1.axhline(10.0, color="#64748b", linestyle=":", linewidth=1.1, label="Scale-In Threshold (10 RPS)")
        l2 = ax2.step(xs, lb_rep, where="post", color="#10b981", linewidth=2.2, label="vnf-lb Ready Replicas")
        l3 = ax2.step(xs, be_rep, where="post", color="#f59e0b", linestyle="--", linewidth=2.0, label="vnf-backend Ready Replicas")

        ax1.set_title("MAPE-K Closed-Loop Auto-Scaling & Anti-Flapping Cooldown", fontsize=12, fontweight="bold")
        ax1.set_xlabel("Elapsed Time (seconds)")
        ax1.set_ylabel("Observed HTTP/HTTPS Rate (RPS)", color="#2563eb")
        ax2.set_ylabel("Active Pod Replicas", color="#059669")
        ax2.set_ylim(0, 4.6)
        ax2.set_yticks([1, 2, 3, 4])
        ax1.grid(True, linestyle="--", alpha=0.35)

        handles1, labels1 = ax1.get_legend_handles_labels()
        handles2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(handles1 + handles2, labels1 + labels2, loc="upper right", fontsize=8.5)
        fig.tight_layout()
        fig.savefig(png_path, dpi=220)
        fig.savefig(svg_path)
        plt.close(fig)
        return "charts/02_mapek_autoscale.png"

    svg_line_chart(
        svg_path,
        "MAPE-K Closed-Loop Auto-Scaling (RPS & Replicas x50)",
        "Elapsed Time (seconds)",
        "RPS / Scaled Replicas",
        xs,
        [
            ("Observed RPS", rps, "#2563eb"),
            ("vnf-lb Replicas (x50)", [v * 50 for v in lb_rep], "#10b981"),
        ],
    )
    return "charts/02_mapek_autoscale.svg"


def generate_mttr_chart(rows: list[dict[str, str]]) -> str | None:
    if not rows:
        return None
    labels = [r["target_vnf"] for r in rows]
    mttr = [float(r["recovery_seconds"]) for r in rows]

    svg_path = CHARTS_DIR / "03_self_healing_mttr.svg"
    png_path = CHARTS_DIR / "03_self_healing_mttr.png"

    if HAS_MPL:
        fig, ax = plt.subplots(figsize=(7.2, 4.3), dpi=200)
        bars = ax.bar(labels, mttr, width=0.42, color=["#f97316", "#0ea5e9"][: len(labels)])
        ax.set_title("VNF Fault Injection & Self-Healing Recovery Time (MTTR)", fontsize=12, fontweight="bold")
        ax.set_ylabel("End-to-End HTTP 200 Recovery Time (seconds)")
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        for bar in bars:
            val = bar.get_height()
            ax.annotate(
                f"{val:.2f} s",
                xy=(bar.get_x() + bar.get_width() / 2, val),
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                fontweight="bold",
            )
        fig.tight_layout()
        fig.savefig(png_path, dpi=220)
        fig.savefig(svg_path)
        plt.close(fig)
        return "charts/03_self_healing_mttr.png"

    svg_bar_chart(
        svg_path,
        "VNF Fault Injection & Self-Healing Recovery Time (MTTR)",
        "Recovery Time (seconds)",
        labels,
        [("End-to-End HTTP 200 MTTR (s)", mttr, "#0ea5e9")],
    )
    return "charts/03_self_healing_mttr.svg"


def generate_comparison_chart(rows: list[dict[str, str]]) -> str | None:
    if not rows:
        return None
    hpa_rows = [r for r in rows if r["controller"] == "k8s_hpa_cpu"]
    reactive_rows = [r for r in rows if r["controller"] in ("reactive_mapek", "custom_mapek_rps")]
    pred_rows = [r for r in rows if r["controller"] == "predictive_mapek"]
    if not hpa_rows or (not reactive_rows and not pred_rows):
        return None

    ref_rows = pred_rows or reactive_rows
    xs = [float(r["elapsed_sec"]) for r in ref_rows]
    hpa_xs = [float(r["elapsed_sec"]) for r in hpa_rows]
    hpa_rep = [float(r["vnf_lb_replicas"]) for r in hpa_rows]
    hpa_cpu = [float(r["cpu_utilization_pct"]) for r in hpa_rows]

    svg_path = CHARTS_DIR / "04_mapek_vs_hpa.svg"
    png_path = CHARTS_DIR / "04_mapek_vs_hpa.png"

    if HAS_MPL:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.5), dpi=200)
        if reactive_rows:
            ax1.step(
                [float(r["elapsed_sec"]) for r in reactive_rows],
                [float(r["vnf_lb_replicas"]) for r in reactive_rows],
                where="post",
                color="#10b981",
                linewidth=2.3,
                marker="o",
                label="Reactive MAPE-K (RPS >= 30)",
            )
        if pred_rows:
            ax1.step(
                [float(r["elapsed_sec"]) for r in pred_rows],
                [float(r["vnf_lb_replicas"]) for r in pred_rows],
                where="post",
                color="#7c3aed",
                linewidth=2.5,
                marker="D",
                label="Predictive MAPE-K (EWMA + Trend)",
            )
        ax1.step(
            hpa_xs,
            hpa_rep,
            where="post",
            color="#ef4444",
            linestyle="--",
            linewidth=2.2,
            marker="s",
            label="Default K8s HPA (CPU >= 60%)",
        )
        ax1.set_title("Scaling Responsiveness (vnf-lb Replicas)", fontsize=11, fontweight="bold")
        ax1.set_xlabel("Elapsed Load Time (seconds)")
        ax1.set_ylabel("Desired Replicas")
        ax1.set_ylim(0.5, 4.5)
        ax1.set_yticks([1, 2, 3, 4])
        ax1.grid(True, linestyle="--", alpha=0.4)
        ax1.legend(fontsize=8.2)

        if pred_rows:
            ax2.plot(
                [float(r["elapsed_sec"]) for r in pred_rows],
                [float(r["observed_rps"]) for r in pred_rows],
                color="#7c3aed",
                marker="D",
                linewidth=2.1,
                label="Predictive MAPE-K RPS",
            )
        if reactive_rows:
            ax2.plot(
                [float(r["elapsed_sec"]) for r in reactive_rows],
                [float(r["observed_rps"]) for r in reactive_rows],
                color="#2563eb",
                marker="o",
                linewidth=2.0,
                label="Reactive MAPE-K RPS",
            )
        ax2.plot(
            hpa_xs,
            hpa_cpu,
            color="#f59e0b",
            marker="^",
            linestyle="--",
            linewidth=2.0,
            label="HPA HAProxy CPU (%)",
        )
        ax2.axhline(60.0, color="#ef4444", linestyle=":", linewidth=1.2, label="HPA 60% CPU Trigger")
        ax2.set_title("Telemetry Signal: L7 RPS vs Low CPU% on I/O VNF", fontsize=11, fontweight="bold")
        ax2.set_xlabel("Elapsed Load Time (seconds)")
        ax2.set_ylabel("RPS / CPU Utilization (%)")
        ax2.grid(True, linestyle="--", alpha=0.4)
        ax2.legend(fontsize=8.2)

        fig.suptitle("Comparative Evaluation: Kubernetes HPA vs Reactive vs Predictive MAPE-K", fontsize=12.2, fontweight="bold")
        fig.tight_layout()
        fig.savefig(png_path, dpi=220)
        fig.savefig(svg_path)
        plt.close(fig)
        return "charts/04_mapek_vs_hpa.png"

    svg_series = []
    if pred_rows:
        svg_series.append(("Predictive MAPE-K", [float(r["vnf_lb_replicas"]) for r in pred_rows], "#7c3aed"))
    if reactive_rows:
        svg_series.append(("Reactive MAPE-K", [float(r["vnf_lb_replicas"]) for r in reactive_rows], "#10b981"))
    svg_series.append(("Default K8s HPA (CPU >= 60%)", hpa_rep[: len(xs)], "#ef4444"))
    svg_line_chart(
        svg_path,
        "Comparative Evaluation: HPA vs Reactive vs Predictive MAPE-K",
        "Elapsed Load Time (seconds)",
        "vnf-lb Replicas",
        xs,
        svg_series,
    )
    return "charts/04_mapek_vs_hpa.svg"


def format_md_table(rows: list[dict[str, str]]) -> str:
    if not rows:
        return "Chưa có dữ liệu.\n"
    headers = list(rows[0].keys())
    display_headers = [COLUMN_LABELS.get(h, h) for h in headers]
    out = [
        "| " + " | ".join(display_headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(h, "")) for h in headers) + " |")
    return "\n".join(out) + "\n"


def generate_architecture_diagram() -> str | None:
    if not HAS_MPL:
        return None
    from matplotlib.patches import FancyBboxPatch

    fig, ax = plt.subplots(figsize=(10.6, 5.2), dpi=220)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 54)
    ax.axis("off")

    # Background planes
    mp = FancyBboxPatch((2, 31), 96, 19, boxstyle="round,pad=0.6", facecolor="#eff6ff", edgecolor="#3b82f6", linewidth=1.4)
    dp = FancyBboxPatch((2, 3), 96, 23, boxstyle="round,pad=0.6", facecolor="#f0fdf4", edgecolor="#10b981", linewidth=1.4)
    ax.add_patch(mp)
    ax.add_patch(dp)

    ax.text(4, 47.8, "Management Plane (Flannel CNI - eth0)", fontsize=11, fontweight="bold", color="#1d4ed8")
    ax.text(4, 23.8, "Data Plane (Multus Bridge CNI - net1 / net2 - Service Function Chaining)", fontsize=11, fontweight="bold", color="#047857")

    def draw_box(x, y, w, h, title, sub, fc, ec):
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4", facecolor=fc, edgecolor=ec, linewidth=1.3)
        ax.add_patch(box)
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=9.5, fontweight="bold", color="#0f172a")
        ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=8.0, color="#334155")

    # Management Plane components
    draw_box(5, 34, 28, 10.5, "Prometheus + Alertmanager", ":30090 PVC + :30093 (5 Alerts)", "#ffffff", "#60a5fa")
    draw_box(37, 34, 21, 10.5, "Grafana (:30300)", "Dashboard 8 biểu đồ", "#ffffff", "#60a5fa")
    draw_box(62, 34, 34, 10.5, "HA Resource Manager (x2)", "Lease HA + Holt-Winters/CUSUM", "#dbeafe", "#2563eb")

    # Data Plane components
    draw_box(4, 7.5, 16, 12.5, "traffic-client", "net1: 10.10.1.100\n(net-access)", "#ffffff", "#34d399")
    draw_box(24, 7.5, 17, 12.5, "vnf-firewall", "10.10.1.10 / 2.10\nSOAR TTL + ConfigMap", "#fef3c7", "#f59e0b")
    draw_box(45, 7.5, 16, 12.5, "vnf-router", "10.10.2.20 / 3.20\nMultus L7 Sync", "#ffffff", "#34d399")
    draw_box(65, 14.5, 15, 7.5, "vnf-lb (1..3)", "TLS 1.3 + L7 DDoS\nStick-Tables", "#dcfce7", "#16a34a")
    draw_box(83, 14.5, 13, 7.5, "vnf-backend", "NGINX (1..4)\nmTLS :8443", "#ffffff", "#16a34a")
    draw_box(67, 5.0, 27, 6.8, "vnf-iperf-server (10.10.3.100)", "Đích đo thông lượng TCP / UDP (net-core)", "#ffffff", "#34d399")

    # Arrows
    arrow_kw = dict(arrowstyle="-|>", lw=1.6, color="#334155", mutation_scale=12)
    ax.annotate("", xy=(38, 39.2), xytext=(30, 39.2), arrowprops=arrow_kw)
    ax.annotate("", xy=(68, 41.2), xytext=(30, 41.2), arrowprops=dict(arrowstyle="-|>", lw=1.2, ls="--", color="#2563eb", mutation_scale=11, connectionstyle="arc3,rad=-0.18"))
    ax.annotate("", xy=(72.5, 22.4), xytext=(80, 34), arrowprops=dict(arrowstyle="-|>", lw=1.4, ls="--", color="#1d4ed8", mutation_scale=11))
    ax.annotate("", xy=(89.5, 22.4), xytext=(83, 34), arrowprops=dict(arrowstyle="-|>", lw=1.4, ls="--", color="#1d4ed8", mutation_scale=11))

    ax.annotate("", xy=(24, 13.7), xytext=(20, 13.7), arrowprops=arrow_kw)
    ax.annotate("", xy=(45, 13.7), xytext=(41, 13.7), arrowprops=arrow_kw)
    ax.annotate("", xy=(65, 18.2), xytext=(61, 15.5), arrowprops=arrow_kw)
    ax.annotate("", xy=(83, 18.2), xytext=(80, 18.2), arrowprops=arrow_kw)
    ax.annotate("", xy=(67, 8.4), xytext=(61, 11.5), arrowprops=arrow_kw)

    ax.set_title("Kiến trúc hệ thống VNF-K8s Platform (ETSI NFV / CNF)", fontsize=12.5, fontweight="bold", pad=8)
    out_png = CHARTS_DIR / "00_architecture_sfc.png"
    fig.tight_layout()
    fig.savefig(out_png, dpi=220)
    plt.close(fig)
    return "charts/00_architecture_sfc.png"


def generate_mapek_diagram() -> str | None:
    if not HAS_MPL:
        return None
    from matplotlib.patches import FancyBboxPatch

    fig, ax = plt.subplots(figsize=(9.6, 4.4), dpi=220)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 46)
    ax.axis("off")

    def box(x, y, w, h, title, sub, fc, ec):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.5", facecolor=fc, edgecolor=ec, linewidth=1.4)
        ax.add_patch(p)
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontsize=10, fontweight="bold", color="#0f172a")
        ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=8.3, color="#334155")

    box(4, 24, 20, 14, "1. Monitor", "Truy vấn Prometheus (5s)\nRPS & Firewall bps", "#dbeafe", "#2563eb")
    box(29, 24, 22, 14, "2. Analyze", "Hysteresis + Streak\nRPS>=30 | bps>=80M", "#fef3c7", "#d97706")
    box(56, 24, 19, 14, "3. Plan", "Cooldown 25s\nTính replicas (1..4)", "#dcfce7", "#16a34a")
    box(79, 24, 17, 14, "4. Execute", "PATCH K8s Scale API\nvnf-lb & vnf-backend", "#f3e8ff", "#7c3aed")
    box(25, 4, 50, 12, "Knowledge (Tri thức & Giám sát)", "Lưu lịch sử quyết định (rm_decisions.csv) & xuất :9105/metrics", "#f1f5f9", "#64748b")

    akw = dict(arrowstyle="-|>", lw=1.7, color="#334155", mutation_scale=13)
    ax.annotate("", xy=(29, 31), xytext=(24, 31), arrowprops=akw)
    ax.annotate("", xy=(56, 31), xytext=(51, 31), arrowprops=akw)
    ax.annotate("", xy=(79, 31), xytext=(75, 31), arrowprops=akw)
    ax.annotate("", xy=(75, 10), xytext=(87.5, 24), arrowprops=dict(arrowstyle="-|>", lw=1.4, color="#64748b", mutation_scale=12, connectionstyle="arc3,rad=-0.2"))
    ax.annotate("", xy=(14, 24), xytext=(25, 10), arrowprops=dict(arrowstyle="-|>", lw=1.4, ls="--", color="#2563eb", mutation_scale=12, connectionstyle="arc3,rad=-0.2"))

    ax.set_title("Vòng lặp quản lý tài nguyên tự động MAPE-K chống dao động", fontsize=12.5, fontweight="bold", pad=8)
    out_png = CHARTS_DIR / "00_mapek_loop.png"
    fig.tight_layout()
    fig.savefig(out_png, dpi=220)
    plt.close(fig)
    return "charts/00_mapek_loop.png"


def generate_xdp_chart(rows: list[dict[str, str]]) -> str | None:
    if not rows:
        return None
    label_map = {
        "iptables": "iptables (Netfilter)",
        "ebpf_xdp": "eBPF / XDP (Driver)",
    }
    labels = [label_map.get(r["engine"], r["engine"]) for r in rows]
    mbps = [float(r["measured_mbps"]) for r in rows]
    cpu = [float(r.get("host_cpu_pct", 0.0)) for r in rows]

    svg_path = CHARTS_DIR / "05_xdp_vs_iptables.svg"
    png_path = CHARTS_DIR / "05_xdp_vs_iptables.png"

    if HAS_MPL:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 4.2), dpi=200)
        b1 = ax1.bar(labels, mbps, width=0.45, color=["#f59e0b", "#2563eb"][: len(labels)])
        ax1.set_title("Packet Filtering Throughput (Mbps)", fontsize=11, fontweight="bold")
        ax1.set_ylabel("Throughput (Mbps)")
        ax1.grid(axis="y", linestyle="--", alpha=0.4)
        for bar in b1:
            v = bar.get_height()
            ax1.annotate(f"{v:.0f}", xy=(bar.get_x() + bar.get_width() / 2, v), xytext=(0, 3), textcoords="offset points", ha="center", fontweight="bold")

        b2 = ax2.bar(labels, cpu, width=0.45, color=["#ef4444", "#10b981"][: len(labels)])
        ax2.set_title("Host CPU Utilization (%)", fontsize=11, fontweight="bold")
        ax2.set_ylabel("Host CPU (%)")
        ax2.grid(axis="y", linestyle="--", alpha=0.4)
        for bar in b2:
            v = bar.get_height()
            ax2.annotate(f"{v:.1f}%", xy=(bar.get_x() + bar.get_width() / 2, v), xytext=(0, 3), textcoords="offset points", ha="center", fontweight="bold")

        fig.suptitle("So sánh hiệu năng lọc gói: iptables vs eBPF/XDP", fontsize=12.5, fontweight="bold")
        fig.tight_layout()
        fig.savefig(png_path, dpi=220)
        fig.savefig(svg_path)
        plt.close(fig)
        return "charts/05_xdp_vs_iptables.png"

    svg_bar_chart(
        svg_path,
        "Packet Filtering Comparison: iptables vs eBPF/XDP",
        "Throughput (Mbps)",
        labels,
        [("Throughput (Mbps)", mbps, "#2563eb")],
    )
    return "charts/05_xdp_vs_iptables.svg"


def generate_forecast_chart(rows: list[dict[str, str]]) -> str | None:
    if not rows:
        return None
    xs = [float(r["step"]) for r in rows]
    actual = [float(r["actual_rps"]) for r in rows]
    ewma = [float(r["ewma_pred_rps"]) for r in rows]
    hw = [float(r["hw_cusum_pred_rps"]) for r in rows]
    spikes = [int(r.get("spike_detected", 0)) for r in rows]

    svg_path = CHARTS_DIR / "07_forecast_holt_winters.svg"
    png_path = CHARTS_DIR / "07_forecast_holt_winters.png"

    if HAS_MPL:
        fig, ax = plt.subplots(figsize=(9.2, 4.6), dpi=200)
        ax.plot(xs, actual, color="#0f172a", linewidth=2.3, marker="o", markersize=4, label="Actual Workload (Periodic + Non-Linear Spike)")
        ax.plot(xs, ewma, color="#f59e0b", linestyle="--", linewidth=2.0, label="Classic EWMA + Linear Trend")
        ax.plot(xs, hw, color="#2563eb", linewidth=2.2, marker="s", markersize=3.5, label="Holt-Winters Seasonal + CUSUM Hybrid")

        spike_xs = [x for x, s in zip(xs, spikes) if s == 1]
        spike_ys = [y for y, s in zip(actual, spikes) if s == 1]
        if spike_xs:
            ax.scatter(spike_xs, spike_ys, color="#ef4444", s=70, zorder=5, label="CUSUM Non-Linear Spike Trigger")

        ax.axvspan(0, 11.5, color="#f1f5f9", alpha=0.7, label="Initial Seasonal Warm-up (1 Cycle)")
        ax.set_title("Traffic Forecasting: Holt-Winters Seasonal + CUSUM vs Classic EWMA", fontsize=12, fontweight="bold")
        ax.set_xlabel("Time Step (t)")
        ax.set_ylabel("HTTP/HTTPS Request Rate (RPS)")
        ax.grid(True, linestyle="--", alpha=0.38)
        ax.legend(loc="upper left", fontsize=8.5)
        fig.tight_layout()
        fig.savefig(png_path, dpi=220)
        fig.savefig(svg_path)
        plt.close(fig)
        return "charts/07_forecast_holt_winters.png"

    svg_line_chart(
        svg_path,
        "Traffic Forecasting: Holt-Winters + CUSUM vs EWMA",
        "Time Step (t)",
        "Request Rate (RPS)",
        xs,
        [
            ("Actual RPS", actual, "#0f172a"),
            ("EWMA Pred", ewma, "#f59e0b"),
            ("Holt-Winters + CUSUM", hw, "#2563eb"),
        ],
    )
    return "charts/07_forecast_holt_winters.svg"


def main() -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    generate_architecture_diagram()
    generate_mapek_diagram()
    qos_rows = read_csv_dicts(RES_DIR / "qos_throughput.csv")
    udp_rows = read_csv_dicts(RES_DIR / "qos_udp_jitter.csv")
    auto_rows = read_csv_dicts(RES_DIR / "autoscale_timeseries.csv")
    mttr_rows = read_csv_dicts(RES_DIR / "self_healing_mttr.csv")
    cmp_rows = read_csv_dicts(RES_DIR / "mapek_vs_hpa.csv")
    sec_rows = read_csv_dicts(RES_DIR / "security_mitigation.csv")
    xdp_rows = read_csv_dicts(RES_DIR / "xdp_vs_iptables.csv")
    mn_rows = read_csv_dicts(RES_DIR / "multinode_failover.csv")
    fc_rows = read_csv_dicts(RES_DIR / "forecast_comparison.csv")
    res_rows = read_csv_dicts(RES_DIR / "resilience_l7_security.csv")

    c1 = generate_qos_chart(qos_rows)
    c2 = generate_autoscale_chart(auto_rows)
    c3 = generate_mttr_chart(mttr_rows)
    c4 = generate_comparison_chart(cmp_rows)
    c5 = generate_xdp_chart(xdp_rows)
    c7 = generate_forecast_chart(fc_rows)

    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    backend_label = "matplotlib PNG+SVG" if HAS_MPL else "pure-Python SVG"
    md: list[str] = [
        "# Tổng hợp kết quả thực nghiệm (vnf-k8s-platform)",
        "",
        f"Cập nhật tự động từ dữ liệu CSV thực nghiệm lúc {now_utc} (bộ vẽ: {backend_label}).",
        "",
        "## 1. Định hình băng thông QoS với Linux tc (TBF) trên vnf-firewall",
        "",
    ]
    if c1:
        md.extend([f"![QoS Throughput]({c1})", ""])
    md.extend([format_md_table(qos_rows), ""])
    if udp_rows:
        md.extend(["### Đo kiểm Jitter và tỷ lệ mất gói UDP (iperf3 UDP 20 Mbps)", "", format_md_table(udp_rows), ""])

    md.extend(["## 2. Co giãn tài nguyên khép kín MAPE-K và chống dao động", ""])
    if c2:
        md.extend([f"![MAPE-K Autoscaling]({c2})", ""])
    md.extend([format_md_table(auto_rows), ""])

    md.extend(["## 3. Tự phục hồi sự cố (Self-Healing MTTR) khi xóa nóng Pod VNF", ""])
    if c3:
        md.extend([f"![Self-Healing MTTR]({c3})", ""])
    md.extend([format_md_table(mttr_rows), ""])

    if cmp_rows:
        md.extend(["## 4. Đối sánh Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K", ""])
        if c4:
            md.extend([f"![MAPE-K vs HPA]({c4})", ""])
        md.extend([format_md_table(cmp_rows), ""])

    if sec_rows:
        md.extend(["## 5. Tự phòng thủ vòng kín chống quét cổng (Mini-SOAR)", "", format_md_table(sec_rows), ""])

    if xdp_rows:
        md.extend(["## 6. So sánh hiệu năng lọc gói eBPF/XDP và iptables", ""])
        if c5:
            md.extend([f"![eBPF/XDP vs iptables]({c5})", ""])
        md.extend([format_md_table(xdp_rows), ""])

    if mn_rows:
        md.extend(["## 7. Thử nghiệm cụm 3 node và tự phục hồi khi mất Worker Node", "", format_md_table(mn_rows), ""])

    if (CHARTS_DIR / "06_grafana_dashboard.png").exists():
        md.extend(["## 8. Ảnh chụp giao diện Grafana Dashboard thực tế", "", "![Grafana Dashboard](charts/06_grafana_dashboard.png)", ""])

    if fc_rows:
        md.extend(["## 9. Dự báo tải chu kỳ và đột biến phi tuyến (Holt-Winters + CUSUM vs EWMA)", ""])
        if c7:
            md.extend([f"![Holt-Winters Forecast]({c7})", ""])

    if res_rows:
        md.extend(["## 10. Kiểm chứng HA Leader Election, Lưu trạng thái, Phòng thủ L7 DDoS, mTLS & Helm/Alertmanager", "", format_md_table(res_rows), ""])

    summary_path = RES_DIR / "SUMMARY.md"
    summary_path.write_text("\n".join(md), encoding="utf-8")
    print(f"Generated charts in {CHARTS_DIR} and summary report at {summary_path}")


if __name__ == "__main__":
    main()
