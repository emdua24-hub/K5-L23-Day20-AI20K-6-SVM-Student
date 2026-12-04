# Changelog guideline

Mỗi dòng thay đổi ghi kèm mã form (`cr_id`). Không sửa quy tắc mà không có form.

## v1 — 11:50
Nguồn bất đồng: IAA v0 trên overlap clip `c01`, `c02` (Task 4) + edge case P1 gửi sau khi gán `c01`–`c04`.

| # | Thay đổi | Lớp ảnh hưởng | cr_id | Số track phải sửa lại | Status |
|---|---|---|---|---|---|
| 1 | `lane` và `stop_line` bị che: vẽ xuyên qua vật che, giữ liền 1 track, `occluded_by_vehicle = true`. Che > 5 frame thì đóng track | `lane`, `stop_line` | CR-6-01 | ~6 (c01, c02) | chờ coach |
| 2 | `drivable` chỉ vẽ phần mặt đường nhìn thấy, cắt lõm quanh xe/người, không đoán đường dưới xe. Mặt đường bị chia thành nhiều mảng rời: mỗi mảng 1 track. `lane`/`stop_line` được chồng lên `drivable`. Chiều vẽ polyline: `lane` gần→xa, `stop_line` trái→phải | `drivable`, `lane`, `stop_line` | CR-6-02 | 4–6 (c01, c02) | chờ coach |
| 3 | Chỉ gán `traffic_light`/`traffic_sign` áp dụng cho hướng xe đang đi. Không gán đèn/biển ngược chiều, đường cắt ngang, hoặc quay lưng về camera. `direction` theo hình bóng đèn, không theo màu | `traffic_light`, `traffic_sign` | CR-6-03 | 2–4 | chờ coach |
| 4 | Không gán `traffic_sign` cho bảng công trình, bảng quảng cáo, bảng hiệu, biển tư nhân — chỉ biển QCVN 41. Vật cản thi công không gán lớp riêng; biên `drivable` dừng tại chân vật cản | `traffic_sign`, `drivable` | CR-6-04 | 0–3 | chờ coach |
| 5 | Vệt trên mặt đường không chắc là vạch sơn (bóng xe, vệt nước, vệt dầu, mảng vá): không gán, ghi loại C. Chỉ gán `lane` khi có dấu hiệu là sơn | `lane` | CR-6-05 | 1 (c01) | chờ coach |
| 6 | `occluded_by_vehicle = true` cho mọi vật che, không phân biệt xe / ô dù / mái che / cành cây. Không sửa `cvat_labels.json` giữa buổi | cả 4 lớp có thuộc tính này | CR-6-06 | 0–2 | chờ coach |
| 7 | Biên của `drivable` nằm trên vạch biên đường, không lấy lề giữa vạch và tường bê tông / lan can. Clip không có vạch biên thì giữ quy ước hẻm ở §4.5 | `drivable` | CR-6-07 | 2–4 (c01, c02) | chờ coach |
| 8 | Không gán `traffic_sign`/`traffic_light` khi chiều rộng box < 20 px (không đọc được `sign_group`); ≥ 20 px mà không đọc được nhóm thì gán `sign_group = unclear` | `traffic_sign`, `traffic_light` | CR-6-08 | 4 (c01, P2) | chờ coach |

Ba ca v0 được chốt và chuyển lên §2/§3 của v1: vạch mờ, đèn-biển ngược chiều, vật che không phải xe.
Năm ca v0 còn lại giữ nguyên ở §4 vì chưa gặp trong 10 clip.

## v0 — 10:20
Bản đầu, chưa có thay đổi. Chốt 5 lớp, 5 quy tắc video, vùng không gán, 6 ca chưa rõ kèm quy ước tạm.
