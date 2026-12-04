# Báo cáo đồng thuận (IAA) — Nhóm 6 (SVM/Road)

Người phụ trách: P3 Đỗ Quang Tùng (MSSV 2A202603108)
Script đo: `code/iaa.py` (lệnh: `python code/iaa.py --dir cvat_export --clips c01 c02 --suffix _v0`)
Overlap clip: `c01` (giao lộ có đèn, ban ngày — 20 frame), `c02` (giao lộ có đèn đỏ→xanh quanh frame 010, ban đêm — 20 frame).
Người gán: `P1`, `P2`, `P3` (6 cặp so sánh: `P1–P2`, `P1–P3`, `P2–P3` trên mỗi clip).

## Bảng tổng hợp v0 → v1

| Chỉ số | v0 (6 cặp) | v1 (chờ Round 2) |
|---|---|---|
| F1 — `lane` | `0.864` (3 cặp `c01`) | |
| F1 — `drivable` | `0.720` (6 cặp) | |
| F1 — `traffic_light` | `0.458` (6 cặp) | |
| F1 — `traffic_sign` | `0.333` (6 cặp) | |
| F1 — `stop_line` | `0.670` (3 cặp `c01`) | |
| Độ lệch đường vạch (px, đạt ≤ 5) | `2.44 px` (đạt ≤ 5 px) | |
| Cohen's kappa — chung (TB có trọng số) | `0.694` (N = 872 cặp thuộc tính) | |
| Cohen's kappa — `traffic_light.color` | `0.535` (N = 123) | |
| Cohen's kappa — `traffic_light.direction` | `0.237` (N = 123) | |
| Cohen's kappa — `lane.occluded_by_vehicle` | `0.000` (N = 93) | |
| Cohen's kappa — `stop_line.occluded_by_vehicle` | `0.035` (N = 24) | |
| ID switch (tổng / TB mỗi cặp) | `234` (`39.00`/cặp; riêng `P1–P3 = 0`) | |
| Flicker (QCV-22) | `0` (trên cả 6 file) | |

*(Các thuộc tính đạt `kappa = 1.000` ở v0: `drivable.surface` (N=80), `lane.line_color` (N=93), `lane.line_type` (N=93), `traffic_light.occluded_by_vehicle` (N=123), `traffic_sign.sign_group` (N=60), `traffic_sign.occluded_by_vehicle` (N=60).)*

### Chi tiết từng cặp ở Round 1 (`v0`)

| Clip | Cặp | Overall F1 | `drivable` | `lane` | `stop_line` | `traffic_light` | `traffic_sign` | Lệch vạch (px) | Kappa TB | ID switch | Flicker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `c01` | `P1 vs P2` | `0.713` | `1.000` | `0.836` | `0.552` | `0.612` | `0.000` | `2.02` | `0.507` | `86` | `0 / 0` |
| `c01` | `P1 vs P3` | `0.674` | `0.950` | `0.794` | `0.842` | `0.653` | `0.000` | `2.87` | `0.671` | `0` | `0 / 0` |
| `c01` | `P2 vs P3` | `0.622` | `0.950` | `0.962` | `0.615` | `0.485` | `0.000` | `2.44` | `0.718` | `90` | `0 / 0` |
| `c02` | `P1 vs P2` | `0.559` | `0.710` | — | — | `0.000` | `1.000` | — | `1.000` | `29` | `0 / 0` |
| `c02` | `P1 vs P3` | `0.500` | `0.000` | — | — | `1.000` | `0.500` | — | `1.000` | `0` | `0 / 0` |
| `c02` | `P2 vs P3` | `0.411` | `0.710` | — | — | `0.000` | `0.500` | — | `1.000` | `29` | `0 / 0` |

## 3 chỗ đồng thuận thấp nhất (v0)
1. **`traffic_sign` (`F1 TB = 0.333`; `c01` frame 19 `P2 vs P3`: `F1 = 0.000`, `TP = 0, A = 2, B = 2`)** — Loại A: 3 người bất đồng về ngưỡng kích thước/độ rõ của biển báo xa và biển phụ (`c01`: P1 gán `0` shape, P2 gán `4` shape, P3 gán `30` shape; `c02`: P1 và P2 gán `20` shape, P3 gán `60` shape).
2. **`traffic_light` (`F1 TB = 0.458`; `c01` frame 15 `P2 vs P3`: `F1 = 0.000`, `TP = 0, A = 5, B = 4`; `c02` `P1–P2` và `P2–P3`: `F1 = 0.000`)** — Loại A + B: ở `c01`, số box đèn chênh lệch lớn do quy ước đèn phụ/đèn đếm ngược (`P1 = 43`, `P3 = 58`, `P2 = 78` shape) và `direction` có `kappa = 0.237`; ở `c02`, `P1–P3` khớp tuyệt đối (`F1 = 1.000`, `kappa = 1.000`) nhưng box đèn của `P2` lệch ngưỡng `IoU ≥ 0.5` ở cả 20 frame.
3. **`stop_line` (`c01` frame 11 `P1 vs P2`: `F1 = 0.000`, `TP = 0, A = 1, B = 2`), thuộc tính `occluded_by_vehicle` (`lane`: `kappa = 0.000`, `stop_line`: `kappa = 0.035`) và `ID switch = 234` (`39.00`/cặp)** — Loại A + B: ở `c01`, 3 người chưa thống nhất ngưỡng đánh `occluded_by_vehicle = true` khi xe che một phần vạch; đồng thời file `_v0` của `P2` tạo track ID mới qua từng frame (`86 + 90 + 29 + 29 = 234` ID switch, trong khi `P1–P3 = 0` ở cả 2 clip). Ngoài ra `drivable` ở `c02` giữa `P1–P3` có `IoU TB = 0.464` (dưới ngưỡng `0.500` ở cả 20 frame → `F1 = 0.000`) do khác nhau cách vẽ quanh xe đứng trên đường.

## Nhận xét v0 → v1
*(Đang chờ đủ 6 file Round 2 `c01_P1/P2/P3.xml` và `c02_P1/P2/P3.xml` theo `docs/guideline_v1.md` để chạy lại `python code/iaa.py --dir cvat_export --clips c01 c02` và cập nhật số liệu so sánh `v0 → v1`.)*
