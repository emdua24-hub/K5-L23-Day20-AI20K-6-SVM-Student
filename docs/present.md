# Khuôn present 5 slide (xuất ra present.pdf)

## 1 — Dữ liệu & pre-label
Nguồn 10 clip: 0 tự quay / 0 dashcam / 10 CC BY 4.0 (YouTube; 9 Hà Nội, 1 Hải Phòng; 8 ngày gồm 1 âm u mặt ướt, 2 đêm) · loại cảnh (1 clip có thể nhiều loại): đèn 5 · vạch rõ 4 · biển 3 · hẻm 2 · clip đã loại: không có (cả 10 clip đạt yêu cầu ở `raw/README.md` ngay từ đầu)
Dữ liệu: 10 clip × 20 frame = 200 frame, 5 fps, rộng 1280 px · overlap c01, c02 · kiểm `code/check_data.py`: QCD-25 0 lỗi, QCD-27 0 lỗi (0 frame trùng) · lỗi dữ liệu loại D ghi ở cột `note` của `sources.csv` (7/10 clip: đêm, mặt ướt phản chiếu, bóng đổ giống vạch, đầu xe che khung)
Model: … · giữ …% / sửa …% / xoá …%

## 2 — Quy trình & phân vai
7 bước: thu thập → guideline v0 → pre-label → gán độc lập → đo đồng thuận → xử lý bất đồng + v1 → kiểm tra + quyết định
Round 1: P1 Data lead kiêm A1 (c01, c02 overlap + c03, c04) · P2 A2 (c01, c02 + c05, c06) · P3 A3 (c01, c02 + c07, c08) · P4 Reviewer (c09 + kiểm chéo) · P5 Guideline owner (c10 + guideline/edge case/form)
Round 2 (Task 6, đổi vai): P1 → Reviewer · P2 → Guideline owner · P3 giữ annotator · P4 → annotator, chốt team-gold · P5 → Reviewer, chạy Phiếu QC 2
Quy mô: 14 task CVAT (8 clip riêng + 2 overlap × 3 người) · 200 frame · 22 file export · overlap clip ngồi tách nhau, không trao đổi đến Task 5
Quy ước chung: `code/cvat_labels.json` import qua tab Raw cho **mọi** task — khác label config là không đo được đồng thuận

## 3 — Đồng thuận v0 → v1
F1 … → … · kappa … → … · ID switch … → … · flicker … → …

## 4 — 2 edge case + form
1. **`drivable` ở `c02`: F1 = 0.000** — P1 cắt lõm quanh taxi/xe máy, P3 vẽ khác → IoU TB `P1–P3` = 0.464, dưới ngưỡng 0.5 ở **cả 20 frame** nên không cặp nào khớp. Loại B (quy tắc thiếu, không phải gán sai). → `CR-6-02` (cắt lõm quanh xe, mặt đường chia mảng thì mỗi mảng 1 track) + `CR-6-07` (biên nằm trên vạch biên, bằng chứng `c10` f0–19: lề rộng 60–90 px, đo chân tường nhảy > 10 px/frame) → chờ coach
2. **`occluded_by_vehicle`: kappa = 0.000** (`lane`, N = 93) và **0.035** (`stop_line`, N = 24) — 3 người không cùng ngưỡng đánh "bị che"; `c01` f0–9 vạch bị xe buýt che, f9–17 stop_line bị xe máy đè. Loại B. → `CR-6-01` (vẽ xuyên qua vật che, giữ liền 1 track, che > 5 frame thì đóng track) → chờ coach
Tổng: 12 edge case · 8 form `CR-6-01`…`CR-6-08` · 0 form bị Reject

## 5 — Quyết định + bài học
- **Quyết định: Hold** *(kèm yêu cầu Rework riêng `c05_P2`, `c06_P2`)* — Mẫu kiểm Phiếu QC 2 đạt **60 nhãn (≥ 60)**: `0` lỗi nặng, **`13/60 = 21.67%` lỗi chính** (`> 5%`, toàn bộ là `QCV-21` đứt ID trên `c05_P2` và `c06_P2` do mỗi frame 1 track riêng), `18` lỗi nhẹ (`QCV-23` giật `> 10 px`), `0` lỗi dữ liệu (`QCD-25/27`). Toàn lô giữ **Hold** vì **8 form `CR-6-01`…`CR-6-08` đang chờ coach duyệt** trước khi sửa đồng loạt ở Round 2.
- **Đối chiếu `team-gold` (`c01_gold.xml`, `c02_gold.xml` theo v1):** `P1_v0` sát chuẩn nhất (`c01` F1 = `0.959`, `c02` F1 = `1.000`, `0` ID switch); `P2_v0` có `76 + 29 = 105` ID switch so với gold do tạo track rời từng frame; `P3_v0` đạt `0` ID switch nhưng lệch quy ước `drivable` ở `c02` (`F1 = 0.000`) và gắn thêm biển xa/làn ngược chiều.
- **Rủi ro cần xử lý trước khi Release:** (1) Gán lại `P2` (`c01`, `c02`, `c05`, `c06`) bằng chế độ Track thật để xóa lỗi `QCV-21`; (2) Vẽ lại `drivable` ở `c01`, `c02` theo `CR-6-02` + `CR-6-07` và chốt ngưỡng biển xa theo `CR-6-08` sau khi coach duyệt.
- **Bài học cốt lõi:** Đo đồng thuận sớm (IAA v0) và kiểm chéo tự động (`check_track.py`) giúp phát hiện sớm lỗi hệ thống do **thiếu quy tắc** (`drivable` cắt quanh xe, ngưỡng `occluded_by_vehicle`) và **thao tác sai chế độ Track** (`234` ID switch + `21.67%` lỗi chính trên mẫu QC 2) — mọi quyết định bàn giao phải nói bằng số liệu cụ thể.

Ảnh frame phải làm mờ biển số + mặt người, che toạ độ GPS (QCD-26).
