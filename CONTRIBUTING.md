# Quy ước làm việc trên repo — Lab Day 20 nhóm 6

Buổi lab chỉ có 210 phút và 5 người sửa cùng một repo. Các quy ước dưới đây để không ai ghi đè file của người khác.

## 1. Ai sửa file nào

Không sửa file ngoài cột của mình. Thấy sai ở file người khác thì nhắn vào chat nhóm, không tự sửa.

| Người | File được sửa |
|---|---|
| P1 Phạm Huỳnh (Data lead) | `sources.csv`, `raw/`, `frames/`, `code/make_frames.py`, `code/check_data.py` |
| P2 Trần Như Thái (A2) | `docs/prelabel_report.md`, `code/count_prelabel.py`, `cvat_export/*_P2.xml` |
| P3 Đỗ Quang Tùng (A3) | `docs/iaa_report.md`, `code/read_cvat.py`, `code/iaa.py`, `cvat_export/*_P3.xml` |
| P4 Nguyễn Quang Tùng (Reviewer) | `qc/qc2_sheet.csv`, `qc/decision.md`, `code/check_track.py`, `cvat_export/*_gold.xml` |
| P5 Đặng Thu Hương (Guideline owner) | `docs/guideline_v0.md`, `docs/guideline_v1.md`, `docs/changelog.md`, `qc/edge_cases.csv`, `qc/change_requests.csv`, `CONTRIBUTING.md` |
| Cả nhóm | `README.md`, `docs/present.md` |

`cvat_export/*_P1.xml` thuộc P1 (kiêm annotator A1).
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
| Frame | `cNN_III.jpg` (III = 001…020) | `c01_007.jpg` |
| Contact sheet | `contact_sheet_cNN.jpg` | `frames/c01/contact_sheet_c01.jpg` |
| Export CVAT | `cNN_PK.xml` | `c01_P1.xml` |
| Team-gold | `cNN_gold.xml` | `c01_gold.xml` |
| Export Round 1 của overlap clip | thêm hậu tố `_v0` | `c01_P1_v0.xml` |
| Task CVAT | `cNN` hoặc `cNN_PK` | `c02_P3` |

`P1`…`P5` theo bảng vai ở §1. Giữ số 0 đứng trước (`c01`, không phải `c1`), nếu không CVAT xếp sai thứ tự frame và vi phạm QCD-27.

## 4. Export CVAT

Định dạng **`CVAT for video 1.1`**, bỏ tick `Save images`. Code §11 đọc thẻ `<track>` và shape `outside="1"`, các định dạng khác không chạy được.

**Export bản Round 1 của `c01` và `c02` với hậu tố `_v0` ngay khi xong Task 3**, trước khi Round 2 ghi đè. Không có bản `_v0` thì không chứng minh được F1 cải thiện từ v0 sang v1, mất 12 điểm mục đồng thuận.

## 4b. Round 2 — ai gán, đặt tên thế nào (P5 chốt)

**Người gán Round 2 trên `c01` và `c02`: vẫn là P1, P2, P3.** Không đổi người.

Lý do: `iaa_report.md` phải so v0 với v1 trên **cùng một bộ người gán**. Đổi sang P3/P4/P5 thì số liệu v1 lẫn hai biến — guideline đổi và người đổi — và không chứng minh được guideline v1 làm tăng đồng thuận.

Việc đổi vai ở Task 6 vẫn giữ, nhưng là đổi vai *quản lý*, không đổi người gán:

| Người | Vai Round 2 | Việc |
|---|---|---|
| P1 Huỳnh | Reviewer | Gán lại `c01`, `c02` theo v1 · kiểm chéo · chốt team-gold |
| P2 Thái | Guideline owner | Gán lại `c01`, `c02` theo v1 **bằng track thật** · sửa `c05`, `c06` |
| P3 Q.Tùng | Annotator | Gán lại `c01`, `c02` theo v1 · chạy IAA v1 |
| P4 N.Q.Tùng | Annotator | Bản gán thứ 4 dùng làm cơ sở chốt team-gold |
| P5 Hương | Reviewer | Phiếu QC 2 · theo dõi coach duyệt form · cập nhật `decision.md` |

### Tên file Round 2

| File | Ai xuất |
|---|---|
| `c01_P1.xml`, `c01_P2.xml`, `c01_P3.xml` | P1, P2, P3 |
| `c02_P1.xml`, `c02_P2.xml`, `c02_P3.xml` | P1, P2, P3 |
| `c01_gold.xml`, `c02_gold.xml` | P1 (Reviewer) chốt |

**Không có hậu tố `_v0`** — hậu tố đó chỉ dành cho bản Round 1. Không ghi đè file `_v0`.

Lệnh chạy IAA v1 sau khi đủ 6 file:

```bash
py -3.13 code/iaa.py --dir cvat_export --clips c01 c02
```

Không cần `--suffix`; mặc định `--annotators P1 P2 P3`. So với lệnh v0 chỉ khác ở chỗ bỏ `--suffix _v0`.

Tổng số file trong `cvat_export/`: 8 clip riêng + 6 bản overlap Round 2 + 2 team-gold + 6 bản `_v0` = **22 file**.

## 5. Dữ liệu không commit

Video gốc `raw/*.mp4` đã bị `.gitignore` chặn — file quá lớn, GitHub giới hạn 100 MB mỗi file. Video để trên thư mục Drive của lớp.

Frame JPG thì commit được (200 file, mỗi file ~200 KB).

## 6. Quyền riêng tư (QCD-26)

Ảnh frame đưa ra ngoài thư mục nhóm — slide, form đề xuất, Sheet chung — phải **làm mờ biển số và mặt người**, và che dòng toạ độ GPS nếu camera in lên hình. Repo này là private; đừng chuyển sang public.

## 7. Sửa guideline

Không sửa quy tắc gán nhãn bằng lời nói trong chat nhóm. Mọi thay đổi đi qua `qc/change_requests.csv` và được coach duyệt. Sửa không qua form bị **trừ 5 điểm**.

Gặp ca khó khi đang gán: ghi một dòng vào `qc/edge_cases.csv` rồi gán theo quy ước tạm ở §4 của `docs/guideline_v0.md`, đừng dừng lại chờ.
