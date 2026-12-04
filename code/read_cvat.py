"""Parser cho file export CVAT for video 1.1 (XML).

Nguoi phu trach: P3 Do Quang Tung (MSSV 2A202603108).
Dung chung cho Task 2 (P2), Task 3/6 (P4) va Task 4/6 (P3).

Quy uoc theo guideline_v0.md & CONTRIBUTING.md:
- Doc the <track> chua <box>, <polygon>, <polyline> va <attribute>.
- Mac dinh BO QUA moi shape co outside="1".
- Khong dung thu vien ngoai (chi dung thu vien chuan Python).
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple


Point = Tuple[float, float]
BBox = Tuple[float, float, float, float]  # (xtl, ytl, xbr, ybr)

SUPPORTED_SHAPES = {"box", "polygon", "polyline"}


@dataclass
class Shape:
    """Mot hinh gan nhan tai mot frame cu the thuoc mot track."""

    track_id: int
    label: str
    shape_type: str  # "box" | "polygon" | "polyline"
    frame: int
    outside: bool = False
    occluded: bool = False
    keyframe: bool = False
    bbox: Optional[BBox] = None
    points: List[Point] = field(default_factory=list)
    attributes: Dict[str, str] = field(default_factory=dict)

    def get_bbox(self) -> BBox:
        """Tra ve (xtl, ytl, xbr, ybr) cho moi loai shape."""
        if self.bbox is not None:
            return self.bbox
        if not self.points:
            return (0.0, 0.0, 0.0, 0.0)
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        return (min(xs), min(ys), max(xs), max(ys))

    def center(self) -> Point:
        """Tam hinh hoc (dung kiem tra giat vi tri QCV-23 hoac debug)."""
        if self.bbox is not None:
            xtl, ytl, xbr, ybr = self.bbox
            return ((xtl + xbr) / 2.0, (ytl + ybr) / 2.0)
        if not self.points:
            return (0.0, 0.0)
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        return (sum(xs) / len(xs), sum(ys) / len(ys))


@dataclass
class Track:
    """Mot doi tuong duoc theo doi xuyen suot nhieu frame."""

    track_id: int
    label: str
    shapes: Dict[int, Shape] = field(default_factory=dict)

    def frames(self) -> List[int]:
        """Danh sach so frame tang dan co shape hop le."""
        return sorted(self.shapes.keys())


@dataclass
class CVATVideo:
    """Ket qua parse toan bo mot file XML CVAT for video 1.1."""

    source_path: str
    task_name: str = ""
    num_frames: int = 0
    width: int = 0
    height: int = 0
    tracks: Dict[int, Track] = field(default_factory=dict)
    skipped_outside_count: int = 0
    unsupported_shapes: Dict[str, int] = field(default_factory=dict)

    def shapes_by_frame(self) -> Dict[int, List[Shape]]:
        """Gom tat ca shape theo so frame."""
        by_frame: Dict[int, List[Shape]] = defaultdict(list)
        for track in self.tracks.values():
            for frame_idx, shape in track.shapes.items():
                by_frame[frame_idx].append(shape)
        return dict(sorted(by_frame.items()))

    def all_shapes(self) -> List[Shape]:
        """Tra ve danh sach phang moi shape (da loc outside="1")."""
        result: List[Shape] = []
        for track in self.tracks.values():
            for frame_idx in sorted(track.shapes.keys()):
                result.append(track.shapes[frame_idx])
        return result

    def summary(self) -> Dict[str, object]:
        """Thong ke nhanh so track va so shape theo tung lop."""
        tracks_per_label: Counter[str] = Counter()
        shapes_per_label: Counter[str] = Counter()
        frames_seen = set()

        for track in self.tracks.values():
            if not track.shapes:
                continue
            tracks_per_label[track.label] += 1
            shapes_per_label[track.label] += len(track.shapes)
            frames_seen.update(track.shapes.keys())

        return {
            "source_path": self.source_path,
            "task_name": self.task_name,
            "num_frames_meta": self.num_frames,
            "frames_with_shapes": len(frames_seen),
            "size": (self.width, self.height),
            "total_tracks": sum(tracks_per_label.values()),
            "total_shapes": sum(shapes_per_label.values()),
            "skipped_outside": self.skipped_outside_count,
            "unsupported_shapes": dict(self.unsupported_shapes),
            "tracks_per_label": dict(sorted(tracks_per_label.items())),
            "shapes_per_label": dict(sorted(shapes_per_label.items())),
        }


def _parse_points(points_str: str) -> List[Point]:
    """Chuyen chuoi 'x1,y1;x2,y2;...' cua CVAT thanh list (x, y)."""
    pts: List[Point] = []
    for pair in points_str.strip().split(";"):
        pair = pair.strip()
        if not pair:
            continue
        x_str, y_str = pair.split(",")
        pts.append((float(x_str), float(y_str)))
    return pts


def _parse_bool_flag(val: Optional[str]) -> bool:
    return (val or "0").strip().lower() in {"1", "true", "yes"}


def parse_cvat_xml_str(
    xml_text: str,
    source_path: str = "<memory>",
    include_outside: bool = False,
) -> CVATVideo:
    """Parse chuoi XML CVAT for video 1.1 thanh doi tuong CVATVideo."""
    root = ET.fromstring(xml_text)

    task_name = ""
    num_frames = 0
    width = 0
    height = 0

    task_el = root.find("./meta/task")
    if task_el is None:
        task_el = root.find("./meta/job")  # export theo job
    if task_el is not None:
        name_el = task_el.find("name")
        if name_el is not None and name_el.text:
            task_name = name_el.text.strip()
        size_el = task_el.find("size")
        if size_el is not None and size_el.text:
            num_frames = int(size_el.text.strip())
        orig_el = task_el.find("original_size")
        if orig_el is not None:
            w_el = orig_el.find("width")
            h_el = orig_el.find("height")
            if w_el is not None and w_el.text:
                width = int(float(w_el.text.strip()))
            if h_el is not None and h_el.text:
                height = int(float(h_el.text.strip()))

    video = CVATVideo(
        source_path=source_path,
        task_name=task_name,
        num_frames=num_frames,
        width=width,
        height=height,
    )

    track_elements = root.findall("track")
    if not track_elements and root.findall("image"):
        raise ValueError(
            f"{source_path}: File dung the <image> (CVAT for images), "
            "khong phai dinh dang 'CVAT for video 1.1' (<track>). "
            "Hay export lai dung dinh dang CVAT for video 1.1."
        )

    for track_el in track_elements:
        track_id = int(track_el.attrib["id"])
        label = track_el.attrib["label"].strip()
        track = Track(track_id=track_id, label=label)

        for shape_el in track_el:
            tag = shape_el.tag.strip().lower()
            if tag not in SUPPORTED_SHAPES:
                # Dem shape khong ho tro (mask, points, ...); bo qua shape outside="1"
                if tag != "attribute" and not _parse_bool_flag(shape_el.attrib.get("outside")):
                    video.unsupported_shapes[tag] = video.unsupported_shapes.get(tag, 0) + 1
                continue

            outside = _parse_bool_flag(shape_el.attrib.get("outside"))
            if outside and not include_outside:
                video.skipped_outside_count += 1
                continue

            frame = int(shape_el.attrib["frame"])
            occluded = _parse_bool_flag(shape_el.attrib.get("occluded"))
            keyframe = _parse_bool_flag(shape_el.attrib.get("keyframe"))

            bbox: Optional[BBox] = None
            points: List[Point] = []
            if tag == "box":
                bbox = (
                    float(shape_el.attrib["xtl"]),
                    float(shape_el.attrib["ytl"]),
                    float(shape_el.attrib["xbr"]),
                    float(shape_el.attrib["ybr"]),
                )
            else:
                points = _parse_points(shape_el.attrib.get("points", ""))

            attrs: Dict[str, str] = {}
            for attr_el in shape_el.findall("attribute"):
                attr_name = attr_el.attrib["name"].strip()
                attr_val = (attr_el.text or "").strip().lower()
                attrs[attr_name] = attr_val

            shape = Shape(
                track_id=track_id,
                label=label,
                shape_type=tag,
                frame=frame,
                outside=outside,
                occluded=occluded,
                keyframe=keyframe,
                bbox=bbox,
                points=points,
                attributes=attrs,
            )
            track.shapes[frame] = shape

        if track.shapes or include_outside:
            video.tracks[track_id] = track

    if video.unsupported_shapes:
        print(
            f"[CANH BAO] {source_path}: bo qua shape khong ho tro: {video.unsupported_shapes}",
            file=sys.stderr,
        )

    return video


def read_cvat_xml(
    path: str | Path,
    include_outside: bool = False,
) -> CVATVideo:
    """Doc file XML CVAT for video 1.1 tu dia."""
    p = Path(path)
    xml_text = p.read_text(encoding="utf-8")
    return parse_cvat_xml_str(
        xml_text,
        source_path=str(p),
        include_outside=include_outside,
    )


def _self_test() -> None:
    """Kiem tra nhanh parser bang vi du XML nho co ca outside='1'."""
    sample_xml = """<?xml version="1.0" encoding="utf-8"?>
    <annotations>
      <meta>
        <task>
          <name>c01_P3</name>
          <size>20</size>
          <original_size><width>1280</width><height>720</height></original_size>
        </task>
      </meta>
      <track id="0" label="traffic_light">
        <box frame="0" outside="0" occluded="0" keyframe="1" xtl="100" ytl="50" xbr="140" ybr="110">
          <attribute name="color">red</attribute>
          <attribute name="direction">straight</attribute>
          <attribute name="occluded_by_vehicle">false</attribute>
        </box>
        <box frame="1" outside="0" occluded="0" keyframe="1" xtl="102" ytl="50" xbr="142" ybr="110">
          <attribute name="color">green</attribute>
          <attribute name="direction">straight</attribute>
          <attribute name="occluded_by_vehicle">false</attribute>
        </box>
        <box frame="2" outside="1" occluded="0" keyframe="1" xtl="102" ytl="50" xbr="142" ybr="110">
          <attribute name="color">green</attribute>
        </box>
      </track>
      <track id="1" label="lane">
        <polyline frame="0" outside="0" occluded="0" keyframe="1" points="100,700;300,500">
          <attribute name="line_type">solid</attribute>
          <attribute name="line_color">white</attribute>
          <attribute name="occluded_by_vehicle">false</attribute>
        </polyline>
      </track>
      <track id="2" label="drivable">
        <polygon frame="0" outside="0" occluded="0" keyframe="1" points="0,720;1280,720;900,400;380,400">
          <attribute name="surface">asphalt</attribute>
        </polygon>
      </track>
    </annotations>
    """
    video = parse_cvat_xml_str(sample_xml, source_path="<self-test>")
    assert video.task_name == "c01_P3"
    assert video.num_frames == 20
    assert (video.width, video.height) == (1280, 720)
    assert video.skipped_outside_count == 1
    assert len(video.tracks) == 3
    assert list(video.tracks[0].frames()) == [0, 1]  # frame 2 outside="1" da bi bo
    assert video.tracks[0].shapes[1].attributes["color"] == "green"
    assert video.tracks[1].shapes[0].points == [(100.0, 700.0), (300.0, 500.0)]
    assert len(video.tracks[2].shapes[0].points) == 4

    job = parse_cvat_xml_str(
        "<annotations><meta><job><size>5</size><original_size><width>640</width>"
        "<height>480</height></original_size></job></meta>"
        '<track id="0" label="drivable"><mask frame="0" outside="0"/></track></annotations>',
        source_path="<self-test job>",
    )
    assert (job.num_frames, job.width, job.height) == (5, 640, 480)
    assert job.unsupported_shapes == {"mask": 1}
    assert job.summary()["unsupported_shapes"] == {"mask": 1}
    print("read_cvat.py self-test: PASS")
    print("Summary:", video.summary())


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Doc va kiem tra nhanh file export CVAT for video 1.1 (XML)."
    )
    parser.add_argument("xml_file", nargs="?", help="Duong dan file XML CVAT 1.1")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Chay kiem thu nho voi XML mau (co shape outside='1').",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        _self_test()
        return 0

    if not args.xml_file:
        parser.print_help()
        return 1

    video = read_cvat_xml(args.xml_file)
    info = video.summary()
    print(f"File       : {info['source_path']}")
    print(f"Task       : {info['task_name']} ({info['size'][0]}x{info['size'][1]}, meta={info['num_frames_meta']} frames)")
    print(f"Tracks     : {info['total_tracks']} | Shapes hop le: {info['total_shapes']} | Bo qua outside=1: {info['skipped_outside']}")
    print("Chi tiet theo lop:")
    for label in sorted(info["tracks_per_label"].keys()):
        t_cnt = info["tracks_per_label"][label]
        s_cnt = info["shapes_per_label"][label]
        print(f"  - {label:15s}: {t_cnt:3d} tracks, {s_cnt:4d} shapes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
