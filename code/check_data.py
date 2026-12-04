"""Kiem quy cach du lieu Task 0 / Task 6: QCD-25 va QCD-27.

Nguoi phu trach: P1 Pham Huynh (MSSV 2A202603135).

QCD-25 (nguon + giay phep, thieu la Hold) - doc sources.csv:
  - Du 12 cot, dung 10 clip c01..c10, khong trung clip_id.
  - 4 cot bat buoc khong trong: source_type, url_or_owner,
    licence_or_consent, start_time.
  - source_type / licence_or_consent nam trong danh sach hop le va khop nhau
    (tu_quay <-> nhom tu quay, dashcam_nguoi_than <-> chu xe dong y,
    creative_commons <-> CC BY 4.0).
  - start_time dang hh:mm:ss.
  - Dung 2 clip overlap=yes.
  - Quota canh: moi tu khoa den / vach_ro / hem / bien co >= 2 clip.
    Tu khoa nam o dau cot scene, truoc dau '|', cach nhau bang ';'.

QCD-27 (quy cach frame) - doc frames/cNN/:
  - Dung 20 frame ten cNN_001.jpg .. cNN_020.jpg, khong thieu so nao.
  - Moi frame rong dung 1280 px (doc kich thuoc tu header JPEG).
  - Khong co frame trung: so ma bam SHA-256 cua noi dung file, tren ca 200 frame.
    Chi bat duoc frame giong het tung byte, khong bat frame gan giong.
  - Co contact_sheet_cNN.jpg. File la khac (ngoai .gitkeep) bi bao loi.

Chi dung thu vien chuan Python.

Dung:
  python code/check_data.py              # kiem repo hien tai
  python code/check_data.py --repo DUONG_DAN
  python code/check_data.py --self-test  # kiem cong thuc tren vi du nho
Ma thoat: 0 = dat, 1 = co loi.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

COLUMNS = [
    "clip_id", "video_file", "source_type", "url_or_owner", "licence_or_consent",
    "recorded_date", "location", "start_time", "scene", "conditions", "overlap", "note",
]
REQUIRED = ["source_type", "url_or_owner", "licence_or_consent", "start_time"]
# source_type -> licence_or_consent tuong ung (phan-cong.md muc 3)
LICENCE_OF = {
    "tu_quay": "nhóm tự quay",
    "dashcam_nguoi_than": "chủ xe đồng ý dùng nội bộ",
    "creative_commons": "CC BY 4.0",
}
QUOTA_KEYS = ["den", "vach_ro", "hem", "bien"]
QUOTA_MIN = 2
N_CLIPS = 10
N_FRAMES = 20
FRAME_WIDTH = 1280
TIME_RE = re.compile(r"^\d{2}:[0-5]\d:[0-5]\d$")


# ---------------------------------------------------------------------------
# Tien ich
# ---------------------------------------------------------------------------

def jpeg_size(data: bytes) -> Optional[Tuple[int, int]]:
    """Tra ve (rong, cao) cua anh JPEG, hoac None neu khong doc duoc.

    JPEG la chuoi segment: 0xFF + ma marker + 2 byte do dai + du lieu.
    Kich thuoc nam trong segment SOF (marker 0xC0..0xCF tru C4, C8, CC):
    [do dai 2B][precision 1B][cao 2B][rong 2B].
    """
    if data[:2] != b"\xff\xd8":  # SOI - moi file JPEG deu bat dau bang FFD8
        return None
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker == 0xFF:  # byte dem, bo qua
            i += 1
            continue
        seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        i += 2 + seg_len
    return None


def scene_keys(scene: str) -> List[str]:
    """'den;vach_ro | mo ta' -> ['den', 'vach_ro']."""
    head = scene.split("|", 1)[0]
    return [k.strip() for k in head.split(";") if k.strip()]


# ---------------------------------------------------------------------------
# QCD-25: sources.csv
# ---------------------------------------------------------------------------

def check_sources(header: List[str], rows: List[Dict[str, str]]) -> Tuple[List[str], Dict]:
    """Tra ve (danh sach loi, thong ke)."""
    err: List[str] = []
    if header != COLUMNS:
        err.append(f"QCD-25 header phai dung 12 cot {COLUMNS}, dang la {header}")

    ids = [r.get("clip_id", "") for r in rows]
    expect = [f"c{i:02d}" for i in range(1, N_CLIPS + 1)]
    if sorted(ids) != expect:
        err.append(f"QCD-25 clip_id phai la c01..c10 moi cai 1 lan, dang la {ids}")

    quota: Counter = Counter()
    overlap = []
    for r in rows:
        cid = r.get("clip_id", "?")
        for col in REQUIRED:
            if not (r.get(col) or "").strip():
                err.append(f"QCD-25 {cid}: cot bat buoc '{col}' dang trong")
        st, lic = (r.get("source_type") or "").strip(), (r.get("licence_or_consent") or "").strip()
        if st and st not in LICENCE_OF:
            err.append(f"QCD-25 {cid}: source_type '{st}' khong hop le {list(LICENCE_OF)}")
        if lic and lic not in LICENCE_OF.values():
            err.append(f"QCD-25 {cid}: licence_or_consent '{lic}' khong hop le {list(LICENCE_OF.values())}")
        if st in LICENCE_OF and lic in LICENCE_OF.values() and LICENCE_OF[st] != lic:
            err.append(f"QCD-25 {cid}: source_type '{st}' phai di voi licence '{LICENCE_OF[st]}', dang la '{lic}'")
        t = (r.get("start_time") or "").strip()
        if t and not TIME_RE.match(t):
            err.append(f"QCD-25 {cid}: start_time '{t}' khong dung dang hh:mm:ss")
        vf = (r.get("video_file") or "").strip()
        if re.fullmatch(r"c\d{2}", cid) and vf != f"v{cid[1:]}.mp4":
            err.append(f"QCD-25 {cid}: video_file phai la v{cid[1:]}.mp4, dang la '{vf}'")
        if (r.get("overlap") or "").strip() == "yes":
            overlap.append(cid)
        for k in set(scene_keys(r.get("scene") or "")):
            if k in QUOTA_KEYS:
                quota[k] += 1

    if len(overlap) != 2:
        err.append(f"QCD-25 can dung 2 clip overlap=yes, dang co {len(overlap)}: {overlap}")
    for k in QUOTA_KEYS:
        if quota[k] < QUOTA_MIN:
            err.append(f"QCD-25 quota '{k}' can >= {QUOTA_MIN} clip, dang co {quota[k]}")
    return err, {"quota": {k: quota[k] for k in QUOTA_KEYS}, "overlap": overlap}


# ---------------------------------------------------------------------------
# QCD-27: frames/
# ---------------------------------------------------------------------------

def check_frames(frames_dir: Path, clips: List[str]) -> Tuple[List[str], Dict]:
    err: List[str] = []
    seen: Dict[str, str] = {}  # sha256 -> ten file dau tien co ma bam do
    n_ok = n_dup = 0
    widths: Counter = Counter()
    for cid in clips:
        d = frames_dir / cid
        if not d.is_dir():
            err.append(f"QCD-27 {cid}: thieu thu muc {d}")
            continue
        pat = re.compile(rf"^{cid}_(\d{{3}})\.jpg$")
        sheet = f"contact_sheet_{cid}.jpg"
        idx = []
        for f in sorted(d.iterdir()):
            m = pat.match(f.name)
            if not m:
                if f.name not in (sheet, ".gitkeep"):
                    err.append(f"QCD-27 {cid}: file la sai quy uoc ten '{f.name}'")
                continue
            idx.append(int(m.group(1)))
            data = f.read_bytes()
            size = jpeg_size(data)
            if size is None:
                err.append(f"QCD-27 {cid}: {f.name} khong doc duoc header JPEG")
            else:
                widths[size[0]] += 1
                if size[0] != FRAME_WIDTH:
                    err.append(f"QCD-27 {cid}: {f.name} rong {size[0]} px, can {FRAME_WIDTH}")
            h = hashlib.sha256(data).hexdigest()
            if h in seen:
                n_dup += 1
                err.append(f"QCD-27 {cid}: {f.name} trung noi dung voi {seen[h]}")
            else:
                seen[h] = f.name
            n_ok += 1
        if sorted(idx) != list(range(1, N_FRAMES + 1)):
            missing = sorted(set(range(1, N_FRAMES + 1)) - set(idx))
            extra = sorted(set(idx) - set(range(1, N_FRAMES + 1)))
            err.append(f"QCD-27 {cid}: can {N_FRAMES} frame 001..{N_FRAMES:03d}, "
                       f"dang co {len(idx)} (thieu {missing}, thua {extra})")
        if not (d / sheet).exists():
            err.append(f"QCD-27 {cid}: thieu {sheet}")
    return err, {"frames": n_ok, "duplicates": n_dup, "widths": dict(widths)}


# ---------------------------------------------------------------------------
# Chay
# ---------------------------------------------------------------------------

def run(repo: Path) -> int:
    with open(repo / "sources.csv", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        header = list(reader.fieldnames or [])
    e25, s25 = check_sources(header, rows)
    clips = sorted(r["clip_id"] for r in rows if re.fullmatch(r"c\d{2}", r.get("clip_id", "")))
    e27, s27 = check_frames(repo / "frames", clips)

    print(f"QCD-25 sources.csv: {len(rows)} clip, overlap = {s25['overlap']}, quota = {s25['quota']}")
    print(f"QCD-27 frames/: {s27['frames']} frame (can {N_CLIPS * N_FRAMES}), "
          f"do rong = {s27['widths']}, trung = {s27['duplicates']}")
    for e in e25 + e27:
        print("  [LOI]", e)
    total = len(e25) + len(e27)
    print(f"Ket qua: {'DAT' if total == 0 else 'KHONG DAT'} - QCD-25 {len(e25)} loi, QCD-27 {len(e27)} loi")
    return 0 if total == 0 else 1


def _fake_jpeg(w: int, h: int, payload: bytes = b"") -> bytes:
    """JPEG toi gian: SOI + APP0 (bo qua) + SOF0 chua kich thuoc + EOI."""
    app0 = b"\xff\xe0" + struct.pack(">H", 4) + b"\x00\x00"
    sof0 = b"\xff\xc0" + struct.pack(">HBHHB", 8, 8, h, w, 0)
    return b"\xff\xd8" + app0 + sof0 + payload + b"\xff\xd9"


def _self_test() -> None:
    import tempfile

    # 1. Doc kich thuoc JPEG: tinh tay header -> rong 1280, cao 720
    assert jpeg_size(_fake_jpeg(1280, 720)) == (1280, 720)
    assert jpeg_size(b"not a jpeg") is None

    # 2. Tach tu khoa scene
    assert scene_keys("den;vach_ro | giao_lo_co_den") == ["den", "vach_ro"]
    assert scene_keys("hem") == ["hem"]

    # 3. sources.csv: 10 clip hop le, sau do lam hong 3 cho -> dung 3 loi
    def row(i: int, scene: str) -> Dict[str, str]:
        r = {c: "" for c in COLUMNS}
        r.update(clip_id=f"c{i:02d}", video_file=f"v{i:02d}.mp4", source_type="creative_commons",
                 url_or_owner="https://x", licence_or_consent="CC BY 4.0",
                 start_time="00:01:00", scene=scene, overlap="yes" if i <= 2 else "")
        return r
    scenes = ["den", "den", "hem", "hem", "vach_ro;bien", "vach_ro", "bien", "", "", ""]
    rows = [row(i, s) for i, s in enumerate(scenes, 1)]
    err, stats = check_sources(COLUMNS, rows)
    assert err == [], err
    assert stats["quota"] == {"den": 2, "vach_ro": 2, "hem": 2, "bien": 2}
    rows[3]["licence_or_consent"] = "CC BY"   # loi 1: gia tri khong hop le
    rows[3]["scene"] = ""                     # loi 2: quota hem con 1
    rows[4]["start_time"] = "1:00"            # loi 3: sai dang thoi gian
    err, _ = check_sources(COLUMNS, rows)
    assert len(err) == 3, err

    # 4. frames/: 1 clip, 20 frame; frame 005 rong 1920, frame 020 trung frame 001, thieu sheet
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "c01"
        d.mkdir()
        for k in range(1, 21):
            data = _fake_jpeg(1920 if k == 5 else 1280, 720, payload=bytes([1 if k == 20 else k]))
            (d / f"c01_{k:03d}.jpg").write_bytes(data)
        err, stats = check_frames(Path(tmp), ["c01"])
        assert stats["frames"] == 20 and stats["duplicates"] == 1, stats
        assert len(err) == 3, err  # rong sai + trung + thieu contact sheet
    print("self-test: DAT (jpeg_size, scene_keys, QCD-25 3 loi, QCD-27 3 loi)")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Kiem quy cach du lieu QCD-25 / QCD-27.")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent,
                    help="Thu muc goc repo (mac dinh: thu muc cha cua code/).")
    ap.add_argument("--self-test", action="store_true", help="Kiem cong thuc tren vi du nho.")
    a = ap.parse_args(argv)
    if a.self_test:
        _self_test()
        return 0
    return run(a.repo)


if __name__ == "__main__":
    sys.exit(main())
