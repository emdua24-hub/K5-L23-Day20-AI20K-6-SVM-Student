# Lab Day 20 — Xưởng nhãn video Road/SVM

Repo chứa **bài nộp** của nhóm. Video gốc để trên Drive của lớp (`raw/*.mp4` bị `.gitignore` chặn).

Trước khi sửa bất cứ file nào, đọc [CONTRIBUTING.md](CONTRIBUTING.md): ai sửa file nào, quy ước tên file, cách export CVAT.

## 9 mục bài nộp (theo §7 của đề)

| # | File / thư mục | Nội dung | Xong? |
|---|---|---|---|
| 1 | `sources.csv` · `contact_sheet.jpg` · `frames/` | Nguồn + giấy phép 10 clip, 10 × 20 = 200 frame | ☐ |
| 2 | `docs/guideline_v0.md` · `docs/guideline_v1.md` · `docs/changelog.md` | Guideline 1 trang + nhật ký thay đổi (mỗi dòng có `cr_id`) | ☐ |
| 3 | `cvat_export/` | CVAT for video 1.1 từng clip; overlap clip: mỗi người 1 file + 1 file team-gold | ☐ |
| 4 | `docs/iaa_report.md` | Đồng thuận v0 và v1: F1, kappa, ID switch, flicker | ☐ |
| 5 | `docs/prelabel_report.md` | Model, giữ / sửa / xoá / bỏ sót, 3 chỗ model bỏ sót | ☐ |
| 6 | `qc/edge_cases.csv` · `qc/change_requests.csv` | ≥ 5 ca khó, ≥ 3 form đề xuất (≥ 1 được duyệt) | ☐ |
| 7 | `qc/qc2_sheet.csv` · `qc/decision.md` | Mẫu ≥ 60 nhãn + memo Release / Hold / Rework | ☐ |
| 8 | `docs/present.md` → `present.pdf` | Khuôn 5 slide | ☐ |
| 9 | `code/` | Code nhóm tự viết (§11) | ☐ |

## Quy ước đặt tên

- Frame: `<team>_<clip_id>_NNN.jpg` — ví dụ `teamA_c01_001.jpg`
- Export CVAT: `<team>_<clip>_<nguoigan>.xml` — ví dụ `teamA_c01_ann1.xml`; team-gold: `teamA_c01_gold.xml`
- `sources.csv`: 12 cột, `overlap=yes` cho đúng 2 clip khó nhất

## Code cần viết (§11)

| Việc | Dùng ở |
|---|---|
| Kiểm quy cách dữ liệu (QCD-25 / QCD-27) | Task 0, Task 6 |
| Đọc file CVAT for video 1.1 (XML, bỏ shape `outside="1"`) | Task 2, 4, 6 |
| Đếm giữ / sửa / xoá / bỏ sót | Task 2 |
| Đo đồng thuận: IoU ≥ 0,5 → F1, Cohen's kappa, ID switch, flicker | Task 4, 6 |
| Kiểm lỗi track (QCV-22, QCV-23) + so với team-gold | Task 3, 6 |

## Quyền riêng tư

Ảnh đưa ra ngoài thư mục nhóm (slide, form, bảng chung) phải làm mờ biển số + mặt người
và che toạ độ GPS in trên hình — QCD-26, kiểm bằng mắt.
