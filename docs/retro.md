# Retro — P5 Đặng Thu Hương (MSSV 2A202603047)

**1. Chỉ số nào làm nhóm bất ngờ nhất, vì sao?**

`drivable` ở `c02`, cặp `P1–P3`: F1 = 0.000 trong khi `drivable` là lớp dễ nhất, F1 trung bình 6 cặp vẫn 0.720. Nhìn hai polygon thì chúng gần như chồng nhau, nhưng IoU trung bình chỉ 0.464 — dưới ngưỡng 0.500 ở **cả 20 frame**, nên không cặp nào được ghép và F1 rơi thẳng xuống 0. Bất ngờ ở chỗ nguyên nhân không phải ai gán sai, mà là guideline v0 không nói lề ngoài vạch biên có tính vào `drivable` không. Một câu thiếu trong quy tắc đủ làm một lớp mất sạch điểm đồng thuận.

Bất ngờ thứ hai: `ID switch = 234` nhưng cặp `P1–P3` = 0. Chênh lệch đó không phải do bất đồng mà do một người dùng sai công cụ — `c01_P2_v0.xml` có 159 track / 159 shape, tức mỗi frame một track riêng.

**2. Quy tắc nào trong guideline thay đổi nhiều nhất từ v0 sang v1?**

Quy tắc 2, "bị che". v0 viết chung một câu cho mọi lớp: giữ track, đánh `occluded_by_vehicle = true`, "vẽ hình theo vị trí suy ra được". Câu đó đọc được theo hai cách và áp cho cả 5 lớp.

v1 tách thành ba nhánh ngược nhau, qua 3 form:
- `CR-6-01`: `lane` và `stop_line` **vẽ xuyên qua** vật che, giữ liền một track, che > 5 frame mới đóng track.
- `CR-6-02`: `drivable` thì **ngược lại** — chỉ vẽ phần nhìn thấy, cắt lõm quanh xe, mặt đường chia mảng thì mỗi mảng một track.
- `CR-6-07`: biên của `drivable` nằm **trên vạch biên đường**, không lấy lề.

Lý do hai lớp xử lý ngược nhau: vạch sơn là vật liên tục nên suy ra được phần bị che; mặt đường bị xe đè thì không suy ra được gì.

**3. Nếu thu thập lại dữ liệu, nhóm sẽ thay đổi gì?**

- **Nguồn**: 10/10 clip đều là Creative Commons từ cùng một kênh YouTube, 9 clip Hà Nội. Lần sau phải có ít nhất 3–4 clip tự quay ở địa bàn khác, nếu không guideline chỉ đúng cho một kiểu đường.
- **Loại cảnh**: quota lệch — 5 clip có đèn nhưng chỉ 2 clip hẻm không vạch, trong khi `drivable` lại là lớp chọn *vì* hẻm. Lần sau cân lại theo lớp định đo, không theo cảnh nào dễ tìm.
- **Cách chọn overlap clip**: `c01` và `c02` đều là giao lộ có đèn. Chọn trùng loại cảnh làm `lane` chỉ đo được trên 3 cặp của `c01`, còn `c02` không có `lane` và `stop_line` nào. Lần sau chọn 2 overlap clip **khác loại cảnh** để mọi lớp đều có đủ 6 cặp.
- **Trước khi gán**: bắt buộc chạy `code/check_track.py lint` trên một clip thử của *từng người* ngay sau Task 1. Lỗi "mỗi frame một track" của P2 lộ ra sau 5 giây lint, nhưng nhóm chỉ phát hiện ở Task 6, khi đã mất 356 shape ở `c05`/`c06` và 210 shape ở 2 overlap clip.
