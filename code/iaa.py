"""Tinh do dong thuan (IAA) cho file export CVAT for video 1.1.

Nguoi phu trach: P3 Do Quang Tung (MSSV 2A202603108).
Dung cho Task 4 (v0) va Task 6 (v1) de dien docs/iaa_report.md.

Chi so tinh toan (theo phan-cong.md & iaa_report.md):
1. F1 theo tung lop:
   - box (traffic_light, traffic_sign): IoU >= 0.5
   - polygon (drivable): Polygon IoU >= 0.5 (xap xi bang quet scanline, ho tro da giac lom)
   - polyline (lane, stop_line): do lech doi xung trung binh <= poly_thresh_px (mac dinh 15 px)
2. Do lech duong vach (px) cho lane va stop_line (chuan dat <= 5 px).
3. Cohen's kappa cho thuoc tinh tren cac cap shape da khop.
4. ID switch giua hai nguoi gan qua cac frame lien tiep.
5. Flicker (QCV-22): thuoc tinh mutable nhay qua lai (X -> Y -> X) hoac thuoc tinh immutable bi doi trong cung 1 track.
6. Liet ke 3 cho dong thuan thap nhat de dua vao Task 5 & iaa_report.md.

Khong dung thu vien ngoai (chi dung thu vien chuan Python).
"""

from __future__ import annotations

import argparse
import itertools
import math
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from read_cvat import BBox, CVATVideo, Point, Shape, parse_cvat_xml_str, read_cvat_xml


MUTABLE_ATTRS = {"color", "occluded_by_vehicle"}
IMMUTABLE_ATTRS = {"line_type", "line_color", "surface", "direction", "sign_group"}
POLYLINE_LABELS = {"lane", "stop_line"}
ALL_LABELS = ["lane", "drivable", "traffic_light", "traffic_sign", "stop_line"]


# ---------------------------------------------------------------------------
# 1. Hinh hoc: Box IoU, Polygon IoU (scanline), Polyline distance (px)
# ---------------------------------------------------------------------------

def box_iou(b1: BBox, b2: BBox) -> float:
    """Tinh IoU giua 2 hinh chu nhat (xtl, ytl, xbr, ybr)."""
    ix1 = max(b1[0], b2[0])
    iy1 = max(b1[1], b2[1])
    ix2 = min(b1[2], b2[2])
    iy2 = min(b1[3], b2[3])
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    a1 = max(0.0, b1[2] - b1[0]) * max(0.0, b1[3] - b1[1])
    a2 = max(0.0, b2[2] - b2[0]) * max(0.0, b2[3] - b2[1])
    union = a1 + a2 - inter
    return inter / union if union > 0.0 else 0.0


def _scanline_intervals(poly: Sequence[Point], y: float) -> List[Tuple[float, float]]:
    """Tim cac doan [x_start, x_end] nam ben trong da giac tai duong ngang y."""
    n = len(poly)
    if n < 3:
        return []
    xs: List[float] = []
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 <= y < y2) or (y2 <= y < y1):
            t = (y - y1) / (y2 - y1)
            xs.append(x1 + t * (x2 - x1))
    xs.sort()
    intervals: List[Tuple[float, float]] = []
    for i in range(0, len(xs) - 1, 2):
        intervals.append((xs[i], xs[i + 1]))
    return intervals


def _merge_intervals(intervals: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    if not intervals:
        return []
    intervals = sorted(intervals)
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        prev_s, prev_e = merged[-1]
        if start <= prev_e:
            merged[-1] = (prev_s, max(prev_e, end))
        else:
            merged.append((start, end))
    return merged


def _intervals_intersection_len(
    a: List[Tuple[float, float]], b: List[Tuple[float, float]]
) -> float:
    i = j = 0
    total = 0.0
    while i < len(a) and j < len(b):
        s = max(a[i][0], b[j][0])
        e = min(a[i][1], b[j][1])
        if e > s:
            total += e - s
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return total


def polygon_iou(p1: Sequence[Point], p2: Sequence[Point], num_scanlines: int = 200) -> float:
    """Tinh IoU giua 2 da giac bat ky (ke ca lom) bang quet scanline ngang."""
    if len(p1) < 3 or len(p2) < 3:
        return 0.0

    # Kiem tra nhanh giao nhau cua bounding box truoc
    b1 = (min(p[0] for p in p1), min(p[1] for p in p1), max(p[0] for p in p1), max(p[1] for p in p1))
    b2 = (min(p[0] for p in p2), min(p[1] for p in p2), max(p[0] for p in p2), max(p[1] for p in p2))
    if b1[2] <= b2[0] or b2[2] <= b1[0] or b1[3] <= b2[1] or b2[3] <= b1[1]:
        return 0.0

    y_min = min(b1[1], b2[1])
    y_max = max(b1[3], b2[3])
    if y_max <= y_min:
        return 0.0

    dy = (y_max - y_min) / num_scanlines
    inter_area = 0.0
    union_area = 0.0

    for k in range(num_scanlines):
        y = y_min + (k + 0.5) * dy
        iv1 = _merge_intervals(_scanline_intervals(p1, y))
        iv2 = _merge_intervals(_scanline_intervals(p2, y))
        if not iv1 and not iv2:
            continue
        len1 = sum(e - s for s, e in iv1)
        len2 = sum(e - s for s, e in iv2)
        inter_len = _intervals_intersection_len(iv1, iv2)
        inter_area += inter_len * dy
        union_area += (len1 + len2 - inter_len) * dy

    return inter_area / union_area if union_area > 0.0 else 0.0


def _point_to_segment_dist(p: Point, a: Point, b: Point) -> float:
    """Khoang cach Euclid tu diem p den doan thang ab."""
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq == 0.0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / seg_len_sq
    t = max(0.0, min(1.0, t))
    proj_x = a[0] + t * dx
    proj_y = a[1] + t * dy
    return math.hypot(p[0] - proj_x, p[1] - proj_y)


def _resample_polyline(pts: Sequence[Point], step_px: float = 4.0) -> List[Point]:
    """Lay mau deu cac diem doc theo polyline (luon giu dinh)."""
    if len(pts) <= 1:
        return list(pts)
    sampled: List[Point] = [pts[0]]
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        dist = math.hypot(b[0] - a[0], b[1] - a[1])
        n_steps = max(1, int(math.ceil(dist / step_px)))
        for k in range(1, n_steps + 1):
            t = k / n_steps
            sampled.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return sampled


def _directed_polyline_dist(src: Sequence[Point], dst: Sequence[Point]) -> float:
    """Khoang cach trung binh tu cac diem lay mau tren src toi polyline dst."""
    if not src or not dst:
        return float("inf")
    samples = _resample_polyline(src)
    if len(dst) == 1:
        return sum(math.hypot(p[0] - dst[0][0], p[1] - dst[0][1]) for p in samples) / len(samples)
    total = 0.0
    for p in samples:
        min_d = min(
            _point_to_segment_dist(p, dst[i], dst[i + 1]) for i in range(len(dst) - 1)
        )
        total += min_d
    return total / len(samples)


def polyline_deviation_px(p1: Sequence[Point], p2: Sequence[Point]) -> float:
    """Do lech duong vach doi xung trung binh (pixel) giua 2 polyline."""
    d12 = _directed_polyline_dist(p1, p2)
    d21 = _directed_polyline_dist(p2, p1)
    return 0.5 * (d12 + d21)


# ---------------------------------------------------------------------------
# 2. Cohen's kappa, Flicker (QCV-22), Matching & Pairwise IAA
# ---------------------------------------------------------------------------

def cohens_kappa(y_a: Sequence[str], y_b: Sequence[str]) -> Optional[float]:
    """Tinh Cohen's kappa cho hai day gia tri thuoc tinh da khop.

    Cong thuc:
      p_o = so cap trung / N
      p_e = tong_c P_A(c) * P_B(c)
      kappa = (p_o - p_e) / (1 - p_e)
    """
    n = len(y_a)
    if n == 0 or n != len(y_b):
        return None
    agree = sum(1 for a, b in zip(y_a, y_b) if a == b)
    p_o = agree / n
    cnt_a = Counter(y_a)
    cnt_b = Counter(y_b)
    categories = set(cnt_a.keys()) | set(cnt_b.keys())
    p_e = sum((cnt_a[c] / n) * (cnt_b[c] / n) for c in categories)
    denom = 1.0 - p_e
    if abs(denom) < 1e-12:
        return 1.0 if abs(p_o - 1.0) < 1e-12 else 0.0
    return (p_o - p_e) / denom


def weighted_kappa_mean(
    attr_pairs: Dict[str, List[Tuple[str, str]]]
) -> Tuple[Optional[float], int]:
    """Trung binh kappa cua tung thuoc tinh, trong so theo so cap N.

    Khong gop nhan 'attr=value' vao mot day chung vi lam giam p_e va thoi phong kappa.
    """
    total = 0.0
    n_total = 0
    for pairs in attr_pairs.values():
        k = cohens_kappa([a for a, _ in pairs], [b for _, b in pairs])
        if k is not None:
            total += k * len(pairs)
            n_total += len(pairs)
    return ((total / n_total) if n_total else None, n_total)


@dataclass
class FlickerEvent:
    track_id: int
    label: str
    attr_name: str
    frame: int
    pattern: str
    kind: str  # "mutable_spike" | "immutable_change"


def count_flicker(video: CVATVideo) -> List[FlickerEvent]:
    """Dem loi flicker (QCV-22) trong 1 file XML.

    - Thuoc tinh mutable (color, occluded_by_vehicle): nhay X -> Y -> X o 3 frame lien tiep.
    - Thuoc tinh immutable (line_type, line_color, surface, direction, sign_group):
      doi bat ky gia tri nao trong cung 1 track.
    """
    events: List[FlickerEvent] = []
    for track in video.tracks.values():
        frames = track.frames()
        if len(frames) < 2:
            continue
        attr_names = sorted({k for f in frames for k in track.shapes[f].attributes.keys()})
        for attr in attr_names:
            seq = [(f, track.shapes[f].attributes.get(attr, "")) for f in frames]
            if attr in IMMUTABLE_ATTRS:
                for i in range(1, len(seq)):
                    if seq[i][1] != seq[i - 1][1]:
                        events.append(
                            FlickerEvent(
                                track_id=track.track_id,
                                label=track.label,
                                attr_name=attr,
                                frame=seq[i][0],
                                pattern=f"{seq[i - 1][1]}->{seq[i][1]}",
                                kind="immutable_change",
                            )
                        )
            else:
                # Mutable: kiem tra spike 1 frame X -> Y -> X
                for i in range(1, len(seq) - 1):
                    v_prev = seq[i - 1][1]
                    v_curr = seq[i][1]
                    v_next = seq[i + 1][1]
                    consecutive = (
                        seq[i - 1][0] == seq[i][0] - 1 and seq[i + 1][0] == seq[i][0] + 1
                    )
                    if consecutive and v_prev == v_next and v_curr != v_prev:
                        events.append(
                            FlickerEvent(
                                track_id=track.track_id,
                                label=track.label,
                                attr_name=attr,
                                frame=seq[i][0],
                                pattern=f"{v_prev}->{v_curr}->{v_next}",
                                kind="mutable_spike",
                            )
                        )
    return events


@dataclass
class PairwiseIAAResult:
    name_a: str
    name_b: str
    tp_by_label: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    na_by_label: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    nb_by_label: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    polyline_dists_by_label: Dict[str, List[float]] = field(
        default_factory=lambda: defaultdict(list)
    )
    attr_pairs: Dict[str, List[Tuple[str, str]]] = field(
        default_factory=lambda: defaultdict(list)
    )
    id_switch_a_to_b: int = 0
    id_switch_b_to_a: int = 0
    flicker_a: int = 0
    flicker_b: int = 0
    frame_label_scores: List[Tuple[float, int, str, int, int, int]] = field(
        default_factory=list
    )  # (f1, frame, label, tp, na, nb)

    def f1_for_label(self, label: str) -> Optional[float]:
        denom = self.na_by_label[label] + self.nb_by_label[label]
        if denom == 0:
            return None
        return (2.0 * self.tp_by_label[label]) / denom

    def overall_f1(self) -> Optional[float]:
        tp = sum(self.tp_by_label.values())
        denom = sum(self.na_by_label.values()) + sum(self.nb_by_label.values())
        return (2.0 * tp) / denom if denom > 0 else None

    def mean_polyline_px(self, label: Optional[str] = None) -> Optional[float]:
        if label is not None:
            vals = self.polyline_dists_by_label.get(label, [])
        else:
            vals = [d for ds in self.polyline_dists_by_label.values() for d in ds]
        return (sum(vals) / len(vals)) if vals else None

    def kappa_by_attr(self) -> Dict[str, Tuple[Optional[float], int]]:
        out: Dict[str, Tuple[Optional[float], int]] = {}
        for key, pairs in sorted(self.attr_pairs.items()):
            ya = [p[0] for p in pairs]
            yb = [p[1] for p in pairs]
            out[key] = (cohens_kappa(ya, yb), len(pairs))
        return out

    def overall_kappa(self) -> Tuple[Optional[float], int]:
        return weighted_kappa_mean(self.attr_pairs)

    @property
    def total_id_switches(self) -> int:
        return self.id_switch_a_to_b + self.id_switch_b_to_a


def _match_shapes_in_frame(
    shapes_a: List[Shape],
    shapes_b: List[Shape],
    iou_thresh: float = 0.5,
    poly_thresh_px: float = 15.0,
) -> List[Tuple[Shape, Shape, float]]:
    """Khop 1-1 tham lam (greedy) cac shape cung lop trong cung 1 frame.

    Tra ve danh sach (shape_a, shape_b, metric) voi:
    - box/polygon: metric la IoU (cao hon la tot hon)
    - polyline: metric la do lech px (thap hon la tot hon)
    """
    candidates: List[Tuple[float, int, int, float]] = []  # (sort_key, idx_a, idx_b, metric)
    for i, sa in enumerate(shapes_a):
        for j, sb in enumerate(shapes_b):
            if sa.shape_type == "box" and sb.shape_type == "box":
                iou = box_iou(sa.get_bbox(), sb.get_bbox())
                if iou >= iou_thresh:
                    candidates.append((-iou, i, j, iou))
            elif sa.shape_type == "polygon" and sb.shape_type == "polygon":
                iou = polygon_iou(sa.points, sb.points)
                if iou >= iou_thresh:
                    candidates.append((-iou, i, j, iou))
            elif sa.shape_type == "polyline" and sb.shape_type == "polyline":
                dist = polyline_deviation_px(sa.points, sb.points)
                if dist <= poly_thresh_px:
                    candidates.append((dist, i, j, dist))

    candidates.sort(key=lambda x: x[0])
    used_a = set()
    used_b = set()
    matches: List[Tuple[Shape, Shape, float]] = []
    for _, i, j, metric in candidates:
        if i in used_a or j in used_b:
            continue
        used_a.add(i)
        used_b.add(j)
        matches.append((shapes_a[i], shapes_b[j], metric))
    return matches


def compute_pairwise_iaa(
    video_a: CVATVideo,
    video_b: CVATVideo,
    name_a: str = "A",
    name_b: str = "B",
    iou_thresh: float = 0.5,
    poly_thresh_px: float = 15.0,
) -> PairwiseIAAResult:
    """Tinh toan bo chi so dong thuan giua 2 file XML cua 2 nguoi gan."""
    res = PairwiseIAAResult(name_a=name_a, name_b=name_b)
    res.flicker_a = len(count_flicker(video_a))
    res.flicker_b = len(count_flicker(video_b))

    frames_a = video_a.shapes_by_frame()
    frames_b = video_b.shapes_by_frame()
    all_frames = sorted(set(frames_a.keys()) | set(frames_b.keys()))

    last_match_a_to_b: Dict[int, int] = {}
    last_match_b_to_a: Dict[int, int] = {}

    for frame in all_frames:
        by_label_a: Dict[str, List[Shape]] = defaultdict(list)
        by_label_b: Dict[str, List[Shape]] = defaultdict(list)
        for s in frames_a.get(frame, []):
            by_label_a[s.label].append(s)
        for s in frames_b.get(frame, []):
            by_label_b[s.label].append(s)

        labels_in_frame = sorted(set(by_label_a.keys()) | set(by_label_b.keys()))
        for label in labels_in_frame:
            la = by_label_a[label]
            lb = by_label_b[label]
            matches = _match_shapes_in_frame(
                la, lb, iou_thresh=iou_thresh, poly_thresh_px=poly_thresh_px
            )
            tp = len(matches)
            res.tp_by_label[label] += tp
            res.na_by_label[label] += len(la)
            res.nb_by_label[label] += len(lb)

            frame_f1 = (2.0 * tp) / (len(la) + len(lb)) if (len(la) + len(lb)) > 0 else 1.0
            res.frame_label_scores.append((frame_f1, frame, label, tp, len(la), len(lb)))

            for sa, sb, metric in matches:
                if sa.shape_type == "polyline":
                    res.polyline_dists_by_label[label].append(metric)

                # Thuoc tinh chung tren cap shape da khop
                common_attrs = sorted(set(sa.attributes.keys()) & set(sb.attributes.keys()))
                for attr in common_attrs:
                    res.attr_pairs[f"{label}.{attr}"].append(
                        (sa.attributes[attr], sb.attributes[attr])
                    )

                # Kiem tra ID switch
                prev_b = last_match_a_to_b.get(sa.track_id)
                if prev_b is not None and prev_b != sb.track_id:
                    res.id_switch_a_to_b += 1
                last_match_a_to_b[sa.track_id] = sb.track_id

                prev_a = last_match_b_to_a.get(sb.track_id)
                if prev_a is not None and prev_a != sa.track_id:
                    res.id_switch_b_to_a += 1
                last_match_b_to_a[sb.track_id] = sa.track_id

    return res


# ---------------------------------------------------------------------------
# 3. Bao cao dep de dien thang vao docs/iaa_report.md
# ---------------------------------------------------------------------------

def _fmt_float(v: Optional[float], digits: int = 3) -> str:
    return f"{v:.{digits}f}" if v is not None else "N/A"


def print_pairwise_report(res: PairwiseIAAResult) -> None:
    print(f"=== Cap so sanh: {res.name_a} vs {res.name_b} ===")
    labels = sorted(set(res.na_by_label.keys()) | set(res.nb_by_label.keys()))
    print(f"  Overall F1           : {_fmt_float(res.overall_f1())}")
    for lb in labels:
        f1 = res.f1_for_label(lb)
        extra = ""
        if lb in POLYLINE_LABELS:
            px = res.mean_polyline_px(lb)
            if px is not None:
                status = "DAT <=5px" if px <= 5.0 else "VUOT >5px"
                extra = f" | do lech = {px:.2f} px ({status})"
        print(
            f"  - F1 {lb:14s}: {_fmt_float(f1)} "
            f"(TP={res.tp_by_label[lb]}, A={res.na_by_label[lb]}, B={res.nb_by_label[lb]}){extra}"
        )

    all_px = res.mean_polyline_px()
    if all_px is not None:
        print(f"  Do lech vach TB (px) : {all_px:.2f} px ({'DAT' if all_px <= 5.0 else 'CHUA DAT'} <= 5 px)")

    ov_k, ov_n = res.overall_kappa()
    print(f"  Kappa TB co trong so : {_fmt_float(ov_k)} (N={ov_n} cap thuoc tinh)")
    for attr_key, (k_val, n_cnt) in res.kappa_by_attr().items():
        print(f"  - kappa {attr_key:32s}: {_fmt_float(k_val)} (N={n_cnt})")

    print(
        f"  ID switch            : {res.total_id_switches} "
        f"(A->B={res.id_switch_a_to_b}, B->A={res.id_switch_b_to_a})"
    )
    print(
        f"  Flicker (QCV-22)     : {res.name_a}={res.flicker_a}, {res.name_b}={res.flicker_b}"
    )

    worst = sorted(res.frame_label_scores, key=lambda x: (x[0], -(x[4] + x[5])))[:3]
    if worst:
        print("  Top 3 (frame, lop) F1 thap nhat:")
        for f1, fr, lb, tp, na, nb in worst:
            print(f"    * frame {fr:02d} | {lb:14s} | F1={f1:.3f} (TP={tp}, A={na}, B={nb})")
    print()


def top_distinct(rows: List[tuple], n: int = 3) -> List[tuple]:
    """Lay n dong dau tien (da sap xep) khac nhau ve (clip, frame, label)."""
    seen = set()
    top: List[tuple] = []
    for row in rows:
        key = (row[1], row[3], row[4])
        if key not in seen:
            seen.add(key)
            top.append(row)
        if len(top) == n:
            break
    return top


def run_batch(
    export_dir: Path,
    clips: List[str],
    annotators: List[str],
    suffix: str,
    iou_thresh: float,
    poly_thresh_px: float,
) -> int:
    """Chay so sanh tat ca cap annotator (P1-P2, P1-P3, P2-P3) tren cac overlap clip."""
    all_results: List[Tuple[str, PairwiseIAAResult]] = []
    flicker_per_file: Dict[str, int] = {}

    for clip in clips:
        loaded: Dict[str, CVATVideo] = {}
        for ann in annotators:
            fname = f"{clip}_{ann}{suffix}.xml"
            fpath = export_dir / fname
            if fpath.exists():
                loaded[ann] = read_cvat_xml(fpath)
                flicker_per_file[fname] = len(count_flicker(loaded[ann]))
            else:
                print(f"[CANH BAO] Khong tim thay file: {fpath}")

        if len(loaded) < 2:
            print(f"[BO QUA] Clip {clip}: can it nhat 2 file annotator de tinh IAA.\n")
            continue

        print(f"================ CLIP {clip} (suffix='{suffix}') ================")
        for a, b in itertools.combinations(sorted(loaded.keys()), 2):
            res = compute_pairwise_iaa(
                loaded[a],
                loaded[b],
                name_a=f"{clip}_{a}",
                name_b=f"{clip}_{b}",
                iou_thresh=iou_thresh,
                poly_thresh_px=poly_thresh_px,
            )
            print_pairwise_report(res)
            all_results.append((clip, res))

    if not all_results:
        print("Khong co cap file nao hop le de tong hop.")
        return 1

    # Tong hop trung binh tren toan bo cac cap de dien thang vao docs/iaa_report.md
    print("================ TONG HOP TRUNG BINH (DIEN VAO iaa_report.md) ================")
    for lb in ALL_LABELS:
        vals = [r.f1_for_label(lb) for _, r in all_results]
        vals = [v for v in vals if v is not None]
        if vals:
            print(f"F1 — {lb:14s}: {sum(vals) / len(vals):.3f} (tu {len(vals)} cap)")

    all_poly_px = [r.mean_polyline_px() for _, r in all_results if r.mean_polyline_px() is not None]
    if all_poly_px:
        avg_px = sum(all_poly_px) / len(all_poly_px)
        print(f"Do lech duong vach : {avg_px:.2f} px ({'DAT' if avg_px <= 5.0 else 'CHUA DAT'} <= 5 px)")

    # Kappa theo thuoc tinh (gop tat ca cap)
    merged_attr_pairs: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for _, r in all_results:
        for k, pairs in r.attr_pairs.items():
            merged_attr_pairs[k].extend(pairs)
    for k, pairs in sorted(merged_attr_pairs.items()):
        ya = [p[0] for p in pairs]
        yb = [p[1] for p in pairs]
        kv = cohens_kappa(ya, yb)
        print(f"Cohen's kappa — {k:28s}: {_fmt_float(kv)} (N={len(pairs)})")
    all_k, all_n = weighted_kappa_mean(merged_attr_pairs)
    print(f"Cohen's kappa chung (TB co trong so): {_fmt_float(all_k)} (N={all_n})")

    total_ids = sum(r.total_id_switches for _, r in all_results)
    avg_ids = total_ids / len(all_results)
    print(f"ID switch          : tong={total_ids} | trung binh={avg_ids:.2f}/cap")

    total_fl = sum(flicker_per_file.values())
    print(f"Flicker (QCV-22)   : tong={total_fl} tren {len(flicker_per_file)} file ({flicker_per_file})")

    # Top 3 cho dong thuan thap nhat tren toan bo overlap clip
    worst_all: List[Tuple[float, str, str, int, str, int, int, int]] = []
    for clip, r in all_results:
        for f1, fr, lb, tp, na, nb in r.frame_label_scores:
            worst_all.append((f1, clip, f"{r.name_a} vs {r.name_b}", fr, lb, tp, na, nb))
    worst_all.sort(key=lambda x: (x[0], -(x[6] + x[7])))
    print("\nTop 3 cho dong thuan thap nhat:")
    for idx, (f1, clip, pair_name, fr, lb, tp, na, nb) in enumerate(top_distinct(worst_all), 1):
        print(f"  {idx}. {clip} frame {fr:02d} | {lb} | {pair_name} | F1={f1:.3f} (TP={tp}, A={na}, B={nb})")
    return 0


# ---------------------------------------------------------------------------
# 4. Self-test bang vi du tinh tay nho (yeu cau §4 phan-cong.md)
# ---------------------------------------------------------------------------

def _self_test() -> None:
    """Kiem chung moi cong thuc bang vi du nho co dap an tinh tay chinh xac."""
    # (1) Kiem tra Box IoU tinh tay:
    # Box1 = [0, 0, 100, 100] (area 10000), Box2 = [20, 0, 120, 100] (area 10000)
    # Giao = [20, 0, 100, 100] = 8000; Hop = 12000 => IoU = 8000 / 12000 = 2/3
    iou_b = box_iou((0, 0, 100, 100), (20, 0, 120, 100))
    assert abs(iou_b - (2.0 / 3.0)) < 1e-9, f"Box IoU sai: {iou_b}"

    # (2) Kiem tra Polygon IoU tinh tay (2 hinh vuong 100x100 lech 20px => IoU = 2/3)
    sq1 = [(0, 0), (100, 0), (100, 100), (0, 100)]
    sq2 = [(20, 0), (120, 0), (120, 100), (20, 100)]
    iou_p = polygon_iou(sq1, sq2)
    assert abs(iou_p - (2.0 / 3.0)) < 1e-3, f"Polygon IoU sai: {iou_p}"

    # (3) Kiem tra do lech polyline tinh tay:
    # 2 duong nam ngang dai 100 px, cach nhau dung 4 px => do lech = 4.0 px
    line1 = [(0, 100), (100, 100)]
    line2 = [(0, 104), (100, 104)]
    dev = polyline_deviation_px(line1, line2)
    assert abs(dev - 4.0) < 1e-6, f"Polyline deviation sai: {dev}"

    # (4) Kiem tra Cohen's kappa tinh tay:
    # A = [red, red, green, green], B = [red, green, green, green]
    # p_o = 3/4 = 0.75
    # P_A(red)=0.5, P_A(green)=0.5; P_B(red)=0.25, P_B(green)=0.75
    # p_e = 0.5*0.25 + 0.5*0.75 = 0.5
    # kappa = (0.75 - 0.5) / (1 - 0.5) = 0.5
    k = cohens_kappa(["red", "red", "green", "green"], ["red", "green", "green", "green"])
    assert k is not None and abs(k - 0.5) < 1e-9, f"Kappa sai: {k}"

    # (5) Kiem tra toan bo pipeline XML (F1, polyline px, kappa, ID switch, flicker)
    xml_a = """<?xml version="1.0" encoding="utf-8"?>
    <annotations>
      <track id="0" label="traffic_light">
        <box frame="0" outside="0" xtl="0" ytl="0" xbr="100" ybr="100">
          <attribute name="color">red</attribute>
        </box>
        <box frame="1" outside="0" xtl="0" ytl="0" xbr="100" ybr="100">
          <attribute name="color">green</attribute>
        </box>
        <box frame="2" outside="0" xtl="0" ytl="0" xbr="100" ybr="100">
          <attribute name="color">red</attribute>
        </box>
        <box frame="3" outside="1" xtl="0" ytl="0" xbr="100" ybr="100">
          <attribute name="color">red</attribute>
        </box>
      </track>
      <track id="1" label="lane">
        <polyline frame="0" outside="0" points="0,100;100,100">
          <attribute name="line_type">solid</attribute>
        </polyline>
      </track>
    </annotations>
    """
    xml_b = """<?xml version="1.0" encoding="utf-8"?>
    <annotations>
      <track id="10" label="traffic_light">
        <box frame="0" outside="0" xtl="20" ytl="0" xbr="120" ybr="100">
          <attribute name="color">red</attribute>
        </box>
      </track>
      <track id="11" label="traffic_light">
        <box frame="1" outside="0" xtl="20" ytl="0" xbr="120" ybr="100">
          <attribute name="color">green</attribute>
        </box>
        <box frame="2" outside="0" xtl="20" ytl="0" xbr="120" ybr="100">
          <attribute name="color">green</attribute>
        </box>
      </track>
      <track id="20" label="lane">
        <polyline frame="0" outside="0" points="0,104;100,104">
          <attribute name="line_type">solid</attribute>
        </polyline>
      </track>
    </annotations>
    """
    va = parse_cvat_xml_str(xml_a, "test_A")
    vb = parse_cvat_xml_str(xml_b, "test_B")
    res = compute_pairwise_iaa(va, vb, name_a="test_A", name_b="test_B")

    # traffic_light: 3 frame deu khop (IoU=2/3 >= 0.5) => F1 = 1.0
    assert abs((res.f1_for_label("traffic_light") or 0.0) - 1.0) < 1e-9
    # lane: 1 frame khop, do lech = 4.0 px <= 5 px
    assert abs((res.mean_polyline_px("lane") or 0.0) - 4.0) < 1e-6
    # ID switch: track 0 (A) khop track 10 (B) o frame 0, chuyen sang track 11 (B) o frame 1 => 1 ID switch
    assert res.id_switch_a_to_b == 1 and res.id_switch_b_to_a == 0
    # Flicker: A co red -> green -> red (1 spike); B khong co flicker (0)
    assert res.flicker_a == 1 and res.flicker_b == 0

    # (6) Flicker khong tinh khi cac frame bi ngat quang
    gap = parse_cvat_xml_str(
        '<annotations><track id="0" label="traffic_light">'
        + "".join(
            f'<box frame="{f}" outside="0" xtl="0" ytl="0" xbr="9" ybr="9">'
            f'<attribute name="color">{c}</attribute></box>'
            for f, c in [(0, "red"), (1, "green"), (50, "red")]
        )
        + "</track></annotations>",
        "test_gap",
    )
    assert count_flicker(gap) == []

    # (7) Hai thuoc tinh deu co kappa = 0 thi kappa chung cung phai = 0
    pairs = [("r", "r"), ("r", "g"), ("g", "r"), ("g", "g")]
    wk, wn = weighted_kappa_mean({"x.c": pairs, "x.d": pairs})
    assert wk is not None and abs(wk) < 1e-9 and wn == 8

    # (8) Top 3 khong lap lai cung (clip, frame, label) giua cac cap
    rows = [
        (0.0, "c01", pair, fr, "lane", 0, 1, 1)
        for pair, fr in [("P1-P2", 5), ("P1-P3", 5), ("P2-P3", 5), ("P1-P2", 6), ("P1-P2", 7)]
    ]
    assert [(r[2], r[3]) for r in top_distinct(rows)] == [("P1-P2", 5), ("P1-P2", 6), ("P1-P2", 7)]

    print("iaa.py self-test: PASS (toan bo cong thuc khop dap an tinh tay)")
    print_pairwise_report(res)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Tinh do dong thuan (IAA) giua cac file XML CVAT for video 1.1."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="2 file XML de so sanh truc tiep (bo qua neu dung --dir hoac --self-test).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Chay kiem thu cong thuc tren vi du tinh tay nho.",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        help="Thu muc cvat_export de chay hang loat cho cac overlap clip.",
    )
    parser.add_argument(
        "--clips",
        nargs="+",
        default=["c01", "c02"],
        help="Danh sach overlap clip (mac dinh: c01 c02).",
    )
    parser.add_argument(
        "--annotators",
        nargs="+",
        default=["P1", "P2", "P3"],
        help="Danh sach nguoi gan (mac dinh: P1 P2 P3).",
    )
    parser.add_argument(
        "--suffix",
        default="",
        help="Hau to file XML: dung '_v0' cho Round 1, de rong '' cho Round 2.",
    )
    parser.add_argument(
        "--iou-thresh",
        type=float,
        default=0.5,
        help="Nguong IoU cho box/polygon (mac dinh: 0.5).",
    )
    parser.add_argument(
        "--poly-thresh",
        type=float,
        default=15.0,
        help="Nguong khop polyline theo pixel (mac dinh: 15.0 px).",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        _self_test()
        return 0

    if args.dir:
        return run_batch(
            export_dir=args.dir,
            clips=args.clips,
            annotators=args.annotators,
            suffix=args.suffix,
            iou_thresh=args.iou_thresh,
            poly_thresh_px=args.poly_thresh,
        )

    if len(args.files) == 2:
        p1, p2 = Path(args.files[0]), Path(args.files[1])
        va = read_cvat_xml(p1)
        vb = read_cvat_xml(p2)
        res = compute_pairwise_iaa(
            va,
            vb,
            name_a=p1.stem,
            name_b=p2.stem,
            iou_thresh=args.iou_thresh,
            poly_thresh_px=args.poly_thresh,
        )
        print_pairwise_report(res)
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
