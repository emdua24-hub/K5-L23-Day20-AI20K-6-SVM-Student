# Báo cáo đồng thuận (IAA) — Nhóm 6 (SVM/Road)

Người phụ trách: P3 Đỗ Quang Tùng (MSSV 2A202603108)
Script đo: `code/iaa.py`
- Lệnh v0: `python code/iaa.py --dir cvat_export --clips c01 c02 --suffix _v0`
- Lệnh v1: `python code/iaa.py --dir cvat_export --clips c01 c02`

Overlap clip: `c01` (giao lộ có đèn, ban ngày — 20 frame), `c02` (giao lộ có đèn đỏ→xanh quanh frame 010, ban đêm — 20 frame).
Người gán: cùng bộ 3 người `P1`, `P2`, `P3` ở cả Round 1 (`v0`) và Round 2 (`v1`) — 6 cặp so sánh (`P1–P2`, `P1–P3`, `P2–P3` trên mỗi clip).

## Bảng tổng hợp v0 → v1

| Chỉ số | v0 (6 cặp) | v1 (6 cặp) | Thay đổi |
|---|---|---|---|
| F1 — `lane` | `0.864` (3 cặp `c01`) | `0.765` (3 cặp `c01`) | `-0.099` |
| F1 — `drivable` | `0.720` (6 cặp) | **`0.975`** (6 cặp) | **`+0.255`** |
| F1 — `traffic_light` | `0.458` (6 cặp) | **`0.514`** (6 cặp) | **`+0.056`** |
| F1 — `traffic_sign` | `0.333` (6 cặp) | **`0.778`** (3 cặp `c02`; `c01` 3/3 người đều `0` biển) | **`+0.445`** |
| F1 — `stop_line` | `0.670` (3 cặp `c01`) | **`0.864`** (3 cặp `c01`) | **`+0.194`** |
| Độ lệch đường vạch (px, đạt ≤ 5) | `2.44 px` (đạt ≤ 5 px) | `3.48 px` (đạt ≤ 5 px) | `+1.04 px` (vẫn đạt ≤ 5 px) |
| Cohen's kappa — chung (TB có trọng số) | `0.694` (N = 872) | **`0.862`** (N = 668) | **`+0.168`** |
| Cohen's kappa — `traffic_light.color` | `0.535` (N = 123) | `0.560` (N = 68) | `+0.025` |
| Cohen's kappa — `traffic_light.direction` | `0.237` (N = 123) | **`1.000`** (N = 68) | **`+0.763`** |
| Cohen's kappa — `lane.occluded_by_vehicle` | `0.000` (N = 93) | `0.356` (N = 67) | `+0.356` |
| Cohen's kappa — `stop_line.occluded_by_vehicle` | `0.035` (N = 24) | `0.257` (N = 26) | `+0.222` |
| ID switch (tổng / TB mỗi cặp) | `234` (`39.00`/cặp; `P1–P3 = 0`) | **`0`** (`0.00`/cặp) | **`-234` (giảm 100%)** |
| Flicker (QCV-22) | `0` (trên 6 file) | **`0`** (trên 6 file) | giữ `0` |

*(Các thuộc tính đạt `kappa = 1.000` ở cả v0 và v1: `drivable.surface`, `lane.line_color`, `lane.line_type`, `traffic_light.occluded_by_vehicle`, `traffic_sign.sign_group`, `traffic_sign.occluded_by_vehicle`; ở v1 tăng thêm `traffic_light.direction = 1.000`.)*

### Chi tiết từng cặp ở Round 1 (`v0`)

| Clip | Cặp | Overall F1 | `drivable` | `lane` | `stop_line` | `traffic_light` | `traffic_sign` | Lệch vạch (px) | Kappa TB | ID switch | Flicker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `c01` | `P1 vs P2` | `0.713` | `1.000` | `0.836` | `0.552` | `0.612` | `0.000` | `2.02` | `0.507` | `86` | `0 / 0` |
| `c01` | `P1 vs P3` | `0.674` | `0.950` | `0.794` | `0.842` | `0.653` | `0.000` | `2.87` | `0.671` | `0` | `0 / 0` |
| `c01` | `P2 vs P3` | `0.622` | `0.950` | `0.962` | `0.615` | `0.485` | `0.000` | `2.44` | `0.718` | `90` | `0 / 0` |
| `c02` | `P1 vs P2` | `0.559` | `0.710` | — | — | `0.000` | `1.000` | — | `1.000` | `29` | `0 / 0` |
| `c02` | `P1 vs P3` | `0.500` | `0.000` | — | — | `1.000` | `0.500` | — | `1.000` | `0` | `0 / 0` |
| `c02` | `P2 vs P3` | `0.411` | `0.710` | — | — | `0.000` | `0.500` | — | `1.000` | `29` | `0 / 0` |

### Chi tiết từng cặp ở Round 2 (`v1`)

| Clip | Cặp | Overall F1 | `drivable` | `lane` | `stop_line` | `traffic_light` | `traffic_sign` | Lệch vạch (px) | Kappa TB | ID switch | Flicker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `c01` | `P1 vs P2` | `0.781` | `1.000` | `0.833` | `0.909` | `0.542` | — (`0/0`) | `2.65` | `0.928` | `0` | `0 / 0` |
| `c01` | `P1 vs P3` | `0.708` | `0.950` | `0.667` | `0.842` | `0.542` | — (`0/0`) | `2.91` | `0.674` | `0` | `0 / 0` |
| `c01` | `P2 vs P3` | `0.881` | `0.950` | `0.794` | `0.842` | `1.000` | — (`0/0`) | `4.87` | `0.704` | `0` | `0 / 0` |
| `c02` | `P1 vs P2` | `0.667` | `1.000` | — | — | `0.000` | `0.667` | — | `1.000` | `0` | `0 / 0` |
| `c02` | `P1 vs P3` | `0.983` | `0.950` | — | — | `1.000` | `1.000` | — | `1.000` | `0` | `0 / 0` |
| `c02` | `P2 vs P3` | `0.667` | `1.000` | — | — | `0.000` | `0.667` | — | `1.000` | `0` | `0 / 0` |

## 3 chỗ đồng thuận thấp nhất (v0)
1. **`traffic_sign` (`F1 TB = 0.333`; `c01` frame 19 `P2 vs P3`: `F1 = 0.000`, `TP = 0, A = 2, B = 2`)** — Loại A: 3 người bất đồng về ngưỡng kích thước/độ rõ của biển báo xa và biển phụ (`c01`: P1 gán `0` shape, P2 gán `4` shape, P3 gán `30` shape; `c02`: P1 và P2 gán `20` shape, P3 gán `60` shape).
2. **`traffic_light` (`F1 TB = 0.458`; `c01` frame 15 `P2 vs P3`: `F1 = 0.000`, `TP = 0, A = 5, B = 4`; `c02` `P1–P2` và `P2–P3`: `F1 = 0.000`)** — Loại A + B: ở `c01`, số box đèn chênh lệch lớn do quy ước đèn phụ/đèn đếm ngược (`P1 = 43`, `P3 = 58`, `P2 = 78` shape) và `direction` có `kappa = 0.237`; ở `c02`, `P1–P3` khớp tuyệt đối (`F1 = 1.000`, `kappa = 1.000`) nhưng box đèn của `P2` lệch ngưỡng `IoU ≥ 0.5` ở cả 20 frame.
3. **`stop_line` (`c01` frame 11 `P1 vs P2`: `F1 = 0.000`, `TP = 0, A = 1, B = 2`), thuộc tính `occluded_by_vehicle` (`lane`: `kappa = 0.000`, `stop_line`: `0.035`) và `ID switch = 234` (`39.00`/cặp)** — Loại A + B: ở `c01`, 3 người chưa thống nhất ngưỡng đánh `occluded_by_vehicle = true` khi xe che một phần vạch; đồng thời file `_v0` của `P2` tạo track ID mới qua từng frame (`86 + 90 + 29 + 29 = 234` ID switch, trong khi `P1–P3 = 0` ở cả 2 clip). Ngoài ra `drivable` ở `c02` giữa `P1–P3` có `IoU TB = 0.464` (dưới ngưỡng `0.500` ở cả 20 frame → `F1 = 0.000`) do khác nhau cách vẽ quanh xe đứng trên đường.

## Nhận xét v0 → v1
- **Cải thiện mạnh sau khi áp dụng `guideline_v1.md` (CR-6-01…CR-6-08) và gán bằng Track thật:**
  - `ID switch` giảm **100%** từ `234` (`39.00`/cặp) xuống **`0`** (`0.00`/cặp) trên toàn bộ 6 cặp sau khi `P2` chuyển sang chế độ Track xuyên suốt; `Flicker (QCV-22)` giữ vững **`0`**.
  - `drivable` F1 tăng **`+0.255`** (`0.720 → 0.975`), đặc biệt cặp `c02` `P1–P3` tăng từ `0.000` lên `0.950` nhờ chốt quy tắc cắt lõm quanh xe và lấy biên theo vạch biên (`CR-6-02`, `CR-6-07`).
  - `traffic_sign` F1 tăng **`+0.445`** (`0.333 → 0.778`), `c01` cả 3 người đều thống nhất bỏ biển không hợp lệ (`0/0/0`), `c02` `P1–P3` đạt `1.000` nhờ `CR-6-03`, `CR-6-04`, `CR-6-08`.
  - `stop_line` F1 tăng **`+0.194`** (`0.670 → 0.864`) và độ lệch đường vạch trung bình đạt **`3.48 px ≤ 5 px`**.
  - `Cohen's kappa` trung bình có trọng số tăng **`+0.168`** (`0.694 → 0.862`), trong đó `traffic_light.direction` tăng từ `0.237` lên **`1.000`** (`CR-6-03`), `lane.occluded_by_vehicle` tăng `0.000 → 0.356`, `stop_line.occluded_by_vehicle` tăng `0.035 → 0.257` (`CR-6-01`, `CR-6-06`).
- **Điểm bất đồng còn lại ở v1 (cần lưu ý khi đối chiếu gold):**
  - `traffic_light` F1 mới đạt `0.514` (`+0.056`) vì ở `c02` đèn chính rộng `14.8 px < 20 px` nên `P2` bỏ theo `CR-6-08` (`0` shape) trong khi `P1` và `P3` vẫn giữ (`20` shape, khớp `F1 = 1.000`); ở `c01` `P2–P3` khớp `1.000` (`16/16` shape) còn `P1` giữ thêm 2 đèn ở xa (`43` shape).
  - `lane` F1 giảm `-0.099` (`0.864 → 0.765`) do ở `c01`, `P1` bỏ vạch sát xe buýt bên phải theo `CR-6-05` (`20` shape), `P2` giữ 1 phần (`28` shape) và `P3` giữ đủ 2 vạch (`40` shape).
