# Guideline v0 — Nhóm 6 (SVM/Road)

Phiên bản: v0 · Ngày: 2026-12-04 · Chủ guideline: P5 Đặng Thu Hương (MSSV 2A202603047)
Áp dụng cho: 10 clip × 20 frame trong `frames/`, định dạng export `CVAT for video 1.1`.
Label config dùng chung cho mọi task CVAT: `code/cvat_labels.json` (import qua tab **Raw** khi tạo task).

---

## 1. Lớp đã chọn (5 lớp) + lý do

| Lớp | Hình vẽ | Thuộc tính bắt buộc | Vì sao chọn |
|---|---|---|---|
| `lane` | polyline | `line_type` (solid/dashed/double/unclear), `line_color` (white/yellow/unclear), `occluded_by_vehicle` | Vạch làn là phần tử xuất hiện ở mọi clip; cũng là lớp dễ bất đồng nhất vì xe máy che liên tục → cần thiết để đo đồng thuận có ý nghĩa |
| `drivable` | polygon | `surface` (asphalt/concrete/dirt/unclear) | Các clip hẻm và đoạn vạch mờ gần như không có vạch để gán; `drivable` là lớp duy nhất còn gán được ở những cảnh đó |
| `traffic_light` | rectangle | `color` (red/yellow/green/off/unclear), `direction` (straight/left/right/pedestrian/unclear), `occluded_by_vehicle` | Quota bắt buộc ≥ 2 clip giao lộ có đèn. `color` là thuộc tính duy nhất đổi theo thời gian → dùng để đo flicker (QCV-22) và Cohen's kappa |
| `traffic_sign` | rectangle | `sign_group` (cam/nguy_hiem/hieu_lenh/chi_dan/phu/unclear), `occluded_by_vehicle` | Quota bắt buộc ≥ 2 clip nhiều biển báo. Model pre-label (COCO) chỉ biết `stop sign` → đây là chỗ đo "bỏ sót" rõ nhất ở Task 2 |
| `stop_line` | polyline | `occluded_by_vehicle` | Đi kèm giao lộ có đèn; vạch ngắn, dễ bị che → dùng để kiểm độ lệch polyline ≤ 5 px |

**Không gán**: xe máy, ô tô, xe tải, xe buýt, người đi bộ, người đi xe đạp, `road_curb`, `crosswalk`, `road_arrow`, `road_text`.
Khi xe hoặc người che một phần tử đường, **không** gán cái che, chỉ đánh `occluded_by_vehicle = true` trên phần tử bị che.

Số clip thực tế sau Task 0: đèn 5 (c01, c02, c06, c07, c08) · vạch rõ 4 (c05, c07, c09, c10) · nhiều biển 3 (c05, c08, c09) · hẻm không vạch 2 (c03, c04). Điều kiện: 8 ngày, 2 đêm (c02, c06).

---

## 2. Năm quy tắc cho video

1. **Giữ ID.** Một phần tử đường = một `track` = một ID duy nhất trong suốt clip. Không bao giờ dùng lại ID của track đã kết thúc cho một vật khác. Hai vạch song song là hai track riêng, không gộp.
2. **Bị xe máy che.** Phần tử vẫn còn trong cảnh nhưng bị che một phần hoặc toàn phần: **giữ nguyên track và ID**, đánh `occluded_by_vehicle = true` ở các frame bị che, vẽ hình theo vị trí suy ra được. Bị che liên tục **tối đa 5 frame (1 giây)** thì vẫn giữ ID cũ khi hiện lại. Che quá 5 frame thì kết thúc track cũ và mở track mới.
3. **Kết thúc một track khi** phần tử ra khỏi khung hình, hoặc bị che quá 5 frame liên tục, hoặc không còn phân biệt được do quá mờ hay quá xa. Đánh `outside = 1` tại frame đầu tiên phần tử không còn.
4. **Mở track mới khi** một phần tử lần đầu xuất hiện trong khung hình, hoặc khi không chắc phần tử vừa hiện lại có phải phần tử cũ không — khi đó mở track mới **và ghi một dòng vào `qc/edge_cases.csv`**.
5. **Đổi thuộc tính theo thời gian.** Chỉ `traffic_light.color` và các `occluded_by_vehicle` là thuộc tính thay đổi được (`mutable: true`). Chỉ đổi đúng tại frame mà ngoài thực tế đổi; các frame còn lại giữ nguyên giá trị. Không để thuộc tính nhảy qua lại giữa hai frame liền nhau (QCV-22). Thuộc tính còn lại (`line_type`, `line_color`, `surface`, `direction`, `sign_group`) đặt một lần cho cả track; nếu thấy phải đổi giữa clip thì thực ra là hai phần tử khác nhau → hai track.

**Cách vẽ**: vẽ ở keyframe rồi để CVAT nội suy các frame giữa; chỉ sửa frame bị lệch. Không vẽ lại từ đầu mọi frame. Hình không được nhảy quá 10 px giữa hai frame liền nhau nếu không do xe di chuyển (QCV-23).

---

## 3. Vùng không gán

- **Chữ giờ / tốc độ / toạ độ GPS in trên hình**: toàn bộ dải chữ do camera hành trình in lên. Không vẽ nhãn chạm vào dải này; phần tử đường bị dải chữ che thì coi như bị che và đánh `occluded_by_vehicle = true`.
- **Nắp capo, đầu xe, gương chiếu hậu**: dải dưới cùng của hình. Không gán `drivable` lên phần nắp capo; biên dưới của polygon `drivable` dừng tại mép nắp capo.
- **Vết bẩn, nước, vệt gạt mưa trên kính**: không gán phần tử đường mà chỉ nhìn ra được qua vùng mờ này. Nếu một clip bị bẩn quá nửa hình, ghi vào cột `note` của `sources.csv` (lỗi dữ liệu loại D).
- **Phản chiếu trên kính** (bảng đồng hồ, trần xe hắt vào kính): không gán.
- **Biển số xe và mặt người**: không gán. Vẫn là dữ liệu cá nhân — mọi ảnh frame đưa ra ngoài thư mục nhóm (slide, form, Sheet chung) phải làm mờ biển số, mặt người và che toạ độ GPS (QCD-26).

---

## 4. Ca còn chưa rõ (chờ bằng chứng ở Task 5)

1. **Vạch đứt (`dashed`)**: mỗi đoạn vạch là một track riêng, hay cả hàng vạch đứt là một polyline dài một track? Tạm quy ước: **một polyline chạy dọc cả hàng vạch đứt, một track**, `line_type = dashed`.
2. **Đèn đếm ngược số giây** đặt cạnh đèn tín hiệu: có phải `traffic_light` không? Tạm quy ước: **không gán**.
3. **Đèn bị cây hoặc xe tải che một nửa bóng đèn**, không đọc được màu: `color = unclear` hay giữ màu của frame trước? Tạm quy ước: **`unclear`**.
4. **Biển phụ gắn dưới biển chính**: một track chung với biển chính, hay track riêng `sign_group = phu`? Tạm quy ước: **track riêng, `sign_group = phu`**.
5. **Hẻm không có vạch, không rõ mép đường**: biên của polygon `drivable` lấy đến đâu khi hai bên là nhà dân? Tạm quy ước: **lấy đến mép phần mặt đường cứng xe chạy được, không tính bậc thềm nhà**.
6. **Vạch mờ gần như không thấy**: gán `line_type = unclear` hay bỏ không gán? Tạm quy ước: **bỏ không gán nếu không xác định được hướng vạch**; ghi vào `qc/edge_cases.csv` loại C.

Mỗi ca ở trên khi gặp thật trong clip phải được ghi vào `qc/edge_cases.csv` kèm clip và số frame, rồi gửi form (`qc/change_requests.csv`) để coach duyệt. **Không sửa guideline bằng lời nói** — sửa không qua form bị trừ 5 điểm.
