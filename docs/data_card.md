# Data Card — SCEMS Synthetic IoT Dataset V1.0

## Nguồn và phạm vi
- Đề thi CSE3051 CK05, trang 10: tự sinh có seed, 30 phòng, 8 tuần, 5 phút, lịch học và lỗi cảm biến.
- Đây là dữ liệu mô phỏng hoàn toàn, không chứa số đo thực tế hay định danh cá nhân; không có dữ liệu nội bộ trường. Không sử dụng mã nguồn dự án mẫu của giảng viên.
- Seed 2026; khoảng mô phỏng 05/10/2026 00:00 đến 30/11/2026 00:00 (không gồm mốc cuối), UTC+7. Timestamp là đầu kỳ đo; công suất là trung bình trong 5 phút.
- 3 tòa nhà, 10 phòng/tòa; 10 phòng nhỏ, 15 phòng vừa, 5 phòng lớn. Các thông số thiết bị là giả định, không phải thông số khảo sát.
- Dữ liệu UCI sau là nguồn tham khảo đề xuất, CHƯA được tải/phân tích hoặc dùng để hiệu chỉnh bản V1.0: https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction ; https://archive.ics.uci.edu/dataset/357/occupancy-detection ; https://archive.ics.uci.edu/dataset/864/room+occupancy+estimation . Không gọi V1.0 là hybrid đã hiệu chỉnh.

## Mô hình sinh
- Nhiệt độ ngoài trời có chu kỳ ngày, dao động theo ngày và nhiễu; dùng chung cho các phòng.
- Lịch học theo phòng/ngày, có hủy tiết, ngày cuối tuần ít hoạt động, số người thay đổi nhẹ và đến/rời phòng theo từng bước. Thiết bị có thời gian tắt trễ một mẫu bình thường.
- Công suất = tải nền + điều hòa theo duty cycle + đèn + tải khác theo số người + nhiễu. Điều hòa có tải phụ thuộc nhiệt độ; nhiệt độ phòng có quán tính; độ ẩm có nhiễu tương quan thời gian. Đây là mô hình giản lược, không phải mô phỏng HVAC được hiệu chuẩn.
- 300 khoảng sự kiện không chồng lấn trong một phòng; loại và số lượng trong config/simulation.json. 165 lãng phí (AC, đèn, sau giờ); 35 đột biến công suất; 80 lỗi dữ liệu/cảm biến; 20 đối chứng hoạt động ngoài lịch hợp lệ. Tổng sự kiện lỗi là 80, gồm drift, occupancy fault, missing, duplicate, invalid. Các lỗi được cố ý sinh.
- Dữ liệu sạch loại bản ghi thiếu (không điền), trùng và công suất âm; vẫn giữ cảm biến trôi, hiện diện sai, đột biến để phục vụ phát hiện. Không hiểu sensor_status=OK là bảo đảm đúng: các lỗi ẩn được giữ kín. Khoảng thiếu phải được nhận diện bằng thời gian, không được coi là 0 kWh.
- Nhãn đánh giá tách riêng; start_time inclusive, end_time exclusive. excess_energy_kwh là năng lượng tăng thêm so với công suất nền phản thực trong các sự kiện lãng phí, bằng 0 ở các loại còn lại. normal_power_kw là công suất mô phỏng trước khi chèn sự kiện, không phải giá trị đo thực.
- Sự kiện lãng phí có thể phát sinh bất kỳ lúc nào phòng trống và ngoài lịch, không nhất thiết nối tiếp tiết học. Các sự kiện extra class mô phỏng hoạt động ngoài lịch hợp lệ. Các loại sự kiện có cơ chế tương đối đơn giản, nên mô hình có thể đạt điểm cao hơn thực tế.

## Tập dữ liệu và đánh giá
- Train tuần 1–5, validation tuần 6–7, test tuần 8. Không shuffle theo dòng. Tập train có cả sự kiện bất thường; nếu huấn luyện mô hình one-class trên mẫu bình thường, chỉ sử dụng nhãn train để loại sự kiện, không đọc nhãn validation/test khi fit.
- Chọn ngưỡng bằng validation; test chỉ chạy sau khi đóng băng mô hình/ngưỡng. TV1 nên giữ riêng nhãn tuần 8. File ground_truth.csv chỉ dùng kiểm chứng, không phải feature đầu vào. Không dùng nhãn để tạo đặc trưng dự đoán.
- Đánh giá theo sự kiện, so khớp cùng phòng và khoảng thời gian, gộp cảnh báo trùng; phân biệt lãng phí, đột biến và lỗi dữ liệu. Không xem EXTRA_CLASS là lãng phí. KPI theo đề: Recall >=85% và <=1 false alarm/phòng/tuần, khoảng tin cậy tiết kiệm và 0 cảnh báo trùng. Chưa huấn luyện mô hình hoặc đo KPI AI.
- Kết quả kiểm tra cấu trúc ở data_quality_report.json. Số liệu ước tính lãng phí là ground truth mô phỏng, không phải điện đã tiết kiệm.
- Có thể xây dựng stress test bằng raw hoặc trích xuất khoảng lỗi từ events.csv; malformed_samples.csv chỉ chứa bản ghi trùng/âm, không chứa khoảng mất dữ liệu. Kiểm tra drift bằng các khoảng SENSOR_DRIFT trong dữ liệu sạch.

## Biểu giá điện
- Nguồn: Quyết định 2892/QĐ-BCT 31/10/2026, hiệu lực 01/11/2026; https://baochinhphu.vn/chi-tiet-bieu-gia-ban-le-dien-moi-ap-dung-tu-ngay-1-11-2026-102261104104434646.htm (kiểm tra 05/12/2026).
- Giá cơ sở giáo dục <=1 kV: 2030 đồng/kWh; >1 kV: 1901 đồng/kWh, chưa VAT. Chưa biết cấp điện áp và hợp đồng của trường; dùng 2030 làm kịch bản giả định giá hiện hành cho toàn kỳ mô phỏng, không phải hóa đơn lịch sử. Kỳ mô phỏng bắt đầu trước ngày hiệu lực; nếu cần tái dựng hóa đơn đúng lịch sử, phải bổ sung biểu giá trước 01/11.
- Có 5 bậc sinh hoạt để tham chiếu yêu cầu đề; không áp dụng vào ROI trường học trừ kịch bản giả định được ghi rõ. min_kwh/max_kwh biểu diễn ranh giới lượng điện tích lũy; tính phần điện từng bậc, không tính toàn bộ điện theo bậc cuối.

## Hạn chế và quản trị
- Không đủ cơ sở khẳng định hiệu quả ngoài môi trường mô phỏng; cần dữ liệu thực tế độc lập khi được phép.
- Chỉ lưu hiện diện theo phòng, không có tên/MSSV. Đề xuất xóa bản ghi cảm biến sau 90 ngày trong hệ thống thật (giả định thiết kế, cần phê duyệt); bản mô phỏng có thể tái sinh.
- Phiên bản thực thi tạo bộ CSV: Python môi trường Linux với NumPy 2.3.5, pandas 2.2.3. requirements-dataset.txt dùng NumPy 2.2.6 hỗ trợ Python 3.10 của người dùng; cần chạy lại validator khi tái sinh trên Windows. Không cam kết byte-identical giữa các phiên bản thư viện; bộ CSV phát hành được cố định trong ZIP.
