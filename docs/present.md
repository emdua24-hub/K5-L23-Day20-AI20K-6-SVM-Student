# Khuôn present 5 slide (xuất ra present.pdf)

## 1 — Dữ liệu & pre-label
Nguồn 10 clip: 0 tự quay / 0 dashcam / 10 CC BY 4.0 (YouTube; 9 Hà Nội, 1 Hải Phòng; 8 ngày gồm 1 âm u mặt ướt, 2 đêm) · loại cảnh (1 clip có thể nhiều loại): đèn 5 · vạch rõ 4 · biển 3 · hẻm 2 · clip đã loại: không có (cả 10 clip đạt yêu cầu ở `raw/README.md` ngay từ đầu)
Dữ liệu: 10 clip × 20 frame = 200 frame, 5 fps, rộng 1280 px · overlap c01, c02 · kiểm `code/check_data.py`: QCD-25 0 lỗi, QCD-27 0 lỗi (0 frame trùng) · lỗi dữ liệu loại D ghi ở cột `note` của `sources.csv` (7/10 clip: đêm, mặt ướt phản chiếu, bóng đổ giống vạch, đầu xe che khung)
Model: heuristic + RANSAC, không có model · giữ 100% / sửa 0% / xoá 0%

## 2 — Quy trình & phân vai
7 bước: thu thập → guideline v0 → pre-label → gán độc lập → đo đồng thuận → xử lý bất đồng + v1 → kiểm tra + quyết định
Round 1: P1 Data lead kiêm A1 (c01, c02 overlap + c03, c04) · P2 A2 (c01, c02 + c05, c06) · P3 A3 (c01, c02 + c07, c08) · P4 Reviewer (c09 + kiểm chéo) · P5 Guideline owner (c10 + guideline/edge case/form)
Round 2 (Task 6, đổi vai): P1 → Reviewer · P2 → Guideline owner · P3 giữ annotator · P4 → annotator, chốt team-gold · P5 → Reviewer, chạy Phiếu QC 2
Quy mô: 14 task CVAT (8 clip riêng + 2 overlap × 3 người) · 200 frame · 22 file export · overlap clip ngồi tách nhau, không trao đổi đến Task 5
Quy ước chung: `code/cvat_labels.json` import qua tab Raw cho **mọi** task — khác label config là không đo được đồng thuận

## 3 — Đồng thuận v0 → v1
- Cùng bộ 3 người (`P1`, `P2`, `P3`) trên 2 overlap clip (`c01`, `c02` — 6 cặp so sánh, `code/iaa.py`):
  - **F1**: `drivable` **`0.720 → 0.975`** (`+0.255`) · `traffic_sign` **`0.333 → 0.778`** (`+0.445`) · `stop_line` **`0.670 → 0.864`** (`+0.194`) · `traffic_light` **`0.458 → 0.514`** (`+0.056`) · `lane` `0.864 → 0.765` (riêng cặp `c02 P1–P3` đạt Overall F1 **`0.983`**)
  - **Độ lệch vạch**: `2.44 px → 3.48 px` (**đạt ≤ 5 px** cả 2 vòng) · **Cohen's kappa TB**: **`0.694 → 0.862`** (`+0.168`; `traffic_light.direction` `0.237 → 1.000`)
  - **ID switch**: **`234 → 0`** (giảm 100% sau khi P2 gán bằng Track thật) · **Flicker (QCV-22)**: **`0 → 0`** trên cả 6 file

## 4 — 2 edge case + form
1. **`drivable` ở `c02`: F1 = 0.000** — P1 cắt lõm quanh taxi/xe máy, P3 vẽ khác → IoU TB `P1–P3` = 0.464, dưới ngưỡng 0.5 ở **cả 20 frame** nên không cặp nào khớp. Loại B (quy tắc thiếu, không phải gán sai). → `CR-6-02` (cắt lõm quanh xe, mặt đường chia mảng thì mỗi mảng 1 track) + `CR-6-07` (biên nằm trên vạch biên, bằng chứng `c10` f0–19: lề rộng 60–90 px, đo chân tường nhảy > 10 px/frame) → chờ coach
2. **`occluded_by_vehicle`: kappa = 0.000** (`lane`, N = 93) và **0.035** (`stop_line`, N = 24) — 3 người không cùng ngưỡng đánh "bị che"; `c01` f0–9 vạch bị xe buýt che, f9–17 stop_line bị xe máy đè. Loại B. → `CR-6-01` (vẽ xuyên qua vật che, giữ liền 1 track, che > 5 frame thì đóng track) → chờ coach
Tổng: 12 edge case · 8 form `CR-6-01`…`CR-6-08` · 0 form bị Reject

## 5 — Quyết định + bài học
- **Quyết định: Hold** — Sau khi P2 gán lại `c05_P2.xml` (12 track / 193 shape) và `c06_P2.xml` (7 track / 126 shape) bằng track thật, lấy mẫu chấm lại Phiếu QC 2 đạt **60 nhãn (≥ 60)**: `0` lỗi nặng, **`1/60 = 1.67%` lỗi chính** (`≤ 5%`, `S004` tại `c06_P2` track 2 f4 lỗi `QCV-22` flicker `occluded_by_vehicle`), `25` lỗi nhẹ (`QCV-23` giật `> 10 px`), `0` lỗi dữ liệu (`QCD-25/27`). Giữ **Hold** vì **8 form `CR-6-01`…`CR-6-08` đang chờ coach duyệt**.
- **Kết quả Round 2 & đối chiếu `team-gold` (`c01_gold.xml`, `c02_gold.xml` theo v1):** `ID switch` giảm từ **`234 → 0`**, `drivable` F1 tăng **`0.720 → 0.979`**, `traffic_sign` F1 tăng **`0.333 → 0.833`**, `Kappa TB` tăng **`0.694 → 0.888`**; riêng `c02_P4.xml` đã vẽ lại `drivable` theo `CR-6-02` + `CR-6-07` đạt **`F1 = 1.000`** với `c02_gold.xml`.
- **Việc cần làm để chuyển Release:** (1) Nhận duyệt 8 form `CR-6-01`…`CR-6-08` từ coach; (2) Sửa nốt 1 lỗi `QCV-22` trên `c06_P2` (`traffic_sign` track 2 f4–f5) và rà lại `traffic_light` / `stop_line` trên `c01_P2`, `c01_P3`.
- **Bài học cốt lõi:** Đo đồng thuận sớm (IAA v0) và kiểm chéo tự động (`check_track.py`) giúp phát hiện sớm lỗi hệ thống do **thiếu quy tắc** và **thao tác sai chế độ Track** (`234 → 0` ID switch sau khi sửa), đưa tỉ lệ lỗi chính từ `26.67%` (Rework) xuống `1.67%` (đạt ngưỡng `≤ 5%`).

Ảnh frame phải làm mờ biển số + mặt người, che toạ độ GPS (QCD-26).
