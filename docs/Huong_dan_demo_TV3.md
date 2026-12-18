# Thành viên 3 — Kịch bản demo phục hồi MySQL

## Trước khi trình bày

Mở **Demo.bat** ở thư mục gốc và đợi trình duyệt tải xong
http://127.0.0.1:8765/. Máy chủ chạy nền nên cửa sổ lệnh có thể tự đóng.
Mở lại Demo.bat khi đang chạy sẽ giữ nguyên phiên hiện tại. Khi kết thúc, mở
**Stop_Demo.bat** để tắt máy chủ và dọn dữ liệu tạm. Trên máy khác, xem
[hướng dẫn cài đặt](../recovery/README.md).

Nếu thấy **Connection lost** hoặc **Failed to fetch**, mở Demo.bat rồi tải lại
trang bằng Ctrl+F5. Trình duyệt chỉ tự thử đọc trạng thái, không tự lặp thao tác
thay đổi dữ liệu. Sau khi khởi động một phiên mới, bấm Full backup lại.

**Full backup** tạo file SQL của bookstore_db. **Restore copy** nạp file đó
vào bản sao bookstore_test_… rồi so sánh với dữ liệu gốc. Mỗi lần chỉ chọn một
lỗi. Chờ trạng thái **Verified** trước khi chuyển sang lỗi tiếp theo.

## Chế độ sáng tối và so sánh kết quả

- Góc phải phía trên có ba biểu tượng. Mặt trời chọn giao diện sáng, mặt trăng
  chọn giao diện tối, màn hình dùng cài đặt của hệ điều hành. Trình duyệt ghi
  nhớ lựa chọn này.
- Sau khi chạy **Restore copy**, bấm **Compare restore** dưới bảng kiểm tra.
  Cột **Before** là dữ liệu trên màn hình trước khi bấm phục hồi. Cột **After**
  cho biết kết quả đã kiểm chứng. Các dòng thay đổi được tô màu và in đậm.
- Vào **Activity**, lọc **Restores** rồi bấm **Compare** ở lần cần xem.
  Trình duyệt lưu tối đa 25 bản so sánh. Các lần phục hồi trước khi cập nhật,
  trên thiết bị khác hoặc không có đủ dữ liệu sẽ không có nút này. Có thể
  lọc riêng các lần sao lưu, mô phỏng, PITR hoặc thao tác thất bại.
  **Export CSV** luôn xuất toàn bộ lịch sử.

## Trình tự demo khoảng 4 phút

1. **Giới thiệu.** Chỉ vào nguồn có 75.005 dòng và 5 bảng. Bấm Full backup rồi
   Restore copy. Chỉ cho lớp thấy tên đích khác tên nguồn trước khi xác nhận.
   Chờ năm bảng khớp và hai chỉ số toàn vẹn đều bằng 0.
2. **Xóa một dòng.** Chọn Delete a record. Bảng order_details giảm từ 40.000
   xuống 39.999 dòng. Tổng tiền một đơn hàng không còn khớp vì thiếu chi tiết.
   Bấm Restore copy.
3. **Cập nhật sai.** Chọn Change an order total. Đơn số 1 tăng từ 313.352 lên
   313.353. Số đơn vẫn là 20.000. Bấm orders để chỉ ra hai mã SHA-256 khác
   nhau dù cấu trúc bảng vẫn khớp. Đóng hộp thoại rồi phục hồi.
4. **Xóa bảng.** Chọn Drop a table. Bảng order_details mất hẳn, còn 35.005
   dòng. Hai truy vấn kiểm tra không chạy được do thiếu bảng. Giải thích vì
   sao không được ghi kết quả là 0. Phục hồi lại.
5. **Mất cơ sở dữ liệu.** Chọn Drop the database. Cả 5 bảng của bản sao biến
   mất. Restore copy tạo lại cơ sở dữ liệu rồi nạp dữ liệu. Nguồn vẫn đủ
   75.005 dòng.
6. **PITR.** Chọn Point-in-time → Run PITR demo. Kho có 21 cuốn, nhập thêm 5
   thành 26 rồi bị cập nhật sai thành 0. Khôi phục bản sao lưu chỉ lấy lại 21.
   Phát lại binary log đến trước giao dịch sai thì lấy lại đúng 26. Chương
   trình tự đọc vị trí log trong từng lần chạy.
7. **Kết luận.** Mở Activity rồi Export CSV. Bảng trong báo cáo dùng số đo
   của lần chạy tự động riêng nên thời gian trên màn hình có thể khác.

## Lời trình bày bằng tiếng Anh

I am responsible for database recovery and failure simulation. We created a
separate MySQL test database from a full backup of our bookstore. I will
demonstrate four incidents and verify the recovery after each one.

The incorrect update is particularly useful. The orders table still contains
twenty thousand rows, yet one total is wrong. The changed checksum and the
order reconciliation both reveal the error. After recovery, all five tables
match the source again.

Finally, a full restore returns the stock to twenty-one. We also need to
preserve the five books received after the backup. By replaying the binary
log up to the start of the incorrect transaction, we recover twenty-six books.
This demonstrates why the recovery point matters.

## Câu hỏi dễ gặp

- **Tại sao không chỉ dùng ROLLBACK?** Các lệnh cập nhật và xóa dòng đã
  commit. Các lệnh DROP trong demo cũng không thể hoàn tác bằng ROLLBACK
  thông thường.
- **Làm sao biết phục hồi đúng?** So số dòng từng bảng, SHA-256 theo thứ tự
  khóa chính, định nghĩa bảng và hai truy vấn nghiệp vụ. Mã của file SQL
  dùng để kiểm tra file có thay đổi sau khi sao lưu.
- **Có mất thay đổi mới không?** Full restore chỉ về thời điểm sao lưu. Trong
  ví dụ PITR, các giao dịch từ điểm dừng trở đi bị loại. Muốn giữ giao dịch
  hợp lệ sau sự cố cần phân tích và phát lại có chọn lọc.
- **Giới hạn là gì?** Một người vận hành, một file log và dữ liệu giả lập.
  Chương trình biết ranh giới giao dịch vì tự tạo sự cố. Trong thực tế cần
  giữ đủ chuỗi log và điều tra để tìm điểm dừng.
- **Làm lại bảng kết quả thế nào?** Mở PowerShell trong thư mục dự án, chạy
  `.\Demo.bat --check`. Kết quả mới nằm trong backups/demo/trial_….
  [Bảng dùng trong báo cáo](recovery/recovery.csv) nằm riêng trong docs.
