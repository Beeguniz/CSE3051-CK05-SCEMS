# TV4 — Handoff và tiêu chí nghiệm thu

## Phạm vi trong prototype hiện tại

Frontend vanilla HTML/CSS/JavaScript trong `frontend/`; không thêm runtime/dependency. Danh mục tòa nhà, phòng, lịch được tải từ CSV hiện có. `frontend/api.js` chỉ là REST transport tổng quát và chưa gọi endpoint nào vì API contract chưa được cung cấp.

## FE01–FE15

| FE | Sản phẩm/tiêu chí hoàn thành | Trạng thái hiện tại |
|---|---|---|
| FE01 | User Flow cho các vai trò/luồng và trạng thái dữ liệu | Có bản giả định trong `docs/tv4_user_flow.md`; cần TV1/nhóm xác nhận |
| FE02 | Wireframe/prototype cho các màn hình phạm vi | Có prototype điều hướng trong frontend; chưa có review/duyệt UI |
| FE03 | Dashboard dùng số liệu từ service/API, có loading/error/empty | Khung có metadata CSV và trạng thái; KPI năng lượng chờ TV2 |
| FE04 | Building View theo dữ liệu tòa/phòng | Có danh mục CSV; thuộc tính thiết bị là giả định dataset |
| FE05 | Room View có metadata, lịch và trạng thái telemetry | Metadata/lịch CSV có; telemetry chờ TV2 |
| FE06 | Biểu đồ chuỗi thời gian có đơn vị/tooltip/lọc và nguồn | Có vùng trống theo schema; chờ dữ liệu sensor/API |
| FE07 | Alert View theo detection, lọc và trạng thái xử lý | Có empty state; chờ TV3/API và quy tắc alert |
| FE08 | Frontend Services theo contract, lỗi/timeout/response mapping | Có generic transport; chưa tích hợp do thiếu contract TV2 |
| FE09 | Chat UI theo giao diện RAG, citations và lỗi | Có trạng thái unavailable; chờ schema/endpoint TV3 |
| FE10 | Weekly Reporting theo KPI/period được xác nhận | Có layout chờ dữ liệu; cần định nghĩa KPI/API |
| FE11 | ROI Dashboard theo công thức/đầu vào TV1 phê duyệt | Có layout/ghi rõ input thiếu; chưa tính ROI |
| FE12 | UI Test Report có evidence kiểm tra độc lập | Có checklist/chưa chạy trong `docs/tv4_ui_test_report.md` |
| FE13 | Poster PNG chứa mô tả sản phẩm/số liệu đã xác minh | Chưa xuất; cần nội dung cuối và nhận diện nhóm. Dataset facts chỉ có thể làm poster prototype |
| FE14 | Video MP4 demo luồng chạy có dữ liệu đúng nguồn | Chưa xuất; cần prototype được duyệt/ghi hình và dữ liệu đủ, hoặc cho phép video prototype |
| FE15 | Slide bảo vệ có kiến trúc, demo, kết quả đúng bằng chứng | Chưa xuất deck; cần quyết định format/template và các kết quả TV2/TV3/TV1 |

## Đầu vào để đóng các phần đang chờ

- TV1: repo/team conventions, tiêu chí nghiệm thu, lịch/mốc, người review độc lập; ROI ownership, công thức và assumptions.
- TV2: API base/auth/endpoints, request/response samples, schema, pagination/filter, error codes; quyền dùng dữ liệu sensor và tệp CSV đầy đủ.
- TV3: detection schema/results; alert lifecycle; RAG request/response, citations, source links and unavailable/error behavior.
- Nhóm: xác nhận vai trò người dùng, nhận diện/logo, format poster/video/slides, chấp thuận video prototype khi chưa có tích hợp.

## Ranh giới ROI

TV4 xây UI; TV1/nhóm cần sở hữu hoặc duyệt công thức nghiệp vụ, baseline, biểu giá áp dụng, VAT, CAPEX/OPEX và quy tắc quy kết khoản tiết kiệm. Data Card chỉ đưa giá điện kịch bản giả định và simulated waste ground truth; không dùng hai mục này làm ROI thực tế.

## Hạn chế của API scaffold

`requestJson(path)` yêu cầu caller cung cấp đường dẫn theo hợp đồng đã thống nhất và `window.SCEMS_API_BASE_URL` được cấu hình khi triển khai. Hiện không có endpoint mặc định, không tự gửi request, không xử lý schema cụ thể hoặc xác thực.
