# SIM-01 · Hợp đồng giả lập cho bản sao Yellow Taxi
Ngày hiệu lực mô phỏng 01/01/2025 theo thời điểm đón khách. Phiên bản 1 cho phép mã thanh toán nguyên 0–6. Phiên bản 2 bổ sung duy nhất mã 7, mô phỏng thanh toán qua ví. Không áp dụng hồi tố. Mã 8 chưa có quyết định, chuyển duyệt riêng. Mã ngoài hai nhóm trên là lỗi khi được tiêm có chủ đích. Không áp dụng thay đổi cho dữ liệu thực của TLC.

Đơn vị đánh giá là phép biến đổi trong phạm vi trường được kiểm tra. Đối chứng giữ nguyên những trường đã sàng lọc. Chuyến dài 15–26 dặm được chấp nhận trong mô phỏng, bất kể phân vị. Thay đổi sai tỷ lệ đo vẫn là lỗi kể cả khi số đo sau biến đổi thuộc miền thông thường. Các cặp thời gian phải có thứ tự, cho phép hai mốc bằng nhau.

Chỉ xét duyệt bản sửa mã trên tháng 01 nếu giảm số FP, không tăng FN và không lọt mã 7 trước thời điểm hiệu lực. Không đổi các luật còn lại. Không tối ưu theo tháng 02.
