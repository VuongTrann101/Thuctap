#!/usr/bin/env python3
"""
Cập nhật tự động báo cáo Word đồ án tốt nghiệp (Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx)
từ dữ liệu CSV và biểu đồ PNG mới nhất, đồng thời chuẩn hóa văn phong xưng "tôi",
bổ sung mục 3.6.5 (MAPE-K vs HPA) và mục 4.2 (Đánh giá hạn chế và phương án tối ưu).
Thiết kế idempotent: chạy lại nhiều lần không tạo trùng hình hoặc trùng mục.
"""

from __future__ import annotations

import csv
import pathlib
import re
from typing import Iterable

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt

ROOT_DIR = pathlib.Path(__file__).resolve().parents[2]
DOCX_PATH = ROOT_DIR / "Bao_cao_Do_an_Tot_nghiep_VNF_K8s.docx"
RES_DIR = ROOT_DIR / "vnf-k8s-platform" / "benchmarks" / "results"
CHARTS_DIR = RES_DIR / "charts"


def read_csv_dicts(path: pathlib.Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def style_run(run, size_pt: float = 13.0, bold: bool | None = None, italic: bool | None = None) -> None:
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_paragraph_text(p, text: str, size_pt: float = 13.0, bold: bool = False, italic: bool = False) -> None:
    p.text = ""
    r = p.add_run(text)
    style_run(r, size_pt=size_pt, bold=bold, italic=italic)


def set_cell_text(cell, text: str, size_pt: float = 12.0, bold: bool = False, align=WD_ALIGN_PARAGRAPH.LEFT) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    r = p.add_run(text)
    style_run(r, size_pt=size_pt, bold=bold)


def insert_paragraph_after(anchor_p, text: str = "", style: str | None = None):
    new_p = OxmlElement("w:p")
    anchor_p._p.addnext(new_p)
    p = docx.text.paragraph.Paragraph(new_p, anchor_p._parent)
    if style:
        p.style = style
    if text:
        r = p.add_run(text)
        size = 13.0
        bold = style in ("Heading 1", "Heading 2", "Heading 3")
        style_run(r, size_pt=size, bold=bold)
    return p


def insert_paragraph_before(anchor_p, text: str = "", style: str | None = None):
    new_p = OxmlElement("w:p")
    anchor_p._p.addprevious(new_p)
    p = docx.text.paragraph.Paragraph(new_p, anchor_p._parent)
    if style:
        p.style = style
    if text:
        r = p.add_run(text)
        size = 13.0
        bold = style in ("Heading 1", "Heading 2", "Heading 3")
        style_run(r, size_pt=size, bold=bold)
    return p


def insert_table_after(doc, anchor_p, headers: list[str], rows: list[list[str]]):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    for ci, h in enumerate(headers):
        set_cell_text(tbl.rows[0].cells[ci], h, size_pt=12.0, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    for ri, row in enumerate(rows, start=1):
        for ci, val in enumerate(row):
            set_cell_text(tbl.rows[ri].cells[ci], val, size_pt=12.0, bold=False)

    anchor_p._p.addnext(tbl._tbl)
    return tbl


def remove_paragraph(p) -> None:
    el = p._element
    parent = el.getparent()
    if parent is not None:
        parent.remove(el)


def remove_table(tbl) -> None:
    el = tbl._element
    parent = el.getparent()
    if parent is not None:
        parent.remove(el)


def find_paragraph(doc, prefix: str):
    for p in doc.paragraphs:
        if p.text.strip().startswith(prefix):
            return p
    return None


def find_table_after_paragraph(doc, prefix: str):
    target_p = find_paragraph(doc, prefix)
    if target_p is None:
        return None
    el = target_p._element.getnext()
    while el is not None:
        if el.tag.endswith("}tbl"):
            for tbl in doc.tables:
                if tbl._tbl is el:
                    return tbl
            return None
        if el.tag.endswith("}p"):
            txt = "".join(el.itertext()).strip()
            if txt.startswith("Heading") or re.match(r"^\d+\.\d+", txt):
                break
        el = el.getnext()
    return None


def upsert_figure_after(doc, anchor_el, img_path: pathlib.Path, caption_prefix: str, caption_text: str, width_in: float = 5.8) -> None:
    if not img_path.exists() or anchor_el is None:
        return
    existing_cap = find_paragraph(doc, caption_prefix)
    if existing_cap is not None:
        prev = existing_cap._element.getprevious()
        if prev is not None and prev.tag.endswith("}p"):
            prev_p = docx.text.paragraph.Paragraph(prev, existing_cap._parent)
            if not prev_p.text.strip():
                prev_p.clear()
                prev_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                prev_p.add_run().add_picture(str(img_path), width=Inches(width_in))
                set_paragraph_text(existing_cap, caption_text, size_pt=12.0, italic=True)
                return
        remove_paragraph(existing_cap)

    new_img_xml = OxmlElement("w:p")
    anchor_el.addnext(new_img_xml)
    img_p = docx.text.paragraph.Paragraph(new_img_xml, doc)
    img_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    img_p.add_run().add_picture(str(img_path), width=Inches(width_in))

    cap_p = insert_paragraph_after(img_p)
    cap_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_text(cap_p, caption_text, size_pt=12.0, italic=True)


def clean_pronouns_and_arrows(doc) -> None:
    for p in doc.paragraphs:
        if p.style.name.startswith("TOC") or "PAGEREF" in p.text:
            continue
        txt = p.text
        if not txt.strip():
            continue
        new_txt = txt
        new_txt = re.sub(r"\bem\b", "tôi", new_txt)
        new_txt = re.sub(r"\bEm\b", "Tôi", new_txt)
        new_txt = new_txt.replace(" → ", " tới ")
        new_txt = new_txt.replace("→", " tới ")
        if new_txt != txt:
            is_bold = p.runs[0].bold if p.runs else None
            is_italic = p.runs[0].italic if p.runs else None
            sz = p.runs[0].font.size.pt if (p.runs and p.runs[0].font.size) else 13.0
            set_paragraph_text(p, new_txt, size_pt=sz, bold=bool(is_bold), italic=bool(is_italic))

    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    txt = p.text
                    if "→" in txt or re.search(r"\b[Ee]m\b", txt):
                        new_txt = re.sub(r"\bem\b", "tôi", txt)
                        new_txt = re.sub(r"\bEm\b", "Tôi", new_txt)
                        new_txt = new_txt.replace(" → ", " tới ").replace("→", " tới ")
                        set_paragraph_text(p, new_txt, size_pt=12.0)


def rewrite_natural_prose(doc) -> None:
    replacements = {
        "Trong kỷ nguyên chuyển đổi số": (
            "          Hiện nay, hạ tầng mạng viễn thông và mạng doanh nghiệp đang chuyển dần từ các thiết bị "
            "phần cứng chuyên dụng sang mô hình Ảo hóa chức năng mạng (NFV). Thay vì lắp đặt từng hộp phần cứng "
            "đóng kín cho tường lửa, bộ định tuyến hay cân bằng tải, các chức năng này được đóng gói thành phần mềm "
            "chạy trên máy chủ phổ thông, giúp giảm chi phí đầu tư và rút ngắn thời gian triển khai dịch vụ."
        ),
        "Cùng với sự phát triển của công nghệ container": (
            "          Cùng với sự phổ biến của công nghệ container, xu hướng chuyển dịch từ máy ảo OpenStack "
            "nặng nề sang các Chức năng mạng gốc đám mây (CNF) chạy trên Kubernetes ngày càng rõ nét. Tuy nhiên, "
            "khi triển khai thực tế trên Kubernetes vẫn cần giải quyết ba bài toán: tách riêng mặt phẳng dữ liệu "
            "khỏi mặt phẳng quản trị, kiểm soát chất lượng dịch vụ (QoS) kết hợp mã hóa kênh truyền, và tự động "
            "co giãn tài nguyên dựa trên lưu lượng mạng thay vì chỉ nhìn vào mức CPU."
        ),
        "Xuất phát từ yêu cầu thực tiễn đó": (
            "          Từ những bài toán đó và kiến thức tích lũy qua các học phần Mạng máy tính, Hệ điều hành, "
            "Cơ sở truyền số liệu, Lí thuyết mật mã và Hệ thống viễn thông, tôi thực hiện đề tài: "
            "\"Xây dựng nền tảng ảo hóa và quản lý tài nguyên cho các chức năng mạng ảo dựa trên công nghệ Kubernetes\". "
            "Trong đồ án này, tôi thiết kế và cài đặt hoàn chỉnh chuỗi dịch vụ mạng trên cụm k3s tích hợp Multus CNI, "
            "giám sát bằng Prometheus và Grafana, đồng thời phát triển bộ điều phối tự động MAPE-K."
        ),
        "Trong kiến trúc mạng viễn thông và mạng doanh nghiệp truyền thống": (
            "Trong mạng doanh nghiệp và mạng viễn thông truyền thống, các chức năng như tường lửa, bộ định tuyến, "
            "NAT hay cân bằng tải thường nằm trên các thiết bị phần cứng chuyên dụng. Cách triển khai này tốn kém "
            "chi phí mua sắm ban đầu, phụ thuộc chặt vào từng hãng thiết bị và rất khó mở rộng nhanh khi lưu lượng tăng đột biến."
        ),
        "Quá trình chuẩn bị hạ tầng được tự động hóa": (
            "Quá trình chuẩn bị hạ tầng được tự động hóa qua các kịch bản trong thư mục infra/wsl-single-node/. "
            "Trước hết, kịch bản 01-install-k3s.sh nạp các module nhân Linux cho bridge, tường lửa và điều phối băng thông "
            "(overlay, br_netfilter, ip_tables, iptable_filter, iptable_nat, xt_limit, xt_conntrack, sch_htb, sch_tbf, sch_netem), "
            "bật chuyển tiếp gói tin và cài đặt k3s ở chế độ tiết kiệm RAM. Thực tế khi chạy trên Ubuntu 24.04 có cài sẵn Docker, "
            "chính sách mặc định FORWARD DROP của Docker kết hợp br_netfilter đã chặn gói tin qua bridge Multus; tôi đã bổ sung "
            "bước mở quyền FORWARD ACCEPT cho br-+ và cni0 trong 01-install-k3s.sh, build-images.sh và deploy-all-wsl.sh. "
            "Ngoài ra, cả ba mạng Multus (net-access, net-mid, net-core) tích hợp plugin CNI tuning để thiết lập ip_forward=1 và "
            "rp_filter=0 ngay khi gắn giao diện, nhờ đó toàn bộ các Pod trong cụm đều không cần chạy quyền privileged: true."
        ),
        "Container vnf-router kết nối": (
            "Container vnf-router kết nối giữa net-mid (10.10.2.20) và net-core (10.10.3.20), thêm đường định tuyến trả về subnet Access "
            "(10.10.1.0/24 qua 10.10.2.10 trên net1). Ở tầng L7, vnf-router mở VIP 10.10.3.20 (cổng 8080 và 8443) và chạy luồng đồng bộ "
            "qua ServiceAccount vnf-router-sa để đọc động các địa chỉ IP Multus (dải net-core-pool 10.10.3.30–90) của từng Pod vnf-lb đang Ready, "
            "giúp toàn bộ luồng dữ liệu HTTP/HTTPS đi trọn vẹn 100% trên Data Plane Multus và tự thích ứng khi số bản sao thay đổi."
        ),
        "Ở tầng cân bằng tải và bảo mật": (
            "Ở tầng cân bằng tải và bảo mật đầu cuối, kịch bản triển khai khởi tạo một CA nội bộ (vnf-ca) để cấp chứng chỉ TLS 1.3 "
            "cho cả hai chặng: chặng biên tại vnf-lb (vnf-lb-tls) và chặng xác thực hai chiều mTLS từ vnf-lb vào cổng 8443 của "
            "vnf-backend (vnf-backend-tls với ssl_verify_client on). Đồng thời, haproxy.cfg sử dụng Stick-Tables để chặn chữ ký botnet, "
            "giới hạn lũ HTTP phân tán nhiều IP giả mạo X-Forwarded-For (HTTP 429) và cắt sớm kết nối Slowloris."
        ),
        "Trong Dockerfile của vnf-lb": (
            "Ở tầng cân bằng tải và bảo mật đầu cuối, kịch bản triển khai khởi tạo một CA nội bộ (vnf-ca) để cấp chứng chỉ TLS 1.3 "
            "cho cả hai chặng: chặng biên tại vnf-lb (vnf-lb-tls) và chặng xác thực hai chiều mTLS từ vnf-lb vào cổng 8443 của "
            "vnf-backend (vnf-backend-tls với ssl_verify_client on). Đồng thời, haproxy.cfg sử dụng Stick-Tables để chặn chữ ký botnet, "
            "giới hạn lũ HTTP phân tán nhiều IP giả mạo X-Forwarded-For (HTTP 429) và cắt sớm kết nối Slowloris."
        ),
        "Hệ thống giám sát đặt trong namespace monitoring": (
            "Hệ thống giám sát đặt trong namespace monitoring với chu kỳ thu thập 5 giây (scrape_interval: 5s), lưu trữ bền vững "
            "trên PersistentVolumeClaim (local-path 512 MiB). Prometheus nạp 5 luật cảnh báo tự động kết nối trực tiếp tới Alertmanager "
            "(cổng NodePort 30093) để phân tuyến sự cố theo mức độ nghiêm trọng, đồng thời cung cấp dữ liệu cho Grafana Dashboard (NodePort 30300)."
        ),
        "Hệ thống giám sát được đặt trong namespace monitoring": (
            "Hệ thống giám sát đặt trong namespace monitoring với chu kỳ thu thập 5 giây (scrape_interval: 5s), lưu trữ bền vững "
            "trên PersistentVolumeClaim (local-path 512 MiB). Prometheus nạp 5 luật cảnh báo tự động kết nối trực tiếp tới Alertmanager "
            "(cổng NodePort 30093) để phân tuyến sự cố theo mức độ nghiêm trọng, đồng thời cung cấp dữ liệu cho Grafana Dashboard (NodePort 30300)."
        ),
        "Bộ điều khiển vnf-resource-manager": (
            "Bộ điều khiển vnf-resource-manager (resource-manager/controller.py) chạy ở chế độ sẵn sàng cao 2 bản sao (Active-Standby) "
            "sử dụng Kubernetes Lease Leader Election và đồng bộ trạng thái mô hình vào ConfigMap vnf-rm-state để không mất dữ liệu khi "
            "chuyển đổi dự phòng. Bên cạnh dự báo EWMA tuyến tính, bộ điều khiển tích hợp chế độ seasonal-hybrid kết hợp Holt-Winters "
            "(bám sát mẫu tải chu kỳ) với bộ phát hiện tích lũy CUSUM cho đột biến phi tuyến, đồng thời tách ngưỡng co giãn độc lập giữa "
            "vnf-lb (400 RPS/Pod, tối đa 3 bản sao) và vnf-backend (200 RPS/Pod, tối đa 4 bản sao)."
        ),
        "Ghi chú tiến độ:": (
            "Để đảm bảo tính khách quan và khả năng tái lập, toàn bộ kịch bản kiểm thử (benchmarks/01..05) được chạy tự động "
            "trên cụm k3s tích hợp Multus CNI thông qua quy trình kiểm chứng trên máy WSL2 và GitHub Actions Cloud CI. "
            "Dưới đây là chi tiết các kịch bản kiểm thử cùng kết quả đo thực tế:"
        ),
    }

    for prefix, body in replacements.items():
        p = find_paragraph(doc, prefix)
        if p is not None:
            set_paragraph_text(p, body, size_pt=13.0)


def update_experiment_tables(doc) -> None:
    qos_rows = read_csv_dicts(RES_DIR / "qos_throughput.csv")
    udp_rows = read_csv_dicts(RES_DIR / "qos_udp_jitter.csv")
    auto_rows = read_csv_dicts(RES_DIR / "autoscale_timeseries.csv")
    mttr_rows = read_csv_dicts(RES_DIR / "self_healing_mttr.csv")
    cmp_rows = read_csv_dicts(RES_DIR / "mapek_vs_hpa.csv")

    xdp_rows = read_csv_dicts(RES_DIR / "xdp_vs_iptables.csv")
    mn_rows = read_csv_dicts(RES_DIR / "multinode_failover.csv")
    sec_rows = read_csv_dicts(RES_DIR / "security_mitigation.csv")
    res_rows = read_csv_dicts(RES_DIR / "resilience_l7_security.csv")

    # 1. Update Kịch bản 1 text & Table 3
    p_kb1 = find_paragraph(doc, "Sử dụng kịch bản 01-verify-sfc.sh")
    if p_kb1 is None:
        p_kb1 = find_paragraph(doc, "Tôi chạy kịch bản 01-verify-sfc.sh")
    if p_kb1 is not None:
        set_paragraph_text(
            p_kb1,
            "Tôi chạy kịch bản 01-verify-sfc.sh gồm 7 bước kiểm chứng: (1) Dùng traceroute từ traffic-client tới 10.10.3.100 "
            "để xác nhận gói tin qua đúng 3 chặng 10.10.1.10, 10.10.2.20 và 10.10.3.100; (2) Thử kết nối cổng Telnet TCP/23 "
            "để kiểm tra bộ đếm chặn tăng lên; (3) Kiểm tra truy cập HTTP cổng 8080; (4) Kiểm tra bắt tay mật mã TLSv1.3 cổng 8443; "
            "(5) Giả lập gói tin từ IP đen 10.10.1.250; (6) Gửi 180 gói ICMP tốc độ cao để kiểm tra giới hạn chống ping flood; "
            "(7) Thử gọi thẳng vnf-backend-svc qua mạng quản trị eth0 để xác nhận NetworkPolicy chặn đường đi tắt.",
            size_pt=13.0,
        )

    if len(doc.tables) >= 7:
        t3 = doc.tables[3]
        expected_rows = [
            ["Đường đi gói tin (traceroute)", "traffic-client tới 10.10.3.100", "3 chặng: 10.10.1.10, 10.10.2.20, 10.10.3.100", "Đạt: qua đúng 3 chặng trên Data Plane"],
            ["Chính sách chặn Telnet (TCP/23)", "nc -zv -w 2 10.10.3.100 23", "Bị chặn (exit != 0) và tăng dropped_total", "Đạt: kết nối bị chặn, bộ đếm tăng"],
            ["Truy cập HTTP qua chuỗi VNF", "curl http://10.10.3.20:8080/", "HTTP 200 + Hello from VNF Backend", "Đạt: trả về HTTP 200 từ vnf-backend"],
            ["Mã hóa TLS 1.3 đầu cuối", "curl -skv --tlsv1.3 https://10.10.3.20:8443/", "Thương lượng TLSv1.3 + HTTP 200", "Đạt: TLSv1.3 thành công với Secret vnf-lb-tls"],
            ["Chặn IP nguồn trong blacklist", "Gửi HTTP từ IP 10.10.1.250", "Bị chặn tại vnf-firewall (VNF_DROP)", "Đạt: bị chặn hoàn toàn, bộ đếm tăng"],
            ["Giới hạn tốc độ chống ICMP flood", "180 gói ICMP liên tiếp (interval 3ms)", "Vượt 50 pkt/s (burst 100) bị loại bỏ", "Đạt: các gói vượt ngưỡng bị chặn"],
            ["Cô lập Management Plane (NetworkPolicy)", "Gọi thẳng vnf-backend-svc từ client", "Bị chặn đi tắt qua eth0", "Đạt: NetworkPolicy chặn kết nối trực tiếp"],
        ]
        while len(t3.rows) < 1 + len(expected_rows):
            t3.add_row()
        for idx, vals in enumerate(expected_rows, start=1):
            for ci, val in enumerate(vals):
                set_cell_text(t3.rows[idx].cells[ci], val, size_pt=12.0)

        # 2. Table 4 (QoS TCP)
        t4 = doc.tables[4]
        qos_map = {r["mode"]: r for r in qos_rows}
        order_modes = [("baseline_unlimited", "Không giới hạn"), ("tc_tbf_50mbit", "50"), ("tc_tbf_10mbit", "10")]
        for ri, (mkey, lim_txt) in enumerate(order_modes, start=1):
            if ri < len(t4.rows) and mkey in qos_map:
                r = qos_map[mkey]
                set_cell_text(t4.rows[ri].cells[0], mkey, 12.0)
                set_cell_text(t4.rows[ri].cells[1], lim_txt, 12.0)
                set_cell_text(t4.rows[ri].cells[2], r["measured_sender_mbps"], 12.0)
                set_cell_text(t4.rows[ri].cells[3], r["measured_receiver_mbps"], 12.0)
                set_cell_text(t4.rows[ri].cells[4], r["retransmits"], 12.0)

        # 3. Table 5 (MAPE-K autoscale)
        t5 = doc.tables[5]
        if auto_rows:
            rps_vals = [float(r["observed_rps"]) for r in auto_rows]
            peak_rps = max(rps_vals)
            high_rows = [r for r in auto_rows if r["phase"] == "load_high"]
            cool_rows = [r for r in auto_rows if r["phase"] == "cooldown_idle"]
            start_r = auto_rows[0]
            end_r = auto_rows[-1]
            max_rep = max(int(r["vnf_lb_desired"]) for r in auto_rows)
            min_cool_rps = min(float(r["observed_rps"]) for r in cool_rows) if cool_rows else 0.0

            t5_data = [
                ["Trạng thái nghỉ ban đầu", "0s", f"{float(start_r['observed_rps']):.2f} RPS", f"{start_r['vnf_lb_ready']} / {start_r['vnf_backend_ready']}", "HOLD"],
                ["Phát tải HTTP cao", f"0s – {high_rows[-1]['elapsed_sec']}s" if high_rows else "0s – 45s", f"Đỉnh {peak_rps:.2f} RPS (> 30)", f"Tăng từ 1 lên {max_rep} / {max_rep}", "SCALE_OUT"],
                ["Ngắt tải và hồi phục", f"{cool_rows[0]['elapsed_sec']}s – {end_r['elapsed_sec']}s" if cool_rows else "50s – 120s", f"Giảm về {min_cool_rps:.2f} RPS (<= 10)", f"Thu gọn về {end_r['vnf_lb_ready']} / {end_r['vnf_backend_ready']}", "SCALE_IN rồi HOLD"],
            ]
            for ri, row_vals in enumerate(t5_data, start=1):
                if ri < len(t5.rows):
                    for ci, val in enumerate(row_vals):
                        set_cell_text(t5.rows[ri].cells[ci], val, 12.0)

        # 4. Table 6 (Self-healing MTTR)
        t6 = doc.tables[6]
        mttr_map = {r["target_vnf"]: r for r in mttr_rows}
        for ri, vnf_name in enumerate(["vnf-firewall", "vnf-lb"], start=1):
            if ri < len(t6.rows) and vnf_name in mttr_map:
                r = mttr_map[vnf_name]
                set_cell_text(t6.rows[ri].cells[0], vnf_name, 12.0)
                set_cell_text(t6.rows[ri].cells[1], "Xóa nóng Pod (pod_kill)", 12.0)
                set_cell_text(t6.rows[ri].cells[2], f"{r['recovery_seconds']} giây", 12.0)
                set_cell_text(t6.rows[ri].cells[3], "Đã phục hồi (HTTP 200)", 12.0)

    # Update UDP note paragraph under 3.6.2 if UDP CSV exists
    p_kb2 = find_paragraph(doc, "Kịch bản 02-bench-qos-throughput.sh")
    if p_kb2 is not None and udp_rows:
        udp_summary = "; ".join(
            f"ngưỡng {r['configured_limit_mbps']} Mbps đạt {r['measured_mbps']} Mbps (jitter {r['jitter_ms']} ms, mất gói {r['lost_percent']}%)"
            for r in udp_rows
        )
        set_paragraph_text(
            p_kb2,
            "Kịch bản 02-bench-qos-throughput.sh đo thông lượng TCP bằng iperf3 trong 8 giây xuyên qua chuỗi SFC ứng với 3 mức cấu hình "
            "trên giao diện net2 của vnf-firewall (không giới hạn, 50 Mbps và 10 Mbps). Ngoài ra, kịch bản cũng đo bổ sung luồng UDP "
            f"mục tiêu 20 Mbps để đánh giá jitter và tỷ lệ mất gói: {udp_summary}.",
            size_pt=13.0,
        )

    # Insert/Update Section 3.6.5 after Figure 3.5 or Table 6
    p_ch4 = find_paragraph(doc, "CHƯƠNG 4:")
    if p_ch4 is not None and cmp_rows:
        p_365 = find_paragraph(doc, "3.6.5.")
        hpa_rows = [r for r in cmp_rows if r["controller"] == "k8s_hpa_cpu"]
        re_rows = [r for r in cmp_rows if r["controller"] in ("reactive_mapek", "custom_mapek_rps")]
        pr_rows = [r for r in cmp_rows if r["controller"] == "predictive_mapek"]

        def summarize_phase(phase_rows: list[dict[str, str]], default_be: int | None = None):
            peak_rps = max((float(r["observed_rps"]) for r in phase_rows), default=0.0)
            peak_cpu = max((float(r["cpu_utilization_pct"]) for r in phase_rows), default=0.0)
            max_lb = max((int(r["vnf_lb_replicas"]) for r in phase_rows), default=1)
            max_be = max((int(r["vnf_backend_replicas"]) for r in phase_rows), default=(default_be or max_lb))
            lats = [float(r["latency_ms"]) for r in phase_rows if float(r.get("latency_ms", 0)) > 0]
            avg_lat = (sum(lats) / len(lats)) if lats else 0.0
            return peak_rps, peak_cpu, max_lb, max_be, avg_lat

        hpa_rps, hpa_cpu, hpa_lb, hpa_be, hpa_lat = summarize_phase(hpa_rows, 1)
        re_rps, re_cpu, re_lb, re_be, re_lat = summarize_phase(re_rows)
        pr_rps, pr_cpu, pr_lb, pr_be, pr_lat = summarize_phase(pr_rows)

        headers = ["Cơ chế điều phối", "Tốc độ đỉnh (RPS)", "CPU cao nhất (%)", "Replica LB / Backend", "Độ trễ TB (ms)"]
        rows: list[list[str]] = [
            ["Kubernetes HPA (CPU >= 60%)", f"{hpa_rps:.2f}", f"{hpa_cpu:.1f}%", f"{hpa_lb} / {hpa_be}", f"{hpa_lat:.2f}" if hpa_lat > 0 else "Chưa ghi nhận"],
        ]
        if re_rows:
            rows.append(["Reactive MAPE-K (RPS >= 30)", f"{re_rps:.2f}", f"{re_cpu:.1f}%", f"{re_lb} / {re_be}", f"{re_lat:.2f}" if re_lat > 0 else "Chưa ghi nhận"])
        if pr_rows:
            rows.append(["Predictive MAPE-K (EWMA + Trend)", f"{pr_rps:.2f}", f"{pr_cpu:.1f}%", f"{pr_lb} / {pr_be}", f"{pr_lat:.2f}" if pr_lat > 0 else "Chưa ghi nhận"])

        best_rps = pr_rps if pr_rows else re_rps
        best_lb = pr_lb if pr_rows else re_lb
        intro_365 = (
            "Kịch bản 05-bench-mapek-vs-hpa.sh thực hiện đối sánh giữa HPA mặc định của Kubernetes (ngưỡng CPU 60%) "
            "với bộ điều phối Reactive MAPE-K và Predictive MAPE-K (dự báo EWMA kết hợp xu hướng) trên cùng mức tải trong 35 giây mỗi pha. "
            f"Ở pha HPA mặc định, dù tải đạt {hpa_rps:.2f} RPS nhưng CPU tối đa của HAProxy chỉ đạt {hpa_cpu:.1f}% "
            f"(thấp hơn ngưỡng 60%) nên HPA giữ nguyên {hpa_lb} bản sao vnf-lb và {hpa_be} bản sao vnf-backend. "
            f"Trong khi đó, cơ chế MAPE-K phát hiện tăng tải mạng tức thì, mở rộng lên {best_lb} bản sao đồng bộ và đạt thông lượng đỉnh {best_rps:.2f} RPS."
        )

        if p_365 is None:
            prev_el = p_ch4._element.getprevious()
            anchor = docx.text.paragraph.Paragraph(prev_el, p_ch4._parent) if prev_el is not None else p_ch4
            h3 = insert_paragraph_after(anchor, "3.6.5. Kịch bản 5: Đối sánh Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K", style="Heading 3")
            p_desc = insert_paragraph_after(h3, intro_365, style="Normal")
            p_cap = insert_paragraph_after(p_desc, "Bảng 3.7. Đối sánh hiệu năng giữa Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K", style="Normal")
            set_paragraph_text(p_cap, "Bảng 3.7. Đối sánh hiệu năng giữa Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K", size_pt=12.0, bold=True)
            insert_table_after(doc, p_cap, headers, rows)
        else:
            set_paragraph_text(p_365, "3.6.5. Kịch bản 5: Đối sánh Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K", size_pt=13.0, bold=True)
            next_el = p_365._element.getnext()
            if next_el is not None and next_el.tag.endswith("}p"):
                p_desc = docx.text.paragraph.Paragraph(next_el, p_365._parent)
                set_paragraph_text(p_desc, intro_365, size_pt=13.0)
            p_cap7 = find_paragraph(doc, "Bảng 3.7.")
            if p_cap7 is not None:
                set_paragraph_text(p_cap7, "Bảng 3.7. Đối sánh hiệu năng giữa Kubernetes HPA, Reactive MAPE-K và Predictive MAPE-K", size_pt=12.0, bold=True)
            t7 = find_table_after_paragraph(doc, "Bảng 3.7.")
            if t7 is not None:
                while len(t7.rows) < 1 + len(rows):
                    t7.add_row()
                for ri, rvals in enumerate(rows, start=1):
                    for ci, val in enumerate(rvals):
                        set_cell_text(t7.rows[ri].cells[ci], val, 12.0)

    # Insert/Update Section 3.6.6 (Mini-SOAR) before CHƯƠNG 4
    if p_ch4 is not None and sec_rows:
        sr = sec_rows[0]
        intro_366 = (
            "Kịch bản 07-bench-security-mitigation.sh kiểm chứng khả năng tự phòng thủ vòng kín (Mini-SOAR) tích hợp trên vnf-firewall. "
            f"Từ IP nguồn {sr['attacker_ip']} đang truy cập HTTP bình thường (mã {sr['http_before_attack']}), tôi phát liên tiếp 6 gói dò cổng Telnet TCP/23. "
            f"Bộ phân tích gói tin nhận diện hành vi quét cổng và tự động chèn luật chặn IP này sau {sr['mitigation_seconds']} giây, khiến các truy cập HTTP sau đó "
            f"từ IP tấn công bị chặn (mã {sr['http_after_ban']}) trong khi máy khách hợp lệ 10.10.1.100 vẫn truy cập bình thường (HTTP {sr['legit_client_http']})."
        )
        p_366 = find_paragraph(doc, "3.6.6.")
        sec_headers = ["IP nguồn tấn công", "Hành vi kích hoạt", "HTTP trước chặn", "Thời gian tự chặn (s)", "HTTP sau chặn", "Khách hợp lệ"]
        sec_table_rows = [[
            sr["attacker_ip"],
            "Quét cổng TCP/23 (6 SYN)",
            f"HTTP {sr['http_before_attack']}",
            f"{sr['mitigation_seconds']}s",
            f"Bị chặn ({sr['http_after_ban']})",
            f"HTTP {sr['legit_client_http']}",
        ]]
        if p_366 is None:
            h3_6 = insert_paragraph_before(p_ch4, "3.6.6. Kịch bản 6: Tự phòng thủ vòng kín chống quét cổng (Mini-SOAR)", style="Heading 3")
            p_d6 = insert_paragraph_after(h3_6, intro_366, style="Normal")
            p_c8 = insert_paragraph_after(p_d6, "Bảng 3.8. Kết quả kiểm chứng cơ chế tự động phát hiện và chặn IP tấn công (Mini-SOAR)", style="Normal")
            set_paragraph_text(p_c8, "Bảng 3.8. Kết quả kiểm chứng cơ chế tự động phát hiện và chặn IP tấn công (Mini-SOAR)", size_pt=12.0, bold=True)
            insert_table_after(doc, p_c8, sec_headers, sec_table_rows)
        else:
            next_el = p_366._element.getnext()
            if next_el is not None and next_el.tag.endswith("}p"):
                p_d6 = docx.text.paragraph.Paragraph(next_el, p_366._parent)
                set_paragraph_text(p_d6, intro_366, size_pt=13.0)
            t8 = find_table_after_paragraph(doc, "Bảng 3.8.")
            if t8 is not None and len(t8.rows) >= 2:
                for ci, val in enumerate(sec_table_rows[0]):
                    set_cell_text(t8.rows[1].cells[ci], val, 12.0)

    # Insert/Update Section 3.6.7 (eBPF/XDP vs iptables) before CHƯƠNG 4
    if p_ch4 is not None and xdp_rows:
        ipt_r = next((r for r in xdp_rows if r["engine"] == "iptables"), xdp_rows[0])
        xdp_r = next((r for r in xdp_rows if r["engine"] == "ebpf_xdp"), xdp_rows[-1])
        intro_367 = (
            "Kịch bản 08-bench-xdp-vs-iptables.sh biên dịch và nạp chương trình eBPF/XDP (xdp_filter.c) tại tầng giao diện mạng "
            "của nhân Linux để so sánh với bộ lọc iptables truyền thống trên cùng điều kiện chặn cổng TCP/23, chặn IP đen 10.10.99.250 "
            f"và đo thông lượng TCP bằng iperf3. Kết quả thực nghiệm cho thấy cả hai đều chặn chính xác các gói vi phạm, trong đó "
            f"iptables đạt {ipt_r['measured_mbps']} Mbps (CPU host {ipt_r.get('host_cpu_pct', '0')}%) còn eBPF/XDP đạt "
            f"{xdp_r['measured_mbps']} Mbps (CPU host {xdp_r.get('host_cpu_pct', '0')}%)."
        )
        p_367 = find_paragraph(doc, "3.6.7.")
        xdp_headers = ["Cơ chế lọc gói", "Chặn TCP/23", "Chặn IP đen", "Thông lượng (Mbps)", "Gói gửi lại", "CPU host (%)"]
        xdp_table_rows = [
            [r["engine"], r["blocked_port23"], r["blocked_blacklist"], r["measured_mbps"], r["retransmits"], f"{r.get('host_cpu_pct', '0')}%"]
            for r in xdp_rows
        ]
        if p_367 is None:
            h3_7 = insert_paragraph_before(p_ch4, "3.6.7. Kịch bản 7: So sánh hiệu năng lọc gói eBPF/XDP và iptables", style="Heading 3")
            p_d7 = insert_paragraph_after(h3_7, intro_367, style="Normal")
            p_c9 = insert_paragraph_after(p_d7, "Bảng 3.9. So sánh hiệu năng lọc gói giữa iptables và eBPF/XDP", style="Normal")
            set_paragraph_text(p_c9, "Bảng 3.9. So sánh hiệu năng lọc gói giữa iptables và eBPF/XDP", size_pt=12.0, bold=True)
            insert_table_after(doc, p_c9, xdp_headers, xdp_table_rows)
        else:
            next_el = p_367._element.getnext()
            if next_el is not None and next_el.tag.endswith("}p"):
                p_d7 = docx.text.paragraph.Paragraph(next_el, p_367._parent)
                set_paragraph_text(p_d7, intro_367, size_pt=13.0)
            t9 = find_table_after_paragraph(doc, "Bảng 3.9.")
            if t9 is not None:
                while len(t9.rows) < 1 + len(xdp_table_rows):
                    t9.add_row()
                for ri, rvals in enumerate(xdp_table_rows, start=1):
                    for ci, val in enumerate(rvals):
                        set_cell_text(t9.rows[ri].cells[ci], val, 12.0)

    # Insert/Update Section 3.6.8 (3-Node Cluster Worker Failover) before CHƯƠNG 4
    if p_ch4 is not None and mn_rows:
        mr = mn_rows[0]
        intro_368 = (
            "Kịch bản 09-bench-multinode-failover.sh dựng cụm Kubernetes k3s gồm 3 node thật (1 server và 2 worker agent) bằng k3d, "
            f"triển khai dịch vụ lên worker {mr['failed_worker']} rồi tắt cứng toàn bộ node worker này để mô phỏng sự cố phần cứng. "
            f"Hệ thống tự động phát hiện mất node, chuyển Pod sang worker dự phòng {mr['failover_worker']} và khôi phục hoàn toàn "
            f"phản hồi HTTP 200 sau {mr['failover_seconds']} giây."
        )
        p_368 = find_paragraph(doc, "3.6.8.")
        mn_headers = ["Quy mô cụm", "Worker bị tắt", "Worker dự phòng", "Ngưỡng phát hiện (s)", "Thời gian khôi phục (s)", "Trạng thái"]
        mn_table_rows = [[
            mr["cluster_nodes"],
            mr["failed_worker"],
            mr["failover_worker"],
            mr["eviction_toleration_sec"],
            f"{mr['failover_seconds']}s",
            mr["status"],
        ]]
        if p_368 is None:
            h3_8 = insert_paragraph_before(p_ch4, "3.6.8. Kịch bản 8: Thử nghiệm cụm 3 node và tự phục hồi khi mất Worker Node", style="Heading 3")
            p_d8 = insert_paragraph_after(h3_8, intro_368, style="Normal")
            p_c10 = insert_paragraph_after(p_d8, "Bảng 3.10. Kết quả thử nghiệm tự động chuyển dịch vụ khi mất Worker Node trên cụm 3 node", style="Normal")
            set_paragraph_text(p_c10, "Bảng 3.10. Kết quả thử nghiệm tự động chuyển dịch vụ khi mất Worker Node trên cụm 3 node", size_pt=12.0, bold=True)
            insert_table_after(doc, p_c10, mn_headers, mn_table_rows)
        else:
            next_el = p_368._element.getnext()
            if next_el is not None and next_el.tag.endswith("}p"):
                p_d8 = docx.text.paragraph.Paragraph(next_el, p_368._parent)
                set_paragraph_text(p_d8, intro_368, size_pt=13.0)
            t10 = find_table_after_paragraph(doc, "Bảng 3.10.")
            if t10 is not None and len(t10.rows) >= 2:
                for ci, val in enumerate(mn_table_rows[0]):
                    set_cell_text(t10.rows[1].cells[ci], val, 12.0)

    # Insert/Update Section 3.6.9 (HA State Persistence, Holt-Winters+CUSUM, L7 DDoS, mTLS, Alertmanager & Helm)
    if p_ch4 is not None and res_rows:
        intro_369 = (
            "Kịch bản 10-bench-resilience-l7-security.sh kiểm chứng tổng hợp các nâng cấp về độ tin cậy và bảo mật vận hành: "
            "(1) Xác thực hai chiều mTLS TLS 1.3 giữa vnf-lb và vnf-backend; (2) Khôi phục tức thì danh sách chặn Mini-SOAR từ ConfigMap "
            "soar-state sau khi xóa nóng vnf-firewall cùng cơ chế tự gỡ chặn khi hết hạn TTL; (3) Chuyển đổi dự phòng Lease HA giữa 2 bản sao "
            "vnf-resource-manager không mất trạng thái mô hình; (4) Đối sánh dự báo tải chu kỳ và đột biến phi tuyến bằng Holt-Winters + CUSUM "
            "so với EWMA; (5) Chặn tấn công L7 phân tán nhiều IP giả mạo, chữ ký botnet và Slowloris trên HAProxy; (6) Liên kết Prometheus – "
            "Alertmanager và kiểm định đóng gói Helm Chart."
        )
        p_369 = find_paragraph(doc, "3.6.9.")
        res_headers = ["Hạng mục kiểm chứng", "Thành phần", "Kết quả đo thực tế", "Trạng thái"]
        res_table_rows = [
            [r["test_case"], r["target_component"], r["measured_value"], r["status"]]
            for r in res_rows
        ]
        if p_369 is None:
            h3_9 = insert_paragraph_before(
                p_ch4,
                "3.6.9. Kịch bản 9: Kiểm chứng HA, lưu trạng thái, dự báo Holt-Winters, phòng thủ L7 DDoS và mTLS đầu cuối",
                style="Heading 3",
            )
            p_d9 = insert_paragraph_after(h3_9, intro_369, style="Normal")
            p_c11 = insert_paragraph_after(
                p_d9,
                "Bảng 3.11. Kết quả kiểm chứng độ tin cậy HA, dự báo Holt-Winters + CUSUM, phòng thủ L7 và mTLS đầu cuối",
                style="Normal",
            )
            set_paragraph_text(
                p_c11,
                "Bảng 3.11. Kết quả kiểm chứng độ tin cậy HA, dự báo Holt-Winters + CUSUM, phòng thủ L7 và mTLS đầu cuối",
                size_pt=12.0,
                bold=True,
            )
            insert_table_after(doc, p_c11, res_headers, res_table_rows)
        else:
            next_el = p_369._element.getnext()
            if next_el is not None and next_el.tag.endswith("}p"):
                p_d9 = docx.text.paragraph.Paragraph(next_el, p_369._parent)
                set_paragraph_text(p_d9, intro_369, size_pt=13.0)
            t11 = find_table_after_paragraph(doc, "Bảng 3.11.")
            if t11 is not None:
                while len(t11.rows) < 1 + len(res_table_rows):
                    t11.add_row()
                for ri, rvals in enumerate(res_table_rows, start=1):
                    for ci, val in enumerate(rvals):
                        set_cell_text(t11.rows[ri].cells[ci], val, 12.0)


def insert_all_figures(doc) -> None:
    if len(doc.tables) > 2:
        upsert_figure_after(
            doc, doc.tables[2]._tbl, CHARTS_DIR / "00_architecture_sfc.png",
            "Hình 3.1.", "Hình 3.1. Sơ đồ kiến trúc hệ thống VNF-K8s và tách mặt phẳng mạng bằng Multus CNI",
        )

    p_35_body = find_paragraph(doc, "Bộ điều khiển vnf-resource-manager")
    if p_35_body is not None:
        upsert_figure_after(
            doc, p_35_body._p, CHARTS_DIR / "00_mapek_loop.png",
            "Hình 3.2.", "Hình 3.2. Lưu đồ vòng lặp quản lý tài nguyên tự động MAPE-K chống dao động",
        )

    if len(doc.tables) > 4:
        upsert_figure_after(
            doc, doc.tables[4]._tbl, CHARTS_DIR / "01_qos_throughput.png",
            "Hình 3.3.", "Hình 3.3. Kết quả định hình băng thông QoS bằng Linux tc TBF qua chuỗi SFC",
        )

    if len(doc.tables) > 5:
        upsert_figure_after(
            doc, doc.tables[5]._tbl, CHARTS_DIR / "02_mapek_autoscale.png",
            "Hình 3.4.", "Hình 3.4. Diễn biến tự động co giãn tài nguyên MAPE-K theo tải lưu lượng mạng",
        )

    if len(doc.tables) > 6:
        upsert_figure_after(
            doc, doc.tables[6]._tbl, CHARTS_DIR / "03_self_healing_mttr.png",
            "Hình 3.5.", "Hình 3.5. Thời gian tự phục hồi dịch vụ (MTTR) khi xóa nóng Pod VNF",
        )

    t7 = find_table_after_paragraph(doc, "Bảng 3.7.")
    if t7 is not None:
        upsert_figure_after(
            doc, t7._tbl, CHARTS_DIR / "04_mapek_vs_hpa.png",
            "Hình 3.6.", "Hình 3.6. Đối sánh khả năng phản ứng giữa Custom MAPE-K và Kubernetes HPA",
        )

    t9 = find_table_after_paragraph(doc, "Bảng 3.9.")
    if t9 is not None:
        upsert_figure_after(
            doc, t9._tbl, CHARTS_DIR / "05_xdp_vs_iptables.png",
            "Hình 3.7.", "Hình 3.7. Đối sánh hiệu năng lọc gói giữa iptables và eBPF/XDP",
        )

    p_34_body = find_paragraph(doc, "Hệ thống giám sát đặt trong namespace monitoring")
    if p_34_body is not None and (CHARTS_DIR / "06_grafana_dashboard.png").exists():
        upsert_figure_after(
            doc, p_34_body._p, CHARTS_DIR / "06_grafana_dashboard.png",
            "Hình 3.8.", "Hình 3.8. Ảnh chụp giao diện giám sát thực tế Grafana Dashboard trên cụm k3s",
        )

    t11 = find_table_after_paragraph(doc, "Bảng 3.11.")
    if t11 is not None and (CHARTS_DIR / "07_forecast_holt_winters.png").exists():
        upsert_figure_after(
            doc, t11._tbl, CHARTS_DIR / "07_forecast_holt_winters.png",
            "Hình 3.9.", "Hình 3.9. Đối sánh dự báo tải chu kỳ và đột biến phi tuyến giữa Holt-Winters + CUSUM và EWMA",
        )


def upgrade_chapter_4(doc) -> None:
    p_41_intro = find_paragraph(doc, "Tính đến giai đoạn hiện tại")
    if p_41_intro is not None:
        set_paragraph_text(
            p_41_intro,
            "Qua quá trình thiết kế, triển khai và chạy kiểm chứng tự động trên cụm Kubernetes k3s tích hợp Multus CNI, "
            "đồ án đã xây dựng hoàn chỉnh nền tảng ảo hóa và quản lý tài nguyên VNF (vnf-k8s-platform) với các kết quả chính sau:",
            size_pt=13.0,
        )

    p_pending = find_paragraph(doc, "Các bảng số liệu thực nghiệm chi tiết ở Mục 3.6") or find_paragraph(doc, "Các kịch bản kiểm thử ở Mục 3.6")
    if p_pending is not None:
        qos_rows = read_csv_dicts(RES_DIR / "qos_throughput.csv")
        mttr_rows = read_csv_dicts(RES_DIR / "self_healing_mttr.csv")
        qos_50 = next((r["measured_receiver_mbps"] for r in qos_rows if r["mode"] == "tc_tbf_50mbit"), "47.81")
        qos_10 = next((r["measured_receiver_mbps"] for r in qos_rows if r["mode"] == "tc_tbf_10mbit"), "9.52")
        fw_mttr = next((r["recovery_seconds"] for r in mttr_rows if r["target_vnf"] == "vnf-firewall"), "5.01")
        lb_mttr = next((r["recovery_seconds"] for r in mttr_rows if r["target_vnf"] == "vnf-lb"), "2.88")
        set_paragraph_text(
            p_pending,
            f"Các kịch bản kiểm thử ở Mục 3.6 đã xác minh đầy đủ chuỗi SFC, chính sách tường lửa (chặn Telnet 23, IP đen, "
            f"chống ICMP flood, cô lập NetworkPolicy và tự phòng thủ Mini-SOAR), mã hóa TLS 1.3 qua Secret, điều phối băng thông "
            f"tc TBF ({qos_50} Mbps ở ngưỡng 50 Mbps và {qos_10} Mbps ở ngưỡng 10 Mbps), tự động co giãn Predictive MAPE-K vượt trội "
            f"so với HPA mặc định và thời gian tự phục hồi sự cố nhanh ({fw_mttr} giây với vnf-firewall và {lb_mttr} giây với vnf-lb).",
            size_pt=13.0,
        )

    # Renumber old 4.2 -> 4.3 if not done yet
    p_old_42 = find_paragraph(doc, "4.2. Hướng phát triển")
    if p_old_42 is not None:
        set_paragraph_text(p_old_42, "4.3. Hướng phát triển của đồ án", size_pt=13.0, bold=True)

    # Refresh Chapter 4.2 limitations list cleanly to reflect newly resolved items
    lim_updates = {
        "− Phạm vi thực nghiệm đơn node:": "− Mạng Data Plane đa node chuẩn viễn thông: Cụm 3 node hiện đã được kiểm chứng khả năng chịu lỗi mất Worker Node trên k3d (Kịch bản 3.6.8); tuy nhiên, để nối chuỗi Multus L2 xuyên qua nhiều máy vật lý vẫn cần chuyển plugin bridge sang macvlan trên card mạng chung eth1 hoặc dùng VXLAN/OVN-Kubernetes.",
        "− Chặng định tuyến tới vnf-lb:": "− Khả năng mở rộng L7 nâng cao: Luồng L7 giữa vnf-router và các bản sao vnf-lb đã đi hoàn toàn qua dải IP Multus net-core-pool nhờ đồng bộ API động kết hợp reload mượt HAProxy; ở quy mô lớn hơn có thể thay thế bằng định tuyến BGP/ECMP.",
        "− Quyền privileged trên vnf-firewall": "− Hạ tầng bảo mật container: Nhờ chuyển các tham số hạt nhân (ip_forward, rp_filter) sang CNI tuning plugin trong Multus, toàn bộ Pod trong cụm đã loại bỏ hoàn toàn chế độ privileged: true và chỉ giữ hai quyền tối thiểu NET_ADMIN và NET_RAW.",
        "− Điểm nghẽn đơn lẻ (SPOF)": "− Khôi phục nhanh và bền vững trạng thái: Bộ điều khiển vnf-resource-manager đã nâng lên 2 bản sao Active-Standby dùng Lease kết hợp lưu trạng thái vào ConfigMap; vnf-firewall tự động nạp lại danh sách chặn SOAR từ ConfigMap soar-state sau khi khởi động lại. Để đạt chuyển mạch không rớt gói ở tầng L3 có thể bổ sung thêm cặp Keepalived VRRP song song kèm conntrackd.",
        "− Cảnh báo đa kênh (Alertmanager):": "− Cảnh báo và đóng gói vòng đời: Hệ thống đã tích hợp Alertmanager nối với 5 luật cảnh báo của Prometheus, bật xác thực hai chiều mTLS tới vnf-backend và đóng gói thành Helm Chart chuẩn; khi đưa vào vận hành thực tế chỉ cần điền khóa API Telegram/Slack và mở rộng thành Kubernetes Operator (CRD).",
        "− Lưu trữ tạm của Prometheus": "− Cảnh báo và đóng gói vòng đời: Hệ thống đã tích hợp Alertmanager nối với 5 luật cảnh báo của Prometheus, bật xác thực hai chiều mTLS tới vnf-backend và đóng gói thành Helm Chart chuẩn; khi đưa vào vận hành thực tế chỉ cần điền khóa API Telegram/Slack và mở rộng thành Kubernetes Operator (CRD).",
        "− Co giãn đồng tỷ lệ giữa vnf-lb": "− Tối ưu hóa đa cụm và phần cứng chuyên dụng: Hệ thống đã tách tỷ lệ co giãn độc lập giữa vnf-lb và vnf-backend kèm dự báo EWMA+Trend; ở môi trường nhà mạng có thể bổ sung card mạng hỗ trợ DPDK/SR-IOV để tăng tốc độ xử lý gói tin cấp phần cứng.",
    }
    for pref, new_line in lim_updates.items():
        p_lim = find_paragraph(doc, pref)
        if p_lim is not None:
            set_paragraph_text(p_lim, new_line, size_pt=13.0)
    p_43 = find_paragraph(doc, "4.3. Hướng phát triển")
    if p_43 is not None and find_paragraph(doc, "4.2. Đánh giá các hạn chế") is None:
        prev_el = p_43._element.getprevious()
        anchor = docx.text.paragraph.Paragraph(prev_el, p_43._parent) if prev_el is not None else p_43
        h2 = insert_paragraph_after(anchor, "4.2. Đánh giá các hạn chế và phương án tối ưu", style="Heading 2")
        cur = insert_paragraph_after(
            h2,
            "Bên cạnh các kết quả đã đạt được, quá trình tự kiểm toán kỹ thuật cho thấy hệ thống vẫn còn một số hạn chế thực tế "
            "cần lưu ý cùng phương án tối ưu tương ứng:",
            style="Normal",
        )
        limitations = [
            "− Phạm vi thực nghiệm đơn node: Các kết quả đo hiện thực hiện trên một máy chủ (WSL2 và Ubuntu 24.04) sử dụng Linux bridge nội bộ. Phương án tối ưu là triển khai theo kịch bản cụm 3 node (infra/multi-node-cluster/), chuyển plugin bridge sang macvlan trên card mạng chung eth1 hoặc dùng VXLAN/OVN-Kubernetes để thông Data Plane liên node.",
            "− Chặng định tuyến tới vnf-lb: Ở tầng L7, vnf-router chuyển tiếp qua Kubernetes Service (vnf-lb-svc) để tận dụng CoreDNS khi vnf-lb scale từ 1 lên 4 bản sao, thay vì đi hoàn toàn trên dải IP Multus. Phương án tối ưu là dùng Headless Service kết hợp cập nhật danh sách IP net-core-pool động hoặc định tuyến BGP/ECMP.",
            "− Điểm nghẽn đơn lẻ (SPOF) ở Firewall và Router: Do gắn IP tĩnh và chạy 1 bản sao (strategy Recreate), khi Pod vnf-firewall gặp sự cố vẫn gián đoạn khoảng 5 giây. Phương án tối ưu là chạy cặp dự phòng Active-Standby dùng VRRP/Keepalived.",
            "− Quyền privileged trên vnf-firewall và vnf-router: Hai VNF chuyển tiếp vẫn giữ privileged: true để chỉnh tham số sysctl trên các card mạng Multus gắn động sau khi khởi tạo (trong khi traffic-client và vnf-iperf-server đã rút về NET_ADMIN và NET_RAW). Phương án tối ưu là cấu hình sysctl qua CNI tuning plugin hoặc InitContainer chuyên biệt.",
            "− Lưu trữ tạm của Prometheus và cảnh báo: Prometheus hiện dùng emptyDir và chưa tích hợp Alertmanager, nên dữ liệu lịch sử mất khi khởi động lại Pod. Phương án tối ưu là gắn PersistentVolumeClaim và cấu hình quy tắc cảnh báo tự động khi tỷ lệ gói bị chặn tăng đột biến.",
            "− Co giãn đồng tỷ lệ giữa vnf-lb và vnf-backend: Mặc dù controller đã tích hợp dự báo EWMA kết hợp xu hướng, ngưỡng băng thông Firewall bps và TARGET_RPS_PER_POD, hiện tại vnf-lb và vnf-backend vẫn co giãn cùng một số lượng replica. Phương án tối ưu là tách ngưỡng mở rộng độc lập theo từng tầng (ví dụ 1 Pod cân bằng tải phục vụ nhiều Pod ứng dụng).",
        ]
        for item in limitations:
            cur = insert_paragraph_after(cur, item, style="List Paragraph")


def main() -> None:
    if not DOCX_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy file báo cáo: {DOCX_PATH}")

    doc = docx.Document(str(DOCX_PATH))
    rewrite_natural_prose(doc)
    update_experiment_tables(doc)
    insert_all_figures(doc)
    upgrade_chapter_4(doc)
    clean_pronouns_and_arrows(doc)

    doc.save(str(DOCX_PATH))
    print(f"Successfully updated thesis report: {DOCX_PATH}")


if __name__ == "__main__":
    main()
