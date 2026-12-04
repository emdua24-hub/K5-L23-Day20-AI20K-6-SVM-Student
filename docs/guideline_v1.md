# Guideline v1 — Nhóm 6 (SVM/Road)

Phiên bản: v1 · Ngày: 2026-12-04 · Chủ guideline: P5 Đặng Thu Hương (MSSV 2A202603047)
Dựa trên v0, sửa theo 6 form `CR-6-01` … `CR-6-06`. Thay đổi so với v0 đánh dấu **[CR-6-xx]**.
Nhật ký thay đổi: `docs/changelog.md`. Label config giữ nguyên `code/cvat_labels.json` — **không sửa giữa buổi**.

---

## 1. Lớp đã chọn (5 lớp)

| Lớp | Hình vẽ | Thuộc tính bắt buộc | Vì sao chọn |
|---|---|---|---|
| `lane` | polyline | `line_type`, `line_color`, `occluded_by_vehicle` | Có ở 10/10 clip; F1 v0 = 0.864, bất đồng chủ yếu khi xe che |
| `drivable` | polygon | `surface` | 2/10 clip là hẻm không vạch (c03, c04) — lớp duy nhất còn gán được ở đó; F1 v0 = 0.720 |
| `traffic_light` | rectangle | `color`, `direction`, `occluded_by_vehicle` | 5/10 clip có đèn (c01, c02, c06, c07, c08); F1 v0 = 0.458 — thấp thứ 2 |
| `traffic_sign` | rectangle | `sign_group`, `occluded_by_vehicle` | 3/10 clip nhiều biển (c05, c08, c09); F1 v0 = 0.333 — thấp nhất |
| `stop_line` | polyline | `occluded_by_vehicle` | Đi kèm 5 clip giao lộ; độ lệch polyline v0 = 2.44 px (đạt ≤ 5 px) |

**Không gán**: xe máy, ô tô, xe tải, xe buýt, người đi bộ, người đi xe đạp, `road_curb`, `crosswalk`, `road_arrow`, `road_text`.

**[CR-6-03]** Chỉ gán `traffic_light` và `traffic_sign` **áp dụng cho hướng xe đang đi**. Không gán đèn/biển của làn ngược chiều, của đường cắt ngang, hoặc đèn/biển quay lưng về phía camera.

**[CR-6-04]** Không gán `traffic_sign` cho bảng thông báo công trình, bảng quảng cáo, bảng hiệu cửa hàng, biển chỉ đường của tư nhân. Chỉ gán biển thuộc QCVN 41 (có viền và hình dạng chuẩn).

**[CR-6-08]** Không gán `traffic_sign` và `traffic_light` khi **chiều rộng box < 20 px** — không đọc được hình vẽ để xác định `sign_group`. Ghi một dòng vào `qc/edge_cases.csv` loại C. Rộng ≥ 20 px nhưng không đọc được nhóm biển thì vẫn gán, đặt `sign_group = unclear`.

---

## 2. Quy tắc cho video

1. **Giữ ID.** Một phần tử đường = một `track` = một ID duy nhất trong suốt clip. Không dùng lại ID của track đã kết thúc. Hai vạch song song là hai track riêng.

2. **Bị che.** **[CR-6-01]** `lane` và `stop_line` bị che: **vẽ xuyên qua vật che** theo hướng vạch thực tế, giữ liền một track, đánh `occluded_by_vehicle = true` ở các frame bị che. Che liên tục **> 5 frame (1 giây)** thì đóng track (`outside = 1`) và mở track mới khi hiện lại. Áp dụng giống nhau cho `lane` và `stop_line`.

   **[CR-6-02]** `drivable` thì **ngược lại**: chỉ vẽ trên phần mặt đường **nhìn thấy**, cắt lõm quanh xe và người, **không đoán** phần đường bị xe che.

   **[CR-6-07]** Biên của `drivable` **nằm trên vạch biên đường** (vạch biên trái và vạch biên phải), không lấy lề giữa vạch và tường bê tông hoặc lan can. Clip không có vạch biên thì lấy đến mép mặt đường cứng xe chạy được (§4.5).

   **[CR-6-06]** Dùng `occluded_by_vehicle = true` cho **mọi** trường hợp bị che, không phân biệt vật che là xe, ô dù, mái che hay cành cây. Hiểu tên thuộc tính là "bị che nói chung".

3. **Kết thúc một track khi** phần tử ra khỏi khung hình, bị che quá 5 frame liên tục, hoặc không còn phân biệt được. Đánh `outside = 1` tại frame đầu tiên phần tử không còn.

4. **Mở track mới khi** phần tử lần đầu xuất hiện, hoặc khi không chắc phần tử vừa hiện lại có phải phần tử cũ không — khi đó mở track mới **và ghi một dòng vào `qc/edge_cases.csv`**.

5. **Đổi thuộc tính theo thời gian.** Chỉ `traffic_light.color` và các `occluded_by_vehicle` là `mutable`. Chỉ đổi đúng tại frame ngoài thực tế đổi; không để nhảy qua lại giữa hai frame liền nhau (QCV-22). `line_type`, `line_color`, `surface`, `direction`, `sign_group` đặt một lần cho cả track; phải đổi giữa clip nghĩa là hai phần tử khác nhau → hai track.

6. **[CR-6-02] Mặt đường bị chia thành nhiều mảng rời** do xe chen nhau: **mỗi mảng một track `drivable` riêng**, không gộp thành một polygon. `lane` và `stop_line` được phép nằm chồng lên `drivable`, không vì thế mà tách `drivable`.

7. **[CR-6-02] Chiều vẽ polyline**: `lane` vẽ từ **gần ra xa**, `stop_line` vẽ từ **trái sang phải**. Chiều ngược nhau làm phép đo độ lệch polyline sai.

8. **[CR-6-03] `traffic_light.direction` theo hình bóng đèn, không theo màu.** Đèn tròn (kể cả đỏ) = `straight`; đèn mũi tên = theo hướng mũi tên.

9. **[CR-6-04] Vật cản thi công** (cọc, rào, lan can di động): không gán lớp riêng, nhưng biên `drivable` **dừng tại chân vật cản**.

**Cách vẽ**: vẽ ở keyframe rồi để CVAT nội suy; chỉ sửa frame bị lệch. Hình không nhảy quá 10 px giữa hai frame liền nhau nếu không do xe di chuyển (QCV-23).

---

## 3. Vùng không gán

- **Chữ giờ / tốc độ / toạ độ GPS in trên hình**: không vẽ nhãn chạm vào dải này; phần tử bị dải chữ che thì đánh `occluded_by_vehicle = true`.
- **Nắp capo, đầu xe, gương chiếu hậu**: biên dưới của `drivable` dừng tại mép nắp capo.
- **Vết bẩn, nước, vệt gạt mưa trên kính**: không gán phần tử chỉ nhìn ra được qua vùng mờ. Bẩn quá nửa hình thì ghi vào `note` của `sources.csv` (lỗi dữ liệu loại D).
- **Phản chiếu trên kính**: không gán.
- **[CR-6-05] Vệt trên mặt đường không chắc có phải vạch sơn** (bóng xe, vệt nước, vệt dầu, mảng vá đường): **không gán**, ghi một dòng vào `qc/edge_cases.csv` loại C. Chỉ gán `lane` khi thấy ít nhất một dấu hiệu là sơn: biên thẳng và sắc nét, màu trắng hoặc vàng đều, hoặc nối tiếp với đoạn vạch rõ ở frame khác.
- **Biển số xe và mặt người**: không gán. Ảnh đưa ra ngoài thư mục nhóm phải làm mờ biển số, mặt người, che toạ độ GPS (QCD-26).

---

## 4. Ca còn chưa rõ (chuyển từ v0, chưa gặp trong 10 clip)

1. **Vạch đứt (`dashed`)**: một polyline chạy dọc cả hàng vạch đứt, một track, `line_type = dashed`.
2. **Đèn đếm ngược số giây** cạnh đèn tín hiệu: không gán.
3. **Đèn bị che một nửa bóng đèn, không đọc được màu**: `color = unclear`.
4. **Biển phụ gắn dưới biển chính**: track riêng, `sign_group = phu`.
5. **Hẻm không rõ mép đường**: `drivable` lấy đến mép mặt đường cứng xe chạy được, không tính bậc thềm nhà.

Các ca đã chốt ở v1 (vạch mờ/không chắc là sơn, bị che, đèn-biển ngược chiều, bảng quảng cáo, vật che không phải xe) đã chuyển lên §2 và §3, không còn ở đây.

Gặp ca mới: ghi vào `qc/edge_cases.csv`, gán theo quy ước gần nhất, **không sửa guideline bằng lời nói** — sửa không qua form bị trừ 5 điểm.
