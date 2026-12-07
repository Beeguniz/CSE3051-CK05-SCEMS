import { getApiAvailability } from './api.js';

const root = document.querySelector('#view-root');
const notice = document.querySelector('#app-notice');
const breadcrumb = document.querySelector('#breadcrumb-current');
const state = { buildings: [], rooms: [], schedules: [], selectedBuilding: 'B001', selectedRoom: 'A101', view: 'overview', metadataError: '' };

const viewNames = { overview: 'Tổng quan', buildings: 'Tòa nhà', rooms: 'Phòng học', energy: 'Năng lượng', alerts: 'Cảnh báo', assistant: 'AI Assistant', reports: 'Báo cáo tuần', roi: 'Hiệu quả & ROI' };

function parseCsv(text) {
  const lines = text.trim().split(/\r?\n/);
  const headers = lines.shift().split(',');
  return lines.filter(Boolean).map(line => {
    const cells = line.split(',');
    return Object.fromEntries(headers.map((header, index) => [header, cells[index] ?? '']));
  });
}

async function loadCsv(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`Không tải được ${path} (HTTP ${response.status}).`);
  return parseCsv(await response.text());
}

async function loadMetadata() {
  const results = await Promise.allSettled([
    loadCsv('../data/raw/toa_nha.csv'),
    loadCsv('../data/raw/phong_hoc.csv'),
    loadCsv('../data/raw/thoi_khoa_bieu.csv'),
  ]);
  if (results[0].status === 'fulfilled') state.buildings = results[0].value;
  if (results[1].status === 'fulfilled') state.rooms = results[1].value;
  if (results[2].status === 'fulfilled') state.schedules = results[2].value;
  const failed = results.filter(result => result.status === 'rejected');
  if (failed.length) state.metadataError = 'Không tải được một phần metadata CSV. Hãy mở bằng máy chủ tĩnh từ thư mục gốc repository; nếu lỗi vẫn tiếp diễn, kiểm tra đường dẫn data/raw.';
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
}

function buildingRooms(buildingId) { return state.rooms.filter(room => room.building_id === buildingId); }
function buildingName(buildingId) { return state.buildings.find(item => item.building_id === buildingId)?.building_name ?? buildingId; }
function fmt(value, suffix = '') { return value === '' || value == null ? '—' : `${escapeHtml(value)}${suffix}`; }
function noticeMarkup(text) { return text ? `<div class="status-banner" role="status"><span>ⓘ</span><span>${escapeHtml(text)}</span></div>` : ''; }

function heading(title, description, actions = '') {
  return `<div class="page-heading"><div><div class="eyebrow">SMART CAMPUS ENERGY</div><h1>${title}</h1><p>${description}</p></div>${actions}</div>`;
}

function metric(label, value, foot, icon) {
  return `<article class="metric-card"><div class="metric-top"><span>${label}</span><span class="metric-icon">${icon}</span></div><div class="metric-value">${value}</div><div class="metric-foot">${foot}</div></article>`;
}

function emptyState(title, description, symbol = '⌁') {
  return `<div class="empty-card"><div class="empty-symbol" aria-hidden="true">${symbol}</div><h3>${title}</h3><p>${description}</p></div>`;
}

function buildingCard(building) {
  const rooms = buildingRooms(building.building_id);
  const capacities = rooms.reduce((sum, room) => sum + Number(room.capacity || 0), 0);
  return `<article class="building-card" tabindex="0" role="button" data-open-building="${escapeHtml(building.building_id)}" aria-label="Mở ${escapeHtml(building.building_name)}">
    <div class="building-top"><span class="building-icon">▦</span><span class="tag">${escapeHtml(building.building_id)}</span></div>
    <h3>${escapeHtml(building.building_name)}</h3><p>Thông tin cơ sở từ CSV bộ dữ liệu V1.0</p>
    <div class="building-stats"><span><b>${rooms.length}</b><small>Phòng trong danh mục</small></span><span><b>${capacities.toLocaleString('vi-VN')}</b><small>Sức chứa danh mục</small></span></div>
  </article>`;
}

function overviewView() {
  const totalCapacity = state.rooms.reduce((sum, room) => sum + Number(room.capacity || 0), 0);
  return `${heading('Tổng quan năng lượng', 'Theo dõi danh mục cơ sở và tình trạng sẵn sàng dữ liệu của campus.', '<span class="date-chip">Dataset V1.0 · 05/10–29/11/2026</span>')}
    ${noticeMarkup(state.metadataError || 'Chưa có API hoặc chuỗi số đo sensor. Các chỉ số năng lượng và AI đang để trống; thông tin danh mục bên dưới đọc từ CSV hiện có.')}
    <div class="metric-grid">
      ${metric('Tòa nhà trong danh mục', fmt(state.buildings.length), 'Metadata từ data/raw/toa_nha.csv', '▦')}
      ${metric('Phòng trong danh mục', fmt(state.rooms.length), 'Metadata từ data/raw/phong_hoc.csv', '▤')}
      ${metric('Điện năng tiêu thụ', '<span class="metric-empty">—</span>', 'Chưa có chuỗi đo được tải vào ứng dụng', '⌁')}
      ${metric('Cảnh báo đang mở', '<span class="metric-empty">—</span>', 'Chưa có kết quả detection từ TV3', '♧')}
    </div>
    <div class="section-head"><div><div class="section-label">Danh mục tòa nhà</div><div class="section-caption">Sức chứa là thông số danh mục, không phải số người hiện diện.</div></div><button class="quiet-link" data-navigate="buildings">Xem tất cả →</button></div>
    <div class="building-grid">${state.buildings.map(buildingCard).join('') || emptyState('Chưa có danh sách tòa nhà', 'Không đọc được metadata tòa nhà từ CSV.')}</div>
    <div class="section-head"><div><div class="section-label">Điện năng theo thời gian</div><div class="section-caption">Chưa có chuỗi sensor trong checkout hiện tại.</div></div><button class="quiet-link" data-navigate="energy">Mở phân tích →</button></div>
    <section class="panel"><div class="panel-title">Công suất trung bình theo khoảng 5 phút</div><div class="panel-subtitle">Trường dự kiến theo Data Dictionary: timestamp · power_kw · energy_kwh</div><div class="chart-placeholder"><div class="chart-empty"><strong>Chưa có dữ liệu biểu đồ</strong><span>Kết nối API/CSV sensor đầy đủ để hiển thị chuỗi thời gian.</span></div></div><div class="source-note">Không hiển thị đường biểu đồ giả lập. Dải thời gian mô phỏng trong Data Card: 05/10–29/11/2026 (UTC+7).</div></section>`;
}

function buildingsView() {
  return `${heading('Tòa nhà', 'Danh mục tòa nhà và sức chứa phòng theo metadata của bộ dữ liệu.', `<select class="select-control" id="building-filter" aria-label="Chọn tòa nhà"><option value="all">Tất cả tòa nhà</option>${state.buildings.map(b => `<option value="${escapeHtml(b.building_id)}">${escapeHtml(b.building_name)}</option>`).join('')}</select>`)}
    ${noticeMarkup('Thông số thiết bị và sức chứa là dữ liệu mô phỏng/giả định theo Data Card; chưa phải khảo sát cơ sở thực tế.')}
    <div class="building-grid">${state.buildings.map(buildingCard).join('') || emptyState('Chưa có metadata tòa nhà', 'Kiểm tra data/raw/toa_nha.csv.')}</div>
    <div class="section-head"><div><div class="section-label">Chi tiết tòa nhà</div><div class="section-caption">Chọn một tòa nhà để xem danh sách phòng.</div></div></div><div id="building-detail">${buildingDetail(state.selectedBuilding)}</div>`;
}

function buildingDetail(id) {
  const rooms = buildingRooms(id);
  if (!rooms.length) return emptyState('Chưa có phòng trong danh mục', 'Chọn tòa nhà khác hoặc kiểm tra metadata phòng.');
  return `<section class="panel"><div class="panel-title">${escapeHtml(buildingName(id))} <span class="tag">${escapeHtml(id)}</span></div><div class="panel-subtitle">${rooms.length} phòng · sức chứa danh mục ${rooms.reduce((a, r) => a + Number(r.capacity || 0), 0)} người</div><div class="table-wrap"><table class="room-table"><thead><tr><th>Phòng</th><th>Sức chứa</th><th>Diện tích</th><th>Công suất thiết bị danh mục</th></tr></thead><tbody>${rooms.map(room => `<tr><td><button class="room-link" data-open-room="${escapeHtml(room.room_id)}">${escapeHtml(room.room_id)}</button></td><td>${fmt(room.capacity, ' người')}</td><td>${fmt(room.area_m2, ' m²')}</td><td>AC ${fmt(room.ac_kw, ' kW')} · đèn ${fmt(room.light_kw, ' kW')}</td></tr>`).join('')}</tbody></table></div></section>`;
}

function roomsTable(rooms) {
  if (!rooms.length) return emptyState('Không tìm thấy phòng', 'Thử xóa bộ lọc hoặc chọn tòa nhà khác.', '⌕');
  return `<div class="panel table-wrap"><table class="room-table"><thead><tr><th>Phòng</th><th>Tòa nhà</th><th>Sức chứa danh mục</th><th>Diện tích</th><th>Điện năng hiện tại</th><th></th></tr></thead><tbody>${rooms.map(room => `<tr><td><button class="room-link" data-open-room="${escapeHtml(room.room_id)}">${escapeHtml(room.room_id)}</button></td><td>${escapeHtml(buildingName(room.building_id))}</td><td>${fmt(room.capacity, ' người')}</td><td>${fmt(room.area_m2, ' m²')}</td><td>—</td><td><button class="quiet-link" data-open-room="${escapeHtml(room.room_id)}">Chi tiết</button></td></tr>`).join('')}</tbody></table></div>`;
}

function roomsView() {
  const selected = state.rooms.find(room => room.room_id === state.selectedRoom) ?? state.rooms[0];
  return `${heading('Phòng học', 'Danh mục phòng và sức chứa theo tòa nhà. Dữ liệu hiện diện thời gian thực chưa khả dụng.', `<div class="filter-row"><select class="select-control" id="room-building-filter" aria-label="Lọc theo tòa nhà"><option value="all">Tất cả tòa nhà</option>${state.buildings.map(b => `<option value="${escapeHtml(b.building_id)}">${escapeHtml(b.building_name)}</option>`).join('')}</select><input class="room-search" id="room-search" type="search" placeholder="Tìm mã phòng…" aria-label="Tìm phòng học" /></div>`)}
    ${noticeMarkup('Sức chứa và diện tích là thuộc tính danh mục; không biểu thị số người đang có mặt hay tình trạng thiết bị hiện tại.')}
    <div id="room-list">${roomsTable(state.rooms)}</div>
    <div class="section-head"><div><div class="section-label">Chi tiết phòng</div><div class="section-caption">Thông số mô phỏng được ghi trong CSV; trạng thái sensor chưa kết nối.</div></div><select class="select-control" id="room-detail-select" aria-label="Chọn phòng">${state.rooms.map(room => `<option value="${escapeHtml(room.room_id)}" ${selected?.room_id === room.room_id ? 'selected' : ''}>${escapeHtml(room.room_id)}</option>`).join('')}</select></div>
    <div id="room-detail">${selected ? roomDetail(selected) : emptyState('Chưa có phòng', 'Không tìm thấy metadata phòng.')}</div>`;
}

function roomDetail(room) {
  const schedule = state.schedules.filter(row => row.room_id === room.room_id);
  return `<div class="detail-grid"><section class="panel"><div class="panel-title">${escapeHtml(room.room_id)} · ${escapeHtml(buildingName(room.building_id))}</div><div class="panel-subtitle">Metadata phòng · không phải số đo trực tiếp</div><div class="spec-grid">
    <div class="spec-cell"><span>Sức chứa danh mục</span><b>${fmt(room.capacity, ' người')}</b></div><div class="spec-cell"><span>Diện tích</span><b>${fmt(room.area_m2, ' m²')}</b></div><div class="spec-cell"><span>Điều hòa danh mục</span><b>${fmt(room.ac_kw, ' kW')}</b></div><div class="spec-cell"><span>Đèn danh mục</span><b>${fmt(room.light_kw, ' kW')}</b></div><div class="spec-cell"><span>Tải khác giả định</span><b>${fmt(room.other_kw, ' kW')}</b></div><div class="spec-cell"><span>Tải nền giả định</span><b>${fmt(room.base_kw, ' kW')}</b></div></div>
    <div class="source-note">Các công suất thiết bị do Data Card xác nhận là giả định, chưa khảo sát thực tế.</div></section>
    <section class="panel"><div class="panel-title">Lịch mô phỏng</div><div class="panel-subtitle">${schedule.length} khoảng lịch từ CSV · có thể bị hủy thực tế theo Data Card</div><div class="metric-list">${schedule.slice(0, 5).map(row => `<div><span>${escapeHtml(row.start_time)} – ${escapeHtml(row.end_time)}</span><b>${fmt(row.expected_students, ' dự kiến')}</b></div>`).join('') || '<div><span>Không có khoảng lịch trong CSV</span><b>—</b></div>'}</div>${schedule.length > 5 ? `<div class="source-note">Hiển thị 5 trên ${schedule.length} khoảng lịch.</div>` : ''}</section></div>
    <div class="section-head"><div><div class="section-label">Telemetry của phòng</div><div class="section-caption">Các trường có trong schema, chưa có chuỗi đo trong checkout.</div></div></div>${emptyState('Chưa có dữ liệu sensor', 'Khi có API/CSV telemetry, phần này có thể hiển thị công suất, nhiệt độ, độ ẩm, occupancy và trạng thái điều hòa/đèn.', '⌁')}`;
}

function energyView() {
  return `${heading('Phân tích năng lượng', 'Khung biểu đồ chuỗi thời gian theo schema sensor của dự án.', '<select class="select-control" disabled aria-label="Khoảng thời gian"><option>Khoảng thời gian · chờ dữ liệu</option></select>')}
    ${noticeMarkup('Chưa có data/processed/cam_bien_clean.csv trong checkout và chưa có REST API contract để tải dữ liệu. Không thể vẽ chuỗi năng lượng thực.')}
    <div class="metric-grid">${metric('Điện năng', '<span class="metric-empty">—</span>', 'energy_kwh · chưa có chuỗi đo', '⌁')}${metric('Công suất trung bình', '<span class="metric-empty">—</span>', 'power_kw · chưa có chuỗi đo', 'ϟ')}${metric('Nhiệt độ', '<span class="metric-empty">—</span>', 'temperature_c · chưa có chuỗi đo', '°')}${metric('Occupancy', '<span class="metric-empty">—</span>', 'occupancy_count · chưa có chuỗi đo', '♙')}</div>
    <div class="section-head"><div><div class="section-label">Chuỗi theo thời gian</div><div class="section-caption">Đơn vị và ý nghĩa trường theo docs/data_dictionary.md</div></div><select class="select-control" disabled><option>Chọn tòa nhà/phòng · chờ API</option></select></div>
    <section class="panel"><div class="panel-title">Công suất và điện năng</div><div class="panel-subtitle">timestamp · power_kw (kW) · energy_kwh (kWh / khoảng 5 phút)</div><div class="chart-placeholder"><div class="chart-empty"><strong>Biểu đồ chờ dữ liệu</strong><span>Cấu trúc vùng biểu đồ đã sẵn sàng; chưa có điểm dữ liệu để hiển thị.</span></div></div><div class="data-field-list"><span class="field-pill">temperature_c · °C</span><span class="field-pill">humidity_pct · %</span><span class="field-pill">occupancy_count · người</span><span class="field-pill">scheduled · 0/1</span><span class="field-pill">ac_on · 0/1</span><span class="field-pill">light_on · 0/1</span></div></section>`;
}

function alertsView() {
  return `${heading('Cảnh báo', 'Danh sách cảnh báo theo phòng và mức độ sẽ được nạp từ dịch vụ detection.', '<select class="select-control" disabled><option>Tất cả mức độ</option></select>')}
    ${noticeMarkup('Detection/alert API chưa được cung cấp. Các loại sự kiện mô tả trong Data Card là nhãn dữ liệu mô phỏng, không phải cảnh báo do hệ thống phát hiện.')}
    <div class="metric-grid">${metric('Đang mở', '<span class="metric-empty">—</span>', 'Chưa nhận response detection', '♧')}${metric('Đã xử lý', '<span class="metric-empty">—</span>', 'Chưa có lịch sử xử lý', '✓')}${metric('False alarm', '<span class="metric-empty">—</span>', 'Chưa có kết quả đánh giá model', '◎')}${metric('Cập nhật gần nhất', '<span class="metric-empty">—</span>', 'Chưa kết nối dịch vụ', '◷')}</div>
    <div class="section-head"><div><div class="section-label">Cảnh báo gần đây</div><div class="section-caption">Sẽ hiển thị loại, thời điểm, phòng, mức độ và nguồn detection khi có contract.</div></div></div>
    ${emptyState('Chưa có cảnh báo để hiển thị', 'Không có kết quả detection trong repository hiện tại. Trạng thái này không có nghĩa là hệ thống đã xác nhận không có sự kiện.', '♧')}`;
}

function assistantView() {
  return `${heading('AI Assistant', 'Hỏi đáp về năng lượng campus qua RAG khi dịch vụ và nguồn tài liệu sẵn sàng.', '<span class="date-chip">RAG chưa khả dụng</span>')}
    ${noticeMarkup('TV3 chưa cung cấp giao diện tích hợp hoặc API RAG trong checkout. Chat đang ở chế độ không khả dụng; không sinh câu trả lời giả.')}
    <div class="chat-layout"><section class="panel chat-panel"><div class="panel-title">Trò chuyện với SCEMS</div><div class="chat-placeholder"><div><div class="empty-symbol">✳</div><strong class="panel-title">Trợ lý chưa được kết nối</strong><p class="panel-subtitle">Cần endpoint chat, định dạng trích dẫn nguồn và chính sách lỗi từ TV3.</p></div></div><div class="chat-compose"><input type="text" placeholder="AI/RAG hiện chưa khả dụng" disabled aria-label="Tin nhắn"/><button disabled>Gửi</button></div></section>
    <aside class="panel"><div class="panel-title">Nguồn tham khảo dự kiến</div><div class="panel-subtitle">Nguồn được mô tả trong repository</div><div class="metric-list"><div><span>Data Dictionary</span><b>CSV schema</b></div><div><span>Data Card</span><b>Giới hạn dataset</b></div><div><span>API/knowledge base</span><b>Chưa cung cấp</b></div></div></aside></div>`;
}

function reportsView() {
  return `${heading('Báo cáo tuần', 'Tổng hợp tiêu thụ, cảnh báo và hoạt động theo kỳ báo cáo đã xác nhận.', '<select class="select-control" disabled><option>Tuần báo cáo · chờ dữ liệu</option></select>')}
    ${noticeMarkup('Chưa có dữ liệu sensor/API hoặc quy tắc KPI báo cáo từ nhóm. Không thể tạo báo cáo tuần có số liệu thật.')}
    <div class="metric-grid">${metric('Điện năng tuần', '<span class="metric-empty">—</span>', 'Cần dữ liệu sensor', '⌁')}${metric('So với tuần trước', '<span class="metric-empty">—</span>', 'Cần baseline so sánh', '↗')}${metric('Cảnh báo', '<span class="metric-empty">—</span>', 'Cần detection đã nghiệm thu', '♧')}${metric('Phòng hoạt động', '<span class="metric-empty">—</span>', 'Cần quy tắc xác định hoạt động', '▤')}</div>
    <div class="two-column"><section class="panel"><div class="panel-title">Tóm tắt tuần</div><div class="panel-subtitle">Các phần sẽ được điền sau khi nhóm xác nhận KPI và nguồn.</div><div class="report-list"><div class="report-row"><span>Tiêu thụ theo tòa nhà</span><b>Chưa có dữ liệu</b></div><div class="report-row"><span>Xu hướng công suất</span><b>Chưa có dữ liệu</b></div><div class="report-row"><span>Phân loại cảnh báo</span><b>Chưa có detection</b></div></div></section><section class="panel"><div class="panel-title">Nguồn và cách tính</div><div class="panel-subtitle">Cần thống nhất trước khi xuất báo cáo.</div><div class="metric-list"><div><span>Khoảng thời gian</span><b>Chưa xác nhận</b></div><div><span>Định nghĩa KPI</span><b>Chưa xác nhận</b></div><div><span>API/CSV nguồn</span><b>Chưa kết nối</b></div></div></section></div>`;
}

function roiView() {
  return `${heading('Hiệu quả & ROI', 'Giao diện khung để trình bày kịch bản hiệu quả sau khi được nhóm phê duyệt.', '<span class="date-chip">Chưa có kết quả ROI</span>')}
    <div class="roi-callout"><b>Ranh giới dữ liệu:</b> Data Card ghi giá 2.030 đ/kWh (≤1 kV) là kịch bản giả định cho dataset; cấp điện áp/hợp đồng trường chưa biết. Ground truth mô phỏng không phải khoản tiết kiệm thực tế. Cần TV1/nhóm xác nhận công thức, giả định và đầu vào trước khi tính ROI.</div>
    <div class="metric-grid">${metric('Điện năng tiết kiệm', '<span class="metric-empty">—</span>', 'Chưa có baseline và detection nghiệm thu', '⌁')}${metric('Chi phí tiết kiệm', '<span class="metric-empty">—</span>', 'Chưa xác nhận biểu giá áp dụng', '₫')}${metric('Chi phí đầu tư', '<span class="metric-empty">—</span>', 'Chưa có đầu vào chi phí', '◈')}${metric('Thời gian hoàn vốn', '<span class="metric-empty">—</span>', 'Chưa có công thức/đầu vào', '◷')}</div>
    <div class="section-head"><div><div class="section-label">Kịch bản ROI</div><div class="section-caption">Chỉ điền sau khi xác nhận nguồn và giả định.</div></div></div>
    <div class="two-column"><section class="panel"><div class="panel-title">Đầu vào cần được duyệt</div><div class="metric-list"><div><span>Baseline tiêu thụ</span><b>Chưa có</b></div><div><span>Tỷ lệ tiết kiệm quy trách nhiệm AI</span><b>Chưa có</b></div><div><span>Giá điện / cấp áp / VAT</span><b>Chưa xác nhận</b></div><div><span>Chi phí đầu tư & vận hành</span><b>Chưa có</b></div></div></section><section class="panel"><div class="panel-title">Kết quả</div><div class="chart-placeholder"><div class="chart-empty"><strong>Chưa đủ dữ liệu để tính</strong><span>Không dùng simulated_waste_kwh như khoản tiết kiệm thực tế.</span></div></div></section></div>`;
}

const renderers = { overview: overviewView, buildings: buildingsView, rooms: roomsView, energy: energyView, alerts: alertsView, assistant: assistantView, reports: reportsView, roi: roiView };

function render() {
  const renderView = renderers[state.view] || overviewView;
  root.innerHTML = renderView();
  breadcrumb.textContent = viewNames[state.view] || viewNames.overview;
  document.querySelectorAll('.nav-link').forEach(link => link.classList.toggle('active', link.dataset.view === state.view));
  notice.hidden = true;
}

function navigate(view) { state.view = view; render(); root.focus({ preventScroll: true }); window.scrollTo({ top: 0, behavior: 'smooth' }); }

function updateRoomList() {
  const buildingId = document.querySelector('#room-building-filter')?.value || 'all';
  const query = (document.querySelector('#room-search')?.value || '').trim().toLowerCase();
  const filtered = state.rooms.filter(room => (buildingId === 'all' || room.building_id === buildingId) && room.room_id.toLowerCase().includes(query));
  const target = document.querySelector('#room-list');
  if (target) target.innerHTML = roomsTable(filtered);
}

document.addEventListener('click', event => {
  const nav = event.target.closest('[data-view], [data-navigate]');
  if (nav) { navigate(nav.dataset.view || nav.dataset.navigate); return; }
  const building = event.target.closest('[data-open-building]');
  if (building) { state.selectedBuilding = building.dataset.openBuilding; if (state.view !== 'buildings') navigate('buildings'); else render(); return; }
  const room = event.target.closest('[data-open-room]');
  if (room) { state.selectedRoom = room.dataset.openRoom; navigate('rooms'); return; }
});

document.addEventListener('keydown', event => {
  const building = event.target.closest('[data-open-building]');
  if (building && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); state.selectedBuilding = building.dataset.openBuilding; navigate('buildings'); }
});

document.addEventListener('change', event => {
  if (event.target.id === 'building-filter') { state.selectedBuilding = event.target.value === 'all' ? state.buildings[0]?.building_id : event.target.value; render(); }
  if (event.target.id === 'room-building-filter') updateRoomList();
  if (event.target.id === 'room-detail-select') {
    state.selectedRoom = event.target.value;
    const room = state.rooms.find(item => item.room_id === state.selectedRoom);
    const target = document.querySelector('#room-detail');
    if (target && room) target.innerHTML = roomDetail(room);
  }
});
document.addEventListener('input', event => { if (event.target.id === 'room-search') updateRoomList(); });

await loadMetadata();
if (!getApiAvailability()) document.querySelector('.system-state').innerHTML = '<i></i>API chưa kết nối';
render();
