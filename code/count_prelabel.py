#!/usr/bin/env python3
"""
count_prelabel.py - So sánh pre-label (model) với bản đã sửa tay trên clip chạy thử,
đếm: giữ / sửa / xoá / bỏ sót / ID switch, rồi ghi docs/prelabel_report.md.

Cách chạy (ví dụ):
  python code/count_prelabel.py --clip cXX \
      --pre cvat_export/cXX_prelabel.xml \
      --final cvat_export/cXX_prelabel_fixed.xml \
      --out docs/prelabel_report.md --edge-csv qc/edge_cases.csv

Quy ước:
  - Input là CVAT for video 1.1 (thẻ <track> + <box>). Box có outside="1" bị bỏ qua.
  - "pre"   = file export NGAY SAU KHI model pre-label (chưa sửa).
  - "final" = file export SAU KHI người sửa tay xong.
  - Track pre được ghép với track final có >= --match-ratio số frame trùng box (IoU >= --iou).
      + không ghép được            -> XOÁ
      + ghép được nhưng đổi nhãn / IoU TB < --keep-iou / phủ < --keep-cover -> SỬA
      + còn lại                    -> GIỮ
  - Track final không được pre-label phủ (< --match-ratio) -> BỎ SÓT (ghi vào edge_cases.csv).
  - ID switch: với mỗi track final, đếm số lần track pre "đỡ" nó đổi ID giữa các frame liên tiếp.
"""
import argparse
import csv
import os
import xml.etree.ElementTree as ET
from collections import Counter


# ---------- đọc dữ liệu ----------
def load_tracks(path):
    """Trả về {track_id: {"label": str, "boxes": {frame: (x1,y1,x2,y2)}}}"""
    root = ET.parse(path).getroot()
    tracks = {}
    for t in root.iter("track"):
        boxes = {}
        for b in t.iter("box"):
            if b.get("outside") == "1":
                continue
            boxes[int(b.get("frame"))] = tuple(
                float(b.get(k)) for k in ("xtl", "ytl", "xbr", "ybr")
            )
        if boxes:
            tracks[int(t.get("id"))] = {"label": t.get("label"), "boxes": boxes}
    return tracks


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def pair_stats(pt, ft, thr):
    """Thống kê giữa 1 track pre và 1 track final trên các frame chung."""
    common = set(pt["boxes"]) & set(ft["boxes"])
    ious = [iou(pt["boxes"][f], ft["boxes"][f]) for f in common]
    good = [v for v in ious if v >= thr]
    return {
        "n_good": len(good),
        "mean_iou": sum(good) / len(good) if good else 0.0,
    }


# ---------- phân loại ----------
def classify(pre, fin, a):
    result = {}  # pre_id -> (verdict, matched_final_id)
    for pid, pt in pre.items():
        best, best_n = None, 0
        for fid, ft in fin.items():
            s = pair_stats(pt, ft, a.iou)
            if s["n_good"] > best_n:
                best, best_n, best_s = fid, s["n_good"], s
        ratio = best_n / len(pt["boxes"]) if best is not None else 0.0
        if best is None or ratio < a.match_ratio:
            result[pid] = ("xoá", None)
            continue
        changed = (
            pt["label"] != fin[best]["label"]
            or best_s["mean_iou"] < a.keep_iou
            or ratio < a.keep_cover
        )
        result[pid] = ("sửa" if changed else "giữ", best)
    return result


def find_missed(pre, fin, a):
    """Track final mà pre-label gần như không phủ."""
    missed = []
    for fid, ft in fin.items():
        covered = 0
        for f, fb in ft["boxes"].items():
            if any(f in pt["boxes"] and iou(pt["boxes"][f], fb) >= a.iou for pt in pre.values()):
                covered += 1
        if covered / len(ft["boxes"]) < a.match_ratio:
            fr = sorted(ft["boxes"])
            missed.append((fid, ft["label"], fr[0], fr[-1]))
    return missed


def count_id_switch(pre, fin, a):
    total = 0
    for ft in fin.values():
        seq = []
        for f in sorted(ft["boxes"]):
            cands = [
                (iou(pt["boxes"][f], ft["boxes"][f]), pid)
                for pid, pt in pre.items()
                if f in pt["boxes"]
            ]
            cands = [c for c in cands if c[0] >= a.iou]
            if cands:
                seq.append(max(cands)[1])
        total += sum(1 for x, y in zip(seq, seq[1:]) if x != y)
    return total


# ---------- ghi kết quả ----------
def append_edge_cases(path, clip, missed):
    if not missed:
        return
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["clip", "final_track_id", "label", "start_frame", "end_frame", "note"])
        for fid, lab, s, e in missed:
            w.writerow([clip, fid, lab, s, e, "model bỏ sót (prelabel)"])


def write_report(a, pre, fin, verdicts, missed, n_switch):
    n = len(pre) or 1
    cnt = Counter(v for v, _ in verdicts.values())
    labels = sorted({t["label"] for t in pre.values()} | {t["label"] for t in fin.values()})
    n_frames = len({f for t in pre.values() for f in t["boxes"]} | {f for t in fin.values() for f in t["boxes"]})

    L = []
    L.append("# Báo cáo pre-label\n")
    L.append(f"Clip chạy thử: `{a.clip}` ({n_frames} frame)\n")
    L.append("| Lớp | Model dùng | Chạy được? |\n|---|---|---|")
    for lab in labels:
        L.append(f"| {lab} | … (điền tay) | … (có/không) |")
    L.append("\n## 10 track đầu\n| Track | Lớp | giữ / sửa / xoá |\n|---|---|---|")
    for pid in sorted(pre)[:10]:
        L.append(f"| {pid} | {pre[pid]['label']} | {verdicts[pid][0]} |")
    L.append("")
    L.append(
        f"- Tỉ lệ (trên {len(pre)} track pre-label): giữ {100*cnt['giữ']/n:.0f}% · "
        f"sửa {100*cnt['sửa']/n:.0f}% · xoá {100*cnt['xoá']/n:.0f}%"
    )
    L.append(f"- Bỏ sót (model không nhận ra): {len(missed)} track → đã thêm vào `{a.edge_csv}`")
    L.append(f"- ID switch trước khi sửa: {n_switch}\n")
    L.append("## 3 chỗ model bỏ sót trên cảnh Việt Nam")
    if missed:
        L.append("<!-- Gợi ý từ dữ liệu (track final mà model không phủ) - hãy xem lại video rồi mô tả bằng lời: -->")
        for fid, lab, s, e in missed[:6]:
            L.append(f"<!-- track final {fid}: {lab}, frame {s}-{e} -->")
    L.append("1. TODO: …\n2. TODO: …\n3. TODO: …\n")
    L.append("## Pre-label chốt cho Round 1 + lý do (2 dòng)")
    L.append("TODO: …\nTODO: …\n")

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--clip", required=True)
    p.add_argument("--pre", required=True, help="XML pre-label gốc")
    p.add_argument("--final", required=True, help="XML đã sửa tay")
    p.add_argument("--out", default="docs/prelabel_report.md")
    p.add_argument("--edge-csv", default="qc/edge_cases.csv")
    p.add_argument("--iou", type=float, default=0.5, help="ngưỡng IoU coi là trùng box")
    p.add_argument("--match-ratio", type=float, default=0.5, help="tỉ lệ frame trùng để ghép track")
    p.add_argument("--keep-iou", type=float, default=0.85, help="IoU TB tối thiểu để tính là giữ")
    p.add_argument("--keep-cover", type=float, default=0.9, help="tỉ lệ frame trùng tối thiểu để giữ")
    a = p.parse_args()

    pre, fin = load_tracks(a.pre), load_tracks(a.final)
    verdicts = classify(pre, fin, a)
    missed = find_missed(pre, fin, a)
    n_switch = count_id_switch(pre, fin, a)

    append_edge_cases(a.edge_csv, a.clip, missed)
    write_report(a, pre, fin, verdicts, missed, n_switch)

    cnt = Counter(v for v, _ in verdicts.values())
    print(f"Track pre: {len(pre)} | final: {len(fin)}")
    print(f"giữ={cnt['giữ']} sửa={cnt['sửa']} xoá={cnt['xoá']} | bỏ sót={len(missed)} | ID switch={n_switch}")
    print(f"Đã ghi {a.out}")


if __name__ == "__main__":
    main()
