"""Cat 20 frame + contact sheet cho moi clip tu raw/vNN.mp4 (Task 0).

Nguoi phu trach: P1 Pham Huynh (MSSV 2A202603135).

Moi clip:
  1. ffmpeg -ss OFFSET -i raw/vNN.mp4 -vf "fps=5,scale=1280:-2" -frames:v 20 -q:v 2
           frames/cNN/cNN_%03d.jpg
     5 frame/giay x 20 frame = doan 4 giay; rong 1280 px, cao tu tinh giu ti le.
  2. ffmpeg -i frames/cNN/cNN_%03d.jpg -vf tile=5x4 frames/cNN/contact_sheet_cNN.jpg
     Ghep 20 frame thanh luoi 5 cot x 4 hang de xem nhanh ca clip.

Contact sheet chung (--overview): contact_sheet.jpg o goc repo, 10 hang = c01..c10
(thu tu trong sources.csv), moi hang 5 frame 001/005/010/015/020, moi o 320x180.
Doc tu frames/ da cat, khong can raw/.

OFFSET = giay bat dau cat TRONG FILE raw (khong phai trong video goc):
  start_time trong sources.csv la moc trong video goc (YouTube). Mot so file raw
  da duoc cat san thanh doan ngan, nen OFFSET lay theo thu tu uu tien tu cot note:
    a) "cat tu giay N cua raw"            -> OFFSET = N
    b) "raw/vNN.mp4 la doan MM:SS-MM:SS"  -> OFFSET = start_time - dau doan
    c) khong ghi gi                       -> OFFSET = start_time (raw la video goc)
  Vi du c01: start_time 00:04:26, raw la doan 04:05-04:35 -> OFFSET = 266 - 245 = 21.

Clip thieu nguon / giay phep (QCD-25) thi khong cat.
Chi dung thu vien chuan Python; can ffmpeg trong PATH (hoac --ffmpeg).

Dung:
  python code/make_frames.py --dry-run          # chi in lenh, khong chay
  python code/make_frames.py --clips c01 c02    # cat lai 2 clip
  python code/make_frames.py --self-test
  python code/make_frames.py --overview         # ghep contact_sheet.jpg chung
Sau khi cat, chay python code/check_data.py de kiem QCD-27.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

FPS = 5
N_FRAMES = 20
WIDTH = 1280
REQUIRED = ["source_type", "url_or_owner", "licence_or_consent", "start_time"]

CUT_FROM_RE = re.compile(r"cat tu giay\s+(\d+(?:\.\d+)?)\s+cua raw")
SEGMENT_RE = re.compile(r"la doan\s+(\d{1,2}:\d{2}(?::\d{2})?)\s*-\s*\d{1,2}:\d{2}(?::\d{2})?")


def to_seconds(t: str) -> float:
    """'00:04:26' -> 266, '04:05' -> 245."""
    sec = 0.0
    for part in t.strip().split(":"):
        sec = sec * 60 + float(part)
    return sec


def raw_offset(start_time: str, note: str) -> Tuple[float, str]:
    """Tra ve (giay bat dau cat trong file raw, quy tac da dung)."""
    m = CUT_FROM_RE.search(note)
    if m:
        return float(m.group(1)), "a: note ghi 'cat tu giay N'"
    m = SEGMENT_RE.search(note)
    if m:
        off = to_seconds(start_time) - to_seconds(m.group(1))
        if off < 0:
            raise ValueError(f"start_time {start_time} nam truoc dau doan raw {m.group(1)}")
        return off, f"b: start_time - dau doan {m.group(1)}"
    return to_seconds(start_time), "c: dung start_time"


def build_commands(ffmpeg: str, repo: Path, clip: str, video: str, offset: float) -> List[List[str]]:
    out_dir = repo / "frames" / clip
    pattern = str(out_dir / f"{clip}_%03d.jpg")
    cut = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-ss", f"{offset:g}", "-i", str(repo / "raw" / video),
           "-vf", f"fps={FPS},scale={WIDTH}:-2", "-frames:v", str(N_FRAMES), "-q:v", "2",
           pattern]
    sheet = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
             "-i", pattern, "-vf", "tile=5x4", "-frames:v", "1", "-q:v", "2",
             str(out_dir / f"contact_sheet_{clip}.jpg")]
    return [cut, sheet]


OVERVIEW_PICKS = [1, 5, 10, 15, 20]
CELL_W, CELL_H = 320, 180


def build_overview_command(ffmpeg: str, frames: List[Path], out: Path) -> List[str]:
    """Moi frame 1 input, scale+pad ve CELL_WxCELL_H roi xstack thanh luoi 5 cot."""
    cols = len(OVERVIEW_PICKS)
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    for f in frames:
        cmd += ["-i", str(f)]
    cell = (f"scale={CELL_W}:{CELL_H}:force_original_aspect_ratio=decrease,"
            f"pad={CELL_W}:{CELL_H}:(ow-iw)/2:(oh-ih)/2,setsar=1")
    parts = [f"[{i}:v]{cell}[v{i}]" for i in range(len(frames))]
    layout = "|".join(f"{(i % cols) * CELL_W}_{(i // cols) * CELL_H}" for i in range(len(frames)))
    parts.append("".join(f"[v{i}]" for i in range(len(frames)))
                 + f"xstack=inputs={len(frames)}:layout={layout}[out]")
    return cmd + ["-filter_complex", ";".join(parts), "-map", "[out]",
                  "-frames:v", "1", "-q:v", "2", str(out)]


def overview(repo: Path, ffmpeg: str, dry_run: bool) -> int:
    with open(repo / "sources.csv", newline="", encoding="utf-8") as fh:
        clips = [r["clip_id"] for r in csv.DictReader(fh)]
    frames = [repo / "frames" / c / f"{c}_{i:03d}.jpg" for c in clips for i in OVERVIEW_PICKS]
    missing = [f for f in frames if not f.exists()]
    if missing:
        print(f"[LOI] thieu {len(missing)} frame, vd {missing[0]} - chay cat frame truoc")
        return 1
    cmd = build_overview_command(ffmpeg, frames, repo / "contact_sheet.jpg")
    if dry_run:
        print(subprocess.list2cmdline(cmd))
        return 0
    if shutil.which(ffmpeg) is None:
        print(f"[LOI] Khong tim thay ffmpeg ('{ffmpeg}').")
        return 1
    rc = subprocess.run(cmd).returncode
    print(f"contact_sheet.jpg: {len(clips)} hang ({', '.join(clips)}) x {len(OVERVIEW_PICKS)} frame"
          if rc == 0 else "[LOI] ffmpeg that bai")
    return rc


def run(repo: Path, clips: Optional[List[str]], ffmpeg: str, dry_run: bool) -> int:
    with open(repo / "sources.csv", newline="", encoding="utf-8") as fh:
        rows: List[Dict[str, str]] = list(csv.DictReader(fh))
    if clips:
        rows = [r for r in rows if r["clip_id"] in clips]

    if not dry_run and shutil.which(ffmpeg) is None:
        print(f"[LOI] Khong tim thay ffmpeg ('{ffmpeg}'). Cai: winget install ffmpeg, hoac dung --ffmpeg DUONG_DAN")
        return 1

    n_fail = 0
    for r in rows:
        clip, video = r["clip_id"], r["video_file"]
        missing = [c for c in REQUIRED if not (r.get(c) or "").strip()]
        if missing:
            print(f"[BO QUA] {clip}: thieu {missing} (QCD-25) - khong cat")
            n_fail += 1
            continue
        offset, rule = raw_offset(r["start_time"], r.get("note") or "")
        print(f"{clip}: raw/{video} tu giay {offset:g} ({rule}), {N_FRAMES} frame @ {FPS} fps")
        cmds = build_commands(ffmpeg, repo, clip, video, offset)
        if dry_run:
            for c in cmds:
                print("   ", subprocess.list2cmdline(c))
            continue
        if not (repo / "raw" / video).exists():
            print(f"  [LOI] thieu raw/{video} (video de tren Drive, tai ve truoc)")
            n_fail += 1
            continue
        out_dir = repo / "frames" / clip
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.glob(f"{clip}_*.jpg"):  # xoa frame cu de khong lan frame thua
            old.unlink()
        for c in cmds:
            if subprocess.run(c).returncode != 0:
                print(f"  [LOI] ffmpeg that bai: {subprocess.list2cmdline(c)}")
                n_fail += 1
                break
        else:
            n = len(list(out_dir.glob(f"{clip}_[0-9][0-9][0-9].jpg")))
            print(f"  -> {n} frame + contact_sheet_{clip}.jpg" + ("" if n == N_FRAMES else "  [LOI] khong du 20"))
            n_fail += n != N_FRAMES
    print(f"Xong: {len(rows) - n_fail}/{len(rows)} clip" + (" (dry-run)" if dry_run else ""))
    return 0 if n_fail == 0 else 1


def _self_test() -> None:
    # Tinh tay tu note that trong sources.csv
    assert to_seconds("00:04:26") == 266 and to_seconds("04:05") == 245
    # c01: note ghi ca 2 kieu; quy tac a uu tien -> 21 (khop b: 266 - 245 = 21)
    note_c01 = "raw/v01.mp4 la doan 04:05-04:35 cua video goc; cat tu giay 21 cua raw"
    assert raw_offset("00:04:26", note_c01)[0] == 21
    assert raw_offset("00:04:26", "raw/v01.mp4 la doan 04:05-04:35 cua video goc")[0] == 21
    # c09: chi co doan 05:00-05:30, start 05:10 -> 10
    assert raw_offset("00:05:10", "raw/v09.mp4 la doan 05:00-05:30 cua video goc")[0] == 10
    # c05: note khong noi gi ve raw -> dung start_time 00:31:30 = 1890
    assert raw_offset("00:31:30", "dashed lane markings; traffic signs")[0] == 1890
    # start_time truoc dau doan -> bao loi
    try:
        raw_offset("00:04:00", "la doan 04:05-04:35")
        raise AssertionError("phai bao loi")
    except ValueError:
        pass
    cmd = build_commands("ffmpeg", Path("R"), "c01", "v01.mp4", 21)[0]
    assert cmd[cmd.index("-ss") + 1] == "21" and "fps=5,scale=1280:-2" in cmd
    ov = build_overview_command("ffmpeg", [Path(f"f{i}.jpg") for i in range(10)], Path("o.jpg"))
    fc = ov[ov.index("-filter_complex") + 1]
    # 10 o, 5 cot: o thu 6 (i=5) xuong hang 2, cot 1 -> toa do 0_180
    assert ov.count("-i") == 10 and "xstack=inputs=10" in fc and "|0_180|" in fc
    print("self-test: DAT (to_seconds, raw_offset 3 quy tac, build_commands, overview)")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Cat 20 frame + contact sheet tu raw/ theo sources.csv.")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--clips", nargs="+", help="Chi cat cac clip nay (mac dinh: tat ca).")
    ap.add_argument("--ffmpeg", default="ffmpeg", help="Duong dan ffmpeg (mac dinh: tim trong PATH).")
    ap.add_argument("--dry-run", action="store_true", help="Chi in lenh ffmpeg, khong chay.")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--overview", action="store_true",
                    help="Ghep contact_sheet.jpg chung o goc repo tu frames/ da cat.")
    a = ap.parse_args(argv)
    if a.self_test:
        _self_test()
        return 0
    if a.overview:
        return overview(a.repo, a.ffmpeg, a.dry_run)
    return run(a.repo, a.clips, a.ffmpeg, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
