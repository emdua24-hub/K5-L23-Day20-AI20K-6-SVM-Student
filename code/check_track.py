#!/usr/bin/env python3
"""code/check_track.py: công cụ của P4 (Reviewer), Lab Day 20, nhóm 6.

Chỉ dùng thư viện chuẩn Python. Đọc file `CVAT for video 1.1` (.xml hoặc .zip export).
Quy tắc lấy theo docs/guideline_v0.md và code/cvat_labels.json của nhóm.

Lệnh:
  lint     Kiểm lỗi track trên 1 file hoặc cả thư mục (QCV-21, 22, 23, 24)
             python code/check_track.py lint cvat_export/ --csv qc/lint_findings.csv
  gold     So từng người với team-gold: F1 (IoU >= 0,5), độ lệch vạch (px), kappa, ID switch, flicker
             python code/check_track.py gold cvat_export/c01_gold.xml cvat_export/c01_P1.xml cvat_export/c01_P2.xml
  sample   Lấy mẫu >= 60 nhãn từ clip riêng, ghi khung qc/qc2_sheet.csv (điền sẵn lỗi lint tìm được)
             python code/check_track.py sample cvat_export --clips c03,c04,c05,c06,c07,c08,c09,c10 -n 60
  qc2      Đọc qc/qc2_sheet.csv, áp luật Release / Hold / Rework, in (hoặc ghi) memo 5 dòng
             python code/check_track.py qc2 qc/qc2_sheet.csv --write-decision qc/decision.md
  frames   Kiểm nhanh frames/ trước khi tạo task (20 frame, ngang 1280 px, tên cNN_III.jpg, không trùng)
             python code/check_track.py frames frames/
  selftest Chạy các ví dụ tính tay (dùng để giải thích cách tính với coach)
             python code/check_track.py selftest
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import math
import os
import random
import re
import struct
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from datetime import date

Point = tuple[float, float]

# ---------------------------------------------------------------- Quy tắc lấy từ guideline v0
LABELS = {  # lớp -> kiểu hình trong CVAT
    "lane": "polyline",
    "drivable": "polygon",
    "traffic_light": "box",
    "traffic_sign": "box",
    "stop_line": "polyline",
}
IMMUTABLE_ATTRS = {"line_type", "line_color", "surface", "direction", "sign_group"}  # đặt 1 lần cho cả track
MUTABLE_ATTRS = {"color", "occluded_by_vehicle"}  # được đổi, nhưng chỉ tại frame đổi thật
UNCLEAR = "unclear"  # đèn bị che không đọc được màu: guideline §4 ca 3 cho phép
MAX_OCCLUDED_GAP = 5  # quy tắc 2: che <= 5 frame thì giữ ID, quá 5 frame thì track mới
JITTER_PX = 10.0  # QCV-23
IOU_MATCH = 0.5  # F1 theo IoU
POLYLINE_MATCH_PX = 15.0  # hai polyline cùng vạch nếu lệch trung bình <= 15 px
POLYLINE_OK_PX = 5.0  # chuẩn độ lệch vạch Day 11

SEVERITY_OF = {"QCV-21": "chính", "QCV-22": "chính", "QCV-23": "nhẹ", "QCV-24": "chính"}


# ---------------------------------------------------------------- Đọc CVAT for video 1.1
@dataclass
class Shape:
    frame: int
    kind: str  # box | polyline | polygon
    points: list[Point]
    outside: bool
    attrs: dict[str, str] = field(default_factory=dict)


@dataclass
class Track:
    tid: int
    label: str
    shapes: dict[int, Shape] = field(default_factory=dict)

    def visible(self) -> list[Shape]:
        """Các shape còn hiển thị: bỏ hết shape outside="1"."""
        return [self.shapes[f] for f in sorted(self.shapes) if not self.shapes[f].outside]


def _xml_root(path: str) -> ET.Element:
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as zf:
            names = [n for n in zf.namelist() if n.lower().endswith(".xml")]
            if not names:
                raise ValueError(f"{path}: không có file .xml bên trong")
            return ET.parse(io.BytesIO(zf.read(names[0]))).getroot()
    return ET.parse(path).getroot()


def _points(el: ET.Element) -> list[Point]:
    if el.tag == "box":
        a = el.attrib
        return [(float(a["xtl"]), float(a["ytl"])), (float(a["xbr"]), float(a["ybr"]))]
    out = []
    for item in el.attrib.get("points", "").split(";"):
        if item.strip():
            x, y = item.split(",")
            out.append((float(x), float(y)))
    return out


def read_cvat(path: str) -> tuple[list[Track], int, int]:
    """Trả về (tracks, số frame, số shape vẽ ở chế độ ảnh <image> thay vì track)."""
    root = _xml_root(path)
    n_frames = 0
    size = root.find(".//meta//size")
    if size is not None and (size.text or "").strip().isdigit():
        n_frames = int(size.text.strip())
    tracks = []
    for t in root.findall("track"):
        tr = Track(int(t.attrib.get("id", len(tracks))), t.attrib.get("label", ""))
        for el in t:
            if el.tag not in ("box", "polyline", "polygon"):
                continue
            f = int(el.attrib["frame"])
            attrs = {a.attrib["name"]: (a.text or "").strip() for a in el.findall("attribute")}
            tr.shapes[f] = Shape(f, el.tag, _points(el), el.attrib.get("outside", "0") == "1", attrs)
            n_frames = max(n_frames, f + 1)
        tracks.append(tr)
    loose = sum(1 for img in root.findall("image") for el in img if el.tag in ("box", "polyline", "polygon"))
    return tracks, n_frames, loose


# ---------------------------------------------------------------- Hình học
def box_iou(a: list[Point], b: list[Point]) -> float:
    ax1, ay1, ax2, ay2 = min(a[0][0], a[1][0]), min(a[0][1], a[1][1]), max(a[0][0], a[1][0]), max(a[0][1], a[1][1])
    bx1, by1, bx2, by2 = min(b[0][0], b[1][0]), min(b[0][1], b[1][1]), max(b[0][0], b[1][0]), max(b[0][1], b[1][1])
    iw, ih = max(0.0, min(ax2, bx2) - max(ax1, bx1)), max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return 0.0 if union <= 0 else inter / union


def _row_iv(poly: list[Point], y: float) -> list[tuple[float, float]]:
    xs = []
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 <= y < y2) or (y2 <= y < y1):
            xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    xs.sort()
    return [(xs[k], xs[k + 1]) for k in range(0, len(xs) - 1, 2)]


def _merge(iv: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def polygon_iou(pa: list[Point], pb: list[Point], dy: float = 1.0) -> float:
    """IoU hai polygon bằng quét dòng: cộng độ dài khoảng giao trên từng hàng ảnh."""
    if len(pa) < 3 or len(pb) < 3:
        return 0.0
    y0 = math.floor(min(p[1] for p in pa + pb))
    y1 = math.ceil(max(p[1] for p in pa + pb))
    area_a = area_b = inter = 0.0
    y = y0 + dy / 2
    while y < y1:
        ia, ib = _merge(_row_iv(pa, y)), _merge(_row_iv(pb, y))
        area_a += sum(b - a for a, b in ia) * dy
        area_b += sum(b - a for a, b in ib) * dy
        i = j = 0
        while i < len(ia) and j < len(ib):
            lo, hi = max(ia[i][0], ib[j][0]), min(ia[i][1], ib[j][1])
            if hi > lo:
                inter += (hi - lo) * dy
            if ia[i][1] < ib[j][1]:
                i += 1
            else:
                j += 1
        y += dy
    union = area_a + area_b - inter
    return 0.0 if union <= 0 else inter / union


def _x_at_y(pts: list[Point], y: float) -> float | None:
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if min(y1, y2) <= y <= max(y1, y2) and y1 != y2:
            return x1 + (y - y1) * (x2 - x1) / (y2 - y1)
    return None


def resample(pts: list[Point], n: int = 12) -> list[Point]:
    """n điểm cách đều theo chiều dài polyline."""
    if len(pts) < 2:
        return list(pts) * n if pts else []
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seg) or 1e-9
    out = []
    for k in range(n):
        target, acc = total * k / (n - 1), 0.0
        for i, s in enumerate(seg):
            if acc + s >= target - 1e-9 or i == len(seg) - 1:
                t = 0.0 if s == 0 else min(1.0, max(0.0, (target - acc) / s))
                out.append((pts[i][0] + t * (pts[i + 1][0] - pts[i][0]), pts[i][1] + t * (pts[i + 1][1] - pts[i][1])))
                break
            acc += s
    return out


def polyline_dev(a: list[Point], b: list[Point]) -> float:
    """Độ lệch trung bình giữa hai polyline (px).

    Vạch dọc (lane): lấy |x_a(y) - x_b(y)| trên các hàng ảnh chung, mỗi 4 px.
    Vạch ngang (stop_line) hoặc không có đủ hàng chung: so 12 điểm cách đều, lấy chiều khớp tốt hơn.
    """
    if len(a) >= 2 and len(b) >= 2:
        lo = max(min(p[1] for p in a), min(p[1] for p in b))
        hi = min(max(p[1] for p in a), max(p[1] for p in b))
        if hi - lo >= 8:
            d, y = [], lo
            while y <= hi:
                xa, xb = _x_at_y(a, y), _x_at_y(b, y)
                if xa is not None and xb is not None:
                    d.append(abs(xa - xb))
                y += 4.0
            if d:
                return sum(d) / len(d)
    ra, rb = resample(a), resample(b)
    if not ra or not rb:
        return math.inf
    fwd = sum(math.dist(p, q) for p, q in zip(ra, rb)) / len(ra)
    rev = sum(math.dist(p, q) for p, q in zip(ra, reversed(rb))) / len(ra)
    return min(fwd, rev)


def centroid(s: Shape) -> Point:
    return (sum(p[0] for p in s.points) / len(s.points), sum(p[1] for p in s.points) / len(s.points))


def same_spot(a: Shape, b: Shape) -> bool:
    if a.kind == "box" == b.kind:
        return box_iou(a.points, b.points) >= 0.4
    if a.kind == "polyline" == b.kind:
        return polyline_dev(a.points, b.points) <= 12.0
    if a.kind == "polygon" == b.kind:
        return polygon_iou(a.points, b.points, dy=2.0) >= 0.4
    return False


def jitter(prev: Shape, cur: Shape, nxt: Shape) -> float:
    """Độ giật ở frame t so với trung điểm của t-1 và t+1 (px).

    Xe chạy đều thì hình dịch tuyến tính, phần dư gần 0, nên chuyển động xe không bị báo nhầm.
    Vẽ lệch tay ở riêng frame t thì phần dư lớn: > 10 px là QCV-23.
    """
    if cur.kind == "box":
        cp, cc, cn = centroid(prev), centroid(cur), centroid(nxt)
        return math.dist(cc, ((cp[0] + cn[0]) / 2, (cp[1] + cn[1]) / 2))
    closed = cur.kind == "polygon"
    def rs(s: Shape) -> list[Point]:
        return resample(s.points + ([s.points[0]] if closed else []), 16)
    rp, rc, rn = rs(prev), rs(cur), rs(nxt)
    return sum(math.dist(c, ((p[0] + n[0]) / 2, (p[1] + n[1]) / 2)) for p, c, n in zip(rp, rc, rn)) / len(rc)


# ---------------------------------------------------------------- Flicker
def transitions(seq: list[tuple[int, str]]) -> list[tuple[int, str, str]]:
    """Các lần đổi giá trị giữa hai frame hiển thị liền nhau: (frame, cũ, mới)."""
    return [(seq[i][0], seq[i - 1][1], seq[i][1]) for i in range(1, len(seq)) if seq[i][1] != seq[i - 1][1]]


def flicker_without_gold(attr: str, seq: list[tuple[int, str]]) -> list[tuple[int, str, str]]:
    """Các lần đổi bị tính là flicker khi chỉ có 1 file (chưa có team-gold).

    - Thuộc tính cố định (line_type, sign_group, ...): mọi lần đổi đều sai (quy tắc 5).
    - `color` của đèn: bỏ các frame `unclear` (đèn bị che, guideline cho phép), rồi
      nếu đầu và cuối khác nhau thì giữ 1 lần đổi thật, còn lại là flicker;
      nếu đầu và cuối giống nhau (đỏ -> xanh -> đỏ) thì mọi lần đổi đều là flicker.
    - `occluded_by_vehicle`: chỉ bắt kiểu nháy 1 frame (false, true, false).
    """
    if attr in IMMUTABLE_ATTRS:
        return transitions(seq)
    if attr == "occluded_by_vehicle":
        bad = []
        for i in range(1, len(seq) - 1):
            if seq[i - 1][1] == seq[i + 1][1] != seq[i][1]:
                bad += [(seq[i][0], seq[i - 1][1], seq[i][1]), (seq[i + 1][0], seq[i][1], seq[i + 1][1])]
        return bad
    clean = [x for x in seq if x[1] != UNCLEAR]
    tr = transitions(clean)
    if len(tr) <= 1:
        return []
    return tr[1:] if clean[0][1] != clean[-1][1] else tr


# ---------------------------------------------------------------- lint: QCV-21..24 trên 1 file
@dataclass
class Finding:
    file: str
    clip: str
    qc_code: str
    severity: str  # nặng | chính | nhẹ | cảnh báo (cảnh báo không tính vào tỉ lệ)
    track: str
    label: str
    frame: int
    detail: str


def clip_of(path: str) -> str:
    m = re.match(r"(c\d{2})", os.path.basename(path))
    return m.group(1) if m else "?"


def lint_file(path: str) -> list[Finding]:
    tracks, _, loose = read_cvat(path)
    fn, clip = os.path.basename(path), clip_of(path)
    out: list[Finding] = []

    def add(code: str, tr: str, label: str, frame: int, detail: str, sev: str | None = None) -> None:
        out.append(Finding(fn, clip, code, sev or SEVERITY_OF.get(code, "nhẹ"), tr, label, frame, detail))

    if loose:
        add("QCV-21", "-", "*", 0, f"{loose} shape vẽ ở chế độ ảnh (<image>), không có ID track. Phải vẽ bằng Track.")

    for tr in tracks:
        vis = tr.visible()
        if not vis:
            continue
        if tr.label not in LABELS:
            add("QC1-12", str(tr.tid), tr.label, vis[0].frame, f"Lớp '{tr.label}' không có trong guideline v0.", "nhẹ")
        if len(vis) == 1:
            add("QCV-24", str(tr.tid), tr.label, vis[0].frame, "Track chỉ có 1 frame. Kiểm lại xem có phải vẽ thừa.", "cảnh báo")

        # Khoảng trống outside="1" ở giữa track (quy tắc 2 và 3)
        for a, b in zip(vis, vis[1:]):
            gap = b.frame - a.frame - 1
            if gap <= 0:
                continue
            if gap <= MAX_OCCLUDED_GAP:
                add("QCV-24", str(tr.tid), tr.label, a.frame + 1,
                    f"Tắt track {gap} frame (f{a.frame + 1}–f{b.frame - 1}) rồi bật lại. Che <= {MAX_OCCLUDED_GAP} frame "
                    f"phải giữ hình và đánh occluded_by_vehicle=true, không đặt outside.")
            else:
                add("QCV-21", str(tr.tid), tr.label, b.frame,
                    f"Dùng lại ID sau {gap} frame vắng (> {MAX_OCCLUDED_GAP}). Phải kết thúc track và mở track mới.")

        # Hình suy biến
        for s in vis:
            if (s.kind == "box" and box_iou(s.points, s.points) == 0) or (s.kind == "polyline" and len(s.points) < 2) \
                    or (s.kind == "polygon" and len(s.points) < 3):
                add("QC1-12", str(tr.tid), tr.label, s.frame, f"Hình {s.kind} suy biến (thiếu điểm hoặc box rỗng).", "nhẹ")

        # QCV-22 flicker
        for attr in sorted({k for s in vis for k in s.attrs}):
            seq = [(s.frame, s.attrs[attr]) for s in vis if attr in s.attrs]
            bad = flicker_without_gold(attr, seq)
            if bad:
                ex = ", ".join(f"f{f}:{x}->{y}" for f, x, y in bad[:4])
                add("QCV-22", str(tr.tid), tr.label, bad[0][0], f"'{attr}' đổi sai {len(bad)} lần ({ex}).")

        # QCV-23 giật > 10 px giữa 3 frame liền nhau
        for p, c, n in zip(vis, vis[1:], vis[2:]):
            if c.frame - p.frame == 1 and n.frame - c.frame == 1:
                j = jitter(p, c, n)
                if j > JITTER_PX:
                    add("QCV-23", str(tr.tid), tr.label, c.frame, f"{c.kind} giật {j:.1f} px (> {JITTER_PX:.0f} px).")

    # QCV-21 giữa hai track cùng lớp: vẽ trùng, hoặc đứt ID khi bị che ngắn
    by_label: dict[str, list[Track]] = {}
    for tr in tracks:
        if tr.visible():
            by_label.setdefault(tr.label, []).append(tr)
    for label, group in by_label.items():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                A, B = group[i], group[j]
                va, vb = {s.frame: s for s in A.visible()}, {s.frame: s for s in B.visible()}
                for f in sorted(set(va) & set(vb)):
                    sa, sb = va[f], vb[f]
                    dup = (sa.kind == "box" == sb.kind and box_iou(sa.points, sb.points) >= 0.75) or \
                          (sa.kind == "polyline" == sb.kind and polyline_dev(sa.points, sb.points) <= 4.0)
                    if dup:
                        add("QCV-21", f"{A.tid},{B.tid}", label, f, f"Hai track #{A.tid} và #{B.tid} vẽ đè cùng một vật.")
                        break
                for X, Y in ((A, B), (B, A)):
                    lx, fy = X.visible()[-1], Y.visible()[0]
                    gap = fy.frame - lx.frame - 1
                    if 0 <= gap <= MAX_OCCLUDED_GAP and same_spot(lx, fy):
                        add("QCV-21", f"{X.tid}->{Y.tid}", label, fy.frame,
                            f"Track #{X.tid} dừng ở f{lx.frame}, track #{Y.tid} mở ở f{fy.frame} cùng chỗ (vắng {gap} frame "
                            f"<= {MAX_OCCLUDED_GAP}). Nghi đứt ID: phải giữ track cũ.")
    return out


def files_in(target: str) -> list[str]:
    if os.path.isdir(target):
        return [os.path.join(target, f) for f in sorted(os.listdir(target)) if f.lower().endswith((".xml", ".zip"))]
    return [target]


def cmd_lint(args: argparse.Namespace) -> int:
    allf: list[Finding] = []
    for target in args.targets:
        for p in files_in(target):
            fs = lint_file(p)
            allf += fs
            cnt = {k: sum(1 for x in fs if x.severity == k) for k in ("nặng", "chính", "nhẹ", "cảnh báo")}
            print(f"\n=== {os.path.basename(p)}: chính {cnt['chính']} · nhẹ {cnt['nhẹ']} · cảnh báo {cnt['cảnh báo']}")
            for x in fs:
                print(f"  [{x.qc_code} | {x.severity}] track {x.track} ({x.label}) f{x.frame}: {x.detail}")
            if not fs:
                print("  Không thấy lỗi tự động.")
    if args.csv:
        os.makedirs(os.path.dirname(os.path.abspath(args.csv)), exist_ok=True)
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["file", "clip_id", "qc_code", "severity", "track", "label", "frame", "detail"])
            for x in allf:
                w.writerow([x.file, x.clip, x.qc_code, x.severity, x.track, x.label, x.frame, x.detail])
        print(f"\nĐã ghi {len(allf)} dòng vào {args.csv}")
    print("\nLưu ý: lint chỉ là gợi ý. Reviewer mở CVAT xem bằng mắt trước khi ghi lỗi vào qc/qc2_sheet.csv.")
    return 0


# ---------------------------------------------------------------- gold: so với team-gold
def hungarian(w: list[list[float]]) -> list[tuple[int, int]]:
    """Ghép cặp 1-1 có tổng trọng số lớn nhất (Kuhn-Munkres). Chỉ giữ cặp có trọng số > 0."""
    if not w or not w[0]:
        return []
    nr, nc = len(w), len(w[0])
    n = max(nr, nc)
    big = max(max(r) for r in w)
    cost = [[big] * (n + 1) for _ in range(n + 1)]
    for i in range(nr):
        for j in range(nc):
            cost[i + 1][j + 1] = big - max(0.0, w[i][j])
    u, v, p, way = [0.0] * (n + 1), [0.0] * (n + 1), [0] * (n + 1), [0] * (n + 1)
    for i in range(1, n + 1):
        p[0], j0 = i, 0
        minv, used = [math.inf] * (n + 1), [False] * (n + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], math.inf, 0
            for j in range(1, n + 1):
                if not used[j]:
                    c = cost[i0][j] - u[i0] - v[j]
                    if c < minv[j]:
                        minv[j], way[j] = c, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    return sorted((p[j] - 1, j - 1) for j in range(1, n + 1)
                  if 1 <= p[j] <= nr and j <= nc and w[p[j] - 1][j - 1] > 0)


def f1_score(tp: int, n_pred: int, n_gold: int) -> tuple[float, float, float]:
    if n_pred == 0 and n_gold == 0:
        return 1.0, 1.0, 1.0
    p = tp / n_pred if n_pred else 0.0
    r = tp / n_gold if n_gold else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def cohens_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """kappa = (p_o - p_e) / (1 - p_e). p_o: tỉ lệ trùng; p_e: tỉ lệ trùng do ngẫu nhiên."""
    n = len(pairs)
    if n == 0:
        return None
    cats = {a for a, _ in pairs} | {b for _, b in pairs}
    p_o = sum(a == b for a, b in pairs) / n
    p_e = sum((sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in cats)
    if abs(1 - p_e) < 1e-12:
        return 1.0 if p_o == 1 else 0.0
    return (p_o - p_e) / (1 - p_e)


@dataclass
class GoldReport:
    sub: str
    per_label: dict[str, tuple[int, int, int]]  # lớp -> (TP, số nhãn người gán, số nhãn gold)
    poly_dev: dict[str, float]
    kappa: dict[str, float]
    kappa_all: float | None
    id_switch: int
    flicker: int

    def f1_all(self) -> float:
        tp = sum(v[0] for v in self.per_label.values())
        return f1_score(tp, sum(v[1] for v in self.per_label.values()), sum(v[2] for v in self.per_label.values()))[2]


def compare_gold(gold_path: str, sub_path: str) -> GoldReport:
    gt, ng, _ = read_cvat(gold_path)
    st, ns, _ = read_cvat(sub_path)
    n = max(ng, ns)
    gby: dict[int, list[tuple[Track, Shape]]] = {}
    sby: dict[int, list[tuple[Track, Shape]]] = {}
    for tr in gt:
        for s in tr.visible():
            gby.setdefault(s.frame, []).append((tr, s))
    for tr in st:
        for s in tr.visible():
            sby.setdefault(s.frame, []).append((tr, s))
    labels = sorted({t.label for t in gt} | {t.label for t in st})
    cnt = {lb: [0, 0, 0] for lb in labels}
    devs: dict[str, list[float]] = {}
    attr_pairs: dict[str, list[tuple[str, str]]] = {}
    gold_seq: dict[int, list[tuple[int, int]]] = {}  # gold track -> [(frame, sub track)]
    votes: dict[int, dict[int, int]] = {}  # sub track -> {gold track: số frame khớp}

    for f in range(n):
        for lb in labels:
            g = [(t, s) for t, s in gby.get(f, []) if t.label == lb]
            s_ = [(t, s) for t, s in sby.get(f, []) if t.label == lb]
            cnt[lb][2] += len(g)
            cnt[lb][1] += len(s_)
            if not g or not s_:
                continue
            w = [[0.0] * len(s_) for _ in g]
            dmat = [[math.inf] * len(s_) for _ in g]
            for i, (_, gs) in enumerate(g):
                for j, (_, ss) in enumerate(s_):
                    if gs.kind == "box" == ss.kind:
                        iou = box_iou(gs.points, ss.points)
                        w[i][j] = iou if iou >= IOU_MATCH else 0.0
                    elif gs.kind == "polygon" == ss.kind:
                        iou = polygon_iou(gs.points, ss.points, dy=2.0)
                        w[i][j] = iou if iou >= IOU_MATCH else 0.0
                    elif gs.kind == "polyline" == ss.kind:
                        d = polyline_dev(gs.points, ss.points)
                        dmat[i][j] = d
                        w[i][j] = (POLYLINE_MATCH_PX + 1 - d) if d <= POLYLINE_MATCH_PX else 0.0
            for i, j in hungarian(w):
                (gtr, gs), (str_, ss) = g[i], s_[j]
                cnt[lb][0] += 1
                gold_seq.setdefault(gtr.tid, []).append((f, str_.tid))
                votes.setdefault(str_.tid, {}).setdefault(gtr.tid, 0)
                votes[str_.tid][gtr.tid] += 1
                if gs.kind == "polyline":
                    devs.setdefault(lb, []).append(dmat[i][j])
                for a in set(gs.attrs) & set(ss.attrs):
                    attr_pairs.setdefault(f"{lb}.{a}", []).append((gs.attrs[a], ss.attrs[a]))

    id_switch = sum(1 for seq in gold_seq.values() for k in range(1, len(seq)) if seq[k][1] != seq[k - 1][1])

    # Flicker: lần đổi thuộc tính ở bài gán không trùng frame đổi thật của track gold tương ứng
    gmap = {t.tid: t for t in gt}
    flicker = 0
    for tr in st:
        vis = tr.visible()
        best = max(votes[tr.tid], key=votes[tr.tid].get) if tr.tid in votes else None
        gvis = gmap[best].visible() if best is not None else []
        for a in {k for s in vis for k in s.attrs}:
            real = {f for f, _, _ in transitions([(s.frame, s.attrs[a]) for s in gvis if a in s.attrs])}
            flicker += sum(1 for f, _, _ in transitions([(s.frame, s.attrs[a]) for s in vis if a in s.attrs]) if f not in real)

    kappa = {k: v for k, v in ((k, cohens_kappa(p)) for k, p in sorted(attr_pairs.items())) if v is not None}
    pooled = [(f"{k}={a}", f"{k}={b}") for k, ps in attr_pairs.items() for a, b in ps]
    return GoldReport(os.path.basename(sub_path), {k: tuple(v) for k, v in cnt.items()},
                      {k: sum(v) / len(v) for k, v in devs.items()}, kappa, cohens_kappa(pooled), id_switch, flicker)


def cmd_gold(args: argparse.Namespace) -> int:
    print(f"Team-gold: {os.path.basename(args.gold)}")
    for sub in args.subs:
        r = compare_gold(args.gold, sub)
        print(f"\n=== {r.sub} so với gold ===")
        print(f"  F1 chung: {r.f1_all():.3f}")
        for lb, (tp, npred, ngold) in r.per_label.items():
            p, rc, f1 = f1_score(tp, npred, ngold)
            print(f"    {lb:13s} TP={tp:4d} gán={npred:4d} gold={ngold:4d}  P={p:.3f} R={rc:.3f} F1={f1:.3f}")
        for lb, d in r.poly_dev.items():
            print(f"  Độ lệch vạch {lb}: {d:.2f} px ({'đạt' if d <= POLYLINE_OK_PX else 'chưa đạt'} <= {POLYLINE_OK_PX:.0f} px)")
        if r.kappa_all is not None:
            print(f"  Cohen's kappa chung: {r.kappa_all:.3f}")
        for k, v in r.kappa.items():
            print(f"    kappa {k}: {v:.3f}")
        print(f"  ID switch: {r.id_switch}")
        print(f"  Flicker (so với thay đổi thật ở gold): {r.flicker}")
    return 0


# ---------------------------------------------------------------- sample: khung qc2_sheet.csv
QC2_HEADER = ["sample_id", "clip_id", "frame", "label_class", "qc_code", "severity", "note"]
_SEV_RANK = {"nặng": 3, "chính": 2, "nhẹ": 1}


def _finding_track_ids(track_str: str) -> list[int]:
    """Tách mọi mã track từ chuỗi đơn ('54') lẫn dạng cặp ('33->54', '1,2')."""
    return [int(m) for m in re.findall(r"\d+", track_str)]


def index_lint_findings(base: str, findings: list[Finding]) -> dict[tuple[str, int, int], Finding]:
    """Ánh xạ (file, track_id, frame) -> lỗi nghiêm trọng nhất; giữ cả track nguồn & đích của QCV-21."""
    lint_by: dict[tuple[str, int, int], Finding] = {}
    lint_by_track: dict[tuple[str, int], Finding] = {}
    for x in findings:
        if x.severity == "cảnh báo":
            continue
        rank = _SEV_RANK.get(x.severity, 0)
        for tid in _finding_track_ids(x.track):
            key = (base, tid, x.frame)
            prev = lint_by.get(key)
            if prev is None or rank > _SEV_RANK.get(prev.severity, 0):
                lint_by[key] = x
            tkey = (base, tid)
            prev_t = lint_by_track.get(tkey)
            if prev_t is None or rank > _SEV_RANK.get(prev_t.severity, 0):
                lint_by_track[tkey] = x
    # Gắn lỗi mức track (ví dụ QCV-21) cho cả track nguồn ở frame kết thúc của nó
    for (b, tid), x in lint_by_track.items():
        if x.qc_code == "QCV-21":
            lint_by.setdefault((b, tid, -1), x)
    return lint_by


def cmd_sample(args: argparse.Namespace) -> int:
    clips = {c.strip() for c in args.clips.split(",") if c.strip()} if args.clips else None
    pool: list[tuple[str, str, Track]] = []
    lint_by: dict[tuple[str, int, int], Finding] = {}
    for p in files_in(args.export_dir):
        base = os.path.basename(p)
        if "_gold" in base or "_v0" in base:
            continue
        c = clip_of(p)
        if clips and c not in clips:
            continue
        tracks, _, _ = read_cvat(p)
        pool += [(c, base, t) for t in tracks if t.visible()]
        lint_by.update(index_lint_findings(base, lint_file(p)))
    if not pool:
        print("Không có track nào để lấy mẫu. Kiểm lại thư mục và --clips.")
        return 1
    rng = random.Random(args.seed)
    by_clip: dict[str, list[tuple[str, str, Track]]] = {}
    for item in pool:
        by_clip.setdefault(item[0], []).append(item)
    for v in by_clip.values():
        rng.shuffle(v)
    picked: list[tuple[str, str, Track, Shape]] = []
    used: set[tuple[str, int, int]] = set()
    # Lấy xoay vòng từng clip cho đều; mỗi lượt 1 track, chọn 1 frame ngẫu nhiên (ưu tiên frame lint báo lỗi)
    while len(picked) < args.n and any(by_clip.values()):
        for c in sorted(by_clip):
            if not by_clip[c] or len(picked) >= args.n:
                continue
            clip, base, tr = by_clip[c][0]
            vis = [s for s in tr.visible() if (base, tr.tid, s.frame) not in used]
            if not vis:
                by_clip[c].pop(0)
                continue
            flagged = [s for s in vis if (base, tr.tid, s.frame) in lint_by or (base, tr.tid, -1) in lint_by]
            s = flagged[0] if flagged else rng.choice(vis)
            used.add((base, tr.tid, s.frame))
            picked.append((clip, base, tr, s))
            by_clip[c].append(by_clip[c].pop(0))
    if len(picked) < args.n:
        print(f"Cảnh báo: chỉ lấy được {len(picked)} nhãn (< {args.n}). Cần thêm file export.")
    if os.path.exists(args.out) and not args.force:
        with open(args.out, encoding="utf-8") as f:
            if len(f.read().strip().splitlines()) > 1:
                print(f"{args.out} đã có dữ liệu. Thêm --force nếu muốn ghi đè.")
                return 1
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(QC2_HEADER)
        for k, (clip, base, tr, s) in enumerate(picked, 1):
            x = lint_by.get((base, tr.tid, s.frame)) or lint_by.get((base, tr.tid, -1))
            code, sev = (x.qc_code, "") if x else ("", "")
            note = f"track={tr.tid} file={base}" + (f" | lint: {x.detail}" if x else "")
            w.writerow([f"S{k:03d}", clip, s.frame, tr.label, code, sev, note])
    print(f"Đã ghi {len(picked)} dòng mẫu vào {args.out}.")
    print("Reviewer mở từng dòng trong CVAT, điền severity: ok | nhẹ | chính | nặng | mơ hồ (và qc_code nếu có lỗi).")
    return 0


# ---------------------------------------------------------------- qc2: luật quyết định + memo
def norm_sev(s: str) -> str:
    s = s.strip().lower()
    table = {"ok": "ok", "đạt": "ok", "dat": "ok", "nhẹ": "nhe", "nhe": "nhe", "minor": "nhe",
             "chính": "chinh", "chinh": "chinh", "major": "chinh", "nặng": "nang", "nang": "nang",
             "critical": "nang", "mơ hồ": "mo_ho", "mo_ho": "mo_ho", "mo ho": "mo_ho", "hold": "mo_ho"}
    return table.get(s, "" if not s else "?")


def decide(n: int, nang: int, chinh: int, mo_ho: int) -> tuple[str, str]:
    """Luật của đề: < 60 nhãn kiểm thêm; >= 1 nặng Rework; chính > 5% Rework; còn ca mơ hồ Hold; còn lại Release."""
    if n < 60:
        return "Kiểm thêm", f"mới kiểm {n} nhãn, chưa đủ 60"
    pct = chinh / n * 100
    if nang >= 1:
        return "Rework", f"{nang} lỗi nặng (cho phép 0)"
    if pct > 5:
        return "Rework", f"lỗi chính {chinh}/{n} = {pct:.2f}% > 5%"
    if mo_ho >= 1:
        return "Hold", f"còn {mo_ho} ca mơ hồ chưa được coach duyệt"
    return "Release", f"0 lỗi nặng, lỗi chính {chinh}/{n} = {pct:.2f}% <= 5%, 0 ca mơ hồ"


def read_qc2(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("sample_id") or "").strip()]
    sev = [norm_sev(r.get("severity") or "") for r in rows]
    res = {
        "n": len(rows),
        "chua_kiem": sev.count(""),
        "sai_gia_tri": sev.count("?"),
        "nang": sev.count("nang"),
        "chinh": sev.count("chinh"),
        "nhe": sev.count("nhe"),
        "mo_ho": sev.count("mo_ho"),
        "qcd": sum(1 for r in rows if (r.get("qc_code") or "").upper().startswith("QCD")),
        "by_code": {},
    }
    for r, s in zip(rows, sev):
        code = (r.get("qc_code") or "").strip()
        if code and s not in ("ok", ""):
            res["by_code"][code] = res["by_code"].get(code, 0) + 1
    return res


def data_summary(sources: str | None, frames: str | None) -> str:
    if not sources or not os.path.exists(sources):
        return "… clip / … frame (… tự quay, … Creative Commons)"
    with open(sources, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    st = [(r.get("source_type") or "").strip() for r in rows]
    nf = 0
    if frames and os.path.isdir(frames):
        nf = sum(1 for d in os.listdir(frames) if os.path.isdir(os.path.join(frames, d))
                 for x in os.listdir(os.path.join(frames, d)) if re.fullmatch(r"c\d{2}_\d{3}\.jpg", x))
    tu_quay = st.count("tu_quay") + st.count("dashcam_nguoi_than")
    return f"{sum(1 for s in st if s)} clip / {nf or '…'} frame ({tu_quay} tự quay, {st.count('creative_commons')} Creative Commons)"


def cmd_qc2(args: argparse.Namespace) -> int:
    r = read_qc2(args.sheet)
    print(f"Số nhãn trong mẫu: {r['n']} · chưa điền severity: {r['chua_kiem']} · giá trị lạ: {r['sai_gia_tri']}")
    print(f"nặng {r['nang']} · chính {r['chinh']} · nhẹ {r['nhe']} · mơ hồ {r['mo_ho']} · lỗi dữ liệu QCD {r['qcd']}")
    if r["by_code"]:
        print("Theo mã lỗi: " + ", ".join(f"{k}={v}" for k, v in sorted(r["by_code"].items())))
    if r["chua_kiem"] or r["sai_gia_tri"]:
        print("Chưa ra quyết định: còn dòng chưa điền severity hoặc điền sai giá trị.")
        return 1
    dec, why = decide(r["n"], r["nang"], r["chinh"], r["mo_ho"])
    pct = r["chinh"] / r["n"] * 100 if r["n"] else 0.0
    memo = "\n".join([
        f"Nhóm: Nhóm 6   Guideline: v1   Ngày: {date.today().isoformat()}   Dữ liệu: {data_summary(args.sources, args.frames)}",
        f"Mẫu kiểm: {r['n']} nhãn (≥ 60) · lỗi nặng: {r['nang']} · lỗi chính: {pct:.2f}% ({r['chinh']}/{r['n']}) "
        f"· lỗi nhẹ: {r['nhe']} · lỗi dữ liệu (QCD): {r['qcd']}",
        f"Đồng thuận (2 overlap clip): {args.iaa or 'F1 … → …, kappa … → …, ID switch … → …'}",
        f"Quyết định: {dec} — lý do: {why}",
        f"Rủi ro còn lại: {args.risk or '…'}",
    ]) + "\n"
    print("\n" + memo)
    if args.write_decision:
        with open(args.write_decision, "w", encoding="utf-8") as f:
            f.write(memo)
        print(f"Đã ghi {args.write_decision}")
    return 0


# ---------------------------------------------------------------- frames: kiểm nhanh trước khi tạo task
def jpeg_size(path: str) -> tuple[int, int] | None:
    with open(path, "rb") as f:
        if f.read(2) != b"\xff\xd8":
            return None
        while True:
            b = f.read(1)
            while b == b"\xff":
                b = f.read(1)
            if not b:
                return None
            m = b[0]
            if m in (0xD8, 0xD9) or 0xD0 <= m <= 0xD7:
                continue
            ln = struct.unpack(">H", f.read(2))[0]
            if m in (0xC0, 0xC1, 0xC2):
                _, h, w = struct.unpack(">BHH", f.read(5))
                return w, h
            f.seek(ln - 2, os.SEEK_CUR)


def cmd_frames(args: argparse.Namespace) -> int:
    root, total, problems, seen = args.frames_dir, 0, [], {}
    clips = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    for c in clips:
        d = os.path.join(root, c)
        files = sorted(os.listdir(d))
        good = [x for x in files if re.fullmatch(rf"{c}_\d{{3}}\.jpg", x)]
        odd = [x for x in files if x.lower().endswith(".jpg") and x not in good and x != f"contact_sheet_{c}.jpg"]
        total += len(good)
        if len(good) != 20:
            problems.append(f"{c}: {len(good)} frame đúng tên (cần 20)")
        if odd:
            problems.append(f"{c}: {len(odd)} file sai tên, ví dụ {odd[0]} (cần {c}_001.jpg)")
        if f"contact_sheet_{c}.jpg" not in files:
            problems.append(f"{c}: thiếu contact_sheet_{c}.jpg")
        for x in good:
            p = os.path.join(d, x)
            sz = jpeg_size(p)
            if not sz or sz[0] != 1280:
                problems.append(f"{c}/{x}: ngang {sz[0] if sz else '?'} px (cần 1280)")
            h = hashlib.sha256(open(p, "rb").read()).hexdigest()
            if h in seen:
                problems.append(f"{c}/{x} trùng hệt {seen[h]}")
            seen.setdefault(h, f"{c}/{x}")
        print(f"  {c}: {len(good)} frame")
    print(f"Tổng: {len(clips)} thư mục clip, {total} frame (cần 10 clip = 200 frame).")
    for p in problems:
        print(f"  - {p}")
    if not problems and total == 200:
        print("Đạt: đủ 200 frame, ngang 1280 px, đúng tên, không trùng.")
    return 0 if not problems else 1


# ---------------------------------------------------------------- selftest: ví dụ tính tay
def _xml(tmp: str, name: str, tracks: str) -> str:
    p = os.path.join(tmp, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="utf-8"?>\n<annotations><version>1.1</version>{tracks}</annotations>')
    return p


def _box(f: int, x: float, attrs: dict[str, str] | None = None, outside: bool = False) -> str:
    a = "".join(f'<attribute name="{k}">{v}</attribute>' for k, v in (attrs or {}).items())
    return f'<box frame="{f}" outside="{int(outside)}" occluded="0" keyframe="1" xtl="{x}" ytl="100" xbr="{x + 50}" ybr="150">{a}</box>'


def _line(f: int, x: float, outside: bool = False) -> str:
    return f'<polyline frame="{f}" outside="{int(outside)}" occluded="0" keyframe="1" points="{x},400;{x},700"/>'


def cmd_selftest(_: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        # 1. F1. Gold 20 biển, người gán 16 biển, 12 khớp IoU >= 0,5.
        #    P = 12/16 = 0,75; R = 12/20 = 0,60; F1 = 2*0,75*0,60/1,35 = 0,667. Shape outside="1" ở f20 bị bỏ.
        g = "".join(_box(f, 100, {"sign_group": "cam"}) for f in range(20)) + _box(20, 100, outside=True)
        s = "".join(_box(f, 100, {"sign_group": "cam"}) for f in range(12)) + \
            "".join(_box(f, 600, {"sign_group": "cam"}) for f in range(12, 16))
        r = compare_gold(_xml(tmp, "c01_gold.xml", f'<track id="1" label="traffic_sign">{g}</track>'),
                         _xml(tmp, "c01_P1.xml", f'<track id="1" label="traffic_sign">{s}</track>'))
        tp, npred, ngold = r.per_label["traffic_sign"]
        p, rc, f1 = f1_score(tp, npred, ngold)
        assert (tp, npred, ngold) == (12, 16, 20) and abs(f1 - 2 / 3) < 1e-9
        print(f"[ĐẠT] 1. F1: P={p:.2f} R={rc:.2f} F1={f1:.3f} (tính tay 0,667)")

        # 2. Flicker. Đèn 8 frame: đỏ đỏ đỏ xanh đỏ xanh xanh xanh; đèn thật đổi 1 lần ở frame thứ 4 (f3).
        #    3 lần đổi (f3, f4, f5), trừ lần đổi thật f3 -> 2 lần flicker.
        gc = ["red"] * 3 + ["green"] * 5
        sc = ["red", "red", "red", "green", "red", "green", "green", "green"]
        gx = _xml(tmp, "c02_gold.xml", '<track id="1" label="traffic_light">' +
                  "".join(_box(i, 200, {"color": c}) for i, c in enumerate(gc)) + "</track>")
        sx = _xml(tmp, "c02_P2.xml", '<track id="1" label="traffic_light">' +
                  "".join(_box(i, 200, {"color": c}) for i, c in enumerate(sc)) + "</track>")
        assert compare_gold(gx, sx).flicker == 2
        lint22 = [x for x in lint_file(sx) if x.qc_code == "QCV-22"]
        assert len(lint22) == 1 and "2 lần" in lint22[0].detail
        print("[ĐẠT] 2. Flicker: 2 (tính tay 2), lint cũng bắt 2 lần khi chưa có gold")

        # 3. 'unclear' không bị tính flicker: đỏ, unclear, đỏ (đèn bị che 1 frame), guideline §4 ca 3.
        ux = _xml(tmp, "c03_P1.xml", '<track id="1" label="traffic_light">' +
                  "".join(_box(i, 200, {"color": c}) for i, c in enumerate(["red", "unclear", "red", "red"])) + "</track>")
        assert not [x for x in lint_file(ux) if x.qc_code == "QCV-22"]
        print("[ĐẠT] 3. 'unclear' khi đèn bị che không bị tính là flicker")

        # 4. Giật QCV-23. Vạch x = 300, 304, 323, 312, 316 (xe chạy đều +4 px/frame, riêng f2 vẽ lệch).
        #    Tại f2: trung điểm (304 + 312)/2 = 308 -> giật |323 - 308| = 15 px > 10 px.
        #    Tại f1, f3: chỉ lệch 7,5 px -> không báo.
        jx = _xml(tmp, "c04_P1.xml", '<track id="5" label="lane">' +
                  "".join(_line(f, x) for f, x in enumerate([300, 304, 323, 312, 316])) + "</track>")
        j = [x for x in lint_file(jx) if x.qc_code == "QCV-23"]
        assert len(j) == 1 and j[0].frame == 2
        print(f"[ĐẠT] 4. Giật QCV-23: bắt đúng f2 ({j[0].detail})")

        # 5. Quy tắc che <= 5 frame (guideline quy tắc 2).
        #    a) Track tắt 3 frame rồi bật lại cùng ID -> QCV-24 (phải dùng occluded_by_vehicle, không outside).
        #    b) Track tắt 7 frame rồi dùng lại ID -> QCV-21 (phải mở track mới).
        #    c) Track #1 dừng f4, track #2 mở f7 cùng chỗ (vắng 2 frame) -> QCV-21 nghi đứt ID.
        a = "".join(_line(f, 500) for f in range(5)) + _line(5, 500, True) + "".join(_line(f, 500) for f in range(8, 12))
        b = "".join(_line(f, 500) for f in range(5)) + _line(5, 500, True) + "".join(_line(f, 500) for f in range(12, 16))
        c = (f'<track id="1" label="lane">{"".join(_line(f, 500) for f in range(5))}{_line(5, 500, True)}</track>'
             f'<track id="2" label="lane">{"".join(_line(f, 502) for f in range(7, 12))}</track>')
        la = lint_file(_xml(tmp, "c05_a.xml", f'<track id="1" label="lane">{a}</track>'))
        lb = lint_file(_xml(tmp, "c05_b.xml", f'<track id="1" label="lane">{b}</track>'))
        lc = lint_file(_xml(tmp, "c05_c.xml", c))
        assert [x.qc_code for x in la] == ["QCV-24"] and [x.qc_code for x in lb] == ["QCV-21"]
        assert [x.qc_code for x in lc] == ["QCV-21"]
        print("[ĐẠT] 5. Che 3 frame -> QCV-24; dùng lại ID sau 7 frame -> QCV-21; mở track mới sau 2 frame -> QCV-21")

        # 6. ID switch và độ lệch vạch. Gold: 1 vạch f0..f5 tại x=500. Người gán tách 2 track (f0-2, f3-5) tại x=503.
        #    -> 1 ID switch, độ lệch 3,00 px (đạt <= 5 px).
        gx = _xml(tmp, "c06_gold.xml", f'<track id="1" label="lane">{"".join(_line(f, 500) for f in range(6))}</track>')
        sx = _xml(tmp, "c06_P2.xml", f'<track id="10" label="lane">{"".join(_line(f, 503) for f in range(3))}</track>'
                                     f'<track id="11" label="lane">{"".join(_line(f, 503) for f in range(3, 6))}</track>')
        r = compare_gold(gx, sx)
        assert r.id_switch == 1 and abs(r.poly_dev["lane"] - 3.0) < 1e-9
        print(f"[ĐẠT] 6. ID switch = {r.id_switch}, độ lệch vạch = {r.poly_dev['lane']:.2f} px")

        # 7. Kappa. 10 cặp màu đèn: 6 (đỏ,đỏ), 2 (xanh,xanh), 1 (đỏ,xanh), 1 (xanh,đỏ).
        #    p_o = 8/10 = 0,80; p_e = 0,7*0,7 + 0,3*0,3 = 0,58; kappa = 0,22/0,42 = 0,524.
        k = cohens_kappa([("red", "red")] * 6 + [("green", "green")] * 2 + [("red", "green"), ("green", "red")])
        assert k is not None and abs(k - 0.22 / 0.42) < 1e-9
        print(f"[ĐẠT] 7. Cohen's kappa = {k:.3f} (tính tay 0,524)")

        # 8. Luật quyết định.
        cases = [((50, 0, 0, 0), "Kiểm thêm"), ((60, 0, 3, 0), "Release"), ((60, 0, 4, 0), "Rework"),
                 ((60, 1, 0, 0), "Rework"), ((60, 0, 2, 1), "Hold")]
        for inp, exp in cases:
            assert decide(*inp)[0] == exp, (inp, decide(*inp))
        print("[ĐẠT] 8. Luật: 50 nhãn -> Kiểm thêm; 3/60 chính (5,00%) -> Release; 4/60 (6,67%) -> Rework; "
              "1 nặng -> Rework; 1 mơ hồ -> Hold")

        # 9. index_lint_findings bắt được lỗi QCV-21 dạng cặp '1->2' cho cả track 1 lẫn track 2.
        idx_map = index_lint_findings("c05_c.xml", lc)
        assert ("c05_c.xml", 2, 7) in idx_map and idx_map[("c05_c.xml", 2, 7)].qc_code == "QCV-21"
        assert ("c05_c.xml", 1, -1) in idx_map and idx_map[("c05_c.xml", 1, -1)].qc_code == "QCV-21"
        print("[ĐẠT] 9. sample bắt đúng lỗi QCV-21 dạng cặp '1->2' (không bỏ sót như isdigit)")
    print("Tất cả 9 ví dụ tính tay đều khớp.")
    return 0


# ---------------------------------------------------------------- CLI
def main() -> int:
    ap = argparse.ArgumentParser(description="Công cụ P4 Reviewer (Lab Day 20 nhóm 6)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("lint", help="Kiểm lỗi track QCV-21..24")
    s.add_argument("targets", nargs="+")
    s.add_argument("--csv")
    s.set_defaults(fn=cmd_lint)

    s = sub.add_parser("gold", help="So với team-gold")
    s.add_argument("gold")
    s.add_argument("subs", nargs="+")
    s.set_defaults(fn=cmd_gold)

    s = sub.add_parser("sample", help="Lấy mẫu nhãn cho qc2_sheet.csv")
    s.add_argument("export_dir")
    s.add_argument("--clips", help="ví dụ c03,c04,c05,c06,c07,c08,c09,c10")
    s.add_argument("-n", type=int, default=60)
    s.add_argument("--seed", type=int, default=20)
    s.add_argument("--out", default="qc/qc2_sheet.csv")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_sample)

    s = sub.add_parser("qc2", help="Áp luật Release/Hold/Rework và in memo")
    s.add_argument("sheet")
    s.add_argument("--write-decision")
    s.add_argument("--sources", default="sources.csv")
    s.add_argument("--frames", default="frames")
    s.add_argument("--iaa", help='ví dụ "F1 0,62 → 0,78, kappa 0,55 → 0,81, ID switch 9 → 3"')
    s.add_argument("--risk")
    s.set_defaults(fn=cmd_qc2)

    s = sub.add_parser("frames", help="Kiểm nhanh thư mục frames/")
    s.add_argument("frames_dir")
    s.set_defaults(fn=cmd_frames)

    s = sub.add_parser("selftest", help="Chạy ví dụ tính tay")
    s.set_defaults(fn=cmd_selftest)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
