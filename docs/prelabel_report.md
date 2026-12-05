# Báo cáo pre-label

Clip chạy thử: `c01` (20 frame)

| Lớp | Model dùng | Chạy được? |
|---|---|---|
| traffic_light | traffic_light: pre-label bằng YOLO, vạch kẻ đường / biên đường (c10): heuristic + RANSAC, không có model | có |

## 10 track đầu
| Track | Lớp | giữ / sửa / xoá |
|---|---|---|
| 3 | traffic_light | giữ |
| 4 | traffic_light | giữ |
| 5 | traffic_light | giữ |

- Tỉ lệ (trên 3 track pre-label): giữ 100% · sửa 0% · xoá 0%
- Bỏ sót (model không nhận ra): 0 track → đã thêm vào `qc/edge_cases.csv`
- ID switch trước khi sửa: 0

## 3 chỗ model bỏ sót trên cảnh Việt Nam
1. Vạch sơn mờ, bong tróc, bị xe máy che hoặc bị bóng cây/bóng nhà đè: heuristic dựa vào
   "đỉnh sáng hơn nền" (thr 3.5-6.0) nên mất vạch ở các hàng này, RANSAC không đủ số hàng
   (min_rows) và frame bị bỏ trống hoặc khớp nhầm.
2. Đường không có vạch rõ hoặc vạch cong/nhiều làn chen nhau (ngã tư, hẻm, đường xe máy đi
   lấn làn): thuật toán chỉ khớp được đường thẳng x = m*y + c với dải độ dốc và vị trí
   hard-code cho c10, nên vạch cong hoặc nhiều vạch cùng dải bị nhận nhầm mà không báo lỗi.
3. Biên đường/lề không có ranh giới sáng-tối rõ (vỉa hè, lề đất, hàng quán lấn ra mặt đường,
   xe đỗ sát lề): bước tìm biên chọn điểm chênh sáng lớn nhất, không có ngưỡng tối thiểu,
   nên dễ chọn nhầm cạnh xe, biển hiệu, vật thể thay vì mép đường.

## Pre-label chốt cho Round 1 + lý do (2 dòng)
Heuristic cổ điển (đỉnh sáng theo hàng + RANSAC, làm mượt trung bình trượt 9 frame), không dùng model học sâu; người gán nhãn sửa tay toàn bộ trong CVAT.
Lý do: chạy nhanh, không cần dữ liệu huấn luyện và vạch kẻ đường khá đều nên có sẵn đường nền để sửa, còn các lỗi ở trên sẽ được đo bằng count_prelabel.py (giữ/sửa/xoá/bỏ sót) để quyết định có nâng lên model thật ở Round 2 hay không.
