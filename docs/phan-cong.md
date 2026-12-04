# Phân công Lab Day 20 — Xưởng nhãn video Road/SVM

Nhóm 5 người. Vai ở Round 1 ghi bên dưới; Task 6 cả nhóm đổi vai.

---

## 1. Vai và người

| # | Người | MSSV | Vai (Round 1) | Việc chính |
|---|---|---|---|---|
| P1 | Phạm Huỳnh | 2A202603135 | **Data lead** (kiêm annotator A1) | Giữ `sources.csv`, cắt frame, tạo task CVAT, trả lời coach về nguồn + giấy phép lúc 10:05 |
| P2 | Trần Như Thái | 2A202603184 | **Annotator A2** | Gán 2 overlap clip + 2 clip riêng; chạy model pre-label |
| P3 | Đỗ Quang Tùng | 2A202603108 | **Annotator A3** | Gán 2 overlap clip + 2 clip riêng; viết code đo đồng thuận |
| P4 | Nguyễn Quang Tùng | 2A202603080 | **Reviewer** | Kiểm chéo clip người khác, chốt team-gold, chạy Phiếu QC 2 ở Task 6 |
| P5 | Đặng Thu Hương | 2A202603047 | **Guideline owner** | Guideline v0/v1 + changelog, gửi form đề xuất, quản lý tên file và thư mục |

Round 2 (Task 6) đổi vai: A1↔Reviewer, A2↔Guideline owner, A3 giữ annotator.

---

## 2. Chia 10 clip

| Clip | Loại | Ai gán |
|---|---|---|
| `c01` | **Overlap** — giao lộ có đèn (khó nhất) | A1, A2, A3 — mỗi người một task CVAT riêng |
| `c02` | **Overlap** — vạch mờ / xe máy che nhiều | A1, A2, A3 — mỗi người một task CVAT riêng |
| `c03`, `c04` | Clip riêng | A1 — Phạm Huỳnh |
| `c05`, `c06` | Clip riêng | A2 — Trần Như Thái |
| `c07`, `c08` | Clip riêng | A3 — Đỗ Quang Tùng |
| `c09` | Clip riêng | Nguyễn Quang Tùng (Reviewer) |
| `c10` | Clip riêng | Đặng Thu Hương (Guideline owner) |

Mỗi người gán nhãn làm 80 frame (2 overlap × 20 + 2 riêng × 20) trong 30′ ở Task 3.
Khi làm overlap clip: **ngồi tách nhau, không trao đổi** cho đến Task 5.

Quota cảnh bắt buộc trong 10 clip: ≥ 2 giao lộ có đèn, ≥ 2 vạch rõ, ≥ 2 hẻm/vạch mờ, ≥ 2 nhiều biển báo.

### Tổng số task CVAT

| Loại | Số task |
|---|---|
| Overlap: 2 clip × 3 annotator | 6 |
| Clip riêng: 8 clip × 1 người | 8 |
| **Tổng** | **14** |

## 3. Trạng thái Task 0 — chưa đủ để coach kiểm

Dữ liệu đang ở Drive, repo chưa có. Trước 10:05 phải xong 3 việc:

| Mục | Trạng thái | Ai làm | Cách kiểm |
|---|---|---|---|
| 10 video trong `raw/` | ☐ Drive, chưa sync | P1 | `ls raw/*.mp4` ra 10 dòng |
| 10 clip × 20 frame trong `frames/cXX/` | ☐ Drive, chưa sync | P1 | tổng 200 file `.jpg`, rộng 1280 px |
| Contact sheet mỗi clip | ☐ | P1 | `frames/cXX/contact_sheet_cXX.jpg` |
| `sources.csv` đủ nguồn + giấy phép | ☐ **đang rỗng** | P1 + cả nhóm | không ô trống ở 4 cột bắt buộc |
| 2 clip đánh `overlap=yes` | ☑ c01, c02 | — | — |
| Task CVAT (10 clip + 2 task/người cho overlap) | ☐ | P1 | 8 + 6 = 14 task |

### 4 cột bắt buộc của `sources.csv` (QCD-25 — thiếu là Hold)

| Cột | Giá trị hợp lệ |
|---|---|
| `source_type` | `tu_quay` \| `dashcam_nguoi_than` \| `creative_commons` |
| `url_or_owner` | URL video, hoặc tên viết tắt người quay / chủ xe |
| `licence_or_consent` | `nhóm tự quay` \| `chủ xe đồng ý dùng nội bộ` \| `CC BY 4.0` |
| `start_time` | `hh:mm:ss` — thời điểm bắt đầu đoạn 4 s |

Cột `scene` điền kèm từ khoá để đếm quota: `den`, `vach_ro`, `hem`, `bien`.
Clip không có nguồn hợp lệ thì **không đưa vào CVAT**.

---

## 4. Code §11 — chia cho ai

Lớp không phát script. Nộp trong `code/`.

| Việc | Người | Dùng ở |
|---|---|---|
| Cắt frame + contact sheet (đọc `sources.csv`, gọi ffmpeg) | P1 Huỳnh | Task 0 |
| Kiểm quy cách dữ liệu (QCD-25, QCD-27: 20 frame, 1280 px, tên file, frame trùng theo mã băm) | P1 Huỳnh | Task 0, Task 6 |
| Đọc file CVAT for video 1.1 (XML, bỏ shape `outside="1"`) | P3 Q.Tùng | Task 2, 4, 6 |
| Đếm giữ / sửa / xoá / bỏ sót pre-label | P2 Thái | Task 2 |
| Đo đồng thuận: IoU ≥ 0,5 → F1, Cohen's kappa, ID switch, flicker | P3 Q.Tùng | Task 4, 6 |
| Kiểm lỗi track (QCV-22 flicker, QCV-23 giật > 10 px) + so team-gold | P4 N.Q.Tùng | Task 3, 6 |

Dùng trợ lý AI viết code được, nhưng phải giải thích được cách tính khi coach hỏi.
Kiểm code bằng một ví dụ tính tay nhỏ trước khi chạy trên dữ liệu thật.

---

## 5. Lịch theo giờ — ai làm gì

| Giờ | Task | Phạm Huỳnh (P1, Data lead) | P2 A2 | P3 A3 | Nguyễn Quang Tùng (P4, Reviewer) | P5 Guideline |
|---|---|---|---|---|---|---|
| 09:30–09:40 | Kickoff | Nhận vai, coach xem video | | | | Lập Sheet nhóm |
| 09:40–10:05 | **Task 0** | Cắt frame, `sources.csv`, task CVAT | Giúp điền nguồn | Viết code kiểm quy cách | Kiểm đủ 200 frame | Đặt tên file, thư mục |
| 10:05–10:20 | Task 1 | Gán thử 1 frame | Gán thử 1 frame | Gán thử 1 frame | Ghi edge-case log | **Viết guideline v0** |
| 10:20–10:35 | Task 2 | | **Chạy model pre-label** | Đưa kết quả vào CVAT | Đếm 10 track đầu | Ghi 3 chỗ model bỏ sót |
| 10:35–11:05 | **Task 3** | Gán c01,c02,c03,c04 | Gán c01,c02,c05,c06 | Gán c01,c02,c07,c08 | Gán c09 rồi kiểm chéo | Gán c10 |
| 11:05–11:20 | Task 4 | Export XML | Export XML | **Chạy code đo đồng thuận** | Điền Sheet lớp | Chọn 3 chỗ thấp nhất |
| 11:20–11:30 | Nghỉ | | | | | |
| 11:30–11:50 | Task 5 | Ghi lỗi dữ liệu loại D vào `note` | Phân loại bất đồng A–D | Phân loại bất đồng A–D | Dẫn phiên thống nhất | **Gửi ≥ 3 form, cập nhật v1** |
| 11:50–12:10 | **Task 6** | Đổi vai → Reviewer | Đổi vai → Guideline | Round 2 theo v1 | Đổi vai → annotator, chốt team-gold | Đổi vai → Reviewer, Phiếu QC 2 |
| 12:10–12:20 | Task 7 | Slide 1 (dữ liệu) | Slide 1 (pre-label) | Slide 3 (đồng thuận) | Slide 5 (quyết định) | Slide 2, 4 |
| 12:20–12:50 | Present | | Trình bày 4′ | | Trả lời hỏi đáp | |
| 12:50–13:00 | Nộp | Push repo | Exit ticket | Exit ticket | Exit ticket | Retro 3 câu |

---

## 6. Quy tắc buổi — cả nhóm

1. Mọi quyết định về quy tắc gán nhãn đều phải ghi lại.
2. Không sửa guideline bằng lời nói. Mọi thay đổi đi qua form. Sửa không qua form bị trừ 5 điểm.
3. Mọi kết luận phải có số liệu cụ thể. Không dùng "khoảng", "chắc là". Mỗi kết luận thiếu số liệu bị trừ 5 điểm.
4. Clip chưa có nguồn hợp lệ thì chưa gán.
5. Ảnh đưa ra ngoài thư mục nhóm (slide, form, Sheet chung) phải làm mờ biển số và mặt người, che toạ độ GPS (QCD-26).

---

## 7. Nếu trễ giờ

- **Task 0, mốc 10:05**: còn ≥ 8 clip hợp lệ thì làm tiếp với số đó, vẫn giữ đủ 2 overlap clip, ghi vào memo. Dưới 8 clip thì nhận gói dự phòng của coach — điểm thu thập tối đa 3/10. Sau 10:05 không thu thập thêm.
- **Task 3**: trễ quá 5′ thì bớt clip riêng (c09, c10 trước). **Không bao giờ bớt overlap clip**, không bớt Task 4 và Task 5.

---

## 8. Checklist nộp — ai chịu trách nhiệm

| # | File | Người |
|---|---|---|
| 1 | `sources.csv`, `contact_sheet.jpg`, `frames/` | P1 Huỳnh |
| 2 | `docs/guideline_v0.md`, `guideline_v1.md`, `changelog.md` | P5 Hương |
| 3 | `cvat_export/` (từng clip + team-gold) | P4 N.Q.Tùng |
| 4 | `docs/iaa_report.md` | P3 Q.Tùng |
| 5 | `docs/prelabel_report.md` | P2 Thái |
| 6 | `qc/edge_cases.csv`, `qc/change_requests.csv` | P5 Hương |
| 7 | `qc/qc2_sheet.csv`, `qc/decision.md` | P4 N.Q.Tùng |
| 8 | `docs/present.md` → `present.pdf` | cả nhóm |
| 9 | `code/` | Huỳnh, Thái, Q.Tùng, N.Q.Tùng |
