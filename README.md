# Bảo trì luật chất lượng dữ liệu trên NYC Yellow Taxi

Phiên bản v3.0. Đợt chạy ngày 12/12/2026. Xem [bảng so sánh](results/baseline_results.csv), [từng nhóm](results/by_scenario.csv), [quy tắc và điều kiện SQL](results/dq_rules.csv) và [nhật ký kiểm tra](experiment_logs/checks.txt).

## Lấy mã nguồn và kiểm tra kết quả

Dùng **Code → Download ZIP** trên GitHub, giải nén và mở Terminal tại thư mục chứa `README.md` và `verify.py`. Nếu đã cài Git, bạn cũng có thể lấy mã nguồn bằng hai lệnh sau.

```sh
git clone https://github.com/NguyenKhoa311/adaptive-data-quality-rule-maintenance.git
cd adaptive-data-quality-rule-maintenance
```

Với Python 3.13, chạy ba lệnh sau để đối chiếu dữ liệu kiểm thử, nhật ký và các chỉ số đã lưu. Bước này dùng thư viện chuẩn Python, chạy ngoại tuyến và không cần Git, DuckDB hay khóa API.

```sh
python3 verify.py
python3 verify_extension.py
python3 verify_sensitivity.py
```

Mỗi chương trình in kết quả `PASS` khi kiểm tra thành công. Chạy Python ở chế độ mặc định để giữ các phép kiểm tra `assert`.

## Tính lại từ dữ liệu Parquet

Các lệnh bên dưới dành cho macOS và Linux, chạy tại thư mục chứa README. Cần Python 3.13, curl, shasum, kết nối mạng và khoảng 1 GB dung lượng trống. Lệnh đầu tải bốn tệp Parquet của TLC nếu còn thiếu. Các lệnh sau cài DuckDB 1.3.2 vào môi trường riêng và tạo lại kết quả. Dùng thư mục giải nén mới nếu muốn giữ nguyên các tệp trong `results/` và `experiment_logs/`.

```sh
sh download.sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python profile.py
.venv/bin/python benchmark.py
.venv/bin/python verify.py
.venv/bin/python extend.py
.venv/bin/python verify_extension.py
.venv/bin/python sensitivity.py
.venv/bin/python verify_sensitivity.py
shasum -a 256 -c evidence/SHA256SUMS
shasum -a 256 -c experiment_logs/replay.sha256
shasum -a 256 -c experiment_logs/extension.sha256
shasum -a 256 -c experiment_logs/sensitivity.sha256
```

Các hình đã có trong `results/`. Để vẽ lại, cài Pillow và chạy `figure.py`, `compare.py` với phông Arial hoặc DejaVu Sans. Ba tệp kiểm tra trong `experiment_logs/` đối chiếu lần lượt 11, 31 và 5 tệp CSV. Thay đổi cách xuống dòng có thể làm thay đổi mã SHA-256.

## Nguồn đã lưu

- [TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), bản chụp evidence/tlc.html. Bốn URL tải trực tiếp có trong download.sh và trang nguồn. Chọn Yellow, không hợp nhất lược đồ khi đọc. Khoảng thời gian tính theo tên tệp. Không lọc hoặc khử trùng lặp khi thống kê.
- [Yellow Trips Data Dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf), evidence/yellow.pdf, bản 05/11/2026, trang 1. Trường cbd_congestion_fee mô tả khoản phí vùng giảm ùn tắc của MTA từ 05/01/2025. Tháng phát hành cột và ngày áp dụng phí là hai mốc khác nhau. Tài liệu truy cập hồi cứu, không giả định nó đã có vào năm 2024. Dùng tệp thực tế để xác định kiểu cột.
- evidence/SHA256SUMS ghi SHA-256 của 6 tệp gốc. Nếu TLC thay đổi Parquet, mã dừng để tránh so sánh nhầm phiên bản.
- [Hợp đồng SIM-01](evidence/contract.md) chỉ áp dụng trên bản sao mô phỏng. Mã thanh toán 7 và 8 là ví dụ giả lập.
  
## Cách đọc kết quả

- data_profile.csv có một dòng cho mỗi cột của từng tệp. records lặp theo cột, chỉ cộng một lần mỗi tháng. Tỷ lệ thiếu tính theo toàn bộ tệp. Số giá trị phân biệt và các phân vị rời rạc loại NULL. schema_diff.csv đối chiếu từng cặp tháng liền kề, schema_results.csv ghi đánh giá riêng của R1 và phép so khớp chặt với tháng 11. Việc thêm cột phá vỡ so khớp chặt nhưng không vi phạm R1.
- raw_alerts.csv áp dụng cùng R2–R7 trên tất cả các dòng, đếm một lần trong any_alert dù trúng nhiều luật. Không quy mọi cảnh báo thành lỗi. R7 chỉ là ngưỡng sàng lọc. Trường tiền không bị bắt buộc không âm.
- scenarios.csv lưu phép biến đổi, nhãn, seed, nguồn và hành động mong đợi. Với mỗi tháng, lấy dòng có mã 1 hoặc 2, quãng đường 1–10 dặm, 1–6 khách, cờ Y/N, thời lượng 1–90 phút, tháng đón trùng tên tệp. Sắp theo hash(file_row_number,seed) rồi số dòng, không lấy lặp. Mỗi nhóm 1.000 dòng. data/test/ lưu 6 trường gốc và sau biến đổi. Số dòng nguồn tính từ 0. Các dòng đối chứng chỉ được coi là hợp lệ trong phạm vi thuộc tính đã sàng lọc. U thiếu nhãn được loại trước tính điểm.
- Static cố định P99 tháng 11, Refit thay bằng P99 tháng ngay trước trên quãng đường không âm hữu hạn. Contract chỉ sửa R2 theo SIM-01, giữ ngưỡng Static. Đề xuất có hỗ trợ của Codex trong lúc thiết kế, được mã hóa thủ công và kiểm thử bằng DuckDB. prompt.txt là mô tả đầu vào cho ví dụ, output.json ghi đề xuất. Không có lần suy luận API độc lập hoặc đánh giá năng lực LLM. validation.json và boundary_tests.csv ghi tiêu chí và kiểm tra ngoại lệ.
- Chấm từng dòng theo bất kỳ cảnh báo nào, nhãn 1 là lỗi tiêm, 0 là đối chứng hoặc thay đổi được chấp nhận. Precision = TP/(TP+FP), Recall = TP/(TP+FN), FPR = FP/(FP+TN), F1 = 2TP/(2TP+FP+FN). Ô trống khi mẫu số bằng 0. CSV dùng tỷ lệ 0–1. So sánh ba phương án trên cùng tập trong từng tháng. Tháng 12 thiếu B1 và U. Tháng 01 dùng kiểm chứng, tháng 02 để đánh giá. Có dùng chung họ kịch bản, thay dòng và tham số, nên đây là kiểm thử theo thời gian trong cùng thiết kế. Không suy rộng tỷ lệ lỗi hoặc hiệu quả ra toàn bộ NYC.
- Trên tháng 02, Static bỏ sót 833 lỗi nhân năm số dặm. Refit tìm thêm 3 nhưng báo sai thêm 50 chuyến dài. Contract giảm 1.000 FP vì ngoại lệ khớp với thay đổi quy định trong SIM-01, chưa giải quyết lỗi sai hệ số. Không dùng chỉ số này để kết luận LLM ưu việt.

## Phân tích bổ sung v3.0

- Cấu hình ở extension.json. Chạy extend.py sau benchmark.py. Mã đối chiếu SHA-256 của 11 CSV chính trước khi phân tích. Các phân tích về seed và cơ cấu mẫu được thiết kế sau khi đã xem kết quả chính. Chúng dùng lại dữ liệu tháng 02 và giữ nguyên ngưỡng gốc. Đây là phân tích khám phá, chưa cung cấp phép kiểm chứng độc lập trên một tập dữ liệu mới.
- [Bảng 4.4](results/baseline_results.csv) dùng các dòng holdout, seed 20261215. [Bảng 4.5](results/scenario_holdout.csv) đếm cảnh báo theo từng nhóm. Hàng U thiếu nhãn có cột scored=False, không tham gia TP, FP, FN, TN. [Hình 4.2](results/fpr_recall.png) so sánh trên cùng thang 0–100%.
- [Bảng 4.6](results/safety_gate.csv) chỉ dùng 7.000 ca có nhãn của tháng 01/2025. Mỗi ứng viên sửa độc lập một luật so với Static. Điều kiện chấp nhận là FP giảm, FN không tăng và mọi phép thử biên tương ứng đều đạt khi sửa R2. R7 được kiểm tra bằng hồi quy số lỗi, không dùng phép thử riêng của mã thanh toán. R7wide là phép thử giả định nới R7 đến 50 dặm, không thuộc thay đổi do SIM-01 phê duyệt. R2retro cho phép 7 vô điều kiện. R2wide cho phép 7–9 từ mốc hiệu lực. Ba bản sửa sai đều bị từ chối. Đây là phép thử trên ví dụ chủ động tạo, chưa đo phân phối lỗi của đề xuất từ LLM.
- [39 ca kiểm thử gốc](experiment_logs/boundary_tests.csv) là tích của 13 mã (NULL, −1, 0–9, 99) và 3 mốc (31/12/2024 23:59:59, 01/01/2025 00:00:00, thiếu). Mã 0–6 qua R2 ở cả ba mốc. Chỉ chấp nhận 7 khi xác định đã đến thời điểm hiệu lực. Các mã còn lại đều cảnh báo, gồm cả 8 cần xem xét. R6 kiểm tra thiếu thời gian độc lập. [Kiểm tra ứng viên](experiment_logs/extension/gate_boundary.csv) có 117 dòng vì chạy lại cùng 39 ca trên ba biến thể R2. [Chi tiết theo nhóm tháng 01](experiment_logs/extension/gate_groups.csv).
- [Năm seed](results/seed_results.csv) gồm lần chính và bốn lần lấy mẫu lại tháng 02, seed 20261216–20261219. Các seed có thể dùng lại một số dòng nguồn giữa các lần. Không gộp các lần chạy để tăng kích thước mẫu. [Tổng hợp](results/seed_summary.csv) dùng trung bình cộng, độ lệch chuẩn mẫu (điểm phần trăm) và khoảng min–max. Tỷ lệ lớp và số ca B1 cố định làm chênh lệch FPR của Static và Contract luôn bằng 1.000/3.000. Phép thử thay đổi tỷ lệ lỗi được trình bày riêng bên dưới.
- Nhật ký gốc ở experiment_logs/. Các phép thử bổ sung nằm ở experiment_logs/extension/, mỗi seed thêm có thư mục riêng. Tệp extension.sha256 ghi mã kiểm tra các CSV bổ sung. Dữ liệu đầu vào, ứng viên SQL và kết quả từng dòng cho phép kiểm tra lại độc lập.

## Nhãn và cách đọc kết quả v3

H1 và H2 trong báo cáo chỉ các giả thuyết. Các nhóm lỗi E1–E4 lần lượt là sai mã, quãng đường âm, đảo thời gian và sai hệ số đo. Bộ sinh gán nhãn trước khi chạy luật dựa trên phép biến đổi quy định trong SIM-01. B2 được gán nhãn 0 vì mô phỏng đặt đồng thời quãng đường và thời lượng nhất quán (hai phút mỗi dặm, làm tròn đến giây). Quãng đường được lấy đều từng 0,01 dặm trong khoảng 15–25 ở tháng 12 và 01, 16–26 ở tháng 02. E4 chỉ nhân sai số dặm, giữ thời lượng và nhãn 1 kể cả khi dưới ngưỡng. Không dùng ngoại lệ này để xác nhận tính hợp lệ của mọi chuyến xa ngoài thực tế.

Trên mẫu chính, 1.609 trong 3.000 ca hợp lệ bị Static cảnh báo. FPR 53,63% thuộc mẫu kiểm thử. Dữ liệu gốc gồm 14.367.509 dòng chưa có nhãn để xác định FPR. Trong bảng 4.6, bốn ứng viên được đặt trước để kiểm tra logic, chưa đánh giá các bản sửa độc lập do LLM tự sinh.

- [Bảng 4.7](results/boundary_groups.csv) chia 39 ca thành năm nhóm. Ba mốc là trước hiệu lực một giây, đúng hiệu lực và thiếu thời điểm đón. Mã 8 chưa duyệt tạo cảnh báo để chuyển xem xét.
- [Bảng 4.8](results/seed_summary.csv) dùng trung bình và độ lệch chuẩn mẫu với mẫu số 4 trên năm seed từ 20261215 đến 20261219. Độ lệch chuẩn là điểm phần trăm.
- [Bảng 4.9](results/sensitivity_summary.csv) tổng hợp [60 lần chấm](results/sensitivity.csv) trên các dự đoán đã cố định của tháng 02. Trong mỗi seed, sắp xếp từng nhóm theo SHA-256 của chuỗi seed|case_id, lấy các dòng đầu, không lặp trong từng mẫu. Danh sách dòng ở experiment_logs/sensitivity_ids.csv. Cả ba phương án dùng cùng mẫu. Có thể có dòng dùng chung giữa các cấu hình. Không dùng các mẫu phụ để chọn ngưỡng.
- Mỗi mẫu có 1.600 dòng. P01, P10 và P40 lần lượt có 16, 160 và 640 lỗi, chia đều giữa E1–E4. Nhóm hợp lệ được chia đều C, B1 và B2. P10_low_B1 giữ nguyên 160 lỗi và 480 ca B2 của P10, thay đúng 336 ca B1 bằng C, còn 144 ca B1 trong 1.440 ca hợp lệ. Tính chỉ số riêng từng seed rồi lấy trung bình. Nhóm U bị loại. Chỉ 16 lỗi ở cấu hình 1% nên thận trọng với ước lượng Recall.
- [Tám tình huống hành động](evidence/action_cases.csv) dùng hai nguồn giả lập cùng thẩm quyền. Áp dụng tài liệu đã đến ngày hiệu lực. Nếu thiếu nguồn đang hiệu lực hoặc nguồn xung đột thì REVIEW. Nếu cột bổ sung tương thích hoặc nguồn phủ nhận mã mới thì KEEP. Nếu mã mới được cho phép thì REVISE. Hai ca xung đột đảo thứ tự nguồn. Cả tám [quyết định](results/action_checks.csv) khớp nhãn kỳ vọng định trước trên đầu vào có cấu trúc. Kết quả chỉ xác nhận logic chính sách ở các ca đã thử. Thử nghiệm chưa đánh giá khả năng LLM đọc văn bản phi cấu trúc, tự nhận ra mâu thuẫn hay xác định độ tin cậy của nguồn. Phần này tách khỏi 39 ca R2 và bốn ứng viên ở Bảng 4.6.
- Chạy sensitivity.py sau extend.py. Dùng verify_sensitivity.py để kiểm tra lại nhãn và các chỉ số trực tiếp từ nhật ký. Tệp experiment_logs/sensitivity.sha256 xác thực 5 CSV mới.
