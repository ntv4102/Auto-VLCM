# Bản sửa auto_vlcm — 2026-11-29

## Bản v3 (Khắc phục Hồi sinh & Chạy về bãi train)

1. **Hồi sinh Cách 2 (Không cần ảnh mẫu):**
   - Tự động nhận diện nhân vật chết qua vùng thanh máu HP ở góc trên bên trái (máu về 0 / mất pixel đỏ) kết hợp nhân vật đứng yên.
   - Click tự động vào tọa độ nút Hồi Sinh an toàn / Về thành (mặc định theo tỷ lệ chuẩn `46% ngang, 58% dọc`).
   - Thêm ô chỉnh tỷ lệ tọa độ Hồi Sinh và nút `🧪 Thử Click Nút Hồi Sinh` ngay trên giao diện để kiểm tra chuột ảo có bấm trúng nút trong game không.
2. **Khắc phục lỗi về thành tự động bấm auto (Z) chứ không chạy về bãi train:**
   - Khi đang kích hoạt quy trình quay lại bãi train (`is_navigating_to_train`): **KHÓA TOÀN BỘ** việc gửi phím `Z` (tự đánh), **KHÓA** việc click bảng nhiệm vụ (`qx, qy`), **KHÓA** spam skill.
   - Khi ở chế độ Train Bãi (bật `auto_return_train` và không bật `auto_daily`): Bot **KHÔNG BAO GIỜ** click vào dòng nhiệm vụ (`qx, qy`) để nhân vật không bị kéo đi làm quest lung tung.
   - Hỗ trợ điền chuẩn xác 2 ô số riêng biệt (ô X và ô Y) trên bản đồ `M`, bấm nút Đi và gửi phím `Enter`.
   - Sau khi nhân vật di chuyển tới bãi train xong xuôi, bot mới bật lại tự đánh (phím `Z`) và xoay tua combo skill.
3. **Thêm phím tắt & nút thao tác khẩn cấp:**
   - Phím tắt toàn cục **`F8`** (hoặc nút `🏃 Chạy Về Bãi Train Ngay` trên giao diện): Cho phép kích hoạt lệnh mở map/truyền tống chạy về bãi train ngay lập tức bất cứ lúc nào.
   - Nút `🧪 Thử Mở Map & Điền Tọa Độ`: Kiểm tra chuột ảo điền tọa độ trên bản đồ M có chuẩn chưa.
   - Tùy chọn `[x] Tự chạy về bãi train khi bấm Bắt Đầu [F9]`: Giúp người chơi khi đứng ở thành bấm F9 là bot tự chạy ra bãi train trước.

## Bản v2

1. **Gán phím bơm máu/mana ngay trên giao diện.** Thêm ô "Phím máu", "Phím mana" và "Chu kỳ bơm (giây)"; không cần sửa `config_vlcm.json` bằng tay nữa. Nhãn cũ "Bơm Máu [1] / Bơm Mana [2]" gây hiểu nhầm đã được bỏ.
2. **Đếm vòng nhiệm vụ ngày đã có logic thật.** Khi auto bấm nút hoàn thành/trả nhiệm vụ nhận diện bằng ảnh mẫu (tên file chứa `hoanthanh`, `hoan_thanh`, `tra_nhiem`, `tranhiem` hoặc `complete`), bộ đếm tăng 1, nhật ký báo tiến độ `x/20`, và auto tự dừng khi đủ số vòng tối đa. Có chống đếm trùng cùng một hộp thoại (cách nhau tối thiểu 8 giây). Chưa có ảnh mẫu thì nhật ký vẫn cảnh báo rõ.
3. **Nhật ký an toàn theo luồng (thread).** Trước đây vòng lặp auto ghi nhật ký thẳng vào giao diện từ luồng nền — Tkinter không an toàn khi làm vậy và có thể treo/lỗi trên Windows. Nay nhật ký đi qua hàng đợi và được in từ luồng giao diện.
4. **Nút bấm tự về trạng thái chờ khi vòng lặp tự kết thúc** (đủ vòng nhiệm vụ ngày, cửa sổ game đóng...), thay vì vẫn hiện "ĐANG CHẠY".

Phần còn cần bạn: ảnh mẫu nút hoàn thành/trả nhiệm vụ (`templates/npc_hoanthanh.png`) và nút hồi sinh (`templates/hoi_sinh.png`) để đếm vòng + hồi sinh chạy thật; và chạy thử trên Windows/game thật.

## Bản v1

Bản này sửa các lỗi đã kiểm chứng trực tiếp trong `auto_vlcm_master.py` (bản chính chạy bằng `Chay_Auto_Pro.bat`). File gốc bạn gửi không bị đụng vào.

## Đã sửa

1. **Skill đã chọn không còn bị ghi đè khi mở app.** Trước đây, lúc khởi động giao diện gọi hàm đổi môn phái và ghi đè `selected_skills` trong `config_vlcm.json` về combo mặc định `["1","2","3"]` — lựa chọn `["3"]` hiện tại của bạn sẽ mất mỗi lần mở. Nay chỉ khi bạn tự đổi môn phái trên giao diện thì combo mới đặt lại mặc định.
2. **Bấm F9 nhiều lần không còn tạo nhiều vòng lặp chạy chồng nhau.** Trước đây phím F9 gọi thẳng hàm bắt đầu mà không kiểm tra trạng thái, bấm hai lần sẽ chạy hai vòng lặp và nút dừng chỉ dừng vòng mới nhất. Nay nếu auto đang chạy, lệnh bắt đầu sẽ bị bỏ qua kèm thông báo trong nhật ký.
3. **Nhãn phím đánh quái trên giao diện sửa từ "Phím A" thành "Phím Z"** cho khớp với phím engine thực tế gửi (trong code có ghi chú Z là tự đánh, A là bế quan).
4. **Bơm máu/mana: không còn "bật mà không chạy".** Trước đây phần này trong vòng lặp chỉ là dòng chú thích. Nay tool gửi phím bơm theo `hp_key` / `mp_key` trong `config_vlcm.json` mỗi `potion_delay` giây. Hai trường này đang để trống vì các bản cũ mâu thuẫn nhau (bản background dùng phím 1/2, nhưng ở bản master 1–5 là phím skill) nên không tự đoán phím của bạn. Nếu bạn bật bơm máu/mana mà chưa gán phím, nhật ký sẽ cảnh báo rõ lúc bắt đầu.
5. **Thêm `requirements.txt`** (trước đây project chưa có): bản master cần `pywin32`, `opencv-python`, `numpy`, `pynput`; các bản cũ cần thêm `pyautogui`, `mss`, `Pillow`.
6. **Sửa `HUONG_DAN.txt`**: file hướng dẫn cũ nhắc `Auto_MongKiemHiep.bat` không tồn tại trong project; nay chỉ đúng `Chay_Auto_Pro.bat` (master) / `Chay_Auto.bat` (background).

## Cần bạn xác nhận để sửa tiếp

- **Phím bơm máu/mana:** bạn gán máu/mana vào phím nào trong game (ví dụ F1/F2)? Cho mình biết, mình điền sẵn `hp_key`/`mp_key`, hoặc bạn tự sửa hai trường đó trong `config_vlcm.json`.
- **Đếm 20 vòng nhiệm vụ ngày:** bản master có ô bật và số vòng tối đa nhưng engine chưa đếm. Đếm đúng cần biết khi nào một vòng kết thúc — cách chắc chắn là nhận diện nút NPC "Hoàn thành/Trả nhiệm vụ". Thư mục `templates/` hiện chưa có ảnh mẫu nào khớp nút NPC hay nút hồi sinh (`hoi_sinh`). Bạn chụp giúp ảnh nút trả/hoàn thành nhiệm vụ và nút hồi sinh khi nhân vật chết (có thể dùng bản `auto_vlcm_vision.py` phím F6 để khoanh vùng chụp), gửi mình, mình gắn nhận diện + đếm vòng vào.
- Trong lúc chưa có ảnh mẫu, nếu bạn bật "nhiệm vụ ngày" thì nhật ký sẽ cảnh báo là phần đếm vòng chưa hoạt động, thay vì im lặng như trước.

## Đã kiểm tra

- `auto_vlcm_master.py` sau sửa qua kiểm tra cú pháp Python (`py_compile`) thành công.
- Chưa chạy thử trên Windows/game thật được từ phía mình (máy mình không có cửa sổ game của bạn), nên cần bạn chạy thử: mở app kiểm tra skill đã chọn còn nguyên, bấm F9 hai lần xem nhật ký có báo bỏ qua lần hai không.
