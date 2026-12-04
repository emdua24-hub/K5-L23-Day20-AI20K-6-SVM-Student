# Quy ước làm việc trên repo — Lab Day 20 nhóm 6

Buổi lab chỉ có 210 phút và 5 người sửa cùng một repo. Các quy ước dưới đây để không ai ghi đè file của người khác.

## 1. Ai sửa file nào

Không sửa file ngoài cột của mình. Thấy sai ở file người khác thì nhắn vào chat nhóm, không tự sửa.

| Người | File được sửa |
|---|---|
| P1 Phạm Huỳnh (Data lead) | `sources.csv`, `raw/`, `frames/`, `code/make_frames.py`, `code/check_data.py` |
| P2 Trần Như Thái (A2) | `docs/prelabel_report.md`, `code/count_prelabel.py`, `cvat_export/*_ann2.xml` |
| P3 Đỗ Quang Tùng (A3) | `docs/iaa_report.md`, `code/read_cvat.py`, `code/iaa.py`, `cvat_export/*_ann3.xml` |
| P4 Nguyễn Quang Tùng (Reviewer) | `qc/qc2_sheet.csv`, `qc/decision.md`, `code/check_track.py`, `cvat_export/*_gold.xml` |
| P5 Đặng Thu Hương (Guideline owner) | `docs/guideline_v0.md`, `docs/guideline_v1.md`, `docs/changelog.md`, `qc/edge_cases.csv`, `qc/change_requests.csv`, `CONTRIBUTING.md` |
| Cả nhóm | `README.md`, `docs/present.md` |

`cvat_export/*_ann1.xml` thuộc P1 (kiêm annotator A1).
Ở Task 6 cả nhóm đổi vai, nhưng **quyền sửa file vẫn giữ nguyên theo bảng trên** để tránh xung đột.

## 2. Git

Làm việc trực tiếp trên `main`. Không tạo branch — buổi lab quá ngắn, merge tốn thời gian hơn lợi ích.

Trước **mỗi** lần bắt đầu sửa:

```bash
git pull --rebase
```

Sau khi sửa xong một việc:

```bash
git add <đúng file của mình>      # không dùng git add -A
git commit -m "<loại>: <mô tả>"
git push
```

`git push` bị từ chối (`rejected`, `non-fast-forward`) nghĩa là có người đã push trước. Chạy `git pull --rebase` rồi push lại. Đừng dùng `git push --force` — nó xoá commit của người khác.

Loại commit: `data` (frame, nguồn), `docs` (guideline, báo cáo), `qc` (phiếu QC, form), `code`, `chore`.

## 3. Quy ước tên

| Thứ | Mẫu | Ví dụ |
|---|---|---|
| Video gốc | `vNN.mp4` | `v01.mp4` |
| Thư mục frame | `frames/cNN/` | `frames/c01/` |
| Frame | `team6_cNN_III.jpg` (III = 001…020) | `team6_c01_007.jpg` |
| Contact sheet | `contact_sheet_cNN.jpg` | `frames/c01/contact_sheet_c01.jpg` |
| Export CVAT | `team6_cNN_<nguoigan>.xml` | `team6_c01_ann1.xml` |
| Team-gold | `team6_cNN_gold.xml` | `team6_c01_gold.xml` |
| Export Round 1 của overlap clip | thêm hậu tố `_v0` | `team6_c01_ann1_v0.xml` |
| Task CVAT | `team6_cNN` hoặc `team6_cNN_annK` | `team6_c02_ann3` |

`ann1` = P1, `ann2` = P2, `ann3` = P3. Giữ số 0 đứng trước (`c01`, không phải `c1`), nếu không CVAT xếp sai thứ tự frame và vi phạm QCD-27.

## 4. Export CVAT

Định dạng **`CVAT for video 1.1`**, bỏ tick `Save images`. Code §11 đọc thẻ `<track>` và shape `outside="1"`, các định dạng khác không chạy được.

**Export bản Round 1 của `c01` và `c02` với hậu tố `_v0` ngay khi xong Task 3**, trước khi Round 2 ghi đè. Không có bản `_v0` thì không chứng minh được F1 cải thiện từ v0 sang v1, mất 12 điểm mục đồng thuận.

Tổng số file trong `cvat_export/`: 8 clip riêng + 6 bản overlap Round 2 + 2 team-gold + 6 bản `_v0` = **22 file**.

## 5. Dữ liệu không commit

Video gốc `raw/*.mp4` đã bị `.gitignore` chặn — file quá lớn, GitHub giới hạn 100 MB mỗi file. Video để trên thư mục Drive của lớp.

Frame JPG thì commit được (200 file, mỗi file ~200 KB).

## 6. Quyền riêng tư (QCD-26)

Ảnh frame đưa ra ngoài thư mục nhóm — slide, form đề xuất, Sheet chung — phải **làm mờ biển số và mặt người**, và che dòng toạ độ GPS nếu camera in lên hình. Repo này là private; đừng chuyển sang public.

## 7. Sửa guideline

Không sửa quy tắc gán nhãn bằng lời nói trong chat nhóm. Mọi thay đổi đi qua `qc/change_requests.csv` và được coach duyệt. Sửa không qua form bị **trừ 5 điểm**.

Gặp ca khó khi đang gán: ghi một dòng vào `qc/edge_cases.csv` rồi gán theo quy ước tạm ở §4 của `docs/guideline_v0.md`, đừng dừng lại chờ.
