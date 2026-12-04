# raw/ — video gốc (P1 Huỳnh)

Đặt tên: `v01.mp4` … `v10.mp4`, mỗi video ứng với một clip `c01` … `c10`.

Yêu cầu video (đề §3): camera nhìn trước, gắn trên xe, quay ngang, ≥ 720p.
Loại bỏ: tua nhanh, quay dọc, rung mạnh, chữ/logo che > 10% hình, camera quay người trong xe, cảnh tai nạn, video đã ghép hoặc chỉnh màu mạnh.

## Cắt frame

Với mỗi clip, thay `01` và `00:01:23` bằng giá trị `start_time` trong `sources.csv`:

```bash
ffmpeg -ss 00:01:23 -i raw/v01.mp4 -vf "fps=5,scale=1280:-2" \
       -frames:v 20 -q:v 2 frames/c01/team6_c01_%03d.jpg
ls frames/c01/*.jpg | wc -l    # phải ra 20
```

Contact sheet mỗi clip:

```bash
ffmpeg -i "frames/c01/team6_c01_%03d.jpg" -vf "tile=5x4" frames/c01/contact_sheet_c01.jpg
```

## Trước khi tạo task CVAT

Điền xong `sources.csv`, đủ 4 cột bắt buộc: `source_type`, `url_or_owner`, `licence_or_consent`, `start_time`.
Clip thiếu nguồn hoặc giấy phép thì **không đưa vào CVAT** (QCD-25, lỗi nặng).

Mọi task CVAT import `code/cvat_labels.json` qua tab **Raw**. Label config khác nhau giữa các task thì không đo được đồng thuận.
Overlap clip `c01` và `c02`: tạo **một task riêng cho mỗi annotator** — `team6_c01_ann1`, `team6_c01_ann2`, `team6_c01_ann3`, tương tự `c02`. Tổng 8 + 6 = 14 task.
